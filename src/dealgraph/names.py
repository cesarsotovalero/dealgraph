"""Finds out which names mean the same company or person.

Two names are the same if they have the same organisation number, or the same letters without the legal form. Everything
else that looks alike is only proposed to a person, whose decision is stored and can be taken back.
"""

import re
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from itertools import combinations

FORMS = re.compile(
    r"\(publ\)|\b(aktiebolaget|aktiebolag|ab|publ|kommanditbolag|kb|handelsbolag|hb|as|asa|a/s|aps|oy|oyj|ltd|limited|gmbh|inc)\b"
)
NUMBER = re.compile(r"\b(\d{6}-\d{4})\b")
ALIKE = 0.86


def letters(text: str) -> str:
    """Only the letters and digits, in lower case. PDF files put spaces and line breaks anywhere."""
    return "".join(c for c in text.lower() if c.isalnum())


def key(name: str) -> str:
    """The letters of a name without its legal form."""
    return letters(FORMS.sub(" ", name.lower())) or letters(name)


def numbers(text: str, names: Iterable[str]) -> dict[str, str]:
    """The organisation number that follows each name in a document, if no other name stands between them."""
    found = {}
    every = {n for n in names if letters(n)}
    for name in every:
        pattern = r"\s+".join(re.escape(word) for word in name.split())
        for match in re.finditer(pattern, text, re.IGNORECASE):
            after = text[match.end() : match.end() + 60]
            number = NUMBER.search(after)
            between = letters(after[: number.start()]) if number else ""
            if number and not any(key(other) in between for other in every if key(other) != key(name)):
                found[name] = number[1]
                break
    return found


@dataclass(frozen=True)
class Mention:
    document: str
    name: str
    number: str | None


@dataclass
class Entity:
    """A company, a person or an authority, with every way in which the documents write its name."""

    id: str
    name: str
    number: str | None
    names: dict[str, list[str]] = field(default_factory=dict)  # as written: documents


@dataclass(frozen=True)
class Proposal:
    """Two names that look alike. Only a person can say if they are the same."""

    one: str
    other: str
    reason: str


type Decisions = Mapping[tuple[str, str], bool]  # two ids in order, and if they are the same


class Names:
    def __init__(self, mentions: Iterable[Mention], decisions: Decisions) -> None:
        mentions = list(mentions)
        self.known: dict[str, set[str]] = defaultdict(set)
        for m in mentions:
            if m.number:
                self.known[key(m.name)].add(m.number)
        self.same = {b: a for (a, b), same in decisions.items() if same}
        written: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
        found: dict[str, str | None] = {}
        for m in mentions:
            i = self.id(m.name, m.number)
            if m.document not in written[i][m.name]:
                written[i][m.name].append(m.document)
            found[i] = found.get(i) or (i if NUMBER.fullmatch(i) else m.number)
        self.entities = {i: Entity(i, _best(names), found[i], dict(names)) for i, names in written.items()}
        self.proposals = [p for p in self._proposals() if (p.one, p.other) not in decisions]

    def id(self, name: str, number: str | None = None) -> str:
        """The organisation number if there is one, or else the letters of the name."""
        k = key(name)
        numbers = {number} if number else self.known.get(k, set())
        # A name with two numbers belongs to two companies. Without a number nobody knows which one is meant.
        i = next(iter(numbers)) if len(numbers) == 1 else k
        while i in self.same:
            i = self.same[i]
        return i

    def _proposals(self) -> Iterable[Proposal]:
        for a, b in combinations(sorted(self.entities.values(), key=lambda e: e.id), 2):
            if a.number and b.number:
                continue  # two organisation numbers are two companies
            for x in {key(n) for n in a.names}:
                if reason := next((r for y in {key(n) for n in b.names} if (r := _alike(x, y))), None):
                    yield Proposal(a.id, b.id, reason)
                    break


def _best(names: Mapping[str, list[str]]) -> str:
    """The name that most documents use, and of these the longest one."""
    count = Counter({name: len(documents) for name, documents in names.items()})
    return max(count, key=lambda name: (bool(FORMS.search(name.lower())), count[name], not name.isupper(), len(name)))


def _alike(x: str, y: str) -> str | None:
    if x == y:
        return "Two companies have this name, and this document gives no number"
    if SequenceMatcher(None, x, y).ratio() >= ALIKE:
        return "Nearly the same letters"
    short, long = sorted((x, y), key=len)
    return "One name is the start of the other" if len(short) >= 6 and long.startswith(short) else None
