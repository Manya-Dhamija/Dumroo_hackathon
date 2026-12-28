"""The full record of what the agents did, in a file that anyone can check later.

    python -m teachback.logbook record.json

Each agent signed its own messages, so not even the network can invent one. The network signs the whole file, so
nobody else can edit, add or remove an entry without being noticed.
"""
import json
import sys
from pathlib import Path

from teachback.identity import verify
from teachback.network import Network


def export(network: Network) -> dict:
    record = {"network_key": network.identity.public_key,
              "agent_keys": {p.name: [p.public_key, *p.old_keys] for p in network.profiles.values()},
              "entries": [dict(vars(event)) for event in list(network.log)]}
    return {**record, "signature": network.identity.sign(record)}


def problems(record: dict) -> list[str]:
    """Everything wrong with a record. An empty list means it is exactly what the agents and the network signed."""
    unsigned = {k: v for k, v in record.items() if k != "signature"}
    found = [] if verify(record["network_key"], unsigned, record["signature"]) else ["the file was changed after the network signed it"]
    for entry in record["entries"]:
        if not entry["signature"]:
            continue  # written by the network or a person, so covered by the signature on the whole file
        message = {k: entry[k] for k in ("task", "agent", "action", "reason", "content")} | {"number": entry["message_number"]}
        if not any(verify(key, message, entry["signature"]) for key in record["agent_keys"].get(entry["agent"], [])):
            found.append(f"entry {entry['number']}: {entry['agent']} did not sign this '{entry['action']}'")
    return found


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m teachback.logbook record.json")
    try:
        record = json.loads(Path(sys.argv[1]).read_text("utf-8"))
        found = problems(record)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        sys.exit(f"This is not a readable record ({type(error).__name__})")
    signed = sum(bool(e["signature"]) for e in record["entries"])
    print(f"{len(record['entries'])} entries, {signed} signed by agents. Network key: {record['network_key'][:12]}")
    print("\n".join(f"PROBLEM: {problem}" for problem in found) or "Nothing was changed. If the key matches the one on the dashboard, it came from that network.")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
