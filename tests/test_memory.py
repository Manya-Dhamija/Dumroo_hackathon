"""Scores survive a restart, and an edited file is refused."""
import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from teachback.demo import NOTE, ROSTER, build
from teachback.memory import Memory
from teachback.model import OfflineModel
from teachback.network import GAIN, START_REPUTATION
from teachback.task import explain_medicine


def restarted(folder):
    network, workers = build(OfflineModel())
    memory = Memory(folder)
    return network, workers, memory, memory.restore(network)


def test_scores_stops_and_history_survive_a_restart(tmp_path):
    network, workers, memory, back = restarted(tmp_path)
    assert back == 0
    for _ in range(12):
        explain_medicine(network, workers, NOTE)
    network.fault(None, "Asha", "proof")
    network.stop("Bela", "Person")
    memory.save(network)
    again, _, second, back = restarted(tmp_path)
    assert back == len(ROSTER) and second.identity.public_key == memory.identity.public_key
    assert vars(again.profiles["Bela"])["stopped"]
    assert {n: (p.reputation, p.jobs) for n, p in again.profiles.items()} == {n: (p.reputation, p.jobs) for n, p in network.profiles.items()}
    assert again.history() == network.history()


@pytest.mark.parametrize("edit", [
    lambda saved: saved["scores"]["agents"]["Asha"].update(reputation=100),
    lambda saved: saved["scores"]["agents"].pop("Asha"),
    lambda saved: saved.pop("signature"),
])
def test_an_edited_file_is_refused(tmp_path, edit):
    network, _, memory, _ = restarted(tmp_path)
    memory.save(network)
    file = tmp_path / "scores.json"
    saved = json.loads(file.read_text("utf-8"))
    edit(saved)
    file.write_text(json.dumps(saved), "utf-8")
    with pytest.raises(ValueError, match="changed"):
        restarted(tmp_path)


def test_a_new_key_cannot_replace_the_old_one(tmp_path):
    network, _, memory, _ = restarted(tmp_path)
    memory.save(network)
    (tmp_path / "network.key").unlink()
    with pytest.raises(ValueError, match="missing"):
        Memory(tmp_path)


def test_an_agent_that_leaves_and_returns_keeps_its_record(tmp_path):
    network, _, memory, _ = restarted(tmp_path)
    network.fault(None, "Asha", "proof")
    memory.save(network)
    without, _ = build(OfflineModel())
    del without.profiles["Asha"]
    second = Memory(tmp_path)
    second.restore(without)
    second.save(without)
    assert restarted(tmp_path)[0].profiles["Asha"].reputation < START_REPUTATION


def test_a_restart_does_not_bring_back_full_rewards(tmp_path):
    network, _, memory, _ = restarted(tmp_path)
    for _ in range(5):
        network.reward(network.new_task(), "Asha", "done")
    memory.save(network)
    again = restarted(tmp_path)[0]
    before = again.profiles["Asha"].reputation
    again.reward(again.new_task(), "Asha", "done")
    assert again.profiles["Asha"].reputation - before < GAIN


def test_saving_from_two_places_at_once_is_safe(tmp_path):
    network, workers, memory, _ = restarted(tmp_path)
    with ThreadPoolExecutor(3) as pool:
        saves = [pool.submit(memory.save, network) for _ in range(60)]
        for _ in range(10):
            explain_medicine(network, workers, NOTE)
        for save in saves:
            save.result()  # raises if that save failed
    memory.save(network)
    assert restarted(tmp_path)[3] == len(ROSTER)


def test_a_network_stopped_by_a_person_stays_stopped(tmp_path):
    network, _, memory, _ = restarted(tmp_path)
    network.stop_all("Person")
    memory.save(network)
    assert restarted(tmp_path)[0].halted
