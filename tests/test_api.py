"""What each viewer may see, through the same API that the interface uses."""

import numpy as np
import pytest
from fastapi.testclient import TestClient
from fpdf import FPDF

from dealgraph.api import app
from dealgraph.documents import read
from dealgraph.extract import Reading
from dealgraph.ontology import Head, Owns
from dealgraph.room import Room

DEAL = """
target = "Target Holding AB"
closing = 2027-03-31
[viewers]
"Deal team" = ["*"]
"Lender" = ["1 *"]
"""


@pytest.fixture
def room(papers, tmp_path) -> Room:
    """A room on the disk, where only the deal team may open the contract of Buyer AB."""
    clause = {"kind": "change of control", "company": "Target Works AB", "other": "Buyer AB"}
    papers.add(
        "3 Commercial/Contract with Buyer.txt", [("Buyer AB", "customer")], {**clause, "effect": "may end the contract"}
    )
    folder = tmp_path / "room"
    folder.mkdir()
    (folder / "deal.toml").write_text(DEAL)
    room = Room(folder)
    for document, reading in papers.documents.values():
        room.store.save(document, reading, [], np.empty((0, 0)))
    return room


@pytest.fixture
def client(room, tmp_path) -> TestClient:
    return TestClient(app(room, tmp_path / "no interface"), base_url="http://localhost")


def test_a_viewer_learns_nothing_from_a_closed_document(client):
    assert [f["kind"] for f in client.get("/api/0/findings.json").json()] == ["contract ends on the sale"]
    assert client.get("/api/1/findings.json").json() == []
    (contract,) = [d for d in client.get("/api/0/documents.json").json() if "Contract" in d["path"]]
    for address in ("documents.json", "map.json", "names.json"):
        assert "Buyer" in client.get(f"/api/0/{address}").text
        assert "Buyer" not in client.get(f"/api/1/{address}").text
    assert client.get(f"/api/0/documents/{contract['id']}.json").status_code == 200
    assert client.get(f"/api/1/documents/{contract['id']}.json").status_code == 404
    assert client.get("/api/2/findings.json").status_code == 404


def test_only_this_computer_may_ask(client):
    assert client.get("/api/deal.json", headers={"host": "example.com"}).status_code == 400


def test_a_decision_about_names_can_be_taken_back(client):
    def count() -> int:
        return len(client.get("/api/0/names.json").json()["entities"])

    names = {e["name"]: e["id"] for e in client.get("/api/0/names.json").json()["entities"]}
    pair = {"one": names["Seller AB"], "other": names["Buyer AB"]}
    before = count()
    client.post("/api/0/names", json={**pair, "same": True})
    assert count() == before - 1
    client.post("/api/0/names", json={**pair, "same": None})
    assert count() == before


def test_the_mark_lies_on_the_words(room, client):
    pdf = FPDF(format="A4")
    pdf.add_page()
    pdf.set_font("Times", size=12)
    pdf.text(100, 148.5, "Anna Ek owns Seller AB.")  # starts near the middle of the page
    pdf.output(str(room.folder / "note.pdf"))
    document = read(room.folder, room.folder / "note.pdf")
    owns = Owns(line=0, kind="owns", owner="Anna Ek", company="Seller AB", percent=None)
    room.store.save(document, Reading(Head(title="", signed=None, ends=None, parties=[]), [owns]), [], np.empty((0, 0)))
    room.__dict__.pop("_documents", None)
    (line,) = client.get(f"/api/0/documents/{document.id}.json").json()["lines"]
    ((left, top, width, height),) = line["boxes"]
    assert left == pytest.approx(100 / 210, abs=0.01)
    assert top + height == pytest.approx(0.5, abs=0.01)
    assert 0.15 < width < 0.25
    picture = client.get(f"/api/0/documents/{document.id}/1.png")
    assert picture.content.startswith(b"\x89PNG")
    assert client.get(f"/api/0/documents/{document.id}/0.png").status_code == 404
