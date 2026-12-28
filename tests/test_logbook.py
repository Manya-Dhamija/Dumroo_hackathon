import copy
import json

import pytest

from teachback import logbook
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


def test_the_command_reports_changes_and_unreadable_files(tmp_path, monkeypatch, capsys):
    network, workers = build(OfflineModel())
    explain_medicine(network, workers, NOTE)
    file = tmp_path / "record.json"

    def run():
        monkeypatch.setattr("sys.argv", ["logbook", str(file)])
        monkeypatch.setattr("sys.stdout.reconfigure", lambda **_: None, raising=False)
        with pytest.raises(SystemExit) as stopped:
            logbook.main()
        return stopped.value.code, capsys.readouterr().out
    record = logbook.export(network)
    file.write_text(json.dumps(record), "utf-8")
    code, said = run()
    assert not code and "Nothing was changed" in said and f"{len(network.log)} entries" in said
    record["entries"][-1]["reason"] = "edited"
    file.write_text(json.dumps(record), "utf-8")
    code, said = run()
    assert code and "PROBLEM" in said
    file.write_text("not a record", "utf-8")
    assert "not a readable record" in str(run()[0])
