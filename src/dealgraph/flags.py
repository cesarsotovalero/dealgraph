"""Finds the risks. Each rule is plain code over the graph, and each step of a finding points to a line."""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date

from dealgraph.graph import Contract, Edge, Graph, Source, day

ROLES = ("customer", "supplier", "landlord", "lender", "consultant", "licensor")


@dataclass(frozen=True)
class Step:
    """One link of the chain: what it says, and where."""

    text: str
    source: Source


@dataclass(frozen=True)
class Finding:
    kind: str
    area: str
    title: str
    why: str
    names: tuple[str, ...]  # ids, the most important first
    steps: tuple[Step, ...]


@dataclass(frozen=True)
class Rule:
    kind: str
    area: str
    why: str
    find: Callable[[Graph], Iterable[tuple[str, list[str], list[Step]]]]


RULES: list[Rule] = []


def rule(kind: str, area: str, why: str) -> Callable:
    def add(find: Callable) -> Callable:
        RULES.append(Rule(kind, area, why, find))
        return find

    return add


def findings(graph: Graph) -> list[Finding]:
    found: dict[tuple, Finding] = {}
    for r in RULES:
        for title, names, steps in r.find(graph):
            unique = tuple(dict.fromkeys(steps))
            found.setdefault(
                (r.kind, *names), Finding(r.kind, r.area, title, r.why, tuple(dict.fromkeys(names)), unique)
            )
    return list(found.values())


# Sentences for the steps


def owns(g: Graph, e: Edge) -> Step:
    percent = e.form.percent
    share = f"{percent:g}% of " if percent is not None else ""
    return Step(f"{g.name(e.ends['owner'])} owns {share}{g.name(e.ends['company'])}", e.source)


def party(g: Graph, c: Contract, i: str) -> Step:
    others = " and ".join(g.name(o) for o in c.parties if o in g.group) or "the group"
    return Step(f"{g.name(i)} is the {c.parties[i]} of {others}", c.sources[i])


def effect(g: Graph, e: Edge) -> Step:
    words = {
        "may end the contract": "may end the contract if {} gets a new owner",
        "must consent": "must consent if {} gets a new owner",
        "may call the loan": "may call the loan if {} gets a new owner",
        "no effect": "has no say if {} gets a new owner",
    }[e.form.effect]
    return Step(f"{g.name(e.ends['other'])} {words.format(g.name(e.ends['company']))}", e.source)


def up_to(amount: str | None) -> str:
    return f", up to {amount}" if amount else ""


# The rules


def on_sale(g: Graph) -> Iterator[tuple[Edge, bool]]:
    """Clauses that the sale sets off, and whether they are about a loan."""
    lenders = {e.ends["lender"] for e in g.of("loan")} | g.counterparties("lender").keys()
    paid = {e.source for e in g.of("sale bonus")}
    for e in g.of("change of control"):
        if e.form.effect == "no effect" or e.source in paid:  # who is paid on the sale may not leave because of it
            continue
        if e.ends["company"] in g.group and e.ends["other"] not in g.group:
            loan = e.form.effect == "may call the loan" or e.ends["other"] in lenders
            yield e, loan


@rule("loan can be called", "Finance", "The buyer has to refinance this loan at closing, or get a waiver before.")
def loan_called(g: Graph):
    for e, loan in on_sale(g):
        if loan:
            lender = e.ends["other"]
            amounts = [
                Step(f"{g.name(lender)} lends {x.form.amount} to {g.name(x.ends['borrower'])}", x.source)
                for x in g.of("loan")
                if x.ends["lender"] == lender
            ]
            path = [owns(g, o) for o in g.group[e.ends["company"]]]
            yield (
                f"{g.name(lender)} can call its loan when the company is sold",
                [lender],
                [*amounts, *path, effect(g, e)],
            )


@rule(
    "loan falls with another", "Finance", "This loan says nothing about a new owner. It falls because another one does."
)
def loan_falls(g: Graph):
    calls = [e for e, loan in on_sale(g) if loan]
    for e in g.of("cross default"):
        lender, borrower = e.ends["lender"], e.ends["borrower"]
        first = next((c for c in calls if c.ends["other"] != lender), None)
        if first and borrower in g.group:
            steps = [
                effect(g, first),
                Step(f"{g.name(lender)} may then call its loan to {g.name(borrower)} too", e.source),
            ]
            for x in g.of("guarantee"):
                if x.ends["creditor"] == lender:
                    limit = up_to(x.form.limit)
                    steps.append(Step(f"{g.name(x.ends['guarantor'])} answers for the debt{limit}", x.source))
            for x in g.of("security"):
                if x.ends["creditor"] == lender:
                    steps.append(Step(f"{g.name(x.ends['pledgor'])} has pledged: {x.form.asset}", x.source))
            yield f"{g.name(lender)} can call its loan because {g.name(first.ends['other'])} can", [lender], steps


