"""Motor Kokoro-82M: comprobación de instalación, modelos locales y síntesis.

Todo el trabajo pesado (torch, kokoro) se importa de forma perezosa para que
VSG arranque igual que siempre cuando el generador no está instalado.
"""
import gc
import importlib.util
import os
import sys
import threading
from pathlib import Path

os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")

REPO_ID = "hexgrad/Kokoro-82M"
CONFIG_FILE = "config.json"
WEIGHTS_FILE = "kokoro-v1_0.pth"
LANG_CODE = "e"  # español (espeak-ng "es")
SAMPLE_RATE = 24000
SPEED_MIN, SPEED_MAX = 0.5, 2.0
APPROX_MODEL_MB = 330
MODEL_DIR = Path(__file__).resolve().parent.parent / "models" / "kokoro"
PYTHON_MIN, PYTHON_MAX = (3, 10), (3, 12)  # rango que declara kokoro 0.9.x
REQUIRED_PACKAGES = ("kokoro", "torch", "misaki", "espeakng_loader", "phonemizer")


class EngineError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def python_supported():
    return PYTHON_MIN <= sys.version_info[:2] <= PYTHON_MAX


def missing_packages():
    missing = []
    for name in REQUIRED_PACKAGES:
        try:
            if importlib.util.find_spec(name) is None:
                missing.append(name)
        except (ImportError, ValueError):
            missing.append(name)
    return missing


def required_model_files():
    from .voices import voice_file, voice_ids
    return [CONFIG_FILE, WEIGHTS_FILE] + [voice_file(v) for v in voice_ids()]


def missing_model_files():
    return [f for f in required_model_files()
            if not (MODEL_DIR / f).is_file() or (MODEL_DIR / f).stat().st_size == 0]


def status():
    pkgs = missing_packages()
    models = missing_model_files()
    return {
        "python_ok": python_supported(),
        "python_version": f"{sys.version_info.major}.{sys.version_info.minor}",
        "python_range": "3.10–3.12",
        "installed": python_supported() and not pkgs,
        "missing_packages": pkgs,
        "models_ready": not models,
        "missing_models": models,
        "model_size_mb": APPROX_MODEL_MB,
    }


def ensure_ready():
    st = status()
    if not st["python_ok"]:
        raise EngineError("python_unsupported",
                          f"El generador de locuciones requiere Python {st['python_range']} (detectado {st['python_version']}).")
    if st["missing_packages"]:
        raise EngineError("engine_missing", "El motor de locuciones no está instalado. Ejecuta INSTALL_TTS.bat.")
    if not st["models_ready"]:
        raise EngineError("models_missing", "Faltan los modelos de voz. Descárgalos desde la sección de locuciones.")


def download_models(progress=None):
    """Descarga los archivos que falten a MODEL_DIR (acción explícita del usuario)."""
    try:
        from huggingface_hub import hf_hub_download
    except ImportError:
        raise EngineError("engine_missing", "El motor de locuciones no está instalado. Ejecuta INSTALL_TTS.bat.")
    files = required_model_files()
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for i, rel in enumerate(files):
        if progress:
            progress(i, len(files), rel)
        if (MODEL_DIR / rel).is_file() and (MODEL_DIR / rel).stat().st_size > 0:
            continue
        try:
            hf_hub_download(repo_id=REPO_ID, filename=rel, local_dir=str(MODEL_DIR))
        except Exception as exc:
            raise EngineError("download_failed", f"No se pudo descargar {rel}. Comprueba tu conexión a Internet. ({exc})")
    still = missing_model_files()
    if still:
        raise EngineError("download_failed", "La descarga terminó, pero faltan archivos: " + ", ".join(still))


class KokoroEngine:
    """Mantiene una única instancia del modelo en CPU mientras VSG está abierto."""

    def __init__(self):
        self._load_lock = threading.Lock()
        self._infer_lock = threading.Lock()
        self._pipeline = None
        self._voices = {}

    @property
    def loaded(self):
        return self._pipeline is not None

    def load(self):
        with self._load_lock:
            if self._pipeline is not None:
                return
            ensure_ready()
            try:
                from kokoro import KModel, KPipeline
                model = KModel(repo_id=REPO_ID, config=str(MODEL_DIR / CONFIG_FILE),
                               model=str(MODEL_DIR / WEIGHTS_FILE)).to("cpu").eval()
                self._pipeline = KPipeline(lang_code=LANG_CODE, repo_id=REPO_ID, model=model)
            except EngineError:
                raise
            except Exception as exc:
                self._pipeline = None
                raise EngineError("load_failed", f"No se pudo iniciar el motor de voz: {exc}")

    def _voice_pack(self, voice_id):
        pack = self._voices.get(voice_id)
        if pack is None:
            import torch
            from .voices import voice_file
            pack = torch.load(str(MODEL_DIR / voice_file(voice_id)), weights_only=True)
            self._voices[voice_id] = pack
        return pack

    def synthesize(self, texts, voice_id, speed):
        """Generador: produce (índice, ndarray float32 a 24 kHz) por cada texto."""
        import numpy as np
        import torch
        self.load()
        with self._infer_lock, torch.no_grad():
            pack = self._voice_pack(voice_id)
            for i, text in enumerate(texts):
                parts = []
                for result in self._pipeline(text, voice=pack, speed=speed, split_pattern=None):
                    audio = result.audio
                    if audio is not None:
                        parts.append(audio.detach().cpu().numpy().astype(np.float32, copy=False))
                yield i, (np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32))

    def unload(self):
        with self._load_lock:
            self._pipeline = None
            self._voices.clear()
        gc.collect()


engine = KokoroEngine()
