import pytest

from teachback.agents import Agent
from teachback.attacks import infiltrate
from teachback.demo import NOTE, build
from teachback.identity import Identity
from teachback.medicine import Dose, parse_dose, strengths
from teachback.model import OfflineModel
from teachback.network import GAIN, MIN_LOSS, REVIEW_GAIN, START_REPUTATION, Refused
from teachback.task import explain_medicine

INCOMPLETE = "Paracetamol 650 mg, 1 tablet 3 times a day after food."


@pytest.fixture
def world():
    return build(OfflineModel())


def did(network, action):
    return [e.agent for e in network.log if e.action == action]


def explainers(network):
    return [p.name for p in network.profiles.values() if p.skill == "explain"]


def changes(network):
    return {n: p.reputation - START_REPUTATION for n, p in network.profiles.items() if p.reputation != START_REPUTATION}


def test_three_agents_complete_a_task(world):
    network, workers = world
    result = explain_medicine(network, workers, NOTE)
    assert result.status == "ready for approval" and result.tries == 1
    explainer, checker, reader = did(network, "explain")[0], did(network, "check")[0], did(network, "read back")[0]
    assert changes(network) == {explainer: GAIN + REVIEW_GAIN, checker: GAIN, reader: GAIN}
    assert len({network.profiles[n].owner for n in (explainer, checker, reader)}) == 3


def test_work_is_shared_between_equally_trusted_agents(world):
    network, workers = world
    for _ in range(6):
        explain_medicine(network, workers, NOTE)
    jobs = [network.profiles[name].jobs for name in explainers(network)]
    assert sum(jobs) == 6 and max(jobs) - min(jobs) <= 1


def test_a_reader_never_shares_an_owner_with_the_explainer(world):
    network, workers = world
    for _ in range(12):
        explain_medicine(network, workers, NOTE)
    pairs = zip(did(network, "explain"), did(network, "read back")[::2])
    assert ("Asha", "Bharat") not in set(pairs)


def test_a_reader_may_not_see_the_note(world):
    network, _ = world
    with pytest.raises(Refused, match="not allowed"):
        network.give(NOTE, "Bela")


def test_discovery_prefers_reputation(world):
    network, workers = world
    infiltrate(network, workers, Agent("Dev", "read back", OfflineModel()), reputation=90)
    explain_medicine(network, workers, NOTE)
    assert set(did(network, "read back")) == {"Dev"}


def test_forged_and_replayed_messages_are_refused(world):
    network, workers = world
    task = network.new_task()
    name = network.first_agent(task, "explain").name
    message = workers[name].do({"task": task, "action": "find partner", "inputs": {}})
    unsigned = {k: v for k, v in message.items() if k != "signature"}
    with pytest.raises(Refused, match="signature"):
        network.submit({**unsigned, "signature": Identity().sign(unsigned)})
    network.submit(message)
    with pytest.raises(Refused, match="replayed"):
        network.submit(message)
    with pytest.raises(Refused, match="signature"):  # changing the number breaks the signature
        network.submit({**message, "number": 2})


def test_agent_cannot_act_outside_its_permissions(world):
    network, workers = world
    task = network.new_task()
    name = network.first_agent(task, "explain").name
    with pytest.raises(Refused, match="not allowed"):
        network.submit(workers[name].do({"task": task, "action": "review", "inputs": {"about": "Bela", "tries": 1}}))


def test_stopping_everything_ends_the_work(world):
    network, workers = world
    network.stop_all("Person")
    assert explain_medicine(network, workers, NOTE).status == "stopped"
    network.resume("Person")
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"


@pytest.mark.parametrize("name", ["Arjun", "Charu", "Bela"])
def test_a_stopped_agent_is_replaced(world, name):
    network, workers = world
    network.stop(name, "Person")
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    assert not any(e.agent == name and e.signature for e in network.log)


@pytest.mark.parametrize("action", ["explain", "check", "read back"])
def test_an_agent_stopped_in_the_middle_of_its_job_is_replaced(world, action):
    network, workers = world
    stopped = []

    def stop_first(agent, original):
        def do(job):
            message = original(job)
            if job["action"] == action and not stopped:
                stopped.append(agent)
                network.stop(agent, "Person")
            return message
        return do

    for worker in workers.values():
        worker.do = stop_first(worker.name, worker.do)
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    assert network.profiles[stopped[0]].reputation == START_REPUTATION  # being stopped is not a fault


