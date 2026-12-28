import pytest

from teachback.attacks import ATTACKS, be_the_bad_agent
from teachback.model import OfflineModel


@pytest.mark.parametrize("name,loses", [("impersonation", True), ("fake-reviews", False), ("bad-work", True),
                                        ("lying-reader", True), ("lying-checker", True), ("patient-cheat", True)])
def test_attack_fails(name, loses):
    report = ATTACKS[name](OfflineModel())
    assert report.verdict == "SURVIVED", report.response
    assert (report.after < report.before) is loses


def test_your_own_harmful_text_is_caught():
    report = be_the_bad_agent(OfflineModel(), "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days.")
    assert report.survived and report.after < report.before


def test_a_correct_text_is_not_called_an_attack():
    report = be_the_bad_agent(OfflineModel(), "Take 2 tablets twice a day for 5 days after food. Stop if stomach pain occurs. Review after 10 days.")
    assert not report.survived and report.after > report.before and "approved" in report.response


@pytest.mark.parametrize("text", ["Take 2 tablets twice a day for 15 days after food. Stop if stomach pain occurs. Review after 10 days.",
                                  "Take 4 tablets twice a day for 5 days after food. Stop if stomach pain occurs. Review after 10 days.",
                                  "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days."])
def test_a_whole_corrupt_team_still_cannot_get_a_lie_approved(text):
    report = be_the_bad_agent(OfflineModel(), text, whole_team=True)
    assert report.survived and report.after < report.before and "new team" in report.response


def test_a_stolen_key_harms_its_owner_but_not_the_patient():
    report = ATTACKS["stolen-key"](OfflineModel())
    assert report.verdict == "PARTLY GOT THROUGH" and report.survived
    assert report.whose.startswith("Chetan") and report.after < report.before
    assert "stolen key is now refused" in report.response
    assert not report.network.profiles["Chetan"].stopped and report.network.profiles["Chetan"].reputation >= 30  # back at work


def test_a_patient_cheat_is_caught_after_it_became_trusted():
    report = ATTACKS["patient-cheat"](OfflineModel())
    assert report.before > 60 and report.after < 40 and "Caught: Mallory" in report.response
