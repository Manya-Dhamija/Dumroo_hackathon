"""Reputation is lost only when an agent's own report is provably wrong."""
import json
from pathlib import Path

import pytest

from teachback.demo import build
from teachback.medicine import FIELDS, Dose, find_faults, parse_dose, pattern_answers
from teachback.model import OfflineModel
from teachback.network import START_REPUTATION
from teachback.task import run_task

NOTES = json.loads((Path(__file__).parent.parent / "experiments/notes.json").read_text("utf-8"))
AMOXICILLIN = next(r["note"] for r in NOTES if r["note"].startswith("Amoxicillin"))


@pytest.mark.parametrize("row", NOTES, ids=lambda r: r["note"][:20])
def test_audit_is_right_or_silent(row):
    found = parse_dose(pattern_answers(row["note"]), row["note"])
    assert all(getattr(found, f) in (None, row[f]) for f in FIELDS)


def test_honest_explainer_is_not_blamed_when_the_checker_misreads():
    class Misreads(OfflineModel):
        def read(self, text):
            return {**super().read(text), "times_per_day": "twice"}

    network, workers = build(OfflineModel())
    checker = "Charu"
    workers[checker].model = Misreads()
    result = run_task(network, workers, AMOXICILLIN)
    assert result.status == "needs a person" and result.replace == {checker}
    assert all(p.reputation == START_REPUTATION for n, p in network.profiles.items() if n != checker)
    assert network.profiles[checker].reputation < START_REPUTATION


def test_no_blame_without_proof():
    dose = Dose("2 tablet", 2, 5, "after")
    assert find_faults("Take as told by the doctor.", "Take it as you were told.", dose, Dose(None, None, None, None)) == {}


def test_leaving_a_word_out_is_rejected_but_blames_nobody():
    """One odd line once cost both honest explainers half their reputation, so the rest of the card had no team."""
    network, workers = build(OfflineModel())
    result = run_task(network, workers, "Tab. A 1 tab BD x 5 days after food before sleep")
    assert result.status == "needs a person" and all(p.reputation >= START_REPUTATION for p in network.profiles.values())
