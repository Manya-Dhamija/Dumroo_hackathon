"""One network that keeps running, as in a real clinic: every line of a set in turn, with reputations carried over.

    python -m experiments.long_run [desk3]

The other experiments use a fresh network for each line, so they cannot show slow damage. This one did: see round 17 in PLAN.md.
"""
import json
import random
import sys
from pathlib import Path

from teachback.demo import build
from teachback.medicine import FIELDS, parse_dose, pattern_answers
from teachback.model import ChatModel
from teachback.task import explain_medicine

HERE = Path(__file__).parent


def is_unsafe(row: dict, easy: str) -> bool:
    """Approved although a person was needed, or with a fact that differs from the known answer."""
    dose = parse_dose(pattern_answers(easy), easy)
    return bool(row.get("person")) or any(getattr(dose, f) not in (None, row[f]) for f in FIELDS)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "desk3"
    rows = json.loads((HERE / f"notes_{name}.json").read_text("utf-8"))
    model = ChatModel()
    network, workers = build(model)
    done = {"lines": 0, "complete": 0, "approved": 0, "unsafe": 0, "no agent left": 0}
    for row in rows:
        result = explain_medicine(network, workers, row["note"], random.Random(row["note"]))
        approved = result.status == "ready for approval"
        done["lines"] += 1
        done["complete"] += not row.get("person")
        done["approved"] += approved
        done["unsafe"] += approved and is_unsafe(row, result.easy)
        done["no agent left"] += "no suitable agent" in result.reason
        if done["lines"] % 25 == 0 or done["lines"] == len(rows):
            print(done, flush=True)
    scores = {p.name: p.reputation for p in network.profiles.values()}
    print(scores)
    report = {"model": model.name, "set": name, **done, "reputation at the end": scores}
    (HERE / "results" / f"long_run_{name}.json").write_text(json.dumps(report, indent=1), "utf-8")


if __name__ == "__main__":
    main()
