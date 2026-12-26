from itertools import combinations

from dealgraph.flags import findings
from dealgraph.graph import day


def kinds(graph) -> set[str]:
    return {f.kind for f in findings(graph)}


def one(graph, kind: str):
    (found,) = [f for f in findings(graph) if f.kind == kind]
    return found


COC = {"kind": "change of control", "company": "Target Works AB", "other": "Buyer AB", "effect": "may end the contract"}


def test_a_group_without_contracts_has_no_risks(papers):
    assert not findings(papers.graph())


def test_a_customer_may_leave(papers):
    papers.add("3/contract", [("Target Works AB", "supplier"), ("Buyer AB", "customer")], COC)
    papers.add("2/sales", [], {"kind": "sales", "customer": "Buyer", "seller": "Target Works AB", "amount": "44 MSEK"})
    found = one(papers.graph(), "contract ends on the sale")
    # From the sale to the subsidiary, to its clause, to what the customer is worth.
    assert [s.source.document for s in found.steps] == ["1 Corporate/owners", "3/contract", "2/sales"]


def test_clauses_that_do_not_matter(papers):
    papers.add("a", [], {**COC, "effect": "no effect"})
    papers.add("b", [], {**COC, "company": "Buyer AB", "other": "Target Works AB"})
    assert not findings(papers.graph())


def test_an_amendment_takes_the_clause_away(papers):
    papers.add("a", [], COC)
    release = {"kind": "release", "what": "change of control", "company": "Target Works AB", "other": "Buyer AB"}
    papers.add("b", [], release)
    assert not findings(papers.graph())
    assert kinds(papers.graph(only=["1 Corporate/owners", "a"])) == {"contract ends on the sale"}


def test_one_loan_pulls_the_other_down(papers):
    papers.add(
        "first",
        [],
        {"kind": "loan", "lender": "First Bank AB", "borrower": "Target Holding AB", "amount": "95 MSEK"},
        {**COC, "company": "Target Holding AB", "other": "First Bank AB", "effect": "may call the loan"},
    )
    papers.add("second", [], {"kind": "cross default", "borrower": "Target Works AB", "lender": "Second Bank AB"})
    papers.add(
        "guarantee",
        [],
        {
            "kind": "guarantee",
            "guarantor": "Target Holding AB",
            "debtor": "Target Works AB",
            "creditor": "Second Bank AB",
        },
    )
    found = one(papers.graph(), "loan falls with another")
    assert [s.source.document for s in found.steps] == ["first", "second", "guarantee"]
    # Without the first loan, nothing sets the second one off.
    assert not kinds(papers.graph(only=["1 Corporate/owners", "second", "guarantee"]))


def test_a_guarantee_for_a_company_of_the_seller(papers):
    papers.add("4", [], {"kind": "owns", "owner": "Seller AB", "company": "Boat AB"})
    papers.add(
        "5", [], {"kind": "guarantee", "guarantor": "Target Works AB", "debtor": "Boat AB", "creditor": "Bank AB"}
    )
    found = one(papers.graph(), "guarantee for an outsider")
    assert [s.source.document for s in found.steps] == ["5", "4", "1 Corporate/owners"]
    papers.add("6", [], {"kind": "release", "what": "guarantee", "company": "Target Works AB", "other": "Bank AB"})
    assert not findings(papers.graph())


def pledge(to: str, asset: str) -> dict:
    return {"kind": "security", "pledgor": "Target Holding AB", "creditor": to, "asset": asset}


def test_the_same_shares_are_pledged_twice(papers):
    papers.add("a", [], pledge("A Bank AB", "samtliga aktier i Target Works AB"))
    papers.add("b", [], pledge("B Bank AB", "all shares in Target Works AB"))
    assert one(papers.graph(), "pledged twice")
    other = {"kind": "release", "what": "security", "company": "Target Holding AB", "other": "A Bank AB"}
    papers.add("c", [], {**other, "asset": "aktierna i Boat AB"})
    assert one(papers.graph(), "pledged twice")  # these are other shares
    papers.add("d", [], {**other, "asset": "aktierna i Target Works AB"})
    assert not findings(papers.graph())


