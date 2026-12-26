"""Connects the facts of all documents that a viewer may open.

The graph is built again for each viewer from their documents alone. So nothing that it says, not even a name, can come
from a document that the viewer may not open.
"""

import re
import tomllib
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from fnmatch import fnmatchcase
from functools import cached_property
from pathlib import Path
from typing import Any

from dealgraph.documents import Document
from dealgraph.extract import Reading
from dealgraph.names import Decisions, Entity, Mention, Names, letters, numbers
from dealgraph.ontology import NAMES

MONTHS: dict[str, int] = {
    name: i
    for names in (
        "januari februari mars april maj juni juli augusti september oktober november december",
        "january february march april may june july august september october november december",
    )
    for i, name in enumerate(names.split(), 1)
}
# What the other party of a contract is to a company of the group, and the other way round.
COUNTERPART = {
    "customer": "supplier",
    "landlord": "tenant",
    "lender": "borrower",
    "consultant": "client",
    "licensor": "licensee",
    "employee": "employer",
}
COUNTERPART |= {b: a for a, b in COUNTERPART.items()}


def day(text: str | None) -> date | None:
    """Reads 2027-06-30, 30 juni 2027 and 30 June 2027."""
    if not text:
        return None
    try:
        if iso := re.search(r"\d{4}-\d\d-\d\d", text):
            return date.fromisoformat(iso[0])
        if (words := re.search(r"(\d{1,2})\s+([a-zå-ö]+)\s+(\d{4})", text.lower())) and words[2] in MONTHS:
            return date(int(words[3]), MONTHS[words[2]], int(words[1]))
    except ValueError:
        pass
    return None


@dataclass(frozen=True)
class Deal:
    """What a person has to say about the sale, in the file deal.toml of the data room."""

    target: str
    closing: date
    viewers: Mapping[str, list[str]]
    questions: tuple[str, ...] = ()  # examples for the interface

    @classmethod
    def load(cls, folder: Path) -> "Deal":
        deal = tomllib.loads((folder / "deal.toml").read_text())
        return cls(
            deal["target"],
            deal["closing"],
            deal.get("viewers") or {"Everyone": ["*"]},
            tuple(deal.get("questions", ())),
        )

    def may_open(self, viewer: str, path: str) -> bool:
        return any(fnmatchcase(path, pattern) for pattern in self.viewers[viewer])


@dataclass(frozen=True, order=True)
class Source:
    """The line of a document that says something."""

    document: str
    line: int


@dataclass(frozen=True)
class Edge:
    """A fact between entities."""

    form: Any  # one of the forms of the ontology, as `kind` says
    ends: Mapping[str, str]  # the id behind each name in the form
    source: Source

    @property
    def kind(self) -> str:
        return self.form.kind


@dataclass(frozen=True)
class Contract:
    document: str
    title: str
    ends: date | None
    parties: Mapping[str, str]  # id: role
    sources: Mapping[str, Source]  # id: where the document names the party


