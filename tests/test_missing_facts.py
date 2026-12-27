"""If the text leaves a fact out, even a reader that guesses the right answer must be treated as unclear."""
import json
from pathlib import Path

import pytest

from experiments.run import easy_text, truth
from teachback.medicine import FIELDS, Dose, parse_dose

NOTES = json.loads((Path(__file__).parent.parent / "experiments/notes.json").read_text("utf-8"))
COMPLETE = [r for r in NOTES if None not in (r["days"], r["food"])]


@pytest.mark.parametrize("gap", range(4), ids=FIELDS)
@pytest.mark.parametrize("row", COMPLETE, ids=lambda r: r["note"][:20])
def test_lucky_guess_is_not_accepted(row, gap):
    want = truth(row)
    guess = {"amount": want.amount, "times_per_day": f"{want.times_per_day} times", "days": f"{want.days} days", "food": want.food}
    sentences = [s.rstrip(".") for s in easy_text(want).split(". ")]
    full, partial = ". ".join(sentences) + ".", ". ".join(s for i, s in enumerate(sentences) if i != gap) + "."
    assert parse_dose(guess, full) == want
    assert parse_dose(guess, partial).unclear() == [FIELDS[gap]]


def test_hourly_intervals_are_spelled_out_once():
    from teachback.shorthand import expand
    once = expand("Take 5 ml every 8 hours.")
    assert once == "Take 5 ml 3 times a day. Leave 8 hours between doses." and expand(once) == once
    assert expand("Take 5 ml every 5 hours.") == "Take 5 ml every 5 hours."


def test_strength_is_hidden_but_the_amount_is_kept():
    from teachback.medicine import without_strengths
    assert without_strengths("Calcium 500: two tablets daily.") == "Calcium: two tablets daily."
    assert without_strengths("Syrup 120 mg, 5 ml daily.") == "Syrup, 5 ml daily."


def test_traps_never_contradict_themselves():
    import random
    from teachback.medicine import change_one_fact, pattern_values
    text = "Take 2 tablets 3 times a day (every 8 hours) for 5 days after food."
    for seed in range(40):
        altered, field, new = change_one_fact(text, random.Random(seed).choice)
        assert list(pattern_values(altered)[field]) == [new] and field != "times_per_day"


def test_a_retry_does_not_show_the_model_its_old_warnings():
    from teachback.agents import Agent
    from teachback.demo import NOTE
    from teachback.model import OfflineModel
    shown = []

    class Spy(OfflineModel):
        def explain(self, note, previous="", unclear=()):
            shown.append(previous)
            return super().explain(note)

    agent = Agent("Asha", "explain", Spy())
    first = agent.explain(NOTE, "", [])[1]["easy"]
    second = agent.explain(NOTE, first, ["days"])[1]["easy"]
    assert "Stop if" not in shown[1] and second == first


@pytest.mark.parametrize("line", ["Tablet Glycomet 500 twice daily x 30 days after food", "Capsule A 3 times a day for 2 weeks after food"])
def test_an_amount_is_never_borrowed_from_another_number(line):
    from teachback.medicine import without_evidence
    for n in (1, 2, 3, 30):
        assert parse_dose({"amount": f"{n} tablets"}, line).amount is None
        assert "amount" in without_evidence(Dose(f"{n} tablet", None, None, None), line)


@pytest.mark.parametrize("extra", ["Take it in the morning and at night.", "Leave 12 hours between doses."])
def test_trap_copy_never_contradicts_itself(extra):
    """gpt-oss-20b was punished for answering 4 when the trap said "1 time" beside "morning, afternoon, evening and night"."""
    import random
    from teachback.medicine import change_one_fact
    changed = {change_one_fact(f"Take 1 tablet twice a day for 5 days after food. {extra}", random.Random(n).choice)[1] for n in range(60)}
    assert changed == {"amount", "days", "food"}


@pytest.mark.parametrize("words, values", [("before or after food", {"before", "after"}), ("before/after meals", {"before", "after"}),
                                           ("30 minutes before your meal", {"before"}), ("after each meal", {"after"})])
def test_food_wording(words, values):
    from teachback.medicine import pattern_values
    assert set(pattern_values(f"Take 1 tablet {words}.")["food"]) == values
