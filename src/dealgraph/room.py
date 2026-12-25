"""A data room: a folder with documents, the file deal.toml, and next to it what was read from them."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

import numpy as np

from dealgraph import ask, documents, extract, passages
from dealgraph.graph import Deal, Graph
from dealgraph.model import Model
from dealgraph.store import Store


@dataclass
class Room:
    folder: Path

    def __post_init__(self) -> None:
        self.deal = Deal.load(self.folder)
        self.store = Store(self.folder.with_name(f"{self.folder.name}.db"))
        self._graphs: dict[str, Graph] = {}

    def read(self, say: Callable[[str], None]) -> None:
        """Read what is new or changed, and forget what is gone."""
        model = Model()
        known = self.store.hashes()
        files = {p.relative_to(self.folder).as_posix(): p for p in documents.files(self.folder)}
        for path in known.keys() - files.keys():
            self.store.forget(path)
            say(f"{path}: gone")
        for i, (path, file) in enumerate(files.items(), 1):
            document = documents.read(self.folder, file)
            if known.get(path) == document.sha256:
                continue
            if not document.lines:
                self.store.save(document, None, [], np.empty((0, 0)))
                say(f"{i}/{len(files)} {path}: NOT READ, it has no text. Is it a scan?")
                continue
            reading = extract.read(model, document)
            cut = passages.cut(document)
            self.store.save(document, reading, cut, passages.vectors(model, reading.head.title, document, cut))
            say(f"{i}/{len(files)} {path}: {len(reading.facts)} facts")

    @cached_property
    def _documents(self) -> dict:
        return self.store.documents()

    @cached_property
    def _passages(self) -> tuple:
        return self.store.passages()

    def graph(self, viewer: str) -> Graph:
        """What a viewer may see. It is built from their documents alone."""
        if viewer not in self._graphs:
            seen = {path: d for path, d in self._documents.items() if self.deal.may_open(viewer, path)}
            self._graphs[viewer] = Graph(self.deal, seen, self.store.decisions())
        return self._graphs[viewer]

    def decide(self, one: str, other: str, same: bool | None) -> None:
        self.store.decide(one, other, same)
        self._graphs.clear()

    def passages(self, viewer: str) -> ask.Passages:
        where, vectors = self._passages
        seen = [i for i, (path, _) in enumerate(where) if self.deal.may_open(viewer, path)]
        return ask.Passages([where[i] for i in seen], vectors[seen])

    def ask(self, viewer: str, question: str) -> ask.Answer:
        return ask.ask(Model(self.store), self.graph(viewer), self.passages(viewer), question)
