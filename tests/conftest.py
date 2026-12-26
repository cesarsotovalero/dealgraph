from collections.abc import Iterable
from datetime import date
from typing import get_args

import pytest

from dealgraph.documents import Document, digest
from dealgraph.extract import Reading
from dealgraph.graph import Deal, Graph
from dealgraph.ontology import FORMS, Head, Party

KINDS = {get_args(f.model_fields["kind"].annotation)[0]: f for f in FORMS}


class Papers:
    """A data room for tests. Each fact is written on its own line, with the names in it."""

    def __init__(self) -> None:
        self.documents: dict[str, tuple[Document, Reading | None]] = {}

    def add(
        self, path: str, parties: Iterable[tuple[str, str]] = (), *facts: dict, ends: str | None = None, text: str = ""
    ) -> None:
        lines = [name for name, _ in parties] + [f"Ends: {ends}"] * bool(ends) + text.splitlines()
        forms = []
        for fact in facts:
            empty = dict.fromkeys(KINDS[fact["kind"]].model_fields)
            forms.append(KINDS[fact["kind"]].model_validate({**empty, **fact, "line": len(lines)}))
            lines.append(" ".join(str(v) for v in fact.values()))
        body = "\n".join(lines)
        head = Head(
            title=path,
            signed=None,
            ends=ends,
            parties=[Party.model_validate({"name": n, "called": None, "role": r}) for n, r in parties],
        )
        self.documents[path] = Document(path, body, digest(body.encode())), Reading(head, forms)

    def graph(self, decisions: dict | None = None, only: Iterable[str] | None = None) -> Graph:
        deal = Deal("Target Holding AB", date(2027, 3, 31), {"Everyone": ["*"]})
        seen = self.documents if only is None else {p: self.documents[p] for p in only}
        return Graph(deal, seen, decisions or {})


@pytest.fixture
def papers() -> Papers:
    """A group with one subsidiary, sold by Seller AB, which belongs to Anna Ek."""
    p = Papers()
    p.add(
        "1 Corporate/owners",
        [],
        {"kind": "owns", "owner": "Seller AB", "company": "Target Holding AB", "percent": 80},
        {"kind": "owns", "owner": "Target Holding AB", "company": "Target Works AB", "percent": 100},
        {"kind": "owns", "owner": "Anna Ek", "company": "Seller AB", "percent": 100},
        {"kind": "position", "person": "Bo Lind", "company": "Target Holding AB", "role": "board"},
    )
    return p
