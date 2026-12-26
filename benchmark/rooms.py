"""Writes made-up data rooms: the sale of a Swedish group, with planted risks and the answers to questions about them.

    uv run python benchmark/rooms.py example/tallmora          # the example, with the sentences for development
    uv run python benchmark/rooms.py --test 1 rooms/1          # a room for the measurement

Everything is invented. The organisation numbers can't belong to a real company: Swedish ones have at least 20 in the
third and fourth place, and these have 19.
"""

import argparse
import datetime
import itertools
import json
import random
import tomllib
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import docx
from fpdf import FPDF
from fpdf.enums import XPos, YPos

HERE = Path(__file__).parent
WORDING = tomllib.loads((HERE / "wording.toml").read_text())
CLOSING = datetime.date(2027, 3, 31)

STEMS = [
    "Hedlunda",
    "Skogvalla",
    "Åkernäs",
    "Brännfors",
    "Ljungtorpa",
    "Västerholma",
    "Stenbodal",
    "Eklövsta",
    "Sjöryda",
    "Klintmåla",
    "Furunda",
    "Häggfors",
    "Rimbolund",
    "Kvarnudda",
    "Alviksta",
    "Grimsnäs",
    "Olstorpa",
    "Fagerlida",
    "Mossebo",
    "Vintrosa",
    "Lindhulta",
    "Ramsvik",
    "Tornbygda",
    "Ulvshyttan",
    "Bäckahult",
    "Näsviken",
    "Ekeberga",
    "Rönnfors",
    "Tjärnvik",
    "Hultafall",
    "Sandhagen",
    "Björkvreten",
    "Älghult",
    "Lommaryd",
    "Forsaström",
    "Gisselbo",
    "Kråkvik",
    "Svanhalla",
    "Ytterhed",
    "Dalkarlsbo",
]
TARGETS = ["Granhulta", "Norrbygda", "Strömsholma", "Ådalsnäs", "Lillhärna", "Orrfors", "Hällestrand", "Vallmora"]
SELLERS = ["Aspvik", "Bergsäter", "Cederhult", "Djupedala", "Enhörna", "Flisberga", "Gullviken", "Hjortsnäs"]
FIRST = [
    "Karin",
    "Erik",
    "Maria",
    "Johan",
    "Eva",
    "Lars",
    "Sofia",
    "Per",
    "Helena",
    "Mikael",
    "Ulrika",
    "Stefan",
    "Ingrid",
    "Oskar",
    "Camilla",
    "Nils",
    "Petra",
    "Gustav",
]
LAST = [
    "Ekstam",
    "Lindroth",
    "Hallgren",
    "Wikander",
    "Sundell",
    "Norling",
    "Bergenholm",
    "Åkerlind",
    "Ström",
    "Fjällberg",
    "Rosenlund",
    "Tegnér",
    "Hedvall",
    "Öhrn",
    "Dahlqvist",
    "Brandel",
    "Kjellin",
    "Malmsten",
]
MONTHS = [
    "januari",
    "februari",
    "mars",
    "april",
    "maj",
    "juni",
    "juli",
    "augusti",
    "september",
    "oktober",
    "november",
    "december",
]

KINDS = {
    # type: Swedish titles, English titles, name of our company, name of the other party, what the contract is about
    "customer": (
        ["Ramavtal om mätutrustning och service", "Leveransavtal", "Avtal om kalibrering och underhåll"],
        ["Framework agreement for measuring equipment", "Supply and service agreement"],
        ("Leverantören", "Kunden"),
        ("the Supplier", "the Customer"),
        [
            "{we} ska leverera flödesmätare och tryckgivare till {they}s anläggningar och kalibrera dem två gånger per år.",
            "{we} åtar sig att underhålla mätutrustningen vid {they}s produktionslinjer och att hålla reservdelar i lager.",
        ],
        [
            "{we} shall deliver flow meters and pressure sensors to the plants of {they} and calibrate them twice a year."
        ],
    ),
    "supply": (
        ["Leverantörsavtal", "Inköpsavtal avseende komponenter"],
        ["Purchase agreement", "Component supply agreement"],
        ("Köparen", "Säljaren"),
        ("the Buyer", "the Seller"),
        ["{they} levererar kretskort, höljen och kablage enligt {we}s löpande beställningar."],
        ["{they} supplies circuit boards, housings and cables against orders placed by {we}."],
    ),
    "lease": (
        ["Hyreskontrakt för lokal", "Hyresavtal"],
        ["Lease of commercial premises"],
        ("Hyresgästen", "Hyresvärden"),
        ("the Tenant", "the Landlord"),
        [
            "{they} hyr ut verkstads- och kontorslokaler om 2 400 kvadratmeter till {we}. Hyran betalas kvartalsvis i förskott."
        ],
        [
            "{they} lets 2,400 square metres of workshop and office space to {we}. The rent is paid quarterly in advance."
        ],
    ),
    "licence": (
        ["Licensavtal för programvara"],
        ["Software licence agreement"],
        ("Licenstagaren", "Licensgivaren"),
        ("the Licensee", "the Licensor"),
        ["{they} ger {we} rätt att bygga in programbiblioteket FlowCore i sina instrument mot en årlig avgift."],
        ["{they} allows {we} to build the software library FlowCore into its instruments for a yearly fee."],
    ),
    "consultancy": (
        ["Konsultavtal"],
        ["Consultancy agreement"],
        ("Beställaren", "Konsulten"),
        ("the Client", "the Consultant"),
        ["{they} utvecklar {asset} åt {we} på löpande räkning."],
        ["{they} develops {asset} for {we} on a time and material basis."],
    ),
    "loan": (
        ["Kreditavtal", "Låneavtal"],
        ["Term loan facility agreement", "Loan agreement"],
        ("Låntagaren", "Långivaren"),
        ("the Borrower", "the Lender"),
        [
            "{they} ställer ett lån om {amount} till {we}s förfogande. Räntan är STIBOR 3 månader med tillägg av 3,25 procentenheter."
        ],
        [
            "{they} makes a term loan of {amount} available to {we}. Interest is STIBOR 3 months plus 3.25 per cent a year."
        ],
    ),
}


