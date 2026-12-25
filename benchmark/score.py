"""Compares what DealGraph found in made-up data rooms with what was planted there.

    uv run python benchmark/score.py data/rooms/1 data/rooms/2 --to benchmark/results.json

The rooms have to be read first, with `dealgraph read`. The questions need a model server the first time. Each one is
answered twice: by DealGraph, and by a plain search for the closest passages with the same model, which is the baseline.
"""

import argparse
import json
import time
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from dealgraph.ask import Answer, from_text
from dealgraph.flags import Step, findings
from dealgraph.graph import Graph
from dealgraph.model import Model
from dealgraph.names import key, letters
from dealgraph.room import Room


@dataclass
class Check:
    """One planted risk or one question, and what came back."""

    room: str
    kind: str
    right: bool
    expected: list[str]
    found: list[str]
    cited: int = 0
    cited_right: int = 0
    hops: int = 0
    language: str = ""


class Truth:
    def __init__(self, folder: Path) -> None:
        self.data = json.loads(folder.with_name(f"{folder.name}.truth.json").read_text())
        names = {n: n for n in [*self.data["companies"], *self.data["people"]]} | self.data["also written"]
        self.real = {key(written): real for written, real in names.items()}

    def name(self, written: str) -> str:
        return self.real.get(key(written), written)

    def entity(self, g: Graph, i: str) -> str:
        names = g.names.entities[i].names
        return next((self.real[key(n)] for n in names if key(n) in self.real), g.name(i))


def cited(g: Graph, steps: tuple[Step, ...], proof: list[list[str]]) -> tuple[int, int]:
    """How many steps point to a document of the proof, and how many of these to the right line."""
    count = right = 0
    for step in steps:
        sentences = [letters(text) for path, text in proof if path == step.source.document]
        if sentences:
            count += 1
            quote = letters(g.quote(step.source))
            right += any(s in quote or quote in s for s in sentences)
    return count, right


def risks(room: str, g: Graph, truth: Truth) -> tuple[list[Check], list[dict]]:
    found = [(f, {truth.entity(g, i) for i in f.names}) for f in findings(g)]
    checks, used = [], set()
    for p in truth.data["planted"]:
        hits = [n for n, (f, names) in enumerate(found) if f.kind == p["kind"] and set(p["names"]) <= names]
        used.update(hits)
        steps = found[hits[0]][0].steps if hits else ()
        counts = cited(g, steps, p["proof"])
        checks.append(Check(room, p["kind"], bool(hits), p["names"], [found[n][0].title for n in hits], *counts))
    false = [{"room": room, "kind": f.kind, "title": f.title} for n, (f, _) in enumerate(found) if n not in used]
    return checks, false


def merges(room: str, g: Graph, truth: Truth) -> dict:
    """Companies that became one by mistake, and names that were left apart."""
    parts = defaultdict(set)
    wrong = []
    for i, e in g.names.entities.items():
        real = {self_real for n in e.names if (self_real := truth.real.get(key(n)))}
        if len(real) > 1:
            wrong.append(sorted(real))
        for r in real:
            parts[r].add(i)
    proposed = {frozenset((p.one, p.other)) for p in g.names.proposals}
    apart = {r: ids for r, ids in parts.items() if len(ids) > 1}
    return {
        "room": room,
        "names": sum(len(e.names) for e in g.names.entities.values()),
        "companies and people": len(parts),
        "wrongly merged": wrong,
        "left apart": sorted(apart),
        "left apart and proposed": sorted(r for r, ids in apart.items() if frozenset(ids) in proposed),
    }


def judge(room: str, g: Graph, truth: Truth, question: dict, answer: Answer) -> Check:
    found = sorted({truth.name(r.name) for r in answer.results})
    counts = [cited(g, r.steps, question["proof"]) for r in answer.results]
    return Check(
        room,
        question["kind"],
        found == question["answers"],
        question["answers"],
        found,
        sum(c for c, _ in counts),
        sum(r for _, r in counts),
        question["hops"],
        question["language"],
    )


def table(title: str, groups: dict[str, list[Check]]) -> None:
    print(f"\n{title}")
    for name, checks in groups.items():
        print(f"  {name:36} {sum(c.right for c in checks):3} of {len(checks)}")


def by(checks: list[Check], what: str) -> dict[str, list[Check]]:
    groups = defaultdict(list)
    for c in checks:
        groups[str(getattr(c, what))].append(c)
    return dict(sorted(groups.items())) | {"all": checks}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rooms", type=Path, nargs="+")
    parser.add_argument("--to", type=Path)
    parser.add_argument("--no-questions", action="store_true")
    args = parser.parse_args()
    planted, false, names, graph, plain = [], [], [], [], []
    ways: Counter = Counter()
    start = time.monotonic()
    for folder in args.rooms:
        room, truth = Room(folder), Truth(folder)
        viewer = next(iter(room.deal.viewers))
        g = room.graph(viewer)
        checks, wrong = risks(folder.name, g, truth)
        planted += checks
        false += wrong
        names.append(merges(folder.name, g, truth))
        for q in [] if args.no_questions else truth.data["questions"]:
            answer = room.ask(viewer, q["text"])
            ways[answer.way] += 1
            graph.append(judge(folder.name, g, truth, q, answer))
            text = from_text(Model(room.store), g, room.passages(viewer), q["text"])
            plain.append(judge(folder.name, g, truth, q, text))
            print(f"{folder.name} {q['text']}", f"want {q['answers']}", sep="\n  ")
            print(f"  graph {graph[-1].found}", f"plain {plain[-1].found}", sep="\n  ")
    table("Planted risks that were found", by(planted, "kind"))
    print(f"\nFalse alarms: {len(false)}", *(f"  {f['room']}: {f['title']}" for f in false), sep="\n")
    print("\nMissed:", *(f"  {c.room} {c.kind}: {c.expected}" for c in planted if not c.right), sep="\n")
    right, cited = sum(c.cited_right for c in planted), sum(c.cited for c in planted)
    print(f"\nRisks: {right} of {cited} citations are the right line")
    print("\nNames", *names, sep="\n  ")
    if graph:
        table("Questions, DealGraph, by hops", by(graph, "hops"))
        table("Questions, plain search, by hops", by(plain, "hops"))
        table("Questions, DealGraph, by language", by(graph, "language"))
        table("Questions, plain search, by language", by(plain, "language"))
        print(f"\nAnswered from: {dict(ways)}, {time.monotonic() - start:.0f} seconds")
    if args.to:
        model = Model()
        report = {
            "model": model.chat,
            "embedding": model.embedding,
            "risks": [asdict(c) for c in planted],
            "false alarms": false,
            "names": names,
            "questions": [asdict(c) for c in graph],
            "plain search": [asdict(c) for c in plain],
        }
        args.to.write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