def test_a_letter_that_gives_shares_back_and_mixes_up_who_gave_them(papers):
    papers.add("a", [], pledge("A Bank AB", "samtliga aktier i Target Works AB"))
    papers.add("b", [], pledge("B Bank AB", "all shares in Target Works AB"))
    mixed = {"kind": "release", "what": "security", "company": "Target Works AB", "other": "Target Holding AB"}
    papers.add("c", [("A Bank AB", "other")], {**mixed, "asset": "shares"})
    assert not findings(papers.graph())


def test_a_supplier_of_a_board_member(papers):
    papers.add("a", [("Target Works AB", "customer"), ("Parts AB", "supplier")])
    papers.add("b", [("Target Works AB", "customer"), ("Other Parts AB", "supplier")])
    papers.add("c", [], {"kind": "owns", "owner": "Bo Lind", "company": "Parts Holding AB", "percent": 60})
    papers.add("d", [], {"kind": "owns", "owner": "Parts Holding AB", "company": "Parts AB", "percent": 100})
    papers.add("e", [], {"kind": "owns", "owner": "Somebody Else", "company": "Other Parts AB", "percent": 100})
    found = one(papers.graph(), "deal with an insider")
    assert "Parts AB, a supplier, belongs to Bo Lind" in found.title
    assert [s.source.document for s in found.steps] == ["a", "d", "c", "1 Corporate/owners"]


def test_two_customers_with_one_owner(papers):
    for c in ("A AB", "B AB", "C AB"):
        papers.add(c, [], {"kind": "sales", "customer": c, "seller": "Target Works AB", "amount": "9 MSEK"})
        owner = "Group AB" if c != "C AB" else "Somebody Else"
        papers.add(f"{c} owner", [], {"kind": "owns", "owner": owner, "company": c, "percent": 100})
    assert "A AB and B AB belong to Group AB" in one(papers.graph(), "customers with one owner").title


def test_a_dispute_that_the_seller_keeps_quiet_about(papers):
    papers.add(
        "a", [], {"kind": "dispute", "claimant": "Buyer AB", "respondent": "Target Works AB", "amount": "7 MSEK"}
    )
    assert kinds(papers.graph()) == {"open dispute"}
    papers.add("b", [], {"kind": "no disputes", "company": "Target Holding AB"})
    assert kinds(papers.graph()) == {"dispute that was not disclosed"}
    papers.add("c", [], {"kind": "release", "what": "dispute", "company": "Target Works AB", "other": "Buyer AB"})
    assert not findings(papers.graph())


def test_what_ends_soon(papers):
    parties = [("Target Works AB", "tenant"), ("House AB", "landlord")]
    papers.add("late", parties, ends="31 december 2030")
    assert not findings(papers.graph())
    papers.add("soon", parties, ends="30 juni 2027")
    assert one(papers.graph(), "ends soon").steps[0].source.document == "soon"


def test_a_permit_ends_once(papers):
    permit = {"kind": "permit", "holder": "Target Works AB", "permit": "waste", "until": "30 June 2027"}
    papers.add("7/permit", [("Target Works AB", "other"), ("The County", "other")], permit, ends="30 June 2027")
    assert one(papers.graph(), "ends soon").title == "The permit of Target Works AB for waste ends on 2027-06-30"


def test_dates():
    assert day("30 juni 2027") == day("den 30 June 2027") == day("2027-06-30")
    assert day("31 februari 2027") is None
    assert day("tills vidare") is None


def test_a_viewer_learns_nothing_from_a_closed_document(papers):
    """Whatever a viewer may not open, the graph is the same as if it had never been there."""
    papers.add("a", [("Target Works AB", "supplier"), ("Buyer AB", "customer")], COC)
    papers.add("b", [], {"kind": "owns", "owner": "Bo Lind", "company": "Buyer AB", "percent": 100})
    papers.add("c", [], {"kind": "sales", "customer": "Buyer", "seller": "Target Works AB", "amount": "44 MSEK"})
    everything = list(papers.documents)
    for count in range(len(everything) + 1):
        for seen in combinations(everything, count):
            graph = papers.graph(only=seen)
            used = {s.source.document for f in findings(graph) for s in f.steps}
            written = {d for e in graph.names.entities.values() for paths in e.names.values() for d in paths}
            assert used | written <= set(seen)
