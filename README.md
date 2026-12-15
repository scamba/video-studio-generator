# VSG | Video Studio Generator

Aplicación web local para crear vídeos verticales (9:16), horizontales (16:9) o ambos a partir de imágenes y locuciones.

## Inicio rápido

1. Instala Python 3 si todavía no está instalado.
2. Copia las imágenes y los audios en `current` (o selecciona otra carpeta desde la aplicación).
3. Ejecuta `START.bat`.
4. Se abrirá la aplicación en el navegador.
5. Revisa las imágenes, configura audio y formatos y pulsa **Generar vídeos**.

La primera ejecución instala las dependencias necesarias y requiere conexión a Internet.

## Archivos reconocidos

- Imágenes: JPG, JPEG, PNG, WEBP, BMP, GIF, TIFF y AVIF (si FFmpeg puede decodificarlos).
- Locución vertical: `locution-9-16`.
- Locución horizontal: `locution-16-9`.
- Música de fondo opcional: cualquier archivo de audio compatible dentro de `bgmusic/`.
- Audio: MP3, WAV, FLAC, M4A, AAC, OGG, OPUS, WMA o AIFF.

Las extensiones pueden variar. Por compatibilidad también se reconocen los nombres antiguos `locucion-9-16` y `locucion-16-9`. La música es opcional: si `bgmusic/` está vacía, puedes generar vídeos solo con locución o sin audio.

## Uso

- Las imágenes se ordenan por nombre de forma natural (01, 02, 10). Puedes arrastrarlas, quitarlas o añadir otras desde la interfaz.
- La duración, transición y zoom se configuran independientemente para cada formato. La duración inicial es de 5 segundos por imagen en vertical (9:16) y 25 segundos en horizontal (16:9).
- Puedes sustituir las locuciones y ajustar por separado el volumen de cada una. La música de fondo se carga desde `bgmusic`, se selecciona una pista aleatoria al iniciar y tiene un control de volumen independiente (8 % por defecto; locuciones al 100 %). También puedes generar sin audio.
- Los vídeos MP4 se guardan en la carpeta de trabajo.

## Estructura

- `current/`: carpeta predeterminada de trabajo.
- `server.py`: servidor local y API.
- `engine.py`: motor de generación con FFmpeg.
- `templates/` y `static/`: interfaz, estilos e icono.
- `user_audio/`: archivos de audio alternativos cargados desde la interfaz.
- `START.bat`: arranque de la aplicación.

La aplicación solo escucha en `127.0.0.1`. Para cerrarla, cierra la ventana de consola o pulsa `Ctrl+C`.
