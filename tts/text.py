"""Troceado del texto en fragmentos que Kokoro procesa de forma fiable.

Kokoro trunca en silencio cualquier fragmento cuyo fonemizado supere 510
símbolos. En español la relación caracteres/fonemas es cercana a 1, así que
fragmentos de como máximo 240 caracteres dejan un margen amplio y evitan
perder texto.
"""
import re
from dataclasses import dataclass

MAX_CHUNK = 240
PAUSE_SENTENCE = 0.12   # segundos entre fragmentos de un mismo párrafo
PAUSE_PARAGRAPH = 0.45  # segundos tras un salto de línea

_SENTENCE_END = re.compile(r'(?<=[.!?…»"”)])\s+')
_CLAUSE_END = re.compile(r'(?<=[,;:—–])\s+')


@dataclass
class Segment:
    text: str
    pause: float  # silencio a añadir tras el fragmento


def _pack(pieces, limit):
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + 1 + len(p) > limit:
            out.append(cur)
            cur = p
        else:
            cur = f"{cur} {p}".strip() if cur else p
    if cur:
        out.append(cur)
    return out


def _split_long(sentence, limit):
    if len(sentence) <= limit:
        return [sentence]
    pieces = []
    for clause in _CLAUSE_END.split(sentence):
        if len(clause) <= limit:
            pieces.append(clause)
        else:
            pieces.extend(_pack(clause.split(), limit))
    return _pack(pieces, limit)


def split_text(text, limit=MAX_CHUNK):
    """Devuelve la lista de Segment. Cada salto de línea es un límite de párrafo."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    segments = []
    for paragraph in text.split("\n"):
        paragraph = re.sub(r"[ \u00a0]+", " ", paragraph).strip()
        if not paragraph:
            continue
        sentences = []
        for s in _SENTENCE_END.split(paragraph):
            sentences.extend(_split_long(s.strip(), limit))
        chunks = _pack([s for s in sentences if s], limit)
        for i, chunk in enumerate(chunks):
            last = i == len(chunks) - 1
            segments.append(Segment(chunk, PAUSE_PARAGRAPH if last else PAUSE_SENTENCE))
    if segments:
        segments[-1].pause = 0.0
    return segments
