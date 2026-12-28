"""Can agents that run on different companies' models work together? python -m experiments.mixed_team

Set three variables for each role (EXPLAIN, CHECK, READ), for example EXPLAIN_URL, EXPLAIN_MODEL and EXPLAIN_KEY. A role without them uses the
model on this computer. Set EXPLAIN_GAP to wait that many seconds between requests, because free plans have limits.
"""
import json
import os
import sys
import threading
import time

from experiments.run import HERE, h3
from teachback.model import ChatModel

ROLES = {"explain": "EXPLAIN", "check": "CHECK", "read back": "READ"}


class PacedModel(ChatModel):
    def __init__(self, role: str):
        self._gap, self._lock, self.requests = float(os.environ.get(f"{role}_GAP", 0)), threading.Lock(), 0
        super().__init__(*(os.environ.get(f"{role}_{part}") for part in ("URL", "MODEL", "KEY")), timeout=120)
        if "openrouter" in self.url and not self.name.endswith(":free"):
            sys.exit("On OpenRouter this experiment only uses free models")

    def _call(self, path, body=None):
        with self._lock:
            time.sleep(self._gap)
            self.requests += 1
        if body and "openrouter" in self.url:
            body = {**body, "provider": {"max_price": {"prompt": 0, "completion": 0}, "require_parameters": True}, "reasoning": {"effort": "low"}}
        return super()._call(path, body)


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    models = {skill: PacedModel(role) for skill, role in ROLES.items()}
    rows = json.loads((HERE / "notes_desk4.json").read_text("utf-8"))
    start = time.time()
    details, summary = h3(models, rows)
    record = {"experiment": "mixed team", "models": {skill: m.name for skill, m in models.items()},
              "requests": {skill: m.requests for skill, m in models.items()}, "summary": summary,
              "seconds": round(time.time() - start), "details": details}
    (HERE / "results" / "mixed_team.json").write_text(json.dumps(record, indent=1, ensure_ascii=False), "utf-8")
    print({k: v for k, v in record.items() if k != "details"})
    for d in details:
        if d["unsafe"] or d["blamed"] or (not d["approved"] and not d["should_ask_person"]):
            print("  ", json.dumps(d, ensure_ascii=False)[:500])


if __name__ == "__main__":
    main()