@rule(
    "guarantee for an outsider",
    "Finance",
    "After the sale the group still answers for debt of a company that the buyer does not get.",
)
def guarantee_outside(g: Graph):
    for e in g.of("guarantee"):
        guarantor, debtor = e.ends["guarantor"], e.ends["debtor"]
        if guarantor in g.group and debtor not in g.group:
            limit = up_to(e.form.limit)
            step = Step(
                f"{g.name(guarantor)} guarantees the debt of {g.name(debtor)} to {g.name(e.ends['creditor'])}{limit}",
                e.source,
            )
            chain = [owns(g, o) for o in g.owned_by(debtor)]
            yield (
                f"{g.name(guarantor)} guarantees the debt of {g.name(debtor)}, which is not part of the sale",
                [guarantor, debtor],
                [step, *chain],
            )


@rule("pledged twice", "Finance", "Two creditors rely on the same thing. One of them has to give it up before closing.")
def pledged_twice(g: Graph):
    pledges: dict[tuple[str, str], list[Edge]] = {}
    for e in g.of("security"):
        for asset in g.asset(e):
            pledges.setdefault(asset, []).append(e)
    for (what, about), edges in pledges.items():
        creditors = list(dict.fromkeys(e.ends["creditor"] for e in edges))
        if len(creditors) > 1 and what != "other":
            thing = (
                f"The shares in {g.name(about)} are"
                if what == "shares"
                else f"The floating charge of {g.name(about)} is"
            )
            steps = [
                Step(f"{g.name(e.ends['pledgor'])} pledges to {g.name(e.ends['creditor'])}: {e.form.asset}", e.source)
                for e in edges
            ]
            yield f"{thing} pledged to {' and '.join(map(g.name, creditors))}", [about, *creditors], steps


@rule(
    "contract ends on the sale",
    "Commercial",
    "Talk to this party before signing, or agree on a lower price if it leaves.",
)
def contract_ends(g: Graph):
    sales = {e.ends["customer"]: e for e in g.of("sales")}
    for e, loan in on_sale(g):
        if not loan:
            other = e.ends["other"]
            steps = [owns(g, o) for o in g.group[e.ends["company"]]] + [effect(g, e)]
            if row := sales.get(other):
                steps.append(Step(f"{g.name(other)} bought for {row.form.amount}", row.source))
            may = (
                "must consent to the sale" if e.form.effect == "must consent" else "can leave when the company is sold"
            )
            yield f"{g.name(other)} {may}", [other], steps


@rule(
    "customers with one owner",
    "Commercial",
    "These customers count as one. If their owner changes supplier, all of them leave.",
)
def one_owner(g: Graph):
    customers = {
        e.ends["customer"]: Step(f"{g.name(e.ends['customer'])} bought for {e.form.amount}", e.source)
        for e in g.of("sales")
    }
    for i, contracts in g.counterparties("customer").items():
        customers.setdefault(i, party(g, contracts[0], i))
    owned: dict[str, list[str]] = {}
    for c in customers:
        if c not in g.group and (chain := g.owned_by(c)):
            owned.setdefault(chain[-1].ends["owner"], []).append(c)
    for owner, some in owned.items():
        if len(some) > 1:
            steps = [s for c in some for s in (customers[c], *(owns(g, o) for o in g.owned_by(c)))]
            yield f"{' and '.join(map(g.name, some))} belong to {g.name(owner)}", [owner, *some], steps


@rule(
    "deal with an insider",
    "Commercial",
    "Check that the terms are those of the market, and what happens when this person leaves.",
)
def insider(g: Graph):
    inside: dict[str, Step] = {}
    for e in g.of("position"):
        if e.ends["company"] in g.group:
            role = "chief executive" if e.form.role == "chief executive" else "on the board"
            inside.setdefault(
                e.ends["person"], Step(f"{g.name(e.ends['person'])} is {role} of {g.name(e.ends['company'])}", e.source)
            )
    for e in g.owners.get(g.target, []):
        inside.setdefault(e.ends["owner"], owns(g, e))
    for role in ROLES:
        for i, contracts in g.counterparties(role).items():
            chain = [e for e in g.owned_by(i) if i not in inside]
            last = max((n for n, e in enumerate(chain) if e.ends["owner"] in inside), default=None)
            if last is not None:
                people = [e.ends["owner"] for e in chain[: last + 1]]
                who = people[-1]
                steps = [party(g, contracts[0], i), *(owns(g, e) for e in chain[: last + 1]), inside[who]]
                yield f"{g.name(i)}, a {role}, belongs to {g.name(who)}", [i, *people], steps


