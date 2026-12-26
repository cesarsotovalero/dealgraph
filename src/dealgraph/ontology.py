"""The closed list of what DealGraph can know: the kinds of facts, and the head of a document.

A model reads a document into these forms and nothing else. The descriptions below are part of its instructions, so a
change here changes what it finds.
"""

from functools import reduce
from inspect import getdoc
from operator import or_
from typing import Annotated, Any, Literal, get_args, get_origin

from pydantic import BaseModel, Field, TypeAdapter

type Role = Literal[
    "customer",
    "supplier",
    "landlord",
    "tenant",
    "lender",
    "borrower",
    "employer",
    "employee",
    "client",
    "consultant",
    "licensor",
    "licensee",
    "other",
]


class Party(BaseModel):
    """A company, person or authority that the document is between."""

    name: str
    called: str | None
    role: Role


class Head(BaseModel):
    """What a document is, and between whom."""

    title: str
    signed: str | None
    ends: str | None
    parties: list[Party]


class Form(BaseModel):
    line: int = Field(description="Number of the line that says it")


class Owns(Form):
    """Somebody owns shares in a company. In a list of subsidiaries (dotterbolag) without an owner, the owner is the
    company that the document is about."""

    kind: Literal["owns"]
    owner: str
    company: str
    percent: float | None


class Position(Form):
    """A person is on the board of a company, or is its chief executive (verkställande direktör, VD)."""

    kind: Literal["position"]
    person: str
    company: str
    role: Literal["board", "chief executive"]


class Sales(Form):
    """How much a customer bought in a year. One for each customer in a list, without totals and "Övriga kunder"."""

    kind: Literal["sales"]
    customer: str
    seller: str | None
    amount: str = Field(description="As written, with its unit")


class ChangeOfControl(Form):
    """What the other party may do if a company gets a new owner or a new main owner (ägarförändring, change of
    control).

    Use "no effect" only if the text says that a new owner changes nothing.
    """

    kind: Literal["change of control"]
    company: str = Field(description="The company that gets a new owner")
    other: str = Field(description="The party that may act")
    effect: Literal["may end the contract", "must consent", "may call the loan", "no effect"]


class NoAssignment(Form):
    """The contract may not be handed over (överlåtas) without consent. This says nothing about a new owner."""

    kind: Literal["no assignment"]


class Loan(Form):
    """Somebody lends money to a company."""

    kind: Literal["loan"]
    lender: str
    borrower: str
    amount: str = Field(description="As written")


class CrossDefault(Form):
    """A loan can be called because another debt of the borrower or its group falls due early or is not paid."""

    kind: Literal["cross default"]
    borrower: str
    lender: str


class Guarantee(Form):
    """Somebody answers for the debt of somebody else (borgen, moderbolagsgaranti)."""

    kind: Literal["guarantee"]
    guarantor: str
    debtor: str = Field(description="Whose debt it is")
    creditor: str
    limit: str | None = Field(description="Highest amount, as written")


class Security(Form):
    """Something is pledged for a debt (pant, företagsinteckning)."""

    kind: Literal["security"]
    pledgor: str
    creditor: str
    asset: str
    debtor: str | None = Field(description="Whose debt it is for, if that is somebody other than the pledgor")


class Release(Form):
    """A guarantee, a pledge, a claim or a change of control clause no longer applies. A dispute that is settled
    (förlikning) is a release."""

    kind: Literal["release"]
    what: Literal["guarantee", "security", "change of control", "dispute"]
    company: str = Field(description="The company that is freed")
    other: str = Field(description="The party that gives up its right")
    asset: str | None = Field(description="What is given back, for a pledge")


class Dispute(Form):
    """A claim, a lawsuit or an arbitration that is not settled."""

    kind: Literal["dispute"]
    claimant: str
    respondent: str
    amount: str | None = Field(description="As written")


class NoDisputes(Form):
    """Somebody states that a company has no disputes."""

    kind: Literal["no disputes"]
    company: str


class Permit(Form):
    """A permit or licence from an authority that a business needs."""

    kind: Literal["permit"]
    holder: str
    permit: str
    authority: str | None
    until: str | None = Field(description="Last day, as written")


class Rights(Form):
    """Who owns software, a patent, a design or other results of work."""

    kind: Literal["rights"]
    owner: str
    asset: str


class Restriction(Form):
    """A company may not compete, may only buy from one party (such as "hela sitt behov") or sell to one party, or must
    give somebody its lowest price."""

    kind: Literal["restriction"]
    company: str = Field(description="The company that is bound")
    other: str = Field(description="The party that it protects")
    what: Literal["may not compete", "exclusive", "lowest price"]


class SaleBonus(Form):
    """A person is paid if the company or its business is sold."""

    kind: Literal["sale bonus"]
    person: str
    payer: str
    amount: str = Field(description="As written")


RELATIONS = (Owns, Position, Sales, Loan, Guarantee, Security, Release, Dispute, NoDisputes, Permit, SaleBonus)
# Single sentences deep in a contract. The model misses them if it has to look for everything at once.
CLAUSES = (ChangeOfControl, NoAssignment, CrossDefault, Rights, Restriction)
FORMS: tuple[type[Form], ...] = RELATIONS + CLAUSES


def many(forms: tuple[type[Form], ...]) -> Any:
    """The type of a list of facts in these forms. The field `kind` says which form a fact has."""
    return list[Annotated[reduce(or_, forms), Field(discriminator="kind")]]  # ty: ignore[invalid-type-form]


fact = TypeAdapter[Form](get_args(many(FORMS))[0])

# The fields of a form that name a company, a person or an authority.
NAMES = frozenset(
    [
        "owner",
        "company",
        "person",
        "customer",
        "seller",
        "other",
        "borrower",
        "lender",
        "guarantor",
        "debtor",
        "creditor",
        "pledgor",
        "claimant",
        "respondent",
        "holder",
        "authority",
        "payer",
    ]
)


def describe(form: type[Form]) -> str:
    """A form in words, for the instructions of the model."""
    kind = form.model_fields["kind"].annotation
    lines = [f'"{get_args(kind)[0]}": {" ".join((getdoc(form) or "").split())}']
    for name, field in form.model_fields.items():
        if name not in ("line", "kind"):
            choices = " or ".join(
                f'"{c}"' for c in get_args(field.annotation) if get_origin(field.annotation) is Literal
            )
            words = ". ".join(w for w in (field.description, choices) if w)
            lines.append(f"  {name}{': ' + words if words else ''}")
    return "\n".join(lines)
