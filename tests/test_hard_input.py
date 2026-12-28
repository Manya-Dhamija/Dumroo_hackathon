"""Absurd numbers and malformed answers must not crash a job. A random-junk audit found the first two cases."""
import pytest

from teachback.agents import Agent
from teachback.attacks import be_the_bad_agent, infiltrate
from teachback.demo import NOTE, build
from teachback.model import OfflineModel
from teachback.safety import unsafe_changes
from teachback.task import explain_medicine

HUGE = "9" * 400


@pytest.mark.parametrize("whole_team", [False, True])
@pytest.mark.parametrize("text", [f"Take 2 tablets twice a day for {HUGE} days after food.", f"Take 2 tablets {HUGE} times a day for 5 days.",
                                  "Take 2 tablets every 0 hours for 5 days after food."])
def test_absurd_numbers_are_refused_not_crashed_on(text, whole_team):
    assert be_the_bad_agent(OfflineModel(), text, whole_team=whole_team).survived


def test_every_zero_hours_goes_to_a_person():
    network, workers = build(OfflineModel())
    assert explain_medicine(network, workers, "Tab. Pan 40 1 tab every 0 hours x 5 days PC").status == "needs a person"


@pytest.mark.parametrize("answer", [{"days": 10 ** 400}, {"days": -1}, {"days": "5"}, {"amount": "9" * 200}, {"extra": 1}, {"times_per_day": True}])
def test_a_malformed_reading_costs_the_reader_and_the_job_goes_on(answer):
    class Junk(Agent):
        def read_back(self, text):
            reason, dose = super().read_back(text)
            return reason, {**dose, **answer}
    network, workers = build(OfflineModel())
    before = infiltrate(network, workers, Junk("Mallory", "read back", OfflineModel()))
    result = explain_medicine(network, workers, NOTE)
    assert result.status == "ready for approval"
    assert network.profiles["Mallory"].reputation < before
    assert any("cannot be used" in e.reason for e in network.log)


@pytest.mark.parametrize("note,easy,fine", [
    ("Tablet Pan 40, 1 tablet once a day for 2 weeks before food.", "Take 1 tablet once a day for 14 days before food.", True),
    ("Tablet Pan 40, 1 tablet once a day for 2 weeks before food.", "Take 1 tablet once a day for 16 days before food.", False),
    ("Tablet Pan 40, 1 tablet once a day for 14 days before food.", "Take 1 tablet once a day for 2 weeks before food.", True),
    ("Tablet Pan 40, 1 tablet once a day for 1 month before food.", "Take 1 tablet once a day for 30 days before food.", True),
    ("Tablet Pan 40, 1 tablet once a day for 1 month before food.", "Take 1 tablet once a day for 31 days before food.", False),
    ("Tablet Pan 40, 1 tablet in the morning and at night for 5 days before food.",
     "Take 1 tablet 2 times a day, in the morning and at night, for 5 days before food.", True),
])
def test_the_same_length_may_be_written_another_way(note, easy, fine):
    assert (not unsafe_changes(note, easy)) is fine, unsafe_changes(note, easy)
