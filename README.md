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

## Project Structure

- `current/`: Default working folder.
- `server.py`: Local server and API.
- `engine.py`: FFmpeg-based video generation engine.
- `templates/` and `static/`: User interface, styles, and icon.
- `user_audio/`: Alternative audio files uploaded through the interface.
- `START.bat`: Application launcher.

The application only listens on `127.0.0.1`. To shut it down, close the console window or press `Ctrl+C`.
