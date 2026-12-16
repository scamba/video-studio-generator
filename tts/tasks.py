"""Gestor de tareas TTS: una sola tarea a la vez, ejecutada en segundo plano."""
import logging
import os
import threading
import time
import traceback
import uuid
from pathlib import Path

import numpy as np

from . import engine as eng
from .audio import Mp3Encoder, sanitize_filename, validate_mp3
from .text import split_text
from .voices import DEFAULT_VOICE, is_valid_voice

log = logging.getLogger("vsg.tts")
MAX_TEXT_CHARS = 300_000


class TaskError(Exception):
    def __init__(self, code, message, status=400, field=None, **extra):
        super().__init__(message)
        self.code, self.message, self.status, self.field, self.extra = code, message, status, field, extra


def _idle():
    return {"kind": None, "id": None, "state": "idle", "message": "", "detail": "", "progress": None,
            "step": 0, "steps": 0, "file": None, "duration": None, "error": None, "error_code": None, "started": None, "finished": None}


class TaskManager:
    def __init__(self, get_folder, get_ffmpeg):
        self._get_folder, self._get_ffmpeg = get_folder, get_ffmpeg
        self._lock = threading.Lock()
        self._busy = False
        self._state = _idle()

    # ---- estado ----
    def snapshot(self):
        with self._lock:
            s = dict(self._state)
        end = s["finished"] or time.time()
        s["elapsed"] = round(end - s["started"], 1) if s["started"] else 0
        s["busy"] = self._busy
        return s

    def _set(self, **kw):
        with self._lock:
            self._state.update(kw)

    def _begin(self, kind):
        with self._lock:
            if self._busy:
                raise TaskError("busy", "Ya hay una tarea de voz en curso. Espera a que termine.", 409, busy=True)
            self._busy = True
            self._state = {**_idle(), "kind": kind, "id": uuid.uuid4().hex, "state": "preparing",
                           "started": time.time()}
            return self._state["id"]

    def _end(self):
        with self._lock:
            self._state["finished"] = time.time()
            self._busy = False

    # ---- generación ----
    def start_generation(self, payload):
        text, voice, speed, name, overwrite = self._validate(payload)
        folder = Path(self._get_folder())
        if not folder.is_dir():
            raise TaskError("folder_missing", "La carpeta de trabajo no existe o no es accesible.")
        target = folder / name
        if target.resolve().parent != folder.resolve():
            raise TaskError("bad_name", "Nombre de archivo no válido.", field="filename")
        if target.exists() and not target.is_file():
            raise TaskError("bad_name", "Ya existe una carpeta con ese nombre.", field="filename")
        if target.exists() and not overwrite:
            raise TaskError("exists", f"Ya existe {name} en la carpeta de trabajo.", 409, field="filename",
                            exists=True, file=name)
        task_id = self._begin("generate")
        self._set(message="Preparando motor…", file=name)
        threading.Thread(target=self._run_generation, args=(text, voice, speed, target, overwrite),
                         daemon=True, name="tts-generate").start()
        return {"id": task_id, "file": name}

    def _validate(self, p):
        if not isinstance(p, dict):
            raise TaskError("bad_request", "Solicitud no válida.")
        text = p.get("text")
        if not isinstance(text, str) or not text.strip():
            raise TaskError("text_empty", "Escribe o pega el texto de la locución.", field="text")
        if len(text) > MAX_TEXT_CHARS:
            raise TaskError("text_too_long", f"El texto supera el máximo de {MAX_TEXT_CHARS:,} caracteres.", field="text")
        voice = p.get("voice", DEFAULT_VOICE)
        if not is_valid_voice(voice):
            raise TaskError("bad_voice", "Selecciona una voz válida.", field="voice")
        speed = p.get("speed", 1.0)
        if isinstance(speed, bool) or not isinstance(speed, (int, float)) or not (eng.SPEED_MIN <= speed <= eng.SPEED_MAX):
            raise TaskError("bad_speed", f"La velocidad debe estar entre {eng.SPEED_MIN} y {eng.SPEED_MAX}.", field="speed")
        try:
            name = sanitize_filename(p.get("filename"))
        except ValueError as exc:
            raise TaskError("bad_name", str(exc), field="filename")
        overwrite = p.get("overwrite", False)
        if not isinstance(overwrite, bool):
            raise TaskError("bad_request", "Solicitud no válida.")
        return text, voice, float(speed), name, overwrite

    def _run_generation(self, text, voice, speed, target, overwrite):
        tmp, encoder, gen = None, None, None
        try:
            eng.ensure_ready()
            segments = split_text(text)
            if not segments:
                raise TaskError("no_speech", "El texto no contiene nada que se pueda pronunciar.")
            ffmpeg = self._get_ffmpeg()
            eng.engine.load()
            self._set(state="generating", message="Generando locución…", progress=0.0,
                      step=0, steps=len(segments))
            tmp = target.with_name(f".{uuid.uuid4().hex[:8]}.mp3.part")
            encoder = Mp3Encoder(ffmpeg, tmp)
            total_chars = sum(len(s.text) for s in segments) or 1
            done_chars = samples = 0
            gen = eng.engine.synthesize([s.text for s in segments], voice, speed)
            for i, audio in gen:
                if audio.size:
                    encoder.write(audio)
                    samples += audio.size
                    pause = segments[i].pause
                    if pause:
                        silence = np.zeros(int(pause * eng.SAMPLE_RATE), dtype=np.float32)
                        encoder.write(silence)
                        samples += silence.size
                done_chars += len(segments[i].text)
                self._set(progress=min(1.0, done_chars / total_chars), step=i + 1)
            if samples == 0:
                raise TaskError("no_speech", "El texto no contiene nada que se pueda pronunciar.")
            self._set(state="converting", message="Convirtiendo audio…", progress=None, detail="")
            encoder.finish()
            encoder = None
            duration = validate_mp3(ffmpeg, tmp, samples / eng.SAMPLE_RATE)
            if target.exists() and not overwrite:
                raise TaskError("exists", f"{target.name} se creó mientras se generaba la locución.")
            try:
                os.replace(tmp, target)
            except PermissionError:
                raise TaskError("save_failed", f"No se pudo guardar {target.name}. Cierra cualquier programa que lo esté usando.")
            tmp = None
            self._set(state="done", message="Finalizado", progress=1.0, detail="",
                      file=target.name, duration=round(duration, 1))
        except TaskError as exc:
            self._set(state="error", message=exc.message, error=exc.message, error_code=exc.code)
        except eng.EngineError as exc:
            self._set(state="error", message=exc.message, error=exc.message, error_code=exc.code)
        except Exception as exc:
            log.error("Fallo al generar la locución:\n%s", traceback.format_exc())
            msg = f"Error inesperado al generar la locución: {exc}"
            self._set(state="error", message=msg, error=msg, error_code="unexpected")
        finally:
            if hasattr(gen, "close"):
                gen.close()
            if encoder is not None:
                encoder.abort()
            if tmp is not None:
                Path(tmp).unlink(missing_ok=True)
            self._end()

    # ---- descarga de modelos ----
    def start_download(self):
        st = eng.status()
        if not st["installed"]:
            code = "python_unsupported" if not st["python_ok"] else "engine_missing"
            raise TaskError(code, "El motor de locuciones no está instalado en este Python.", 400)
        if st["models_ready"]:
            raise TaskError("models_ready", "Los modelos ya están descargados.", 400)
        task_id = self._begin("download")
        self._set(state="downloading", message="Descargando modelo de voz…")
        threading.Thread(target=self._run_download, daemon=True, name="tts-download").start()
        return {"id": task_id}

    def _run_download(self):
        try:
            def progress(i, n, rel):
                self._set(step=i + 1, steps=n, detail=rel)
            eng.download_models(progress)
            self._set(state="done", message="Modelo descargado", detail="", progress=1.0)
        except eng.EngineError as exc:
            self._set(state="error", message=exc.message, error=exc.message, error_code=exc.code)
        except Exception as exc:
            log.error("Fallo en la descarga:\n%s", traceback.format_exc())
            self._set(state="error", message=str(exc), error=str(exc), error_code="unexpected")
        finally:
            self._end()
