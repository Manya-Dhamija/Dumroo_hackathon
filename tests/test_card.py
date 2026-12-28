"""From the way prescriptions are really written to a card a family can use."""
import json
from pathlib import Path

import pytest

from teachback.card import Card, Item, fill_card, split_prescription
from teachback.demo import PRESCRIPTION, build
from teachback.medicine import FIELDS
from teachback.model import OfflineModel
from teachback.shorthand import expand

ROWS = json.loads((Path(__file__).parent.parent / "experiments/notes_desk.json").read_text("utf-8"))


def fill(*lines):
    network, workers = build(OfflineModel())
    return fill_card(Card([Item(line) for line in lines]), network, workers), network


def test_a_whole_prescription_becomes_a_card():
    card, _ = fill(*split_prescription(PRESCRIPTION))
    assert [i.verified for i in card.items] == [True, True, True, False]
    assert [i.name for i in card.items] == ["Pan 40 mg", "Mox 500", "Ascoril", "Dolo 650"]
    assert card.items[0].dose.days == 5 and "in the morning" in card.items[0].result.easy
    assert card.decision is None  # only a person releases it


@pytest.mark.parametrize("row", ROWS, ids=lambda r: r["note"][:24])
def test_real_style_lines_are_right_or_left_to_a_person(row):
    card, _ = fill(row["note"])
    item = card.items[0]
    if row.get("person"):
        assert not item.verified
    elif item.verified:
        assert vars(item.dose) == {f: row[f] for f in FIELDS}
        assert all(word in item.result.easy for word in row.get("when", "").split())


@pytest.mark.parametrize("short,full", [
    ("Tab. Pan 40 1-0-1 x 5d AC", "Tablet Pan 40, 1 tablet 2 times a day for 5 days before food. Take it in the morning and at night."),
    ("Tab. Lasix ½-0-0 x 7 days PC", "Tablet Lasix, ½ tablet once a day for 7 days after food. Take it in the morning."),
    ("Syp. Calpol 5 ml 1-1-1 x 3/7 PC", "Syrup Calpol 5 ml, 3 times a day for 3 days after food. Take it in the morning, in the afternoon and at night."),
    ("Tab. Atorva 10 mg 1 tab HS x 30 days", "Tablet Atorva 10 mg 1 tab once daily for 30 days. Take it at bedtime."),
])
def test_shorthand_is_written_in_full_once(short, full):
    assert expand(short) == full and expand(full) == full


@pytest.mark.parametrize("line", ["Tab. A 1-0-2 x 5 days PC", "Tab. A 0-0-0 x 5 days PC", "Syp. A 1-0-1 x 5 days PC", "Tab. A 1-0-1 x 2 days, 1-0-0 x 2 days PC"])
def test_uneven_or_incomplete_patterns_are_not_guessed(line):
    card, _ = fill(line)
    assert not card.items[0].verified


def test_the_same_medicine_twice_goes_to_a_person():
    card, _ = fill("Tab. Dolo 650 1-0-1 x 3 days PC", "Tab. Dolo 650 1-1-1 x 5 days PC")
    assert not any(i.verified for i in card.items) and "more than once" in card.items[0].result.reason


def test_numbering_is_dropped_but_doses_are_kept():
    assert split_prescription("1. Tab. A\n\n2) Tab. B\n- 5 ml C\n1 tablet D") == ["Tab. A", "Tab. B", "5 ml C", "1 tablet D"]


def test_two_strengths_of_one_medicine_go_to_a_person():
    card, _ = fill("Tab. Crocin 500 1-1-1 x 3d PC", "Tab. Crocin 650 1-1-1 x 3d PC")
    assert not any(item.verified for item in card.items) and "more than once" in card.items[0].result.reason


def test_od_on_eye_drops_is_never_guessed():
    card, _ = fill("Moxiflox eye drops 1 drop OD x 5 days after food")
    assert "times per day" in card.items[0].result.reason


@pytest.mark.parametrize("short,full", [
    ("Tab. Pan 40 1 tab every 24 hrs x 5 days AC", "Tablet Pan 40 1 tab once a day for 5 days before food. Leave 24 hours between doses."),
    ("Tab. Pan 40 1 tab every 8 hrs x 5 days AC", "Tablet Pan 40 1 tab 3 times a day for 5 days before food. Leave 8 hours between doses."),
    ("Tab. Pan 40 1 tab A/D x 5 days", "Tablet Pan 40 1 tab on alternate days for 5 days"),
    ("tab PAN 1-0-0 x 5 days", "Tablet Pan, 1 tablet once a day for 5 days. Take it in the morning."),
])
def test_more_shorthand(short, full):
    assert expand(short) == full


def test_two_different_intervals_are_left_for_a_person():
    note = "Tab. Pan 40 1 tab every 8 hours or every 6 hours x 5 days"
    assert "every 8 hours or every 6 hours" in expand(note)
