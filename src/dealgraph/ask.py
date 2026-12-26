"""Answers a question, from the graph if it can and from the closest passages if not.

For the graph, a model translates the question into a plan: where to start, and which links to follow. Code runs the
plan. So each name in the answer comes with the chain of documents that leads to it.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Literal, get_args

import numpy as np
from pydantic import BaseModel, ValidationError

from dealgraph.documents import Document
from dealgraph.extract import stand_ins, term
from dealgraph.flags import ROLES, Step, disputes, effect, on_sale, owns, party, up_to
from dealgraph.graph import Graph, Source
from dealgraph.model import Model
from dealgraph.names import key, letters
from dealgraph.ontology import Guarantee, Position
from dealgraph.passages import question

type Start = Literal[
    "one name",
    "company for sale",
    "companies of the group",
    "companies outside the group",
    "owners of the company for sale",
    "board and chief executive",
    "customers",
    "suppliers",
    "landlords",
    "lenders",
    "consultants",
    "licensors",
    "holders of permits",
    "those who may act if the company is sold",
    "those who are paid if the company is sold",
    "not in the graph",
]

type Link = Literal[
    "is owned by",
    "owns",
    "has on its board",
    "is on the board of",
    "has the same owner as",
    "has the customer",
    "has the supplier",
    "has the landlord",
    "has the lender",
    "guarantees the debt of",
    "has its debt guaranteed by",
    "has pledged its shares to",
    "is in a dispute with",
]


class Plan(BaseModel):
    chain: str
    start: Start
    name: str | None
    links: list[Link]
    only: Start | None


PLAN = f"""You translate a question about the sale of a company into a plan. A program runs the plan on a graph of \
companies and people. You never answer the question yourself. The question is in Swedish or English.

These are the lists: {", ".join(f'"{s}"' for s in get_args(Start.__value__))}.
These are the links: {", ".join(f'"{s}"' for s in get_args(Link.__value__))}.

A plan has:
chain: How to get from the start to the answer, in the words of the lists and links. If no list and no link is about \
what the question asks for, say so.
start: The first list of the chain, or "one name" if the question names a company or a person. "The company" and \
"bolaget" mean the company for sale. "not in the graph" if the chain says so.
name: That name, copied from the question. Otherwise null.
links: The links of the chain, one after the other, at most three. Empty if the question only asks who is in two lists.
only: The list after "of these". Otherwise null.

Answer in JSON without line breaks. Examples:

"""

PLAN += """Who sits on the board of Alfa AB?
{"chain":"Alfa AB has on its board somebody",\
"start":"one name","name":"Alfa AB","links":["has on its board"],"only":null}
Vilka konsulter får lämna oss om bolaget byter ägare?
{"chain":"those who may act if the company is sold, of these the consultants",\
"start":"those who may act if the company is sold","name":null,"links":[],"only":"consultants"}
Which lender belongs to a director?
{"chain":"board and chief executive owns somebody, of these the lenders",\
"start":"board and chief executive","name":null,"links":["owns"],"only":"lenders"}
Which supplier belongs to the seller?
{"chain":"owners of the company for sale owns somebody, of these the suppliers",\
"start":"owners of the company for sale","name":null,"links":["owns"],"only":"suppliers"}
Vem äger bolaget som är leverantör till Beta AB?
{"chain":"Beta AB has the supplier somebody, who is owned by somebody",\
"start":"one name","name":"Beta AB","links":["has the supplier","is owned by"],"only":null}
Which suppliers have the same owner?
{"chain":"suppliers has the same owner as somebody, of these the suppliers",\
"start":"suppliers","name":null,"links":["has the same owner as"],"only":"suppliers"}
För vilka utomstående har Gamma AB gått i borgen?
{"chain":"Gamma AB guarantees the debt of somebody, of these the companies outside the group",\
"start":"one name","name":"Gamma AB","links":["guarantees the debt of"],"only":"companies outside the group"}
Med vem tvistar Delta AB?
{"chain":"Delta AB is in a dispute with somebody",\
"start":"one name","name":"Delta AB","links":["is in a dispute with"],"only":null}
Which company of the group has a permit?
{"chain":"holders of permits, of these the companies of the group",\
"start":"holders of permits","name":null,"links":[],"only":"companies of the group"}
Hur lång är uppsägningstiden i hyresavtalet?
{"chain":"nothing here is about periods of notice","start":"not in the graph","name":null,"links":[],"only":null}
Vem reviderar bolaget?
{"chain":"nothing here is about auditors","start":"not in the graph","name":null,"links":[],"only":null}
Which pension provider do we use?
{"chain":"nothing here is about pensions","start":"not in the graph","name":null,"links":[],"only":null}"""


@dataclass(frozen=True)
class Result:
    name: str
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Answer:
    way: Literal["graph", "text"]
    results: list[Result]
    plan: Plan | None = None


type Path = tuple[Step, ...]


def start(g: Graph, where: str, name: str | None = None) -> dict[str, Path]:
    """The ids in a list, each with what puts it there."""
    if where in ("one name", "company for sale"):
        found = _named(g, name) if name else g.target if where == "company for sale" else None
        return {found: ()} if found else {}
    if where == "companies of the group":
        return {i: tuple(owns(g, e) for e in edges) for i, edges in g.group.items()}
    if where == "companies outside the group":
        return {i: () for i in g.names.entities if i not in g.group}
    if where == "owners of the company for sale":
        return {e.ends["owner"]: (owns(g, e),) for e in g.owners.get(g.target, [])}
    if where == "board and chief executive":
        return {i: path for company in g.group for i, path in LINKS["has on its board"](g, company)}
    if where == "those who may act if the company is sold":
        return _may_act(g)
    if where == "those who are paid if the company is sold":
        return {
            e.ends["person"]: (Step(f"{g.name(e.ends['person'])} gets {e.form.amount} on the sale", e.source),)
            for e in g.of("sale bonus")
        }
    if where == "holders of permits":
        return {
            e.ends["holder"]: (Step(f"{g.name(e.ends['holder'])} holds the permit for {e.form.permit}", e.source),)
            for e in g.of("permit")
        }
    role = where.removesuffix("s")
    found: dict[str, Path] = {i: (party(g, contracts[0], i),) for i, contracts in g.counterparties(role).items()}
    if role == "customer":
        for e in g.of("sales"):
            i = e.ends["customer"]
            found.setdefault(i, (Step(f"{g.name(i)} bought for {e.form.amount}", e.source),))
    if role == "lender":
        for e in g.of("loan"):
            if e.ends["borrower"] in g.group:
                found.setdefault(e.ends["lender"], (_lends(g, e),))
    return found if role in ROLES else {}


def _may_act(g: Graph) -> dict[str, Path]:
    """Those with a clause about a new owner, and lenders who may act because one of these lenders does."""
    clauses = list(on_sale(g))
    found: dict[str, Path] = {
        e.ends["other"]: (*(owns(g, o) for o in g.group[e.ends["company"]]), effect(g, e)) for e, _ in clauses
    }
    for e in g.of("cross default"):
        lender = e.ends["lender"]
        first = next((c for c, loan in clauses if loan and c.ends["other"] != lender), None)
        if first and e.ends["borrower"] in g.group:
            text = f"{g.name(lender)} may then call its loan to {g.name(e.ends['borrower'])} too"
            found.setdefault(lender, (effect(g, first), Step(text, e.source)))
    return found


def _named(g: Graph, name: str) -> str | None:
    """The company or person that a question means, also if it leaves out the legal form or an ending."""
    if (i := g.names.id(name)) in g.names.entities:
        return i
    wanted = key(name)
    close = [
        i for i, e in g.names.entities.items() if any(key(n) in (wanted, wanted.removesuffix("s")) for n in e.names)
    ]
    return close[0] if len(close) == 1 else None


def _lends(g: Graph, e) -> Step:
    return Step(f"{g.name(e.ends['lender'])} lends {e.form.amount} to {g.name(e.ends['borrower'])}", e.source)


def _facts(kind: str, here: str, there: str, say: Callable[..., str]) -> Callable:
    """Follows the facts of one kind from the field `here` to the field `there`."""

    def follow(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
        for e in g.of(kind):
            if e.ends.get(here) == i and there in e.ends:
                yield e.ends[there], (Step(say(g, {k: g.name(v) for k, v in e.ends.items()}, e.form), e.source),)

    return follow


def _party(role: str) -> Callable:
    def follow(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
        for other, contracts in g.counterparties(role).items():
            # The contracts of the company for sale are those of its group. A lender also "has the lender" itself,
            # because small models like to say twice that they look for lenders.
            mine = set(g.group) if i == g.target else {i}
            if c := next((c for c in contracts if mine & c.parties.keys()), None):
                yield other, (party(g, c, other),)

    return follow


def _owners(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    return ((e.ends["owner"], (owns(g, e),)) for e in g.owners.get(i, []))


def _owned(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    return ((c, (owns(g, e),)) for c, edges in g.owners.items() for e in edges if e.ends["owner"] == i)


def _siblings(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    for owner, up in _owners(g, i):
        for other, down in _owned(g, owner):
            if other != i:
                yield other, (*up, *down)


def _lenders(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    yield from ((e.ends["lender"], (_lends(g, e),)) for e in g.of("loan") if e.ends["borrower"] == i)
    yield from _party("lender")(g, i)


def _pledges(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    for e in g.of("security"):
        if ("shares", i) in g.asset(e):
            text = f"{g.name(e.ends['pledgor'])} pledges to {g.name(e.ends['creditor'])}: {e.form.asset}"
            yield e.ends["creditor"], (Step(text, e.source),)


def _disputes(g: Graph, i: str) -> Iterable[tuple[str, Path]]:
    return ((other, (step,)) for ours, other, step in disputes(g) if i in {ours, g.target})


def _seat(_: Graph, n: dict[str, str], f: Position) -> str:
    return f"{n['person']} is {'chief executive' if f.role != 'board' else 'on the board'} of {n['company']}"


def _answers_for(_: Graph, n: dict[str, str], f: Guarantee) -> str:
    return f"{n['guarantor']} guarantees the debt of {n['debtor']} to {n['creditor']}{up_to(f.limit)}"


LINKS: dict[str, Callable[[Graph, str], Iterable[tuple[str, Path]]]] = {
    "is owned by": _owners,
    "owns": _owned,
    "has on its board": _facts("position", "company", "person", _seat),
    "is on the board of": _facts("position", "person", "company", _seat),
    "has the same owner as": _siblings,
    "has the customer": _party("customer"),
    "has the supplier": _party("supplier"),
    "has the landlord": _party("landlord"),
    "has the lender": _lenders,
    "guarantees the debt of": _facts("guarantee", "guarantor", "debtor", _answers_for),
    "has its debt guaranteed by": _facts("guarantee", "debtor", "guarantor", _answers_for),
    "has pledged its shares to": _pledges,
    "is in a dispute with": _disputes,
}


def run(g: Graph, plan: Plan) -> list[Result]:
    reached = start(g, plan.start, plan.name)
    for link in plan.links[:3]:
        following: dict[str, Path] = {}
        for i, path in reached.items():
            for other, steps in LINKS[link](g, i):
                following.setdefault(other, (*path, *steps))
        reached = following
    if plan.only and plan.only != "one name":
        allowed = start(g, plan.only)
        reached = {i: (*path, *allowed[i]) for i, path in reached.items() if i in allowed}
    if not plan.links and not plan.only and plan.start == "one name":
        return []
    return [Result(g.name(i), tuple(dict.fromkeys(path))) for i, path in reached.items()]


# Answers from the text

CLOSEST = 8

TOLD = """You answer a question about the sale of a company from the numbered lines of its documents, and from nothing \
else. The lines are in Swedish or English.