@dataclass
class Graph:
    deal: Deal
    documents: Mapping[str, tuple[Document, Reading | None]]
    decisions: Decisions = field(default_factory=dict)

    def __post_init__(self) -> None:
        mentions, written = [], {}
        for path, (document, reading) in self.documents.items():
            if not reading:
                continue
            names = {p.name for p in reading.head.parties} | {
                value for f in reading.facts for n in NAMES & type(f).model_fields.keys() if (value := getattr(f, n))
            }
            written[path] = numbers(document.text, names)
            mentions += [Mention(path, n, written[path].get(n)) for n in sorted(names)]
        self.names = Names(mentions, self.decisions)
        self._numbers = written
        self.edges = [e for path, (_, r) in self.documents.items() if r for e in self._edges(path, r)]
        self.contracts = [c for path, (d, r) in self.documents.items() if r and (c := self._contract(path, d, r))]

    def id(self, path: str, name: str) -> str:
        return self.names.id(name, self._numbers[path].get(name))

    def _edges(self, path: str, reading: Reading) -> Iterable[Edge]:
        for f in reading.facts:
            ends = {n: self.id(path, v) for n in NAMES & type(f).model_fields.keys() if (v := getattr(f, n))}
            yield Edge(f, ends, Source(path, f.line))

    def _contract(self, path: str, document: Document, reading: Reading) -> Contract | None:
        parties = {self.id(path, p.name): p.role for p in reading.head.parties}
        lines = [letters(document.quote(i)) for i in range(len(document.lines))]
        sources = {
            self.id(path, p.name): Source(path, next((i for i, x in enumerate(lines) if letters(p.name) in x), 0))
            for p in reading.head.parties
        }
        return Contract(path, reading.head.title, day(reading.head.ends), parties, sources) if parties else None

    def entity(self, i: str) -> Entity:
        return self.names.entities[i]

    def name(self, i: str) -> str:
        return self.names.entities[i].name if i in self.names.entities else i

    def quote(self, source: Source) -> str:
        return self.documents[source.document][0].quote(source.line)

    def of(self, kind: str) -> list[Edge]:
        """The facts of a kind that still apply."""
        return [e for e in self.edges if e.kind == kind and not self._released(e)]

    @cached_property
    def _releases(self) -> list[Edge]:
        return [e for e in self.edges if e.kind == "release"]

    def _released(self, edge: Edge) -> bool:
        if edge.kind not in ("guarantee", "security", "change of control", "dispute"):
            return False
        return any(r.form.what == edge.kind and self._frees(r, edge) for r in self._releases)

    def _frees(self, release: Edge, edge: Edge) -> bool:
        if edge.kind == "security":
            # The letter that gives a pledge back names the creditor, if not as the one who gives it back.
            letter = {i for c in self.contracts if c.document == release.source.document for i in c.parties}
            return edge.ends["creditor"] in letter | set(release.ends.values()) and bool(
                self.asset(release) & self.asset(edge)
            )
        return set(release.ends.values()) <= set(edge.ends.values())

    def asset(self, edge: Edge) -> set[tuple[str, str]]:
        """What is pledged: the kind of thing, and the companies in its name or else the one that pledges it."""
        words = letters(edge.form.asset or "")
        if any(w in words for w in ("aktie", "share")):
            named = {i for i, e in self.names.entities.items() if any(letters(n) in words for n in e.names)}
            return {("shares", i) for i in named} or {("shares", edge.ends.get("company", words))}
        if any(w in words for w in ("företagsinteckning", "floatingcharge")):
            return {("floating charge", edge.ends.get("pledgor", ""))}
        return {("other", words)}

    # The group and its owners

    @cached_property
    def owners(self) -> dict[str, list[Edge]]:
        """Who owns each company."""
        found: dict[str, list[Edge]] = {}
        for e in self.of("owns"):
            if e.ends["owner"] != e.ends["company"]:
                found.setdefault(e.ends["company"], []).append(e)
        return found

    def controls(self, edge: Edge) -> bool:
        percent = edge.form.percent
        return percent is None or percent > 50

    @cached_property
    def target(self) -> str:
        return self.names.id(self.deal.target)

    @cached_property
    def group(self) -> dict[str, list[Edge]]:
        """The companies that are sold, each with the ownership that ties it to the company for sale."""
        group: dict[str, list[Edge]] = {self.target: []}
        while more := {
            company: [*group[e.ends["owner"]], e]
            for company, edges in self.owners.items()
            for e in edges
            if company not in group and e.ends["owner"] in group and self.controls(e)
        }:
            group |= more
        return group

    def owned_by(self, i: str) -> list[Edge]:
        """The chain of majority owners above a company, the closest first."""
        chain: list[Edge] = []
        seen = {i}
        while (e := next((e for e in self.owners.get(i, []) if self.controls(e)), None)) and e.ends[
            "owner"
        ] not in seen:
            chain.append(e)
            i = e.ends["owner"]
            seen.add(i)
        return chain

    def counterparties(self, role: str) -> dict[str, list[Contract]]:
        """Those that are, for example, a customer in a contract with a company of the group."""
        found: dict[str, list[Contract]] = {}
        for c in self.contracts:
            if any(i in self.group and r == COUNTERPART.get(role) for i, r in c.parties.items()):
                for i, r in c.parties.items():
                    if r == role and i not in self.group:
                        found.setdefault(i, []).append(c)
        return found