@rule(
    "bound to one party",
    "Commercial",
    "The buyer takes this promise over, and it may bind the companies that the buyer already owns.",
)
def bound(g: Graph):
    words = {
        "may not compete": "may not compete with",
        "exclusive": "is bound to buy from or sell to only",
        "lowest price": "must give its lowest price to",
    }
    for e in g.of("restriction"):
        company, other = e.ends["company"], e.ends["other"]
        if company in g.group and other not in g.group:
            text = f"{g.name(company)} {words[e.form.what]} {g.name(other)}"
            yield text, [other, company], [Step(text, e.source)]


@rule("ends soon", "Commercial", "This runs out within a year after closing. Ask what it costs to renew.")
def ends_soon(g: Graph):
    closing = g.deal.closing
    limit = date(closing.year + 1, closing.month, min(closing.day, 28))
    permits = {e.source.document for e in g.of("permit")}
    for c in g.contracts:
        ours = [i for i in c.parties if i in g.group]
        others = [i for i in c.parties if i not in g.group]
        if c.ends and c.ends <= limit and ours and others and c.document not in permits:
            line = next(
                (
                    i
                    for i, _ in enumerate(g.documents[c.document][0].lines)
                    if day(g.quote(Source(c.document, i))) == c.ends
                ),
                None,
            )
            if line is not None:
                yield (
                    f"The contract with {g.name(others[0])} ends on {c.ends}",
                    [others[0]],
                    [Step(f"{c.title} ends on {c.ends}", Source(c.document, line))],
                )
    for e in g.of("permit"):
        until = day(e.form.until)
        if until and until <= limit and e.ends["holder"] in g.group:
            text = f"The permit of {g.name(e.ends['holder'])} for {e.form.permit} ends on {until}"
            yield text, [e.ends["holder"]], [Step(text, e.source)]


@rule(
    "permit held by an outsider",
    "Legal",
    "The business may stop without it. Have it transferred, or apply for a new one before closing.",
)
def permit_outside(g: Graph):
    for e in g.of("permit"):
        holder = e.ends["holder"]
        if holder not in g.group:
            step = Step(f"{g.name(holder)} holds the permit for {e.form.permit}", e.source)
            yield (
                f"{g.name(holder)} holds a permit but is not part of the sale",
                [holder],
                [step, *(owns(g, o) for o in g.owned_by(holder))],
            )


@rule(
    "rights held by others",
    "Legal",
    "The buyer does not get this with the company. Buy the rights, or agree on a licence that lasts.",
)
def rights_outside(g: Graph):
    for e in g.of("rights"):
        if e.ends["owner"] not in g.group:
            text = f"{g.name(e.ends['owner'])} owns the rights to {e.form.asset}"
            yield text, [e.ends["owner"]], [Step(text, e.source)]


@rule(
    "dispute that was not disclosed",
    "Legal",
    "The seller says that there are no disputes. Ask for an explanation and an indemnity.",
)
def undisclosed(g: Graph):
    denied = next((e for e in g.of("no disputes") if e.ends["company"] in g.group), None)
    for e, other, step in disputes(g):
        if denied:
            steps = [
                step,
                Step(f"The seller says that {g.name(denied.ends['company'])} has no disputes", denied.source),
            ]
            yield f"The dispute with {g.name(other)} is not in the seller's disclosures", [other, e], steps


@rule("open dispute", "Legal", "Ask what it can cost, and who pays if it is lost after closing.")
def open_dispute(g: Graph):
    if not any(e.ends["company"] in g.group for e in g.of("no disputes")):
        for e, other, step in disputes(g):
            yield f"{g.name(other)} and {g.name(e)} are in a dispute", [other, e], [step]


def disputes(g: Graph) -> Iterator[tuple[str, str, Step]]:
    """A company of the group, the other side, and the claim."""
    for e in g.of("dispute"):
        claimant, respondent = e.ends["claimant"], e.ends["respondent"]
        if (claimant in g.group) != (respondent in g.group):
            ours, other = (claimant, respondent) if claimant in g.group else (respondent, claimant)
            amount = f" {e.form.amount}" if e.form.amount else " damages"
            yield ours, other, Step(f"{g.name(claimant)} claims{amount} from {g.name(respondent)}", e.source)


@rule("paid on the sale", "People", "The company pays this, so it lowers the price. Ask for all such promises.")
def sale_bonus(g: Graph):
    for e in g.of("sale bonus"):
        payer = f" from {g.name(e.ends['payer'])}" if e.ends.get("payer") else ""
        text = f"{g.name(e.ends['person'])} gets {e.form.amount}{payer} when the company is sold"
        yield text, [e.ends["person"]], [Step(text, e.source)]
