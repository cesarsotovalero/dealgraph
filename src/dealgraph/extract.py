"""Lets a model read a document into the forms of the ontology, and keeps only what the document really says."""

from dataclasses import dataclass, field
from itertools import chain

from pydantic import ValidationError, create_model

from dealgraph.documents import Document
from dealgraph.model import Model, ModelError
from dealgraph.names import letters
from dealgraph.ontology import CLAUSES, NAMES, RELATIONS, Form, Head, Role, describe, fact, many

HEAD = """You read documents of a company sale in Sweden. They are in Swedish or English. Fill in this form about the \
start of a document:

title: The title of the document
signed: The date of the document, as written
ends: The last day of a contract that has a fixed end, as written
parties: Each party once. The companies and people that the document is between, or that it is about. Leave out people \
who only sign for a company, and companies that are only in a list or a table.
  name: Full name as written, with its legal form such as AB, but without the organisation number
  called: What the document calls the party from then on, such as "Kunden", "Banken" or "the Lender"
  role: What the party is in this document. In a lease, "landlord" and "tenant". In a consultancy agreement, \
"consultant" and "client". In a sales, service or purchase agreement, "supplier" and "customer". In a loan, "lender" \
and "borrower". In a licence, "licensor" and "licensee". In all other documents, "other".

Use null for what the document does not say. Answer in JSON without line breaks."""

FACTS = """You read documents of a company sale in Sweden. They are in Swedish or English. List the facts that the \
document states. There are only these kinds of facts, each with its own fields:

{forms}

Rules:
- Each line of the document starts with its number in brackets. Start each fact with the number of the line \
that states it.
- Write full names of companies and people, never "Kunden", "Bolaget", "the Lender" or another stand-in.
- A line can state several facts. List each one, but list no fact twice. In a table, every row is a fact of its own.
- Most lines state no fact of these kinds. Skip them. If no line does, the list is empty.
- Never guess. Use null for what the document does not say.
- Answer in JSON without line breaks."""

# Every section of a document is read once with each of these: a task, and the form of its answer.
READINGS = [
    (FACTS.format(forms="\n".join(map(describe, forms))), create_model("Facts", facts=(many(forms), ...)))
    for forms in (RELATIONS, CLAUSES)
]

# What a document about one company calls it without saying so first.
COMPANY = ("bolaget", "company")

# What a contract calls a party often says what the party is, also when the model does not.
ROLES: dict[str, Role] = {
    "kunden": "customer",
    "customer": "customer",
    "leverantören": "supplier",
    "supplier": "supplier",
    "hyresvärden": "landlord",
    "landlord": "landlord",
    "hyresgästen": "tenant",
    "tenant": "tenant",
    "långivaren": "lender",
    "lender": "lender",
    "låntagaren": "borrower",
    "borrower": "borrower",
    "beställaren": "client",
    "client": "client",
    "konsulten": "consultant",
    "consultant": "consultant",
    "licensgivaren": "licensor",
    "licensor": "licensor",
    "licenstagaren": "licensee",
    "licensee": "licensee",
    "arbetsgivaren": "employer",
    "employer": "employer",
    "arbetstagaren": "employee",
    "employee": "employee",
}


@dataclass
class Reading:
    head: Head
    facts: list[Form] = field(default_factory=list)
    left_out: list[tuple[str, Form]] = field(default_factory=list)


def read(model: Model, document: Document) -> Reading:
    try:
        reading = Reading(Head.model_validate(model.fill(Head, HEAD, document.text[:3000])))
    except ValidationError as e:
        raise ModelError(f"the model did not fill in the form about {document.path}") from e
    for p in reading.head.parties:
        if p.role == "other":
            p.role = ROLES.get(term(p.called or ""), "other")
    parties = "\n".join(f"- {p.name}" + (f', called "{p.called}"' if p.called else "") for p in reading.head.parties)
    for section in document.sections():
        text = f"Title: {reading.head.title}\nParties:\n{parties}\n\nDocument:\n{document.numbered(section)}"
        for answer in chain.from_iterable(model.fill(form, task, text).get("facts", []) for task, form in READINGS):
            try:
                found = fact.validate_python(answer)
            except ValidationError:
                continue  # the last one of an answer that was cut off
            named, problem = check(document, reading.head, found)
            if problem:
                reading.left_out.append((problem, found))
            elif all(named.model_dump(exclude={"line"}) != f.model_dump(exclude={"line"}) for f in reading.facts):
                reading.facts.append(named)
    return reading


def stand_ins(head: Head) -> dict[str, str]:
    """The names behind words such as "Kunden" and "the Lender"."""
    company = dict.fromkeys(COMPANY, head.parties[0].name) if len(head.parties) == 1 else {}
    return company | {term(p.called): p.name for p in head.parties if p.called}


def check(document: Document, head: Head, found: Form) -> tuple[Form, str | None]:
    """The fact with full names, and what is wrong with it if the document does not say it."""
    if found.line not in range(len(document.lines)):
        return found, "it points to no line"
    text = letters(document.text)
    parties = [p.name for p in head.parties]
    called = stand_ins(head)
    names = {}
    for name in NAMES & found.model_fields_set:
        if value := getattr(found, name):
            # "Alfa AB and its affiliates" is Alfa AB.
            party = next((p for p in parties if letters(value).startswith(letters(p))), value)
            names[name] = called.get(term(value), party)
            if len(value) > 80 or term(names[name]) in ("", *COMPANY) or letters(names[name]) not in text:
                return found, f'"{value}" is not a name in the document'
    # The other party of a contract between two is one of the two.
    if len(parties) == 2 and names.get("company") in parties and names.get("other", parties[0]) not in parties:
        names["other"] = next(p for p in parties if p != names["company"])
    return found.model_copy(update=names), None


def term(text: str) -> str:
    return letters(text.lower().removeprefix("the "))