@dataclass(frozen=True)
class Company:
    name: str
    number: str


@dataclass
class File:
    path: str
    language: str
    blocks: list[tuple[str, Any]] = field(default_factory=list)


@dataclass
class Planted:
    """A risk that a careful reader finds, between whom, and the sentences that prove it."""

    kind: str
    names: list[str]
    proof: list[tuple[str, str]]


@dataclass
class Question:
    kind: str
    hops: int
    language: str
    text: str
    answers: list[str]
    proof: list[tuple[str, str]]


class Room:
    def __init__(self, seed: int, pool: str) -> None:
        self.rng = random.Random(seed)  # noqa: S311, made-up names need no secure numbers
        self.pool = pool
        self.files: list[File] = []
        self.planted: list[Planted] = []
        self.questions: list[Question] = []
        self.stems = self.rng.sample(STEMS, len(STEMS))
        self.people = [f"{f} {n}" for f, n in zip(self.rng.sample(FIRST, 18), self.rng.sample(LAST, 18), strict=True)]
        self.numbers = self.rng.sample(range(1000, 9999), 200)
        self.written: dict[str, str] = {}  # names that differ from the real one

    # Small pieces of text

    def company(self, name: str) -> Company:
        nine = f"5519{self.rng.randint(10, 99)}{self.numbers.pop() // 10:03}"
        digits = [int(d) * (2 - i % 2) for i, d in enumerate(nine)]
        return Company(name, f"{nine[:6]}-{nine[6:]}{-sum(d // 10 + d % 10 for d in digits) % 10}")

    def other(self, *kinds: str) -> Company:
        return self.company(f"{self.stems.pop()} {self.rng.choice(kinds)}")

    def language(self) -> str:
        return "sv" if self.rng.random() < 0.7 else "en"

    def say(self, what: str, language: str, **words: str) -> str:
        sentence = self.rng.choice(WORDING[what][language][self.pool]).format(**words)
        return sentence[0].upper() + sentence[1:]

    def day(self, language: str, day: datetime.date) -> str:
        return f"{day.day} {MONTHS[day.month - 1]} {day.year}" if language == "sv" else f"{day.day} {day:%B %Y}"

    def past(self) -> datetime.date:
        return datetime.date(self.rng.randint(2019, 2025), self.rng.randint(1, 12), self.rng.randint(1, 28))

    def money(self, language: str, millions: int) -> str:
        spaced = f"{millions * 1_000_000:,}"
        if language == "en":
            return self.rng.choice([f"SEK {spaced}", f"SEK {millions} million"])
        return self.rng.choice(
            [f"{spaced.replace(',', ' ')} kronor", f"{millions} miljoner kronor", f"{millions} MSEK"]
        )

    # Documents

    def file(self, folder: str, name: str, language: str) -> File:
        kind = "docx" if self.rng.random() < 0.35 else "pdf"
        number = 1 + sum(f.path.startswith(folder) for f in self.files)
        new = File(f"{folder}/{folder[0]}.{number} {name}.{kind}", language)
        self.files.append(new)
        return new

    def contract(
        self,
        kind: str,
        folder: str,
        we: Company,
        they: Company,
        special: list[str],
        *,
        ends: datetime.date | None = None,
        language: str | None = None,
        **words: str,
    ) -> tuple[File, list[str]]:
        """A contract with the special sentences among ordinary ones. Gives back the sentences as they were written."""
        language = language or self.language()
        sv_titles, en_titles, sv_terms, en_terms, sv_scope, en_scope = KINDS[kind]
        swedish = language == "sv"
        title = self.rng.choice(sv_titles if swedish else en_titles)
        file = self.file(folder, f"{title} {they.name.removesuffix(' (publ)')}", language)
        terms = sv_terms if swedish else en_terms
        # Some contracts use short names instead of "the Customer" and so on.
        plain = self.rng.random() < 0.2
        w, t = (we.name.removesuffix(" AB"), they.name.removesuffix(" (publ)").removesuffix(" AB")) if plain else terms
        words = {"we": w, "they": t, "seller": "", **words}
        signed = self.past()
        file.blocks += [("title", title), ("text", self.day(language, signed))]
        parties = [(we, w), (they, t)]
        self.rng.shuffle(parties)
        file.blocks.append(("text", "Mellan" if swedish else "This agreement is made between"))
        for i, (c, term) in enumerate(parties, 1):
            number = f"org.nr {c.number}" if swedish else f"reg. no. {c.number}"
            defined = (
                f' ("{term}")' if swedish else f' (the "{term.removeprefix("the ")}")' if not plain else f' ("{term}")'
            )
            file.blocks.append(("text", f"({i}) {c.name}, {number}{defined}{', och' if swedish and i == 1 else ''}"))
        scope = self.rng.choice(sv_scope if swedish else en_scope).format(**words)
        if ends:
            term = (
                f"Avtalet gäller till och med den {self.day('sv', ends)} och upphör då utan uppsägning."
                if swedish
                else f"This agreement ends on {self.day('en', ends)} without notice."
            )
        else:
            term = (
                "Avtalet gäller tills vidare med en ömsesidig uppsägningstid om tolv månader."
                if swedish
                else "This agreement remains in force until terminated by either party with twelve months' notice."
            )
        clauses = [("Avtalets omfattning" if swedish else "Scope", scope), ("Avtalstid" if swedish else "Term", term)]
        written = [self.say(s, language, **words) for s in special]
        headings = (
            ["Överlåtelse och ägande", "Särskilda villkor", "Övriga bestämmelser", "Upphörande"]
            if swedish
            else ["Assignment and ownership", "Special terms", "Miscellaneous", "Termination"]
        )
        others = [(h, text.format(**words)) for h, text in self.rng.sample(WORDING["filler"][language], 6)]
        others += zip(self.rng.sample(headings, len(written)), written, strict=True)
        self.rng.shuffle(others)
        clauses += others
        clauses.append(
            ("Tillämplig lag", "Svensk lag ska tillämpas. Tvist avgörs genom skiljedom i Stockholm.")
            if swedish
            else (
                "Governing law",
                "This agreement is governed by Swedish law. Disputes are settled by arbitration in Stockholm.",
            )
        )
        for i, (heading, text) in enumerate(clauses, 1):
            capital = text[0].upper() + text[1:]
            file.blocks += [("heading", f"{i}. {heading}"), ("text", capital)]
        file.blocks.append(("text", f"{we.name}\n\n\n{self.rng.choice(self.people[6:])}"))
        file.blocks.append(("text", f"{they.name}\n\n\n{self.rng.choice(self.people[6:])}"))
        return file, written

    def paper(self, folder: str, title: str, language: str, *blocks: tuple[str, object]) -> File:
        file = self.file(folder, title, language)
        file.blocks += [("title", title), *blocks]
        return file

    def plant(self, kind: str, names: list[Company | str], *proof: tuple[File | str, str]) -> None:
        self.planted.append(Planted(kind, [n if isinstance(n, str) else n.name for n in names], clean(proof)))

    def ask(self, kind: str, answers: list[Company | str], *proof: tuple[File | str, str], **words: str) -> None:
        wording = WORDING["question"][kind]
        for language, text in zip(("sv", "en"), wording[self.pool], strict=True):
            names = sorted({a if isinstance(a, str) else a.name for a in answers})
            self.questions.append(Question(kind, wording["hops"], language, text.format(**words), names, clean(proof)))


