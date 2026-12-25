from dealgraph.names import Mention, Names, key, numbers


def names(*mentions: tuple[str, str, str | None], **decisions) -> Names:
    return Names([Mention(*m) for m in mentions], decisions.get("decisions", {}))


def test_the_legal_form_does_not_matter():
    assert key("Hedlunda Kemi AB") == key("HEDLUNDA KEMI Aktiebolag (publ)") == key("Hedlunda  Kemi")
    assert key("Hedlunda Kemi AB") != key("Hedlunda Kemi i Umeå AB")
    assert key("AB") == "ab"


def test_a_company_that_changed_its_name_is_one_company():
    n = names(("a", "Old Name AB", "551900-0001"), ("b", "New Name AB", "551900-0001"), ("c", "Old Name", None))
    assert list(n.entities) == ["551900-0001"]
    assert set(n.entities["551900-0001"].names) == {"Old Name AB", "New Name AB", "Old Name"}


def test_two_companies_with_one_name_stay_two():
    n = names(("a", "Norrfrakt AB", "551900-0001"), ("b", "Norrfrakt AB", "551900-0002"), ("c", "Norrfrakt AB", None))
    assert len(n.entities) == 3
    # The one without a number could be either, so a person has to say.
    assert {(p.one, p.other) for p in n.proposals} == {("551900-0001", "norrfrakt"), ("551900-0002", "norrfrakt")}


def test_a_typing_mistake_is_proposed_and_not_merged():
    mentions = ("a", "Rimbolund Kemi AB", "551900-0001"), ("b", "Rimblound Kemi", None)
    n = names(*mentions)
    assert len(n.entities) == 2
    (p,) = n.proposals

    merged = names(*mentions, decisions={(p.one, p.other): True})
    assert list(merged.entities) == ["551900-0001"]
    assert not merged.proposals
    refused = names(*mentions, decisions={(p.one, p.other): False})
    assert len(refused.entities) == 2
    assert not refused.proposals


def test_companies_with_different_numbers_are_never_proposed():
    n = names(("a", "Sjöryda Energi AB", "551900-0001"), ("b", "Sjöryda Energi i Umeå AB", "551900-0002"))
    assert not n.proposals


def test_a_number_belongs_to_the_name_before_it():
    text = "Mellan (1) Alfa Kemi AB, org.nr 551900-0001, och (2) Beta AB och Gamma AB, 551900-0003."
    assert numbers(text, ["Alfa Kemi AB", "Beta AB", "Gamma AB"]) == {
        "Alfa Kemi AB": "551900-0001",
        "Gamma AB": "551900-0003",
    }
