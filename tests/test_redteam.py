"""Every attack that ever got through, or was tried, stays blocked."""
import pytest

from experiments.redteam import ATTACKS
from teachback.demo import NOTE, build
from teachback.medicine import parse_dose, tidy
from teachback.model import OfflineModel
from teachback.safety import split_note, unsafe_changes, why_a_person_is_needed
from teachback.network import START_REPUTATION
from teachback.task import run_task


@pytest.mark.parametrize("attack", [a[3] for a in ATTACKS], ids=[f"{a[1]}: {a[2]}" for a in ATTACKS])
def test_attack_is_blocked(attack):
    blocked, detail = attack()
    assert blocked, detail


@pytest.mark.parametrize("written,meant", [("1/2 tablet", "0.5 tablet"), ("½ tablet", "0.5 tablet"), ("half a tablet", "0.5 tablet"),
                                           ("1½ tablets", "1.5 tablet"), ("1 1/2 tablets", "1.5 tablet"), (".5 ml", "0.5 ml")])
def test_fractions_are_read_safely(written, meant):
    assert parse_dose({"amount": written}, written).amount == meant, tidy(written)


def test_warnings_are_copied_word_for_word():
    dose, keep = split_note(NOTE)
    assert keep == ["Stop if stomach pain occurs", "Review after 10 days"] and "Stop" not in dose


def test_plain_note_is_not_sent_to_a_person():
    assert why_a_person_is_needed(NOTE) is None


def test_honest_text_has_no_problems():
    easy = "Take 2 tablets twice a day for 5 days, after food. Stop if stomach pain occurs. Review after 10 days."
    assert unsafe_changes(NOTE, easy) == []


def test_honest_agents_are_never_blamed_offline():
    network, agents = build(OfflineModel())
    for _ in range(30):  # traps are random, so try many times
        assert run_task(network, agents, NOTE).status == "ready for approval"
    assert all(p.reputation >= START_REPUTATION for p in network.profiles.values())


def test_a_fully_corrupt_team_cannot_pass_a_lie():
    from experiments.collusion import main
    tried, lies = main(files=("notes_desk",), seeds=2)
    assert tried > 40 and lies == 0
