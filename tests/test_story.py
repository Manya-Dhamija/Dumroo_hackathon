"""The replay must say what the log says: nothing invented, and nothing important left out."""
import pytest

from teachback.attacks import ATTACKS
from teachback.demo import NOTE, ROSTER, build
from teachback.model import OfflineModel
from teachback.network import FRONT_DESK
from teachback.story import attack_story, story
from teachback.task import explain_medicine

INSIDERS = {name for name, _, _ in ROSTER}


def test_a_good_job_goes_from_choice_to_trust():
    network, workers = build(OfflineModel())
    before = len(network.log)
    explain_medicine(network, workers, NOTE)
    beats = story(network, before)
    assert [b["kind"] for b in beats] == ["choose partner"] * 3 + ["read note", "explain", "read back", "trap check", "check", "rated"]
    assert beats[0]["agent"] == FRONT_DESK and len(beats[-1]["team"]) == 3
    assert set(beats[0]["reputation"].values()) == {50}
    assert beats[-1]["reputation"] == {p.name: p.reputation for p in network.profiles.values()}


def test_only_the_new_card_is_told():
    network, workers = build(OfflineModel())
    explain_medicine(network, workers, NOTE)
    before = len(network.log)
    explain_medicine(network, workers, NOTE)
    assert {b["task"] for b in story(network, before)} == {"task-2"}


@pytest.mark.parametrize("name", ATTACKS)
def test_every_loss_of_reputation_in_an_attack_is_shown(name):
    network = ATTACKS[name](OfflineModel()).network
    beats = attack_story(network, INSIDERS)
    lost = [e.number for e in network.log if e.action == "rated" and int(e.reason.split(" -> ")[0].split()[-1]) > int(e.reason.split(" -> ")[1].split(":")[0])]
    assert lost and set(lost) <= {b["number"] for b in beats if b["tone"] == "bad"}
    assert beats[0]["kind"] == "joined" and beats[0]["agent"] not in INSIDERS
    assert len(beats) <= 40


def test_the_trap_result_is_told_as_it_was_logged():
    told = set()
    for _ in range(12):  # the trap changes a random fact, and a liar's guess is sometimes right by luck
        network = ATTACKS["lying-reader"](OfflineModel()).network
        beats = {b["number"]: b["text"] for b in attack_story(network, INSIDERS)}
        for entry in network.log:
            if entry.action == "trap check" and entry.number in beats:
                failed = "failed" in entry.reason
                assert ("failed a trick question" in beats[entry.number]) == failed
                told.add(failed)
    assert True in told


def test_repeated_tries_are_summed_up_in_one_line():
    network = ATTACKS["bad-work"](OfflineModel()).network
    wrote = [e for e in network.log if e.action == "explain" and e.agent == "Mallory"]
    told = [b for b in attack_story(network, INSIDERS) if b["kind"] == "explain" and b["agent"] == "Mallory"]
    assert len(wrote) == 3 and len(told) == 2 and "tries 2 more times" in told[1]["text"]


def test_a_job_that_nobody_can_take_is_explained():
    network, workers = build(OfflineModel())
    for name in ("Asha", "Arjun"):
        network.stop(name, "Person")
    before = len(network.log)
    explain_medicine(network, workers, NOTE)
    assert "a person must take over" in story(network, before)[0]["text"]
