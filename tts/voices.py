"""Catálogo de voces españolas de Kokoro-82M (v1.0).

Los identificadores son los originales del modelo. El frontend solo puede
elegir uno de estos ids; nunca se construye una ruta a partir de texto libre.
"""

VOICES = (
    {"id": "ef_dora", "name": "Dora", "gender": "female"},
    {"id": "em_alex", "name": "Álex", "gender": "male"},
    {"id": "em_santa", "name": "Santa", "gender": "male"},
)

DEFAULT_VOICE = "ef_dora"
_IDS = {v["id"] for v in VOICES}


def voice_ids():
    return [v["id"] for v in VOICES]


def is_valid_voice(voice_id):
    return isinstance(voice_id, str) and voice_id in _IDS


def voice_file(voice_id):
    """Ruta relativa del tensor de voz dentro de la carpeta del modelo."""
    if not is_valid_voice(voice_id):
        raise ValueError("Voz no válida.")
    return f"voices/{voice_id}.pt"
