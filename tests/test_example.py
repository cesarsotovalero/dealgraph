"""The published example, as the model read it. Rules and questions have to keep working on what is stored."""

from collections import Counter
from pathlib import Path

import pytest

from benchmark.score import Truth, risks
from dealgraph.api import Views
from dealgraph.room import Room

FOLDER = Path(__file__).parents[1] / "example/tallmora"


@pytest.fixture
def room(monkeypatch) -> Room:
    monkeypatch.setenv("DEALGRAPH_MODEL_URL", "http://localhost:1/v1")  # nothing answers there
    return Room(FOLDER)


def test_every_planted_risk_is_found_and_nothing_else(room):
    checks, false = risks("example", room.graph("Deal team"), Truth(FOLDER))
    assert Counter(c.right for c in checks) == {True: 21}
    assert false == []


def test_the_answers_are_stored_and_depend_on_the_viewer(room):
    asked = {v: [{r.name for r in room.ask(v, q).results} for q in room.deal.questions] for v in room.deal.viewers}
    team = asked["Deal team"]
    assert team[0] == {"Grimsnäs Pappersbruk AB", "Ramsvik Stål AB", "Gisselbo Livsmedel AB"}
    assert team[1:4] == [{"Hedlunda Elektronik AB"}, {"Granvik Invest AB"}, {"Ytterhed Kredit AB", "Mossebo Finans AB"}]
    assert team[4] == {"twice a year", "två gånger per år"}
    assert asked["Lender"] == [set(), set(), team[2], team[3], set()]
    assert asked["Commercial adviser"][:4] == [team[0], team[1], set(), set()]


def test_a_step_says_who_is_meant_when_the_document_uses_an_old_name(room):
    called = [s["called"] for f in Views(room).findings(0) for s in f["steps"] if s["called"]]
    assert called
    assert all(c == {"Grimsnäs Pappersbruk AB": "Ekeberga Teknik AB"} for c in called)
