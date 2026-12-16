from flask import Flask, jsonify, render_template, request, send_file
from pathlib import Path
from threading import Thread, Lock
import os, re, subprocess, uuid, webbrowser, random

BASE = Path(__file__).resolve().parent
DEFAULT_FOLDER = BASE / "current"
USER_AUDIO_DIR = BASE / "user_audio"
BGMUSIC_DIR = BASE / "bgmusic"
# Ensure all application work directories exist on every startup.
for work_dir in (DEFAULT_FOLDER, USER_AUDIO_DIR, BGMUSIC_DIR):
    work_dir.mkdir(parents=True, exist_ok=True)
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".avif"}
AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma", ".aiff", ".aif"}
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024
lock = Lock()
state = {"running": False, "folder": str(DEFAULT_FOLDER), "items": [], "logs": [], "results": [], "formats": {}, "error": None}


def natural_key(path):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", path.name)]

def get_ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def probe_image(ffmpeg, path):
    result = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-frames:v", "1", "-f", "null", "-"], capture_output=True, text=True, timeout=20)
    return result.returncode == 0

def probe_audio(ffmpeg, path):
    result = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-f", "null", "-"], capture_output=True, text=True, timeout=60)
    return result.returncode == 0

def audio_duration(path):
    from mutagen import File as MutagenFile
    obj = MutagenFile(str(path))
    if obj is None or not getattr(obj, "info", None) or not getattr(obj.info, "length", 0):
        return None
    return float(obj.info.length)

def locate_audio(folder, format_token):
    # The aspect-ratio token may appear anywhere in the filename.
    token = format_token.lower()
    matches = sorted(
        [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS and token in p.stem.lower()],
        key=natural_key,
    )
    return matches[0] if matches else None

def format_elapsed(seconds):
    total = max(0, int(round(float(seconds or 0))))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}" if hours else f"{minutes:02d}:{secs:02d}"

def inspect_audio(path):
    if not path or path.suffix.lower() not in AUDIO_EXTS or not path.is_file():
        return {"valid": False, "file": None, "duration": None}
    try:
        duration = audio_duration(path)
        valid = bool(duration and probe_audio(get_ffmpeg(), path))
        return {"valid": valid, "file": path.name if valid else None, "duration": round(duration, 1) if valid else None}
    except Exception:
        return {"valid": False, "file": None, "duration": None}

def scan(folder):
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise ValueError("La carpeta seleccionada no existe o no es accesible.")
    ffmpeg = get_ffmpeg()
    candidates = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS], key=natural_key)
    valid_images, invalid_images = [], []
    for p in candidates:
        (valid_images if probe_image(ffmpeg, p) else invalid_images).append(p)
    audio = {}
    for fmt, token in (("9:16", "9-16"), ("16:9", "16-9")):
        audio[fmt] = inspect_audio(locate_audio(folder, token))
    music_tracks = []
    for track in sorted([p for p in BGMUSIC_DIR.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS], key=natural_key):
        info = inspect_audio(track)
        if info["valid"]:
            music_tracks.append({"file": track.name, "duration": info["duration"]})
    chosen_music = random.choice(music_tracks) if music_tracks else None
    music = {"valid": bool(music_tracks), **({"file": chosen_music["file"], "duration": chosen_music["duration"]} if chosen_music else {"file": None, "duration": None})}
    return {"folder": str(folder), "images": [p.name for p in valid_images], "invalid_images": [p.name for p in invalid_images], "image_count": len(valid_images), "audio": audio, "music": music, "music_tracks": music_tracks}

def log(message):
    with lock:
        state["logs"].append(message)
        state["logs"] = state["logs"][-250:]

def resolve_audio(token, folder=None):
    if not token:
        return None
    safe_name = Path(token).name
    custom = (USER_AUDIO_DIR / safe_name).resolve()
    if custom.parent == USER_AUDIO_DIR.resolve() and custom.is_file():
        return custom
    bgmusic = (BGMUSIC_DIR / safe_name).resolve()
    if bgmusic.parent == BGMUSIC_DIR.resolve() and bgmusic.is_file() and bgmusic.suffix.lower() in AUDIO_EXTS:
        return bgmusic
    if folder is not None:
        local_folder = Path(folder).resolve()
        local = (local_folder / safe_name).resolve()
        if local.parent == local_folder and local.is_file() and local.suffix.lower() in AUDIO_EXTS:
            return local
    raise ValueError("El archivo de audio seleccionado ya no está disponible. Vuelve a cargarlo.")

