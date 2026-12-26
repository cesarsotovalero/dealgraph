"""Keeps what was read from a data room in one SQLite file next to it."""

import hashlib
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import numpy as np

from dealgraph.documents import Document
from dealgraph.extract import Reading
from dealgraph.ontology import Head, fact

TABLES = """
CREATE TABLE IF NOT EXISTS document (path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, text TEXT NOT NULL, head TEXT);
CREATE TABLE IF NOT EXISTS fact (
    document TEXT NOT NULL REFERENCES document ON DELETE CASCADE, form TEXT NOT NULL, problem TEXT);
CREATE TABLE IF NOT EXISTS passage (
    document TEXT NOT NULL REFERENCES document ON DELETE CASCADE,
    first INTEGER NOT NULL, last INTEGER NOT NULL, vector BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS decision (one TEXT, other TEXT, same INTEGER NOT NULL, PRIMARY KEY (one, other));
CREATE TABLE IF NOT EXISTS answer (request TEXT PRIMARY KEY, answer TEXT NOT NULL);
"""


class Store:
    def __init__(self, path: Path) -> None:
        self.path = path
        with self._open() as db:
            db.executescript(TABLES)

    @contextmanager
    def _open(self) -> Generator[sqlite3.Connection]:
        db = sqlite3.connect(self.path)
        try:
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db
        finally:
            db.close()

    def hashes(self) -> dict[str, str]:
        """The documents that have been read."""
        with self._open() as db:
            return dict(db.execute("SELECT path, sha256 FROM document"))

    def save(self, document: Document, reading: Reading | None, passages: list[range], vectors: np.ndarray) -> None:
        """Replace a document and everything known from it. Without a reading, it had no text."""
        with self._open() as db:
            db.execute("DELETE FROM document WHERE path = ?", [document.path])
            head = reading.head.model_dump_json() if reading else None
            row = [document.path, document.sha256, document.text, head]
            db.execute("INSERT INTO document VALUES (?, ?, ?, ?)", row)
            if reading:
                rows = [(None, f) for f in reading.facts] + reading.left_out
                db.executemany(
                    "INSERT INTO fact VALUES (?, ?, ?)", [(document.path, f.model_dump_json(), p) for p, f in rows]
                )
            db.executemany(
                "INSERT INTO passage VALUES (?, ?, ?, ?)",
                [(document.path, p.start, p.stop, v.tobytes()) for p, v in zip(passages, vectors, strict=True)],
            )

    def forget(self, path: str) -> None:
        with self._open() as db:
            db.execute("DELETE FROM document WHERE path = ?", [path])

    def documents(self) -> dict[str, tuple[Document, Reading | None]]:
        with self._open() as db:
            found = {
                path: (Document(path, text, sha256), Reading(Head.model_validate_json(head)) if head else None)
                for path, sha256, text, head in db.execute("SELECT * FROM document ORDER BY path")
            }
            for path, form, problem in db.execute("SELECT document, form, problem FROM fact ORDER BY rowid"):
                if reading := found[path][1]:
                    if problem:
                        reading.left_out.append((problem, fact.validate_json(form)))
                    else:
                        reading.facts.append(fact.validate_json(form))
        return found

    def passages(self) -> tuple[list[tuple[str, range]], np.ndarray]:
        with self._open() as db:
            rows = db.execute("SELECT * FROM passage ORDER BY document, first").fetchall()
        vectors = np.array([np.frombuffer(v, dtype=np.float32) for *_, v in rows])
        return [(path, range(first, last)) for path, first, last, _ in rows], vectors

    def decisions(self) -> dict[tuple[str, str], bool]:
        with self._open() as db:
            return {(a, b): bool(same) for a, b, same in db.execute("SELECT * FROM decision")}

    def decide(self, one: str, other: str, same: bool | None) -> None:
        """Say that two names are the same or not. None takes the decision back."""
        with self._open() as db:
            db.execute("DELETE FROM decision WHERE one = ? AND other = ?", [one, other])
            if same is not None:
                db.execute("INSERT INTO decision VALUES (?, ?, ?)", [one, other, same])

    # The model's answers to questions, by the hash of the whole request, which has only what its viewer may see.

    def recall(self, request: str) -> str | None:
        with self._open() as db:
            row = db.execute("SELECT answer FROM answer WHERE request = ?", [_hash(request)]).fetchone()
        return row[0] if row else None

    def remember(self, request: str, answer: str) -> None:
        with self._open() as db:
            db.execute("INSERT OR REPLACE INTO answer VALUES (?, ?)", [_hash(request), answer])


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
