from itertools import product

import pytest

from teachback.hindi import in_hindi
from teachback.medicine import Dose
from teachback.shorthand import expand


def hindi(note, dose):
    return in_hindi(dose, expand(note))


def test_a_common_line_with_its_times_of_day():
    card = hindi("Tab. Pan 40 1-0-1 x 5d AC", Dose("1 tablet", 2, 5, "before"))
    assert card == {"text": "1 गोली, दिन में 2 बार, 5 दिन तक, खाने से पहले लें। सुबह और रात को लें।", "english": []}


def test_a_warning_without_a_rule_stays_in_english():
    card = hindi("Syp. Ascoril 5 ml TDS x 5 days after food. Shake well. Stop if rash occurs.", Dose("5 ml", 3, 5, "after"))
    assert "अच्छी तरह हिलाएं" in card["text"] and card["english"] == ["Stop if rash occurs"]


@pytest.mark.parametrize("note", ["1 tablet twice daily after food for 5 days with milk", "1 tablet once daily before breakfast for 5 days",
                                  "Apply 1 drop in left eye 3 times daily for 5 days after food"])
def test_a_dose_that_says_more_than_the_rules_know_gets_no_hindi(note):
    assert hindi(note, Dose("1 tablet", 2, 5, "before")) is None


@pytest.mark.parametrize("when,words", [("30 minutes before food", "खाने से 30 मिनट पहले"), ("on an empty stomach", "खाली पेट"), ("before food", "खाने से पहले")])
def test_how_long_before_food_is_kept(when, words):
    assert words in hindi(f"Tab. Pan 40 1 tablet once daily {when} x 5 days", Dose("1 tablet", 1, 5, "before"))["text"]


def test_no_hindi_without_all_four_facts():
    assert hindi("Tab. Pan 40 1-0-1 AC", Dose("1 tablet", 2, None, "before")) is None


def test_different_doses_never_give_the_same_words():
    doses = [Dose(*facts) for facts in product(("0.5 tablet", "1 tablet", "2 tablet", "1 capsule", "5 ml", "1 drop", "1 puff"), range(1, 7), (1, 5, 15), ("before", "after"))]
    assert len({in_hindi(d, "")["text"] for d in doses}) == len(doses)
