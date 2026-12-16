"""Nombres de archivo seguros, codificación MP3 por tubería y validación."""
import os
import re
import subprocess
import threading
import unicodedata

import numpy as np

from .engine import SAMPLE_RATE

MAX_STEM = 100
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}




def sanitize_filename(raw):
    """Devuelve un nombre `xxx.mp3` válido en Windows o lanza ValueError.

    Se rechazan los nombres que parecen rutas (/, \\, :) en lugar de recortarlos
    en silencio. El resto de caracteres no permitidos se sustituyen por `_`.
    """
    if not isinstance(raw, str):
        raise ValueError("Escribe un nombre para el archivo.")
    name = unicodedata.normalize("NFC", raw).strip()
    if re.search(r"[/\\:]", name):
        raise ValueError("El nombre no puede contener rutas ni los caracteres / \\ :")
    name = re.sub(r"\.mp3$", "", name, flags=re.IGNORECASE)
    name = re.sub(r'[<>"|?*\x00-\x1f]', "_", name)
    name = name.strip(" .")
    if not name:
        raise ValueError("Escribe un nombre para el archivo.")
    name = name[:MAX_STEM].rstrip(" .")
    if name.split(".")[0].upper() in _RESERVED:
        raise ValueError("Ese nombre está reservado por Windows. Elige otro.")
    return f"{name}.mp3"


class Mp3Encoder:
    """Codifica PCM float32 mono a MP3 mediante FFmpeg, sin WAV intermedio."""

    def __init__(self, ffmpeg, dest):
        self.dest = dest
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
               "-f", "f32le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", "pipe:0",
               "-c:a", "libmp3lame", "-b:a", "128k", "-ar", "44100", "-ac", "1",
               "-f", "mp3", str(dest)]
        self._proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._err = []
        self._reader = threading.Thread(target=self._drain, daemon=True)
        self._reader.start()

    def _drain(self):
        for line in self._proc.stderr:
            line = line.decode("utf-8", "replace").strip()
            if line:
                self._err.append(line)

    def write(self, samples):
        data = np.clip(np.asarray(samples, dtype=np.float32), -1.0, 1.0)
        try:
            self._proc.stdin.write(data.tobytes())
        except (BrokenPipeError, OSError):
            raise RuntimeError("FFmpeg se detuvo: " + " ".join(self._err[-3:]))

    def finish(self):
        try:
            self._proc.stdin.close()
        except OSError:
            pass
        code = self._proc.wait(timeout=120)
        self._reader.join(timeout=2)
        if code:
            raise RuntimeError("FFmpeg no pudo crear el MP3: " + " ".join(self._err[-3:]))

    def abort(self):
        try:
            self._proc.stdin.close()
        except OSError:
            pass
        if self._proc.poll() is None:
            self._proc.kill()
        self._proc.wait()


def validate_mp3(ffmpeg, path, expected_seconds):
    """Comprueba que FFmpeg decodifica el MP3 y que la duración es coherente."""
    from mutagen import File as MutagenFile
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise RuntimeError("El MP3 generado está vacío.")
    probe = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-f", "null", "-"],
                           capture_output=True, text=True, timeout=120,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if probe.returncode:
        raise RuntimeError("El MP3 generado no es válido.")
    info = MutagenFile(str(path))
    length = float(getattr(getattr(info, "info", None), "length", 0) or 0)
    if length <= 0 or abs(length - expected_seconds) > max(1.0, expected_seconds * 0.05):
        raise RuntimeError("La duración del MP3 no coincide con el audio generado.")
    return length
