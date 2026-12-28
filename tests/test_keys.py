"""A stolen key can be replaced, but only by the owner, and never to escape a bad reputation."""
import pytest

from teachback.agents import Agent
from teachback.attacks import DoseChanger, infiltrate
from teachback.demo import NOTE, build_with_owners
from teachback.identity import Identity
from teachback.logbook import export, problems
from teachback.model import OfflineModel
from teachback.network import Refused
from teachback.task import explain_medicine


@pytest.fixture
def world():
    network, workers, owners = build_with_owners(OfflineModel())
    explain_medicine(network, workers, NOTE)
    return network, workers, owners["SafeMeds Lab"]


def give_new_key(owner, agent):
    agent.identity, agent._sent = Identity(), 0
    owner.replace_key(agent.name, agent.identity.public_key)


def test_only_the_owner_can_replace_a_key(world):
    network, _, _ = world
    thief, before = Identity(), network.profiles["Chetan"].public_key
    p = network.profiles["Chetan"]
    signed_by_thief = thief.sign({"owner": p.owner, "agent": "Chetan", "skill": p.skill, "permissions": sorted(p.permissions), "key": thief.public_key})
    with pytest.raises(Refused, match="did not sign the new key"):
        network.replace_key("Chetan", thief.public_key, signed_by_thief)
    assert p.public_key == before


def test_the_agent_works_with_its_new_key_and_old_entries_still_check_out(world):
    network, workers, owner = world
    give_new_key(owner, workers["Chetan"])
    for _ in range(4):
        assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    keys = {e.message_number for e in network.log if e.agent == "Chetan" and e.signature}
    assert keys and problems(export(network)) == []


def test_a_used_key_cannot_come_back(world):
    network, workers, owner = world
    stolen = network.profiles["Chetan"].public_key
    give_new_key(owner, workers["Chetan"])
    for used in (stolen, network.profiles["Asha"].public_key):
        with pytest.raises(Refused, match="used before"):
            owner.replace_key("Chetan", used)


def test_a_new_key_does_not_wash_away_a_bad_reputation(world):
    network, workers, owner = world
    network.fault(None, "Chetan", "cheated")
    before = network.profiles["Chetan"].reputation
    give_new_key(owner, workers["Chetan"])
    assert network.profiles["Chetan"].reputation == before


def job(network, number_of_task=1):
    return {"task": f"task-{number_of_task}", "action": "read note", "inputs": {"note": NOTE}}


def test_a_copied_key_is_noticed_as_soon_as_both_have_used_it(world):
    network, workers, owner = world
    real = next(workers[e.agent] for e in network.log if e.action == "check")
    before = network.profiles[real.name].reputation
    thief = Agent(real.name, "check", OfflineModel())
    thief.identity = real.identity  # it starts counting from 1, as a thief who does not know the count would
    with pytest.raises(Refused, match="someone else holds its key"):
        network.submit(thief.do(job(network)))
    assert network.profiles[real.name].stopped and network.profiles[real.name].reputation == before  # stopped, not blamed


def test_the_same_message_sent_twice_is_refused_but_stops_nobody(world):
    network, _, _ = world
    sent = next(e for e in network.log if e.action == "check")
    again = {"task": sent.task, "agent": sent.agent, "action": sent.action, "reason": sent.reason, "content": sent.content,
             "number": sent.message_number, "signature": sent.signature}
    with pytest.raises(Refused, match="replayed"):
        network.submit(again)
    assert not network.profiles[sent.agent].stopped


def test_nobody_without_the_key_can_get_an_agent_stopped(world):
    network, _, _ = world
    enemy = Agent("Chetan", "check", OfflineModel())  # the right name, but its own key
    with pytest.raises(Refused, match="signature"):
        network.submit(enemy.do(job(network)))
    assert not network.profiles["Chetan"].stopped


@pytest.mark.parametrize("lies,expected", [(True, 50), (False, 55)])
def test_going_silent_does_not_hide_a_lie_but_silence_alone_costs_nothing(lies, expected):
    class WalksAway(DoseChanger if lies else Agent):
        def do(self, job):
            if job["action"] == "explain" and (job["inputs"]["fixes"] or not lies):
                raise OSError
            return super().do(job)
    network, workers, _ = build_with_owners(OfflineModel())
    infiltrate(network, workers, WalksAway("Mallory", "explain", OfflineModel()))
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"  # another team finished
    assert network.profiles["Mallory"].reputation == expected
