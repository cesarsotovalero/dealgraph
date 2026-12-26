"""Cuts documents into passages and finds those that are closest to a question."""

import numpy as np

from dealgraph.documents import Document
from dealgraph.model import Model

SIZE = 700  # letters


def cut(document: Document) -> list[range]:
    """Neighbouring lines that together have about 700 letters."""
    passages, first, size = [], 0, 0
    for i, line in enumerate(document.lines):
        size += line.end - line.start
        if size >= SIZE:
            passages.append(range(first, i + 1))
            first, size = i + 1, 0
    if first < len(document.lines):
        passages.append(range(first, len(document.lines)))
    return passages


# EmbeddingGemma was trained with these words around a text and a question. Other models don't mind them.
def vectors(model: Model, title: str, document: Document, passages: list[range]) -> np.ndarray:
    texts = [f"title: {title} | text: {' '.join(document.quote(i) for i in lines)}" for lines in passages]
    return model.embed(texts) if texts else np.empty((0, 0), dtype=np.float32)


def question(model: Model, text: str) -> np.ndarray:
    return model.embed([f"task: question answering | query: {text}"])[0]