def clean(proof: tuple[tuple[File | str, str], ...]) -> list[tuple[str, str]]:
    return [(f if isinstance(f, str) else f.path, text) for f, text in proof]


CORPORATE, FINANCE, COMMERCIAL = "1 Corporate", "2 Finance", "3 Commercial"
PROPERTY, PEOPLE, RIGHTS = "4 Property", "5 People", "6 Intellectual property"
PERMITS, DISPUTES, OTHER = "7 Permits", "8 Disputes", "9 Other"


def build(seed: int, pool: str, target: str, seller: str) -> tuple[Room, dict]:  # noqa: PLR0915, one story from start to end
    r = Room(seed, pool)
    rng = r.rng
    holding = r.company(f"{target} Holding AB")
    main, service, lab = (r.company(f"{target} {k} AB") for k in ("Mätteknik", "Service", "Kalibrering"))
    parent = r.company(f"{seller} Invest AB")
    marine, estate = r.company(f"{seller} Marin AB"), r.company(f"{seller} Fastigheter AB")
    owner, founder, member, independent, finance_chief, engineer = r.people[:6]
    customers = [
        r.other("Pappersbruk AB", "Energi AB", "Livsmedel AB", "Stål AB", "Kemi AB", "Fjärrvärme AB", "Läkemedel AB")
        for _ in range(10)
    ]
    # Two companies that are not the same, although their names nearly are.
    customers[9] = r.company(customers[8].name.replace(" AB", " i Umeå AB"))
    suppliers = [r.other("Komponenter AB", "Elektronik AB", "Gjuteri AB", "Plast AB") for _ in range(4)]
    banks = [r.other("Bank AB (publ)", "Kredit AB", "Finans AB") for _ in range(4)]
    landlord = r.other("Fastigheter AB", "Lokaler AB")
    consultants = [r.other("Systemutveckling AB", "Design AB", "Konsult AB") for _ in range(2)]
    licensor = r.other("Software AB", "Programvara AB")
    outsider = r.other("Bygg AB", "Transport AB")

    # 1 Corporate
    share = rng.choice([70, 75, 80, 85, 90])
    row = [
        [parent.name, parent.number, f"{share * 10} aktier", f"{share} %"],
        [founder, "", f"{1000 - share * 10} aktier", f"{100 - share} %"],
    ]
    r.paper(
        CORPORATE,
        "Aktiebok",
        "sv",
        ("text", f"Aktiebok för {holding.name}, org.nr {holding.number}"),
        ("table", [["Aktieägare", "Org.nr", "Antal aktier", "Andel"], *row]),
    )
    r.paper(
        CORPORATE,
        "Koncernöversikt",
        "sv",
        (
            "text",
            f"{holding.name} (org.nr {holding.number}) är moderbolag i koncernen. Samtliga dotterbolag är helägda.",
        ),
        (
            "table",
            [
                ["Dotterbolag", "Org.nr", "Ägs av", "Andel"],
                *[[c.name, c.number, holding.name, "100 %"] for c in (main, service, lab)],
            ],
        ),
    )
    board = r.paper(
        CORPORATE,
        "Registreringsbevis",
        "sv",
        ("text", f"Bolagsnamn: {holding.name}\nOrganisationsnummer: {holding.number}\nSäte: {target}"),
        (
            "text",
            f"Styrelseordförande: {owner}\nStyrelseledamot: {member}\nStyrelseledamot: {independent}\nVerkställande direktör: {founder}",
        ),
    )
    seats = f"Styrelseordförande: {owner}", f"Styrelseledamot: {member}"
    language = r.language()
    text = r.say("owner_is_person", language, person=owner, percent="100")
    who = f"{parent.name}, {parent.number}"
    parent_file = r.paper(
        CORPORATE,
        "Uppgifter om säljaren" if language == "sv" else "Information on the seller",
        language,
        ("text", who),
        ("text", text),
        (
            "table",
            [
                [
                    "Dotterbolag" if language == "sv" else "Subsidiary",
                    "Org.nr",
                    "Andel" if language == "sv" else "Share",
                ],
                [marine.name, marine.number, "100 %"],
                [estate.name, estate.number, "100 %"],
                [holding.name, holding.number, f"{share} %"],
            ],
        ),
    )
    r.paper(
        CORPORATE,
        "Styrelseprotokoll",
        "sv",
        ("text", f"Protokoll fört vid sammanträde med styrelsen för {holding.name} den {r.day('sv', r.past())}."),
        ("text", f"Närvarande: {owner}, {member}, {independent} och {founder}."),
        ("text", "§ 1 Föregående protokoll godkändes och lades till handlingarna."),
        ("text", "§ 2 Verkställande direktören redogjorde för orderingången, som har ökat under kvartalet."),
        ("text", "§ 3 Styrelsen fastställde budgeten för nästa år. Inga beslut om utdelning fattades."),
    )

    # 2 Finance. One lender may call its loan when the company is sold. That lets the next one call too.
    first, second = rng.sample([40, 55, 65, 80, 95], 2)
    language = r.language()
    calls, (sentence,) = r.contract(
        "loan",
        FINANCE,
        holding,
        banks[0],
        ["loan_called"],
        language=language,
        seller=parent.name,
        amount=r.money(language, first),
    )
    r.plant("loan can be called", [banks[0]], (calls, sentence))
    r.ask("lender_may_call", [banks[0], banks[1]], (calls, sentence))
    language = r.language()
    crossed, (chain,) = r.contract(
        "loan", FINANCE, main, banks[1], ["cross_default"], language=language, amount=r.money(language, second)
    )
    language = r.language()
    amount = r.money(language, second)
    inside_text = r.say(
        "guarantee", language, guarantor=service.name, debtor=main.name, creditor=banks[1].name, amount=amount
    )
    title = "Borgensförbindelse" if language == "sv" else "Guarantee"
    inside = r.paper(
        FINANCE, title, language, ("text", inside_text), ("text", f"{service.name}, {service.number}\n\n{founder}")
    )
    amount = r.money(language := r.language(), second)
    floating_text = r.say("pledge_floating", language, pledgor=main.name, creditor=banks[1].name, amount=amount)
    floating = r.paper(
        FINANCE, "Pantavtal" if language == "sv" else "Pledge agreement", language, ("text", floating_text)
    )
    r.plant(
        "loan falls with another",
        [banks[1]],
        (calls, sentence),
        (crossed, chain),
        (inside, inside_text),
        (floating, floating_text),
    )
    r.questions[-1].proof.append((crossed.path, chain))
    r.questions[-2].proof.append((crossed.path, chain))

    language = r.language()
    amount = r.money(language, rng.choice([12, 18, 25, 30]))
    text = r.say(
        "guarantee", language, guarantor=service.name, debtor=marine.name, creditor=banks[2].name, amount=amount
    )
    outside = r.paper(FINANCE, "Borgensåtagande" if language == "sv" else "Deed of guarantee", language, ("text", text))
    r.plant("guarantee for an outsider", [service, marine], (outside, text), (parent_file, marine.name))
    r.ask("guaranteed_outside", [marine], (outside, text), service=service.name)
    r.ask("owner_of_guaranteed", [parent], (outside, text), (parent_file, marine.name), service=service.name)
    if rng.random() < 0.8:  # a guarantee that has been given back
        language = r.language()
        words = {"guarantor": main.name, "debtor": outsider.name, "creditor": banks[3].name}
        r.paper(
            FINANCE,
            "Äldre borgensförbindelse" if language == "sv" else "Earlier guarantee",
            language,
            ("text", r.say("guarantee", language, **words, amount=r.money(language, 9))),
        )
        r.paper(
            FINANCE,
            "Brev från banken" if language == "sv" else "Letter from the bank",
            language,
            ("text", r.say("release_guarantee", language, **words)),
        )
    # The same shares are pledged twice.
    proof = []
    for bank in banks[2:4]:
        language = r.language()
        text = r.say("pledge_shares", language, pledgor=holding.name, company=service.name, creditor=bank.name)
        proof.append(
            (
                r.paper(
                    FINANCE, "Pantsättning av aktier" if language == "sv" else "Share pledge", language, ("text", text)
                ),
                text,
            )
        )
    r.plant("pledged twice", [service, banks[2], banks[3]], *proof)
    r.ask("pledged_to", [banks[2], banks[3]], *proof, service=service.name)
    if rng.random() < 0.8:  # these too, but the first pledge has been given back
        for bank, released in ((banks[3], True), (banks[1], False)):
            language = r.language()
            words = {"pledgor": holding.name, "company": lab.name, "creditor": bank.name}
            r.paper(
                FINANCE,
                "Aktiepant" if language == "sv" else "Pledge of shares",
                language,
                ("text", r.say("pledge_shares", language, **words)),
            )
            if released:
                r.paper(
                    FINANCE,
                    "Återlämnad pant" if language == "sv" else "Release of pledge",
                    language,
                    ("text", r.say("release_security", language, **words)),
                )
    sales = sorted((rng.randint(6, 48) for _ in customers), reverse=True)
    short = [c.name.removesuffix(" AB") if rng.random() < 0.5 else c.name for c in customers]
    order = rng.sample(customers[:8], 8)
    # The list has a typing mistake in one name.
    wrong = customers.index(order[3])
    at = rng.randint(2, 5)
    short[wrong] = short[wrong][:at] + short[wrong][at + 1] + short[wrong][at] + short[wrong][at + 2 :]
    r.written[short[wrong]] = order[3].name
    bought = [[n, f"{s},{rng.randint(0, 9)}"] for n, s in zip(short, sales, strict=True)]
    r.paper(
        FINANCE,
        "Försäljning per kund 2026",
        "sv",
        ("text", f"Försäljning per kund för {main.name}, räkenskapsåret 2026. Belopp i MSEK."),
        ("table", [["Kund", "Försäljning MSEK"], *bought, ["Övriga kunder", "61,4"]]),
    )

    # 3 Commercial
    leaving = []
    far = datetime.date(2030, 12, 31)
    for customer in order[:3]:
        we = rng.choice([main, service])
        signed_as = customer
        if customer == order[0]:  # signed before the customer changed its name
            signed_as = Company(f"{r.stems.pop()} Teknik AB", customer.number)
            r.written[signed_as.name] = customer.name
            facts = (
                f"Företagsnamn: {customer.name}\nOrganisationsnummer: {customer.number}\nRegistrerat säte: Stockholm"
            )
            r.paper(COMMERCIAL, f"Registreringsbevis {customer.name}", "sv", ("text", facts))
        file, (text,) = r.contract(
            "customer", COMMERCIAL, we, signed_as, ["contract_ends"], ends=rng.choice([None, far])
        )
        r.plant("contract ends on the sale", [customer], (file, text))
        leaving.append((customer, (file, text)))
    r.ask("customers_may_leave", [c for c, _ in leaving], *(p for _, p in leaving))
    r.contract("customer", COMMERCIAL, main, order[3], ["no_effect", "assignment"], ends=far)
    file, _ = r.contract("customer", COMMERCIAL, main, order[4], ["contract_ends"], language="sv", ends=far)
    text = r.say("release_clause", "sv", we=main.name, they=order[4].name)
    r.paper(
        COMMERCIAL,
        f"Tilläggsavtal {order[4].name}",
        "sv",
        ("text", f"Tillägg till avtalet mellan {main.name} och {order[4].name}."),
        ("text", text),
    )
    r.contract(
        "customer", COMMERCIAL, service, order[5], [rng.choice(["their_owner", "their_restriction"]), "assignment"]
    )
    file, (text,) = r.contract("customer", COMMERCIAL, main, order[6], ["restriction"], language="en", ends=far)
    r.plant("bound to one party", [order[6]], (file, text))
    soon = datetime.date(2027, rng.randint(5, 12), 28)
    file, _ = r.contract("customer", COMMERCIAL, main, order[7], ["assignment"], ends=soon)
    r.plant("ends soon", [order[7]], (file, r.day(file.language, soon)))
    file, (text,) = r.contract(
        "supply", COMMERCIAL, main, suppliers[0], [special := rng.choice(["contract_ends", "restriction"])]
    )
    r.plant(
        "contract ends on the sale" if special == "contract_ends" else "bound to one party",
        [suppliers[0]],
        (file, text),
    )
    # A member of the board owns a supplier.
    deal, _ = r.contract("supply", COMMERCIAL, main, suppliers[1], ["assignment"])
    language = r.language()
    percent = rng.choice(["60", "75", "100"])
    text = r.say("owner_is_person", language, person=member, percent=percent)
    report = r.paper(
        COMMERCIAL,
        f"Kreditupplysning {suppliers[1].name}" if language == "sv" else f"Credit report {suppliers[1].name}",
        language,
        ("text", f"{suppliers[1].name}, {suppliers[1].number}"),
        ("text", text),
        (
            "text",
            "Kreditvärdighet: god. Inga betalningsanmärkningar."
            if language == "sv"
            else "Credit rating: good. No records of late payment.",
        ),
    )
    r.plant(
        "deal with an insider", [suppliers[1], member], (deal, suppliers[1].name), (report, text), (board, seats[1])
    )
    r.ask("supplier_of_board_member", [suppliers[1]], (deal, suppliers[1].name), (report, text), (board, seats[1]))
    # Somebody who is not on the board owns another.
    r.contract("supply", COMMERCIAL, service, suppliers[2], ["no_effect"])
    stranger = r.people[7]
    language = r.language()
    r.paper(
        COMMERCIAL,
        f"Kreditupplysning {suppliers[2].name}" if language == "sv" else f"Credit report {suppliers[2].name}",
        language,
        ("text", f"{suppliers[2].name}, {suppliers[2].number}"),
        ("text", r.say("owner_is_person", language, person=stranger, percent="100")),
    )
    # Two customers with one owner.
    group = r.other("Industrier AB", "Gruppen AB")
    pair = customers[0], customers[1]
    proof = []
    for c in pair:
        language = r.language()
        text = r.say("owner_is_person", language, person=group.name, percent="100")
        proof.append(
            (
                r.paper(
                    COMMERCIAL,
                    f"Kreditupplysning {c.name}" if language == "sv" else f"Credit report {c.name}",
                    language,
                    ("text", f"{c.name}, {c.number}"),
                    ("text", text),
                ),
                text,
            )
        )
    r.plant("customers with one owner", [group, *pair], *proof)
    r.ask("customers_with_one_owner", [*pair], *proof)

    # 4 Property. The seller also owns the landlord.
    lease, _ = r.contract("lease", PROPERTY, main, estate, ["no_effect"], ends=far)
    r.plant(
        "deal with an insider", [estate, owner], (lease, estate.name), (parent_file, estate.name), (board, seats[0])
    )
    r.ask("owner_of_landlord", [parent], (lease, estate.name), (parent_file, estate.name), opco=main.name)
    soon = datetime.date(2027, rng.randint(6, 12), 30)
    file, _ = r.contract("lease", PROPERTY, service, landlord, ["assignment"], ends=soon)
    r.plant("ends soon", [landlord], (file, r.day(file.language, soon)))

    # 5 People
    paid = []
    for person, title in ((founder, "Verkställande direktör"), (engineer, "Teknisk chef")):
        language = r.language()
        amount = r.money(language, rng.choice([2, 3, 4, 5]))
        text = r.say("sale_bonus", language, person=person, target=holding.name, payer=main.name, amount=amount)
        name = f"Brev till {person}" if language == "sv" else f"Letter to {person}"
        intro = f"Befattning: {title}" if language == "sv" else "This letter supplements your employment agreement."
        file = r.paper(PEOPLE, name, language, ("text", intro), ("text", text), ("text", f"{main.name}\n\n{owner}"))
        r.plant("paid on the sale", [person], (file, text))
        paid.append((person, (file, text)))
    r.ask("paid_on_sale", [p for p, _ in paid], *(proof for _, proof in paid))
    language = r.language()
    text = r.say("yearly_bonus", language, person=finance_chief, amount=r.money(language, 1))
    r.paper(
        PEOPLE,
        f"Anställningsavtal {finance_chief}" if language == "sv" else f"Employment agreement {finance_chief}",
        language,
        ("text", f"{main.name}, {main.number}, {'anställer' if language == 'sv' else 'employs'} {finance_chief}."),
        ("text", text),
        (
            "text",
            "Uppsägningstiden är sex månader från båda sidor."
            if language == "sv"
            else "The period of notice is six months for both parties.",
        ),
    )

    # 6 Intellectual property
    language = r.language()
    asset = "styrprogrammet TallView" if language == "sv" else "the control software TallView"
    file, (text,) = r.contract(
        "consultancy", RIGHTS, main, consultants[0], ["rights_stay"], language=language, asset=asset
    )
    r.plant("rights held by others", [consultants[0]], (file, text))
    language = r.language()
    asset = "en ny givare för ånga" if language == "sv" else "a new steam sensor"
    r.contract("consultancy", RIGHTS, main, consultants[1], ["rights_ours"], language=language, asset=asset)
    file, (text,) = r.contract(
        "licence", RIGHTS, main, licensor, [special := rng.choice(["contract_ends", "no_effect"])]
    )
    if special == "contract_ends":
        r.plant("contract ends on the sale", [licensor], (file, text))

    # 7 Permits
    authority = f"Länsstyrelsen i {rng.choice(['Dalarna', 'Gävleborg', 'Värmland', 'Örebro'])}"
    chemicals = {"sv": "hantering av kvicksilverhaltigt avfall", "en": "the handling of waste that contains mercury"}
    water = {"sv": "utsläpp av kylvatten", "en": "the discharge of cooling water"}
    radiation = {"sv": "verksamhet med joniserande strålning", "en": "work with ionising radiation"}
    soon = datetime.date(2027, rng.randint(5, 12), 30)
    for holder, what, until in ((marine, chemicals, far), (main, water, far), (lab, radiation, soon)):
        language = r.language()
        text = r.say(
            "permit",
            language,
            authority=authority,
            holder=holder.name,
            permit=what[language],
            until=r.day(language, until),
        )
        file = r.paper(
            PERMITS,
            "Beslut om tillstånd" if language == "sv" else "Permit decision",
            language,
            ("text", f"{holder.name}, {holder.number}"),
            ("text", text),
            ("text", f"{authority}"),
        )
        if holder == marine:
            r.plant("permit held by an outsider", [marine], (file, text), (parent_file, marine.name))
            r.ask("permit_outside", [marine], (file, text), (parent_file, marine.name))
        elif until == soon:
            r.plant("ends soon", [lab], (file, text))

    # 8 Disputes. The seller says that there are none.
    language = r.language()
    claimant = customers[rng.randint(2, 7)]
    text = r.say(
        "dispute",
        language,
        claimant=claimant.name,
        respondent=main.name,
        amount=r.money(language, rng.choice([7, 11, 16])),
        date=r.day(language, datetime.date(2026, 5, 11)),
    )
    claim = r.paper(
        DISPUTES,
        "Kravbrev" if language == "sv" else "Letter of claim",
        language,
        ("text", text),
        (
            "text",
            "Vi emotser ert svar inom tre veckor." if language == "sv" else "We expect your reply within three weeks.",
        ),
    )
    language = r.language()
    denied = r.say("no_disputes", language, company=holding.name)
    statement = r.paper(
        DISPUTES,
        "Säljarens upplysningar" if language == "sv" else "Disclosures of the seller",
        language,
        ("text", denied),
        (
            "text",
            "Upplysningarna lämnas per den 1 december 2026."
            if language == "sv"
            else "These disclosures are made as of 1 December 2026.",
        ),
    )
    r.plant("dispute that was not disclosed", [claimant], (claim, text), (statement, denied))
    r.ask("opponent", [claimant], (claim, text), opco=main.name)
    if rng.random() < 0.8:  # an old dispute that is over
        words = {"claimant": outsider.name, "respondent": service.name}
        language = r.language()
        r.paper(
            DISPUTES,
            "Stämningsansökan" if language == "sv" else "Statement of claim",
            language,
            (
                "text",
                r.say(
                    "dispute",
                    language,
                    **words,
                    amount=r.money(language, 5),
                    date=r.day(language, datetime.date(2023, 2, 6)),
                ),
            ),
        )
        language = r.language()
        r.paper(
            DISPUTES,
            "Förlikning" if language == "sv" else "Settlement",
            language,
            ("text", r.say("settled", language, **words)),
        )

    # 9 Other. Papers without any risk.
    r.paper(
        OTHER,
        "Miljöpolicy",
        "sv",
        (
            "text",
            f"{target}koncernen ska minska sin energianvändning med tre procent per år och välja leverantörer som arbetar på samma sätt.",
        ),
        ("text", "Policyn ses över varje år av ledningsgruppen."),
    )
    r.paper(
        OTHER,
        "Quality certificate",
        "en",
        ("text", f"The quality management system of {main.name} meets the requirements of ISO 9001."),
        ("text", "The certificate covers development, production and calibration of measuring instruments."),
    )
    r.paper(
        OTHER,
        "Försäkringsbevis",
        "sv",
        (
            "text",
            f"Försäkringstagare: {holding.name} med dotterbolag. Försäkringen omfattar egendom, avbrott och ansvar.",
        ),
        ("text", "Självrisken är två basbelopp per skada."),
    )
    r.ask("not_in_the_room", [], opco=main.name)

    companies = [
        holding,
        main,
        service,
        lab,
        parent,
        marine,
        estate,
        *customers,
        *suppliers,
        *banks,
        landlord,
        *consultants,
        licensor,
        outsider,
        group,
    ]
    deal_file = f'''# What DealGraph needs to know about the sale.
target = "{holding.name}"
closing = {CLOSING}
questions = [
  "Vilka kunder får säga upp sina avtal om bolaget säljs?",
  "Which supplier is owned by a member of the board?",
  "Who owns the company outside the group whose debts {target} Service AB has guaranteed?",
  "Vilken långivare kan kräva tillbaka sitt lån om bolaget säljs?",
  "How often are the instruments calibrated?",
]

# Who may open which folders. A viewer sees only what these documents say.
[viewers]
"Deal team" = ["*"]
"Commercial adviser" = ["1 *", "3 *", "4 *", "7 *"]
"Lender" = ["1 *", "2 *"]
'''
    truth = {
        "target": holding.name,
        "companies": {c.name: c.number for c in companies},
        "also written": r.written,
        "people": sorted({owner, founder, member, independent, finance_chief, engineer, stranger}),
        "planted": [asdict(p) for p in r.planted],
        "questions": [asdict(q) for q in r.questions],
    }
    return r, {"deal.toml": deal_file, "truth": truth}


