"""What the dashboard needs to draw the network: who is in it, and who chose whom. It reads the log and changes nothing."""
from collections import Counter

from teachback.network import FRONT_DESK, MIN_REPUTATION, Network


def picture(network: Network) -> dict:
    choices = [(e.task, e.agent, e.content.get("partner")) for e in list(network.log) if e.action == "choose partner"]
    choices = [c for c in choices if c[2] in network.profiles]  # an agent may sign the name of someone who does not exist
    latest = choices[-1][0] if choices else None
    now = {(seeker, partner) for task, seeker, partner in choices if task == latest}
    jobs = Counter((seeker, partner) for _, seeker, partner in choices)
    return {
        "desk": FRONT_DESK,
        "agents": [{"name": p.name, "skill": p.skill, "reputation": p.reputation, "stopped": p.stopped,
                    "shut_out": p.reputation < MIN_REPUTATION} for p in list(network.profiles.values())],
        "links": [{"from": seeker, "to": partner, "jobs": count, "latest": (seeker, partner) in now}
                  for (seeker, partner), count in jobs.items()],
    }