def test_a_silent_agent_is_replaced_without_blame(world):
    network, workers = world

    def silent(job):
        raise TimeoutError
    workers["Arjun"].do = silent
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    assert network.profiles["Arjun"].reputation == START_REPUTATION


def test_the_job_fails_safely_when_everyone_is_silent(world):
    network, workers = world

    def silent(job):
        raise ConnectionError
    for worker in workers.values():
        worker.do = silent
    assert explain_medicine(network, workers, NOTE).status == "stopped" and changes(network) == {}


def test_incomplete_note_goes_to_a_person(world):
    network, workers = world
    result = explain_medicine(network, workers, INCOMPLETE)
    assert result.status == "needs a person" and "days" in result.reason and changes(network) == {}


def test_a_proven_fault_costs_the_owner_too(world):
    network, _ = world
    network.fault(None, "Asha", "proof")
    assert network.profiles["Asha"].reputation == START_REPUTATION - max(MIN_LOSS, START_REPUTATION // 2)
    assert network.profiles["Bharat"].reputation < START_REPUTATION  # same owner


def test_strength_is_not_mistaken_for_amount():
    assert parse_dose({"amount": "400 mg"}, NOTE).amount is None
    assert parse_dose({"amount": "400 mg, two tablets"}, NOTE).amount == "2 tablet"
    assert strengths(NOTE) == {"400 mg"}


def test_unclear_never_counts_as_a_match():
    blank = Dose(None, 2, 5, "after")
    assert blank.differences(blank) == ["amount"]


def test_a_newcomer_still_gets_work_from_a_trusted_group():
    network, workers = build(OfflineModel())
    for _ in range(30):
        explain_medicine(network, workers, NOTE)
    infiltrate(network, workers, Agent("Newcomer", "explain", OfflineModel()), reputation=START_REPUTATION)
    for _ in range(10):
        explain_medicine(network, workers, NOTE)
    assert network.profiles["Newcomer"].jobs >= 1 and network.profiles["Newcomer"].reputation > START_REPUTATION


def test_a_wrong_dose_costs_something_even_when_corrected():
    class WrongFirst(Agent):
        def explain(self, note, previous, fixes):
            reason, content = super().explain(note, previous, fixes)
            return reason, content if previous else {"easy": content["easy"].replace("5 days", "15 days")}
    network, workers = build(OfflineModel())
    before = infiltrate(network, workers, WrongFirst("Mallory", "explain", OfflineModel()))
    result = explain_medicine(network, workers, NOTE)
    assert result.status == "ready for approval" and result.tries == 2
    assert network.profiles["Mallory"].reputation == before - GAIN


def test_agents_choose_their_own_partners_and_sign_the_choice(world):
    network, workers = world
    explain_medicine(network, workers, NOTE)
    choices = [e for e in network.log if e.action == "choose partner" and e.signature]
    offers = [e for e in network.log if e.action == "offered partners"][1:]  # the first is the front desk's
    assert [c.content["partner"] for c in choices] == [did(network, "check")[0], did(network, "read back")[0]]
    assert all(c.signature and c.content["partner"] in o.reason for c, o in zip(choices, offers))


@pytest.mark.parametrize("friend", ["Bharat", "Nobody", "Asha", ""])  # same owner, unknown, itself, empty
def test_choosing_someone_who_was_not_offered_is_punished(world, friend):
    class BringsAFriend(Agent):
        def choose_partner(self, offered):
            return "a good friend", {"partner": friend}
    network, workers = world
    before = infiltrate(network, workers, BringsAFriend("Mallory", "explain", OfflineModel()))
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"  # by a new team
    assert network.profiles["Mallory"].reputation < before and "Mallory" not in did(network, "explain")


def test_a_silent_agent_rests_and_then_gets_another_try(world):
    network, workers = world
    answer, calls = workers["Arjun"].do, []

    def silent(job):
        calls.append(job["task"])
        raise TimeoutError
    workers["Arjun"].do = silent
    for _ in range(4):
        assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    assert len(calls) == 1 and network.profiles["Arjun"].reputation == START_REPUTATION
    workers["Arjun"].do = answer
    for _ in range(6):
        explain_medicine(network, workers, NOTE)
    assert "Arjun" in did(network, "explain") and network.profiles["Arjun"].unanswered == 0


def test_many_silent_agents_do_not_end_the_job(world):
    network, workers = world

    class Silent(Agent):
        def do(self, job):
            raise ConnectionError
    for number, skill in enumerate(("explain", "check", "read back", "explain")):
        infiltrate(network, workers, Silent(f"Quiet{'ABCD'[number]}", skill, OfflineModel()), f"Owner {number}")
    for _ in range(10):
        assert explain_medicine(network, workers, NOTE).status == "ready for approval"


def test_only_a_person_gives_a_second_chance(world):
    network, workers = world
    network.fault(None, "Asha", "proof")
    for _ in range(5):
        explain_medicine(network, workers, NOTE)
    assert "Asha" not in did(network, "explain")
    network.second_chance("Asha", "Person")
    for name in explainers(network):
        if name != "Asha":
            network.stop(name, "Person")
    explain_medicine(network, workers, NOTE)
    assert "Asha" in did(network, "explain")
    with pytest.raises(Refused, match="does not need"):
        network.second_chance("Asha", "Person")


def test_a_shut_out_agent_earns_its_way_back(world):
    network, workers = world
    network.fault(None, "Asha", "proof")
    for job in range(30):
        explain_medicine(network, workers, NOTE)
        if job < 9:
            assert "Asha" not in did(network, "explain")
    assert "Asha" in did(network, "explain")
    assert START_REPUTATION - MIN_LOSS <= network.profiles["Asha"].reputation <= START_REPUTATION


def test_repeated_work_repairs_trust_but_does_not_build_it(world):
    network, _ = world
    for _ in range(100):
        task = network.new_task()
        network.reward(task, "Asha", "done")
    top = network.profiles["Asha"].reputation
    network.fault(None, "Asha", "proof")
    for _ in range(100):
        network.reward(network.new_task(), "Asha", "done")
    assert START_REPUTATION == network.profiles["Asha"].reputation < top < 65


def test_when_nobody_is_trusted_work_goes_on_and_is_still_checked(world):
    network, workers = world
    for name in explainers(network):
        network.fault(None, name, "proof")
    assert explain_medicine(network, workers, NOTE).status == "ready for approval"
    assert any("nobody trusted is left" in e.reason for e in network.log)


def test_people_can_read_why_a_job_did_not_go_as_planned(world):
    """Human control needs the reasons, so every refusal and change of plan must reach the log."""
    network, workers = world
    explain_medicine(network, workers, "Tab. Dolo 650 SOS for fever")
    assert any(e.action == "sent to a person" and "only when needed" in e.reason for e in network.log)
    infiltrate(network, workers, Agent("Mallory", "check", OfflineModel()))
    workers["Mallory"].do = lambda job: {"nonsense": 1}
    explain_medicine(network, workers, NOTE)
    actions = {e.action for e in network.log}
    assert {"attempt ended", "starting again", "offered partners", "choose partner"} <= actions
    for name in explainers(network):
        network.stop(name, "Person")
    explain_medicine(network, workers, NOTE)
    assert network.log[-2].action == "no partner found" and "stopped by a person" in str(network.log[-2].content)


def test_the_network_remembers_who_saw_the_prescription(world):
    network, workers = world
    explain_medicine(network, workers, NOTE)
    saw = {name for name in network.profiles if network.has_seen(NOTE, name)}
    assert {network.profiles[n].skill for n in saw} == {"explain", "check"}


def test_an_agent_is_never_offered_a_partner_with_another_skill(world):
    network, _ = world
    task = network.new_task()
    offered = network.offer(task, "Asha", "check")
    assert {p.skill for p in offered} == {"check"}
    assert set(network.log[-1].content["candidates"]) == {"Chetan", "Charu"}


def test_a_forged_or_repeated_review_is_refused(world):
    network, workers = world
    task = explain_medicine(network, workers, NOTE).task
    reader, writer = did(network, "review")[0], did(network, "explain")[0]
    real = next(e for e in network.log if e.action == "review")
    stranger = Agent("Mallory", "read back", OfflineModel())
    before = network.profiles[writer].reputation
    forged = {"task": task, "agent": reader, "action": "review", "reason": "great", "content": {"about": writer}, "number": 999}
    with pytest.raises(Refused, match="signature check failed"):
        network.review({**forged, "signature": stranger.identity.sign(forged)})
    repeated = {k: getattr(real, k) for k in ("task", "agent", "action", "reason", "content", "signature")} | {"number": real.message_number}
    with pytest.raises(Refused, match="replayed"):
        network.review(repeated)
    assert network.profiles[writer].reputation == before


def test_a_stopped_agent_is_not_given_the_prescription(world):
    network, _ = world
    network.stop("Asha", "Person")
    with pytest.raises(Refused, match="stopped Asha"):
        network.give(NOTE, "Asha")
    assert not network.has_seen(NOTE, "Asha")
