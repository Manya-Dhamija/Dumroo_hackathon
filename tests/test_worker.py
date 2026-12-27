"""Agents as separate processes: real keys, real connections, and jobs only from the network."""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from teachback.agents import Agent
from teachback.demo import NOTE, launch
from teachback.identity import Identity
from teachback.model import OfflineModel
from teachback.task import explain_medicine
from teachback.worker import RemoteAgent, serve


@pytest.fixture
def running():
    network_identity, agent = Identity(), Agent("Bela", "read back", OfflineModel())
    server = serve(agent, network_identity.public_key)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield network_identity, f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


JOB = {"task": "task-1", "action": "read back", "inputs": {"text": "Take 1 tablet once a day for 5 days after food."}}


def test_agent_answers_the_network(running):
    identity, url = running
    assert RemoteAgent("Bela", url, identity).do(JOB)["content"]["days"] == 5


def test_agent_refuses_jobs_from_strangers(running):
    _, url = running
    with pytest.raises(urllib.error.HTTPError, match="403"):
        RemoteAgent("Bela", url, Identity()).do(JOB)


def test_a_job_for_one_agent_cannot_be_sent_to_another(running):
    identity, url = running
    with pytest.raises(urllib.error.HTTPError, match="403"):
        RemoteAgent("Divya", url, identity).do(JOB)


@pytest.mark.parametrize("body", [b"", b"not json", b"[]", b'{"job": 5, "signature": 5}'])
def test_agent_survives_nonsense(running, body):
    identity, url = running
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(urllib.request.Request(url, body), timeout=5)
    assert RemoteAgent("Bela", url, identity).do(JOB)


def test_a_killed_process_is_replaced_and_all_processes_end():
    network, workers, processes = launch(offline=True)
    try:
        next(p for p in processes if p.name == "Arjun").process.kill()
        result = explain_medicine(network, workers, NOTE)
        assert result.status == "ready for approval"
        assert not json.dumps([vars(e) for e in network.log]).count('"agent": "Arjun", "action": "explain"')
    finally:
        for process in processes:
            process.close()
    deadline = time.time() + 10
    while any(p.process.poll() is None for p in processes) and time.time() < deadline:
        time.sleep(0.1)
    assert all(p.process.poll() is not None for p in processes)