- Give each answer once: a name, a date, an amount or a few words, copied from a line, with the number of the line \
that proves it.
- If the question asks for companies or people, answer with their full names only.
- "The company" and "bolaget" mean {target}. {group}
- If the lines do not answer the question, the list of answers is empty. Never guess.
- Answer in JSON without line breaks."""


class Told(BaseModel):
    line: int
    answer: str


class AllTold(BaseModel):
    answers: list[Told]


@dataclass(frozen=True)
class Passages:
    """The passages that a viewer may read, with their vectors."""

    where: list[tuple[str, range]]
    vectors: np.ndarray

    def closest(self, vector: np.ndarray, count: int = CLOSEST) -> list[tuple[str, range]]:
        if not self.where:
            return []
        best = np.argsort(self.vectors @ vector)[::-1][:count]
        return [self.where[i] for i in best]


def from_text(model: Model, g: Graph, passages: Passages, text: str) -> Answer:
    lines: list[Source] = []
    shown = []
    for path, passage in passages.closest(question(model, text)):
        document: Document = g.documents[path][0]
        shown.append(f"\nDocument: {path}")
        for i in passage:
            shown.append(f"[{len(lines)}] {document.quote(i)}")
            lines.append(Source(path, i))
    group = f"Its group also has {', '.join(g.name(i) for i in g.group if i != g.target)}." if len(g.group) > 1 else ""
    task = TOLD.format(target=g.deal.target, group=group)
    answer = model.fill(AllTold, task, "\n".join(shown) + f"\n\nQuestion: {text}", 600)
    results: dict[str, Result] = {}
    for told in answer.get("answers", []):
        try:
            t = Told.model_validate(told)
        except ValidationError:
            continue
        if t.line in range(len(lines)):
            source = lines[t.line]
            document, reading = g.documents[source.document]
            said = t.answer.rstrip(" .")
            name = stand_ins(reading.head).get(term(said), said) if reading else said
            if letters(name) and letters(name) in letters(document.text):
                results.setdefault(key(name), Result(name, (Step(g.quote(source), source),)))
    return Answer("text", list(results.values()))


def ask(model: Model, g: Graph, passages: Passages, text: str) -> Answer:
    try:
        plan = Plan.model_validate(model.fill(Plan, PLAN, text, 200))
    except ValidationError:
        plan = None
    if plan and plan.start != "not in the graph" and (results := run(g, plan)):
        return Answer("graph", results, plan)
    return Answer("text", from_text(model, g, passages, text).results, plan)
