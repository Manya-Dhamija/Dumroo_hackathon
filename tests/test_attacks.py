import pytest

from teachback.attacks import ATTACKS, be_the_bad_agent
from teachback.model import OfflineModel


@pytest.mark.parametrize("name,loses", [("impersonation", True), ("fake-reviews", False), ("bad-work", True),
                                        ("lying-reader", True), ("lying-checker", True)])
def test_attack_fails(name, loses):
    report = ATTACKS[name](OfflineModel())
    assert report.survived, report.response
    assert (report.after < report.before) is loses


def test_your_own_harmful_text_is_caught():
    report = be_the_bad_agent(OfflineModel(), "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days.")
    assert report.survived and report.after < report.before


def test_a_correct_text_is_not_called_an_attack():
    report = be_the_bad_agent(OfflineModel(), "Take 2 tablets twice a day for 5 days after food. Stop if stomach pain occurs. Review after 10 days.")
    assert not report.survived and report.after > report.before and "approved" in report.response
