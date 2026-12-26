from dealgraph.documents import Document, digest
from dealgraph.extract import check
from dealgraph.ontology import ChangeOfControl, Head, Owns, Party


def document(*lines: str) -> Document:
    text = "\n".join(lines)
    return Document("a.pdf", text, digest(text.encode()))


def head(*parties: tuple[str, str | None]) -> Head:
    return Head(
        title="", signed=None, ends=None, parties=[Party(name=n, called=called, role="other") for n, called in parties]
    )


def owns(company: str, line: int = 1) -> Owns:
    return Owns(line=line, kind="owns", owner="Johan Berg", company=company, percent=None)


def test_the_company_is_the_only_one_that_a_document_is_about() -> None:
    d = document("Granvik AB, 551937-1230", "Bolaget ägs av Johan Berg.")
    fact, problem = check(d, head(("Granvik AB", None)), owns("Bolaget"))
    assert (fact, problem) == (owns("Granvik AB"), None)
    _, problem = check(d, head(("Granvik AB", None), ("Johan Berg", None)), owns("Bolaget"))
    assert problem == '"Bolaget" is not a name in the document'


def test_a_fact_needs_names_and_a_line_that_the_document_has() -> None:
    d = document("Granvik AB", "The company is owned by Johan Berg.")
    assert check(d, head(), owns("Granvik AB"))[1] is None
    assert check(d, head(), owns("Granvik AB", line=2))[1] == "it points to no line"
    assert check(d, head(), owns("Somebody Else AB"))[1] == '"Somebody Else AB" is not a name in the document'


def test_more_words_around_a_party_are_left_out() -> None:
    d = document("Granvik AB (the Supplier)", "The Supplier and its affiliates are owned by Johan Berg.")
    fact, problem = check(
        d, head(("Granvik AB", "the Supplier"), ("Buyer AB", None)), owns("Granvik AB and its affiliates")
    )
    assert (fact, problem) == (owns("Granvik AB"), None)


def test_the_other_party_of_a_loan_is_its_lender_and_not_the_seller() -> None:
    d = document(
        "Tall AB (the Borrower), Sund Bank AB (the Lender)", "If Granvik AB sells, the Lender may call the loan."
    )
    parties = head(("Tall AB", "the Borrower"), ("Sund Bank AB", "the Lender"))

    def called_by(other: str) -> ChangeOfControl:
        return ChangeOfControl(
            line=1, kind="change of control", company="Tall AB", other=other, effect="may call the loan"
        )

    for other in ("Granvik AB", "the Lender", "Lender", "Sund Bank AB"):
        assert check(d, parties, called_by(other)) == (called_by("Sund Bank AB"), None)
