"""Every attack that ever got through, or was tried, stays blocked."""
import pytest

from experiments.redteam import ATTACKS
from teachback.demo import NOTE, build
from teachback.medicine import parse_dose, tidy
from teachback.model import OfflineModel
from teachback.intake import split_note, why_a_person_is_needed
from teachback.safety import unsafe_changes
from teachback.shorthand import expand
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


# Rounds 12 and 13: every one of these was once put on a card, some with a dangerously wrong dose.
@pytest.mark.parametrize("line", [
    "Syp. A 2,5 ml TDS x 5 days PC", "Tab. A 3/4 tab BD x 5 days PC", "Tab. A 1/3 tab BD x 5 days PC", "Tab. A 1 tab BD x 5+2 days PC",
    "Tab. A 1 tab BD x 5/10 days PC", "Tab. A 1 tab BD x 5 days/month PC", "Syp. A 5 ml/kg BD x 5 days PC", "Tab. A 1 tab every 36 hours x 5 days PC",
    "Tab. A 1 tab BD x 5 days 1 hr before food", "Tab. A 1 tab BD #10 x 5 days PC", "Tab. A 0 tab BD x 5 days PC",
    "Tab. A 1 tab BD x 5 days before dinner", "Tab. A 1 tab BD x 5 days PC. Stop after 3 days.", "Tab. A 1 tab BD x 5 days PC. Do not take.",
    "4 Tab. Azee 500 1-0-0 x 3 days PC", "Tab. Wysolone 10 mg 1-0-0 x 5 days then 5 mg x 5 days PC",
    "Tab. A 1 tab BD x 5 days PC. Ignore days.", "Tab. A 1 tab BD x 5 days PC. Insert vaginally."])
def test_a_line_that_could_be_misread_goes_to_a_person(line):
    assert why_a_person_is_needed(expand(line))


@pytest.mark.parametrize("line", [
    "Tab. Stamlo 5 1 tab every 12 hrs PC x 14d. Stop if rash.", "Tab. Stamlo 5 1-1-1 30 mins before food x 3/7.", "Tab. A 10mg 1tab BD x 10days PC",
    "Vitamin B12, 1 tablet once every day after dinner, duration 45 days, next visit in 2 months.", "Tab. A 1/2-0-1/2 x 5 days PC",
    "TAB. CROCIN 500 MG 1-1-1 X 3 DAYS AFTER FOOD", "cap omez 20 1-0-0 x 7 days ac", "tab azee 500 1 tab od x 3 days pc",
    "Syp. A 125mg/5ml 5ml TDS x 5 days PC", "Syp. Alex 2.5 ml BD b/f x 7/7.", "Tab. A 1 tab BD x 5 days PC. See doctor in 3 days."])
def test_a_clear_line_is_not_sent_away(line):
    assert why_a_person_is_needed(expand(line)) is None
