"""Endpoints /api/tts/* (Blueprint de Flask)."""
import atexit

from flask import Blueprint, jsonify, request

from . import engine as eng
from .tasks import MAX_TEXT_CHARS, TaskError, TaskManager
from .voices import DEFAULT_VOICE, VOICES

MAX_BODY = 4 * 1024 * 1024


def register_tts(app, get_work_folder, get_ffmpeg):
    """Registra la API TTS. `get_work_folder()` devuelve la carpeta de trabajo (servidor)."""
    bp = Blueprint("tts", __name__, url_prefix="/api/tts")
    tasks = TaskManager(get_work_folder, get_ffmpeg)
    atexit.register(eng.engine.unload)

    def fail(exc):
        body = {"ok": False, "error": exc.message, "code": exc.code, "field": exc.field, **exc.extra}
        return jsonify(body), exc.status

    @bp.get("/status")
    def status():
        return jsonify({
            "ok": True,
            "engine": eng.status(),
            "loaded": eng.engine.loaded,
            "voices": list(VOICES),
            "default_voice": DEFAULT_VOICE,
            "limits": {"max_chars": MAX_TEXT_CHARS, "speed_min": eng.SPEED_MIN, "speed_max": eng.SPEED_MAX},
            "task": tasks.snapshot(),
        })

    @bp.get("/task")
    def task():
        return jsonify({"ok": True, "task": tasks.snapshot()})

    @bp.post("/generate")
    def generate():
        if (request.content_length or 0) > MAX_BODY:
            return jsonify({"ok": False, "error": "El texto es demasiado grande.", "code": "text_too_long"}), 413
        try:
            return jsonify({"ok": True, **tasks.start_generation(request.get_json(silent=True))}), 202
        except TaskError as exc:
            return fail(exc)

    @bp.post("/download-models")
    def download_models():
        try:
            return jsonify({"ok": True, **tasks.start_download()}), 202
        except TaskError as exc:
            return fail(exc)

    app.register_blueprint(bp)
    return tasks
