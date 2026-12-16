# VSG | Video Studio Generator

A local web application for creating vertical (9:16), horizontal (16:9), or both video formats from images and voiceovers.

## Screenshots

### Main interface

![VSG main interface](screenshots/screenshot-0.png)

## Quick Start

1. Install Python 3 if it is not already installed.
2. Copy your images and audio files into the `current` folder (or select another folder from the application).
3. Run `START.bat`.
4. The application will open in your web browser.
5. Review your images, configure audio and output formats, then click **Generate Videos**.

On the first launch, the application installs the required dependencies and requires an Internet connection.

## Supported Files

- Images: JPG, JPEG, PNG, WEBP, BMP, GIF, TIFF, and AVIF (if supported by FFmpeg).
- Vertical voiceover: `locution-9-16`.
- Horizontal voiceover: `locution-16-9`.
- Optional background music: any compatible audio file inside `bgmusic/`.
- Audio formats: MP3, WAV, FLAC, M4A, AAC, OGG, OPUS, WMA, or AIFF.

File extensions may vary. For compatibility, the legacy filenames `locucion-9-16` and `locucion-16-9` are also recognized.

Background music is optional: if `bgmusic/` is empty, you can generate videos with voiceovers only or without audio.

## Usage

- Images are sorted naturally by filename (01, 02, 10). You can drag and drop, remove, or add images directly from the interface.
- Duration, transitions, and zoom can be configured independently for each output format. The default duration is 5 seconds per image for vertical videos (9:16) and 25 seconds for horizontal videos (16:9).
- You can replace voiceovers and adjust the volume of each track independently. Background music is loaded from `bgmusic/`, and a random track is selected when generation starts. It has its own volume control (8% by default; voiceovers are set to 100%). You can also generate videos without audio.
- Generated MP4 videos are saved in the working folder.

## Voiceover generator (optional, AI text to speech)

VSG can create narration audio for you from text. It is an optional section of the interface (**Voiceover generator**) that uses the open-source **Kokoro-82M** engine, runs entirely on your computer (CPU only, no GPU or CUDA needed) and needs no account, API key or paid service.

### Requirements

- Windows 11 (or any system that runs VSG), **Python 3.10, 3.11 or 3.12** (the range supported by the `kokoro` package). With another Python version VSG works as always, but the generator stays disabled.
- Disk space: the Python packages (PyTorch CPU, transformers, spaCy…) take roughly 1-2 GB (estimate), and the voice model about **330 MB**. These figures are approximate.
- Memory: the model stays loaded while VSG is open. 16 GB of RAM is more than enough.
- Internet is needed only for the one-time installation and model download.

### Installation (first time)

1. Run `START.bat`. If the engine is not installed it asks once whether to install it: answer **Y** (**N** = never ask again, **L** = ask next time, which is also the default after 20 seconds). You can also run `INSTALL_TTS.bat` at any time. Dependencies are listed in `requirements-tts.txt`; they are not reinstalled on later starts.
2. Open the **Voiceover generator** section. If the voice model is missing, a notice explains it and offers **Download voice model** (about 330 MB). Nothing is downloaded until you press that button. The files are stored in `models/kokoro/` (not tracked by Git).

After that, voiceovers are generated **without an Internet connection**.

### Creating a voiceover

1. Paste or type the text (no artificially low limit; each line break adds a short pause).
2. Choose a Spanish voice: Dora (female), Álex (male) or Santa (male). Their internal ids are `ef_dora`, `em_alex` and `em_santa`.
3. Adjust the speed (1.00x by default, 0.5x to 2.0x).
4. Enter a file name (`.mp3` is added automatically). Include `9-16` or `16-9` in the name (the buttons fill in `locucion-9-16` / `locucion-16-9`) so VSG assigns the file to that format exactly like a manually added voiceover.
5. Press **CREATE VOICEOVER**. You can keep using VSG meanwhile. If the file already exists you are asked before overwriting it.

The MP3 is saved in the current working folder (`current` by default) and the voiceover is picked up automatically.

### Troubleshooting

- *Engine not installed / Python not supported*: run `INSTALL_TTS.bat`, and check `py --version` shows 3.10-3.12.
- *Download failed*: check your connection and press the download button again; completed files are kept.
- *Error while generating*: your text is kept in the box; the message explains the cause. The console window shows technical details.
- Long texts can take a while on CPU; the bar shows the share of the text already processed.

## Project Structure

- `current/`: Default working folder.
- `server.py`: Local server and API.
- `engine.py`: FFmpeg-based video generation engine.
- `templates/` and `static/`: User interface, styles, and icon.
- `user_audio/`: Alternative audio files uploaded through the interface.
- `START.bat`: Application launcher.
- `INSTALL_TTS.bat` and `requirements-tts.txt`: optional voiceover generator installer and dependencies.
- `tts/`: voiceover generator backend (`engine.py`, `voices.py`, `text.py`, `audio.py`, `tasks.py`, `routes.py`) and `static/js/tts.js` for its interface.
- `models/`: downloaded voice model (created on demand, ignored by Git).

The application only listens on `127.0.0.1`. To shut it down, close the console window or press `Ctrl+C`.
