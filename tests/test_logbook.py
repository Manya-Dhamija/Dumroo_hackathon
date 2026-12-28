import copy
import json

import pytest

from teachback.demo import NOTE, build
from teachback.logbook import export, problems
from teachback.model import OfflineModel
from teachback.task import explain_medicine


@pytest.fixture
def record():
    network, workers = build(OfflineModel())
    explain_medicine(network, workers, NOTE)
    network.stop("Asha", "You")
    return json.loads(json.dumps(export(network)))  # as it comes back from a file


def test_an_untouched_record_passes(record):
    assert problems(record) == [] and sum(bool(e["signature"]) for e in record["entries"]) >= 7


def test_every_kind_of_edit_is_noticed(record):
    for position in range(len(record["entries"])):
        for edit in ("change", "remove"):
            changed = copy.deepcopy(record)
            if edit == "change":
                changed["entries"][position]["reason"] += "!"
            else:
                del changed["entries"][position]
            assert problems(changed)


def test_the_network_cannot_invent_what_an_agent_said():
    network, workers = build(OfflineModel())
    explain_medicine(network, workers, NOTE)
    event = next(e for e in network.log if e.action == "check")
    event.content = {**event.content, "approved": False}
    assert any(event.agent in p for p in problems(export(network)))  # even though the network signs the altered file