# Files


def pdf(file: File, path: Path) -> None:
    p = FPDF(format="A4")
    p.set_creation_date(datetime.datetime(2026, 12, 1, tzinfo=datetime.UTC))
    p.set_margins(25, 25)
    p.set_auto_page_break(True, 22)
    p.add_page()
    for kind, content in file.blocks:
        if kind == "table":
            p.set_font("Times", size=11)
            with p.table(borders_layout="HORIZONTAL_LINES", text_align="LEFT") as table:
                for row in content:
                    table.row(row)
            p.ln(4)
            continue
        style, size, after = {"title": ("B", 16, 6), "heading": ("B", 11, 1), "text": ("", 11, 4)}[kind]
        p.set_font("Times", style, size)
        text = content.upper() if kind == "title" else content
        p.multi_cell(0, size * 0.5, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        p.ln(after)
    p.output(path)


def word(file: File, path: Path) -> None:
    d = docx.Document()
    d.core_properties.created = d.core_properties.modified = datetime.datetime(2026, 12, 1)
    d.core_properties.author = ""
    for kind, content in file.blocks:
        if kind == "table":
            table = d.add_table(rows=0, cols=len(content[0]))
            for row in content:
                for cell, text in zip(table.add_row().cells, row, strict=True):
                    cell.text = text
        elif kind == "text":
            d.add_paragraph(content)
        else:
            d.add_heading(content, level=1 if kind == "title" else 2)
    d.save(str(path))


def write(room: Room, extra: dict, folder: Path) -> None:
    for file in room.files:
        path = folder / file.path
        path.parent.mkdir(parents=True, exist_ok=True)
        (pdf if path.suffix == ".pdf" else word)(file, path)
    (folder / "deal.toml").write_text(extra["deal.toml"])
    folder.with_name(f"{folder.name}.truth.json").write_text(json.dumps(extra["truth"], ensure_ascii=False, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--test", type=int, default=0, help="number of a test room, from 1")
    args = parser.parse_args()
    if args.test:
        i = args.test - 1
        room, extra = build(1000 + args.test, "test", TARGETS[i % len(TARGETS)], SELLERS[i % len(SELLERS)])
    else:
        room, extra = build(7, "dev", "Tallmora", "Granvik")
    write(room, extra, args.folder)
    kinds = itertools.groupby(sorted(p.kind for p in room.planted))
    print(f"{len(room.files)} documents, {len(room.planted)} planted risks, {len(room.questions)} questions")
    print(", ".join(f"{k}: {len(list(v))}" for k, v in kinds))


if __name__ == "__main__":
    main()
