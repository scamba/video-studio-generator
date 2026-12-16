"""Generador de locuciones (TTS) local para VSG, basado en Kokoro-82M.

Este paquete es independiente de la generación de vídeo. Importarlo no carga
torch ni kokoro: esas bibliotecas solo se importan al preparar el motor.
"""
from .routes import register_tts

__all__ = ["register_tts"]
