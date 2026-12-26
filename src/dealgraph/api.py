"""The HTTP API and the web interface.

Every address names its viewer, and every answer is built from the documents of that viewer. There is no login: the
server listens on your own computer, and "viewing as" shows what others would see.
"""

import io
from functools import lru_cache
from pathlib import Path
from threading import Lock
from typing import Any

import pypdfium2 as pdfium
from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from dealgraph.ask import Answer
from dealgraph.documents import PAGE, Document, digest
from dealgraph.flags import Step, findings, owns
from dealgraph.graph import Graph
from dealgraph.model import ModelError
from dealgraph.names import key
from dealgraph.room import Room

PDFIUM = Lock()  # it breaks when two threads use it


class Decision(BaseModel):
    one: str
    other: str
    same: bool | None


class Question(BaseModel):
    text: str


class Views:
    """What the interface shows, as plain data. The static page of the example has the same answers in files."""

    def __init__(self, room: Room) -> None:
        self.room = room
        self.viewers = list(room.deal.viewers)

    def graph(self, viewer: int) -> Graph:
        if viewer not in range(len(self.viewers)):
            raise KeyError(viewer)
        return self.room.graph(self.viewers[viewer])

    def deal(self) -> dict[str, Any]:
        deal = self.room.deal
        return {"target": deal.target, "closing": deal.closing, "viewers": self.viewers, "questions": deal.questions}

    def step(self, g: Graph, step: Step) -> dict[str, Any]:
        document = g.documents[step.source.document][0]
        line = document.lines[step.source.line]
        here = {
            e.name: written
            for e in g.names.entities.values()
            if e.name in step.text and (written := [n for n, papers in e.names.items() if document.path in papers])
        }
        return {
            "text": step.text,
            # Such as the old name of a company. Without it, the quote seems to be about somebody else.
            "called": {name: w[0] for name, w in here.items() if key(name) not in map(key, w)},
            "quote": g.quote(step.source),
            "document": document.id,
            "path": document.path,
            "page": document.page(line.start),
            "line": step.source.line,
        }

    def findings(self, viewer: int) -> list[dict[str, Any]]:
        g = self.graph(viewer)
        return [
            {
                "kind": f.kind,
                "area": f.area,
                "title": f.title,
                "why": f.why,
                "names": list(f.names),
                "steps": [self.step(g, s) for s in f.steps],
            }
            for f in findings(g)
        ]

    def documents(self, viewer: int) -> list[dict[str, Any]]:
        g = self.graph(viewer)
        return [
            {
                "id": d.id,
                "path": path,
                "title": reading.head.title if reading else None,
                "facts": len(reading.facts) if reading else None,
            }
            for path, (d, reading) in g.documents.items()
        ]

    def find(self, viewer: int, document: str) -> tuple[Graph, Document]:
        g = self.graph(viewer)
        return g, {d.id: d for d, _ in g.documents.values()}[document]

    def document(self, viewer: int, document: str) -> dict[str, Any]:
        g, d = self.find(viewer, document)
        reading = g.documents[d.path][1]
        starts = [0, *(i + 1 for i, c in enumerate(d.text) if c == PAGE)]
        lines = []
        with PDFIUM:
            sheets = pages(self.room.folder / d.path, d.sha256)
            for i, line in enumerate(d.lines):
                page = d.page(line.start)
                first = starts[page - 1]
                boxes = sheets[page - 1].boxes(line.start - first, line.end - first) if sheets else []
                lines.append({"text": d.quote(i), "page": page, "boxes": boxes})
        return {
            "id": d.id,
            "path": d.path,
            "title": reading.head.title if reading else None,
            "pages": len(sheets),
            "lines": lines,
            "facts": [self.fact(g, d.path, f) for f in reading.facts] if reading else [],
        }

    def fact(self, g: Graph, path: str, form: Any) -> dict[str, Any]:
        said = {k: v for k, v in form.model_dump(exclude={"line", "kind"}).items() if v is not None}
        return {"kind": form.kind, "line": form.line, "fields": said}

    def page(self, viewer: int, document: str, number: int) -> bytes:
        _, d = self.find(viewer, document)
        with PDFIUM:
            sheets = dict(enumerate(pages(self.room.folder / d.path, d.sha256), 1))
            return sheets[number].picture()

    def names(self, viewer: int) -> dict[str, Any]:
        g = self.graph(viewer)
        decisions = [
            {"one": a, "other": b, "same": same, "names": [g.name(a), g.name(b)]}
            for (a, b), same in g.decisions.items()
            if {a, b} & g.names.entities.keys()
        ]
        return {
            "entities": [
                {"id": e.id, "name": e.name, "number": e.number, "group": i in g.group, "names": e.names}
                for i, e in sorted(g.names.entities.items(), key=lambda x: x[1].name)
            ],
            "proposals": [
                {"one": p.one, "other": p.other, "reason": p.reason, "names": [g.name(p.one), g.name(p.other)]}
                for p in g.names.proposals
            ],
            "decisions": decisions,
        }

    def map(self, viewer: int) -> dict[str, Any]:
        """Companies, people and the links between them."""
        g = self.graph(viewer)
        links: dict[tuple[str, str, str], dict[str, Any]] = {}

        def link(a: str, b: str, kind: str, step: Step) -> None:
            if a != b:
                links.setdefault((a, b, kind), {"from": a, "to": b, "kind": kind, **self.step(g, step)})

        def add(kind: str, here: str, there: str, words: str) -> None:
            for e in g.of(kind):
                if here in e.ends and there in e.ends:
                    a, b = e.ends[here], e.ends[there]
                    link(a, b, kind, Step(f"{g.name(a)} {words} {g.name(b)}", e.source))

        for edges in g.owners.values():
            for e in edges:
                link(e.ends["owner"], e.ends["company"], "owns", owns(g, e))
        add("position", "person", "company", "leads or oversees")
        add("guarantee", "guarantor", "debtor", "guarantees the debt of")
        add("security", "pledgor", "creditor", "has pledged something to")
        add("loan", "lender", "borrower", "lends to")
        add("change of control", "other", "company", "has a say in the sale of")
        add("dispute", "claimant", "respondent", "has a claim against")
        add("sales", "customer", "seller", "buys from")
        for c in g.contracts:
            for ours in (i for i in c.parties if i in g.group):
                for other, role in c.parties.items():
                    if other not in g.group and role != "other":
                        link(
                            other,
                            ours,
                            "contract",
                            Step(f"{g.name(other)} is the {role} of {g.name(ours)}", c.sources[other]),
                        )
        used = {i for a, b, _ in links for i in (a, b)}
        people = {e.ends[k] for e in g.edges for k in ("person",) if k in e.ends}
        return {
            "nodes": [
                {"id": i, "name": g.name(i), "group": i in g.group, "person": i in people, "target": i == g.target}
                for i in sorted(used)
            ],
            "links": list(links.values()),
        }

    def answer(self, viewer: int, text: str) -> dict[str, Any]:
        g = self.graph(viewer)
        answer: Answer = self.room.ask(self.viewers[viewer], text)
        return {
            "question": text,
            "way": answer.way,
            "plan": answer.plan.model_dump() if answer.plan else None,
            "results": [{"name": r.name, "steps": [self.step(g, s) for s in r.steps]} for r in answer.results],
        }


