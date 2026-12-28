"""Explain one prescription in the terminal and print what every agent did: python -m teachback.demo [--offline]"""
import sys

from teachback.agents import Agent
from teachback.card import Card, Item, fill_card, split_prescription
from teachback.identity import Identity
from teachback.model import Model, choose_model
from teachback.network import Network, Owner
from teachback.worker import AgentProcess

NOTE = "Ibuprofen 400 mg. Two tablets twice daily after food for 5 days. Stop if stomach pain occurs. Review after 10 days."
PRESCRIPTION = """1. Tab. Pan 40 mg 1-0-0 x 5 days before food
2. Cap. Mox 500 1-1-1 x 7 days after food. Complete the course.
3. Syp. Ascoril 5 ml TDS x 5 days after food. Shake well.
4. Tab. Dolo 650 SOS for fever"""

# name, skill, owner. Three work on each medicine; the others give discovery a real choice and take over when needed.
ROSTER = (("Asha", "explain", "City Clinic"), ("Arjun", "explain", "Village Health"),
          ("Chetan", "check", "SafeMeds Lab"), ("Charu", "check", "District Pharmacy"),
          ("Bela", "read back", "Reader Co-op"), ("Divya", "read back", "Open Readers"),
          ("Bharat", "read back", "City Clinic"))  # shares an owner with Asha, so never reads her work


def build(model: Model | dict[str, Model]) -> tuple[Network, dict[str, Agent]]:
    """The whole network inside this program, for tests and attacks. Give one model, or one for each skill."""
    return build_with_owners(model)[:2]


def build_with_owners(model: Model | dict[str, Model]) -> tuple[Network, dict[str, Agent], dict[str, Owner]]:
    """The same, and the owners as well, who hold the keys that vouch for the agents."""
    network, workers = Network(), {}
    owners = {owner: Owner(network, owner) for owner in dict.fromkeys(owner for _, _, owner in ROSTER)}
    for name, skill, owner in ROSTER:
        workers[name] = Agent(name, skill, model[skill] if isinstance(model, dict) else model)
        owners[owner].enrol(workers[name])
    return network, workers, owners


def launch(offline: bool, identity: Identity | None = None) -> tuple[Network, dict, list[AgentProcess]]:
    """The same network with every agent as its own process, holding a private key nobody else ever sees."""
    network, workers = Network(identity), {}
    owners = {owner: Owner(network, owner) for owner in dict.fromkeys(owner for _, _, owner in ROSTER)}
    processes = [AgentProcess(name, skill, network.identity, offline) for name, skill, _ in ROSTER]
    for process, (name, skill, owner) in zip(processes, ROSTER):
        key, workers[name] = process.ready()
        owners[owner].enrol_remote(name, skill, key)
    return network, workers, processes


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows terminals may not print every letter
    offline = "--offline" in sys.argv
    print(f"Model: {choose_model(offline).name}\nPrescription:\n{PRESCRIPTION}\n")
    network, workers, processes = launch(offline)
    card = fill_card(Card([Item(line) for line in split_prescription(PRESCRIPTION)]), network, workers)
    for e in network.log:
        print(f"{e.number:>3} {e.agent:<10} {e.action:<14} {e.reason}")
        for name, why in e.content.get("candidates", {}).items():
            print(f"       - {name}: {why}")
        if "easy" in e.content:
            print(f'       "{e.content["easy"]}"')
    print("\nMEDICINE CARD (waiting for a person to approve)")
    for item in card.items:
        print(f"\n  {item.name}\n    " + (item.result.easy if item.verified else f"ASK THE PHARMACIST: {item.result.reason}"))
    for process in processes:
        process.close()


if __name__ == "__main__":
    main()
