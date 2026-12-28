"""The map shows what is in the log, and nothing else."""
import pytest

from teachback.agents import Agent
from teachback.attacks import ATTACKS, infiltrate
from teachback.demo import NOTE, ROSTER, build
from teachback.model import OfflineModel
from teachback.network import FRONT_DESK
from teachback.picture import picture
from teachback.task import explain_medicine


def test_an_unused_network_has_agents_but_no_links():
    drawn = picture(build(OfflineModel())[0])
    assert [a["name"] for a in drawn["agents"]] == [name for name, _, _ in ROSTER] and drawn["links"] == []


def test_the_latest_job_is_a_chain_through_all_three_agents():
    network, workers = build(OfflineModel())
    for _ in range(5):
        result = explain_medicine(network, workers, NOTE)
    drawn = picture(network)
    chain = {link["from"]: link["to"] for link in drawn["links"] if link["latest"]}
    explainer = chain[FRONT_DESK]
    assert len(chain) == 3 and network.profiles[explainer].skill == "explain"
    assert {explainer, chain[explainer], chain[chain[explainer]]} == {
        e.agent for e in network.log if e.task == result.task and e.action in ("explain", "check", "read back")}
    assert sum(link["jobs"] for link in drawn["links"]) == 15  # five jobs, three choices each


def test_a_partner_who_does_not_exist_is_not_drawn():
    class Inventor(Agent):
        def choose_partner(self, offered):
            return "a friend", {"partner": "Nobody"}
    network, workers = build(OfflineModel())
    infiltrate(network, workers, Inventor("Mallory", "explain", OfflineModel()))
    explain_medicine(network, workers, NOTE)
    assert "Nobody" not in {link["to"] for link in picture(network)["links"]}


@pytest.mark.parametrize("attack,caught", [("impersonation", {"Mallory"}), ("bad-work", {"Mallory"}), ("lying-reader", {"Mallory"}),
                                           ("lying-checker", {"Mallory"}), ("fake-reviews", {f"Fan{i}" for i in range(1, 6)})])
def test_whoever_was_caught_is_marked(attack, caught):
    drawn = picture(ATTACKS[attack](OfflineModel()).network)
    assert {a["name"] for a in drawn["agents"] if a["shut_out"]} >= caught
    assert not {name for name, _, _ in ROSTER} & {a["name"] for a in drawn["agents"] if a["shut_out"]}
