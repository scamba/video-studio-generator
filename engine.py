"""Motor FFmpeg para generar vídeos con ajustes independientes por formato."""
import math
import subprocess
import time
from pathlib import Path

FPS = 30
VOLUMEN_VOZ = 1.0
VOLUMEN_MUSICA = 0.10
PRESET = "medium"
CALIDAD = 20


def duration_seconds(audio: Path) -> float:
    from mutagen import File as MutagenFile
    info = MutagenFile(str(audio))
    if info is None or not getattr(info, "info", None) or not getattr(info.info, "length", 0):
        raise ValueError(f"No se puede leer la duración del audio: {audio.name}")
    return float(info.info.length)


def generate(ffmpeg, folder, images, audio, music, fmt, settings, silent, emit):
    width, height = (1080, 1920) if fmt == "9:16" else (1920, 1080)
    duration = max(1, min(300, int(settings.get("duration", 5 if fmt == "9:16" else 25))))
    transition = str(settings.get("transition", "fade"))
    transition_duration = max(0.1, min(3.0, float(settings.get("transition_duration", 1))))
    zoom = bool(settings.get("zoom", True))
    allowed = {"fade", "dissolve", "wipeleft", "wiperight", "slideleft", "slideright", "smoothleft", "smoothright"}
    if transition not in allowed and transition != "none":
        transition = "fade"
    has_transition = transition != "none"
    overlap = min(transition_duration, max(0.1, duration - 0.1)) if has_transition else 0
    step = duration - overlap
    if step <= 0:
        raise ValueError("La duración de imagen debe ser mayor que la transición.")

    audio = Path(audio) if audio else None
    music = Path(music) if music else None
    if audio:
        total_duration = duration_seconds(audio)
    elif music:
        total_duration = duration_seconds(music)
    else:
        total_duration = max(0.1, len(images) * duration - max(0, len(images) - 1) * overlap)
    segments = len(images) if not audio and not music else max(1, math.ceil(max(0, total_duration - duration) / step) + 1)
    output = Path(folder) / ("video-9-16.mp4" if fmt == "9:16" else "video-16-9.mp4")

    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    for i in range(segments):
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", str(duration), "-i", str(images[i % len(images)])]
    audio_index = None
    music_index = None
    next_index = segments
    if audio and not silent:
        audio_index = next_index
        cmd += ["-i", str(audio)]
        next_index += 1
    if music and not silent:
        music_index = next_index
        cmd += ["-stream_loop", "-1", "-i", str(music)]

    filters = []
    for i in range(segments):
        # Render the zoom from a 2x source canvas: zoompan otherwise rounds
        # crop coordinates to output pixels, which can look like tiny jumps.
        motion = (f"zoompan=z='min(1+0.12*on/({duration}*{FPS}),1.12)':" if zoom else "zoompan=z='1':")
        filters.append(
            f"[{i}:v]scale={width*2}:{height*2}:force_original_aspect_ratio=increase,"
            f"crop={width*2}:{height*2},{motion}"
            f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height}:fps={FPS},"
            f"trim=duration={duration},setpts=PTS-STARTPTS,settb=AVTB,fps={FPS},format=yuv420p[v{i}]"
        )

    if segments == 1:
        video_label = "[v0]"
    elif has_transition:
        previous = "[v0]"
        for i in range(1, segments):
            label = f"[xf{i}]"
            offset = i * step
            filters.append(f"{previous}[v{i}]xfade=transition={transition}:duration={overlap}:offset={offset}{label}")
            previous = label
        video_label = previous
    else:
        inputs = "".join(f"[v{i}]" for i in range(segments))
        filters.append(f"{inputs}concat=n={segments}:v=1:a=0[vconcat]")
        video_label = "[vconcat]"
    filters.append(f"{video_label}trim=duration={total_duration},setpts=PTS-STARTPTS[vout]")

    audio_map = None
    voice_volume = max(0, min(2.0, float(settings.get("voice_volume", 100)) / 100))
    music_volume = max(0, min(1.0, float(settings.get("music_volume", 8)) / 100))
    if audio_index is not None and music_index is not None:
        filters.append(f"[{audio_index}:a]volume={voice_volume:.3f}[voice];[{music_index}:a]volume={music_volume:.3f}[bg];[voice][bg]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,atrim=duration={total_duration}[aout]")
        audio_map = "[aout]"
    elif audio_index is not None:
        filters.append(f"[{audio_index}:a]volume={voice_volume:.3f},atrim=duration={total_duration},asetpts=PTS-STARTPTS[aout]")
        audio_map = "[aout]"
    elif music_index is not None:
        filters.append(f"[{music_index}:a]volume={music_volume:.3f},atrim=duration={total_duration},asetpts=PTS-STARTPTS[aout]")
        audio_map = "[aout]"

    started = time.time()
    filter_file = None
    try:
        # FFmpeg 8+ eliminó -filter_complex_script. La sintaxis -/option
        # lee el valor de esa opción desde un archivo y evita superar el
        # límite de longitud de la línea de comandos de Windows.
        filter_file = Path(folder) / f".ffmpeg_filters_{fmt.replace(':', '-')}_{int(time.time() * 1000)}.txt"
        filter_file.write_text(";".join(filters), encoding="utf-8")
        cmd += ["-/filter_complex", str(filter_file), "-map", "[vout]"]
        if audio_map:
            cmd += ["-map", audio_map, "-c:a", "aac", "-b:a", "192k", "-ar", "48000"]
        else:
            cmd += ["-an"]
        cmd += ["-c:v", "libx264", "-preset", PRESET, "-crf", str(CALIDAD), "-pix_fmt", "yuv420p", "-r", str(FPS), "-t", str(total_duration), "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", str(output)]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace", bufsize=1)
        stderr_lines = []
        import threading
        def drain_err():
            for line in proc.stderr:
                if line.strip():
                    stderr_lines.append(line.strip())
        thread = threading.Thread(target=drain_err, daemon=True)
        thread.start()
        last_pct = -1
        for line in proc.stdout:
            if line.startswith("out_time_us="):
                try:
                    elapsed = int(line.split("=", 1)[1]) / 1_000_000
                    pct = min(99.99, round(elapsed / total_duration * 100, 2))
                    if pct != last_pct:
                        emit({"type": "progress", "format": fmt, "percent": pct, "elapsed": round(time.time()-started), "duration": round(total_duration)})
                        last_pct = pct
                except (ValueError, ZeroDivisionError):
                    pass
        code = proc.wait()
        thread.join(timeout=2)
        if code:
            raise RuntimeError("\n".join(stderr_lines[-12:]) or f"FFmpeg terminó con código {code}")
        emit({"type": "progress", "format": fmt, "percent": 100, "elapsed": round(time.time()-started), "duration": round(total_duration)})
        return {"format": fmt, "file": output.name, "seconds": round(time.time()-started)}
    finally:
        if filter_file and filter_file.exists():
            filter_file.unlink(missing_ok=True)