class Sheet:
    """A page of a PDF file: its picture, and where its letters stand on it."""

    def __init__(self, page: pdfium.PdfPage) -> None:
        self.page = page
        self.text = page.get_textpage()
        self.width, self.height = page.get_size()

    def boxes(self, start: int, end: int) -> list[list[float]]:
        """Left, top, width and height of each row of the text, as parts of the page."""
        found = []
        for i in range(self.text.count_rects(start, end - start)):
            left, bottom, right, top = self.text.get_rect(i)
            box = left / self.width, 1 - top / self.height, (right - left) / self.width, (top - bottom) / self.height
            found.append([round(x, 4) for x in box])
        return found

    def picture(self) -> bytes:
        file = io.BytesIO()
        self.page.render(scale=2).to_pil().convert("L").save(file, "PNG", optimize=True)
        return file.getvalue()


@lru_cache(maxsize=32)
def pages(path: Path, sha256: str) -> list[Sheet]:
    """The pages of a PDF file, or none if the file has changed since it was read."""
    if path.suffix.lower() != ".pdf" or not path.exists() or digest(path.read_bytes()) != sha256:
        return []
    return [Sheet(page) for page in pdfium.PdfDocument(path)]


def app(room: Room, web: Path) -> FastAPI:
    views = Views(room)
    api = FastAPI(title="DealGraph", docs_url="/api/docs", openapi_url="/api/openapi.json")
    # Without it, a web page in the same browser could give itself the address of this server and read the data room.
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]"])

    @api.exception_handler(KeyError)
    def missing(*_: Any) -> Response:
        return Response("There is no such thing for this viewer.", 404)

    @api.exception_handler(ModelError)
    def model(_: Any, problem: ModelError) -> Response:
        return Response(str(problem), 502)

    api.get("/api/deal.json")(views.deal)
    api.get("/api/{viewer}/findings.json")(views.findings)
    api.get("/api/{viewer}/map.json")(views.map)
    api.get("/api/{viewer}/names.json")(views.names)
    api.get("/api/{viewer}/documents.json")(views.documents)
    api.get("/api/{viewer}/documents/{document}.json")(views.document)

    @api.get("/api/{viewer}/documents/{document}/{number}.png")
    def page(viewer: int, document: str, number: int) -> Response:
        return Response(views.page(viewer, document, number), media_type="image/png")

    @api.post("/api/{viewer}/ask")
    def question(viewer: int, asked: Question) -> dict[str, Any]:
        return views.answer(viewer, asked.text)

    @api.post("/api/{viewer}/names")
    def decide(viewer: int, decision: Decision) -> dict[str, Any]:
        known = views.graph(viewer).names.entities.keys()
        if not {decision.one, decision.other} & known:
            raise HTTPException(404)
        room.decide(decision.one, decision.other, decision.same)
        return views.names(viewer)

    if web.exists():
        api.mount("/", StaticFiles(directory=web, html=True))
    return api