def worker(folder, ordered_images, selected_formats, audio_files, music_file, settings, silent):
    from engine import generate
    try:
        ffmpeg = get_ffmpeg()
        results = []
        for fmt in selected_formats:
            audio = resolve_audio(audio_files.get(fmt), folder)
            music = resolve_audio(music_file, folder) if music_file else None
            log(f"Preparando vídeo {fmt}: {len(ordered_images)} imágenes" + (f" · locución {audio.name}" if audio else " · sin locución") + (f" · música {music.name}" if music else " · sin música"))
            log(f"Codificando vídeo {fmt} con FFmpeg…")
            last_logged = {"percent": -1, "time": 0}
            def emit(event):
                if event.get("type") == "progress":
                    with lock:
                        state["formats"][event["format"]] = event
                    now = event.get("elapsed", 0)
                    pct = event.get("percent", 0)
                    if pct >= 100 or pct - last_logged["percent"] >= 2 or now - last_logged["time"] >= 2:
                        log(f"Generando {fmt}: {pct:.2f}% · {now}s")
                        last_logged.update({"percent": pct, "time": now})
            try:
                result = generate(ffmpeg, folder, [Path(folder) / n for n in ordered_images], audio, music, fmt, settings.get(fmt, {}), silent, emit)
                results.append({"format": fmt, "ok": True, **result})
                # Mark this format as complete so its UI clock remains frozen.
                with lock:
                    state["formats"][fmt] = {**state["formats"].get(fmt, {}), "format": fmt, "percent": 100, "elapsed": result.get("seconds", 0), "complete": True}
                log(f"✓ Vídeo {fmt} generado: {result['file']} · Tiempo de generación: {format_elapsed(result.get('seconds', 0))}")
            except Exception as exc:
                results.append({"format": fmt, "ok": False, "error": str(exc)})
                log(f"✕ Error en {fmt}: {exc}")
        with lock:
            state["results"] = results
            state["running"] = False
    except Exception as exc:
        log(f"ERROR: {exc}")
        with lock:
            state["error"] = str(exc)
            state["running"] = False

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/scan")
def api_scan():
    folder = request.args.get("folder") or str(DEFAULT_FOLDER)
    try:
        result = scan(folder)
        with lock:
            state["folder"] = result["folder"]
            state["items"] = result["images"]
        return jsonify({"ok": True, **result})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

@app.post("/api/pick-folder")
def pick_folder():
    initial = state.get("folder", str(DEFAULT_FOLDER)).replace("'", "''")
    script = ("Add-Type -AssemblyName System.Windows.Forms; $d = New-Object System.Windows.Forms.FolderBrowserDialog; "
              f"$d.SelectedPath = '{initial}'; $d.Description = 'Seleccionar carpeta de trabajo'; "
              "if ($d.ShowDialog() -eq 'OK') { [Console]::Write($d.SelectedPath) }")
    try:
        result = subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-Command", script], capture_output=True, text=True, timeout=300)
        selected = result.stdout.strip()
    except Exception as exc:
        return jsonify({"ok": False, "error": f"No se pudo abrir el selector: {exc}"}), 500
    return jsonify({"ok": True, "folder": selected}) if selected else jsonify({"ok": False, "cancelled": True})

@app.post("/api/open-folder")
def open_folder():
    folder = Path(request.json.get("folder") or str(DEFAULT_FOLDER)).expanduser().resolve()
    if not folder.is_dir():
        return jsonify({"ok": False, "error": "Folder not found."}), 400
    try:
        if os.name == "nt":
            subprocess.Popen(["explorer.exe", str(folder)])
        else:
            subprocess.Popen(["xdg-open", str(folder)])
        return jsonify({"ok": True})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

@app.post("/api/add-images")
def add_images():
    folder = Path(request.form.get("folder") or str(DEFAULT_FOLDER)).expanduser().resolve()
    if not folder.is_dir():
        return jsonify({"ok": False, "error": "Folder not found."}), 400
    files = request.files.getlist("files")
    if not files:
        return jsonify({"ok": False, "error": "No images selected."}), 400
    saved = []
    ffmpeg = get_ffmpeg()
    for uploaded in files:
        name = Path(uploaded.filename or "").name
        if not name or Path(name).suffix.lower() not in IMAGE_EXTS:
            continue
        dest = folder / name
        if dest.exists():
            stem, suffix, n = dest.stem, dest.suffix, 1
            while (folder / f"{stem}_{n}{suffix}").exists(): n += 1
            dest = folder / f"{stem}_{n}{suffix}"
        uploaded.save(dest)
        if probe_image(ffmpeg, dest): saved.append(dest.name)
        else: dest.unlink(missing_ok=True)
    return jsonify({"ok": True, "files": saved})



