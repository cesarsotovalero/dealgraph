"""Plans on a graph, and answers from the text. A stand-in takes the place of the model."""

import numpy as np
import pytest

from dealgraph.ask import Passages, Plan, ask, run
from dealgraph.model import Model


class Scripted(Model):
    """Gives the prepared answers, one for each question to the model."""

    def __init__(self, *answers: dict) -> None:
        self.answers = list(answers)

    def fill(self, *_, **__) -> dict:
        return self.answers.pop(0)

    def embed(self, texts: list[str]) -> np.ndarray:
        return np.ones((len(texts), 1), dtype=np.float32)


@pytest.fixture
def deal(papers):
    clause = {"kind": "change of control", "company": "Target Works AB", "effect": "may end the contract"}
    papers.add("3/a", [("Buyer AB", "customer"), ("Target Works AB", "supplier")], {**clause, "other": "Buyer AB"})
    papers.add("3/b", [("Parts AB", "supplier"), ("Target Works AB", "customer")], {**clause, "other": "Parts AB"})
    papers.add("3/c", [], {"kind": "owns", "owner": "Bo Lind", "company": "Parts AB", "percent": 75})
    guarantee = {"kind": "guarantee", "guarantor": "Target Works AB", "debtor": "Boat AB", "creditor": "Bank"}
    papers.add("2/a", [], guarantee)
    papers.add("2/b", [], {"kind": "owns", "owner": "Seller AB", "company": "Boat AB", "percent": 100})
    return papers


def answers(graph, start: str, *links: str, name: str | None = None, only: str | None = None) -> dict[str, int]:
    """The names, each with the number of its steps."""
    plan = Plan.model_validate({"chain": "", "only": only, "start": start, "name": name, "links": links})
    return {r.name: len(r.steps) for r in run(graph, plan)}


def test_a_plan_follows_links_and_keeps_what_was_asked_for(deal):
    g = deal.graph()
    assert answers(g, "customers", only="those who may act if the company is sold") == {"Buyer AB": 3}
    assert answers(g, "those who may act if the company is sold", only="customers") == {"Buyer AB": 3}
    assert answers(g, "board and chief executive", "owns", only="suppliers") == {"Parts AB": 3}
    links = ["guarantees the debt of", "is owned by", "is owned by"]
    assert answers(g, "one name", *links, name="Target Works") == {"Anna Ek": 3}
    assert answers(g, "one name", "owns", name="Nobody AB") == {}
    # A name says more than the list that it was filed under.
    assert answers(g, "company for sale", "is owned by", name="Parts AB") == {"Bo Lind": 1}
    # Customers of the company for sale are those of its group. To say it twice changes nothing.
    assert answers(g, "company for sale", "has the customer") == answers(g, "customers") == {"Buyer AB": 1}
    assert answers(g, "customers", "has the customer") == {"Buyer AB": 1}


def passages(papers) -> Passages:
    where = [(path, range(len(d.lines))) for path, (d, _) in papers.documents.items()]
    return Passages(where, np.ones((len(where), 1), dtype=np.float32))


def test_a_question_that_the_graph_can_not_answer_goes_to_the_text(deal):
    deal.add("9/policy", text="The instruments are calibrated every six months.")
    seen = passages(deal)
    outside = {"chain": "", "only": None, "start": "not in the graph", "name": None, "links": []}
    # The second is not in the documents, and the third points to no line.
    told = [{"line": i, "answer": a} for i, a in [(0, "every six months"), (0, "every nine months"), (999, "six")]]
    answer = ask(Scripted(outside, {"answers": told}), deal.graph(), seen, "How often are they calibrated?")
    assert (answer.way, [r.name for r in answer.results]) == ("text", ["every six months"])


def test_a_name_that_is_not_in_the_documents_is_no_answer(deal):
    broken = {"start": "somewhere"}
    told = {"answers": [{"line": 0, "answer": "Made Up AB"}]}
    assert ask(Scripted(broken, told), deal.graph(), passages(deal), "Who?").results == []
