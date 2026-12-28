"""A stolen key can be replaced, but only by the owner, and never to escape a bad reputation."""
import pytest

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