@app.post("/api/pick-audio")
def pick_audio():
    fmt = request.form.get("format")
    kind = request.form.get("kind", "locution")
    uploaded = request.files.get("file")
    if kind not in ("locution", "music") or (kind == "locution" and fmt not in ("9:16", "16:9")):
        return jsonify({"ok": False, "error": "Selección de audio no válida."}), 400
    if not uploaded or Path(uploaded.filename or "").suffix.lower() not in AUDIO_EXTS:
        return jsonify({"ok": False, "error": "Selecciona un archivo de audio compatible."}), 400
    ext = Path(uploaded.filename).suffix.lower()
    token = f"{uuid.uuid4().hex}{ext}"
    dest = USER_AUDIO_DIR / token
    uploaded.save(dest)
    info = inspect_audio(dest)
    if not info["valid"]:
        dest.unlink(missing_ok=True)
        return jsonify({"ok": False, "error": "El archivo no es un audio válido o FFmpeg no puede leerlo."}), 400
    return jsonify({"ok": True, "token": token, "file": uploaded.filename, "duration": info["duration"]})

@app.get("/api/bgmusic")
def list_bgmusic():
    tracks = []
    for path in sorted([p for p in BGMUSIC_DIR.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS], key=natural_key):
        info = inspect_audio(path)
        if info["valid"]:
            tracks.append({"file": path.name, "duration": info["duration"]})
    return jsonify({"ok": True, "tracks": tracks})

@app.get("/api/bgmusic/<path:name>")
def bgmusic_file(name):
    path = (BGMUSIC_DIR / Path(name).name).resolve()
    if path.parent != BGMUSIC_DIR.resolve() or path.suffix.lower() not in AUDIO_EXTS or not path.is_file():
        return "No encontrado", 404
    return send_file(path, conditional=True)

@app.get("/api/open-bgmusic")
def open_bgmusic():
    try:
        if os.name == "nt": subprocess.Popen(["explorer.exe", str(BGMUSIC_DIR)])
        else: subprocess.Popen(["xdg-open", str(BGMUSIC_DIR)])
        return jsonify({"ok": True})
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

@app.get("/api/image")
def image_file():
    folder = Path(request.args.get("folder", str(DEFAULT_FOLDER))).expanduser().resolve()
    name = request.args.get("name", "")
    path = (folder / name).resolve()
    if path.parent != folder or path.suffix.lower() not in IMAGE_EXTS or not path.is_file():
        return "No encontrado", 404
    return send_file(path)

@app.get("/api/output")
def output_file():
    folder = Path(request.args.get("folder", str(DEFAULT_FOLDER))).expanduser().resolve()
    name = request.args.get("name", "")
    path = (folder / name).resolve()
    if path.parent != folder or path.suffix.lower() != ".mp4" or not path.is_file():
        return "No encontrado", 404
    return send_file(path, as_attachment=False)

@app.post("/api/start")
def start():
    data = request.get_json(force=True)
    folder = Path(data.get("folder", str(DEFAULT_FOLDER))).expanduser().resolve()
    order = data.get("images", [])
    formats = data.get("formats", [])
    audio_files = data.get("audio", {})
    music_file = data.get("music")
    silent = bool(data.get("silent", False))
    try:
        fresh = scan(folder)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    if not order or not set(order).issubset(set(fresh["images"])) or len(order) != len(set(order)):
        return jsonify({"ok": False, "error": "La lista de imágenes ha cambiado. Vuelve a cargar la carpeta."}), 400
    if not formats or any(f not in ("9:16", "16:9") for f in formats):
        return jsonify({"ok": False, "error": "Selecciona al menos un formato."}), 400
    try:
        for fmt in formats:
            token = audio_files.get(fmt)
            if token:
                custom = resolve_audio(token, folder)
                if not inspect_audio(custom)["valid"]:
                    raise ValueError(f"La locución seleccionada para {fmt} no es válida.")
        if music_file:
            resolve_audio(music_file, folder)
        if not silent and not music_file and not any(audio_files.get(fmt) for fmt in formats):
            raise ValueError("No hay ninguna pista de audio. Marca 'Crear vídeo sin audio' para continuar.")
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    if silent:
        audio_files = {f: None for f in formats}
        music_file = None
    settings = data.get("settings", {})
    with lock:
        if state["running"]:
            return jsonify({"ok": False, "error": "Ya hay una generación en curso."}), 409
        state.update({"running": True, "folder": str(folder), "logs": [], "results": [], "formats": {}, "error": None})
    Thread(target=worker, args=(folder, order, formats, audio_files, music_file, settings, silent), daemon=True).start()
    return jsonify({"ok": True})

@app.get("/api/status")
def status():
    with lock:
        return jsonify({k: v for k, v in state.items() if k != "items"})

# Generador de locuciones (TTS). Es opcional: si falla, VSG arranca igualmente.
def current_work_folder():
    with lock:
        return Path(state["folder"])

try:
    from tts import register_tts
    register_tts(app, current_work_folder, get_ffmpeg)
except Exception as exc:  # pragma: no cover
    print(f"Generador de locuciones no disponible: {exc}")

if __name__ == "__main__":
    import threading
    threading.Timer(1.2, lambda: webbrowser.open("http://127.0.0.1:8765")).start()
    app.run(host="127.0.0.1", port=8765, debug=False, threaded=True)
