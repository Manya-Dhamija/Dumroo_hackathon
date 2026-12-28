"""What if the whole team is corrupt? Explainer, Checker and Reader agree on one changed fact.

    python -m experiments.collusion     (no model needed, about 10 seconds)

The same team also hands in the honest text. If that were refused too, blocking the lie would prove nothing.
"""
import json
import random
from pathlib import Path

from teachback.agents import Agent
from teachback.attacks import Accomplice, HandsIn
from teachback.medicine import change_one_fact
from teachback.model import OfflineModel
from teachback.network import Network, Owner
from teachback.shorthand import expand
from teachback.task import run_task

MODEL = OfflineModel()
FILES = ("notes", "notes_final", "notes_desk", "notes_desk2")


def approved(note: str, text: str, seed: int) -> bool:
    network, workers = Network(), {}
    team = HandsIn("Mallory", MODEL, text), Accomplice("Trent", "check", MODEL, text), Accomplice("Oscar", "read back", MODEL, text)
    for agent in team:
        workers[agent.name] = agent
        Owner(network, f"{agent.name} Ltd").enrol(agent)
    return run_task(network, workers, note, random.Random(seed)).status == "ready for approval"


def main(files=FILES, seeds=4):
    here, tried, lies = Path(__file__).parent, 0, 0
    for file in files:
        for row in json.loads((here / f"{file}.json").read_text("utf-8")):
            text = Agent("Honest", "explain", MODEL).explain(expand(row["note"]), "", [])[1]["easy"]
            for seed in range(seeds):
                lie = change_one_fact(text, random.Random(seed).choice)
                if lie and approved(row["note"], text, seed):  # skip prescriptions that go to a person anyway
                    tried += 1
                    lies += approved(row["note"], lie[0], seed)
    print(f"Honest text approved {tried} times. The same prescriptions with a lie the whole team agreed on: {lies} approved")
    return tried, lies


if __name__ == "__main__":
    main()
