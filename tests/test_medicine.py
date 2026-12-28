"""How numbers and claims are read. Each case was added because breaking that line on purpose went unnoticed."""
import pytest

from teachback.intake import why_a_person_is_needed
from teachback.medicine import Dose, find_faults, numbers, without_evidence


@pytest.mark.parametrize("word,value", [("one", 1), ("two", 2), ("three", 3), ("four", 4), ("five", 5), ("six", 6), ("seven", 7),
                                        ("eight", 8), ("nine", 9), ("ten", 10), ("fourteen", 14), ("twice", 2), ("thrice", 3)])
def test_number_words(word, value):
    assert numbers(f"take {word} now") == [value]


@pytest.mark.parametrize("days,text,proven", [(14, "Take 1 tablet for 2 weeks.", True), (15, "Take 1 tablet for 2 weeks.", False),
                                              (30, "Take 1 tablet for 1 month.", True), (31, "Take 1 tablet for 1 month.", False)])
def test_weeks_and_months_are_evidence_only_for_the_same_length(days, text, proven):
    assert (without_evidence(Dose(None, None, days, None), text) == []) is proven


def test_a_reader_that_misreports_the_text_is_at_fault():
    text = "Take 2 tablets twice a day for 5 days after food."
    right = Dose("2 tablet", 2, 5, "after")
    assert find_faults(text, text, right, right) == {}
    faults = find_faults(text, text, right, Dose("2 tablet", 2, 7, "after"))
    assert faults.keys() == {"reader"} and "days as 7" in faults["reader"]


def test_two_amounts_go_to_a_person():
    assert "more than one amount" in why_a_person_is_needed("Tablet Pan, 1 tablet and 1 tablet twice a day for 5 days after food.")
