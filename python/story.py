"""Turns the log into short beats that the dashboard can replay. It reads the log and changes nothing."""
import re

from teachback.network import FRONT_DESK, MIN_REPUTATION, Network

_RATED = re.compile(r"^(.+) (\d+) -> (\d+): (.*)$", re.S)


def story(network: Network, since: int = 0, until: int | None = None) -> list[dict]:
    """The beats after entry number `since`, up to `until`. Each has who acts, what they say, and everyone's reputation at that moment."""
    log = list(network.log)[:until]
    reputation = _at_the_start(network, log)
    beats, team = [], {}
    for entry in log:
        rated = _RATED.match(entry.reason) if entry.action == "rated" else None
        if rated:
            reputation[rated[1]] = int(rated[3])
        partner = entry.content.get("partner")
        chose = entry.action == "choose partner" and partner in network.profiles
        if chose:
            chain = team.setdefault(entry.task, [])
            if entry.agent == FRONT_DESK:
                chain.clear()  # a new attempt has a new team
            chain.append([entry.agent, partner])
        beat = _beat(entry, rated, beats[-1] if beats else None)
        if beat and entry.number > since:
            beats.append({"number": entry.number, "task": entry.task, **beat, "to": partner if chose else None,
                          "team": list(team.get(entry.task, [])), "reputation": dict(reputation),
                          "out": [name for name, value in reputation.items() if value < MIN_REPUTATION]})
    return beats


def attack_story(network: Network, insiders: set[str]) -> list[dict]:
    """Only what matters in an attack: who came in from outside, then every job from the first one that went wrong."""
    beats = story(network)
    wrong = next((b["task"] for b in beats if b["tone"] == "bad" and b["task"]), None)
    start = next((i for i, b in enumerate(beats) if b["task"] == wrong), 0)
    earlier = {b["task"] for b in beats[:start]} - {None}
    joined = [b for b in beats[:start] if b["kind"] == "joined" and b["agent"] not in insiders]
    shown = [b for b in beats[start:] if b["kind"] != "joined" or b["agent"] not in insiders]
    # After the attack, it is enough to see who was chosen instead and that they succeeded.
    shown = [b for b in shown if b["task"] == wrong or b["kind"] in ("choose partner", "rated", "joined") or not b["task"]]
    shown = _sum_up_second_tries(shown)
    if earlier and shown:
        shown.insert(0, {**beats[start - 1], "kind": "later", "agent": None, "says": None, "to": None, "tone": "",
                         "text": f"{len(earlier)} honest jobs later. Trust has grown."})
    return joined + shown


def _sum_up_second_tries(beats: list[dict]) -> list[dict]:
    """Second and third tries look like the first, so one line stands for all of them."""
    seen, kept, tries = set(), [], {}
    for beat in beats:
        step = (beat["task"], beat["agent"], beat["kind"])
        again = step in seen and beat["kind"] in ("explain", "read back", "trap check", "check")
        seen.add(step)
        if not again:
            kept.append(beat)
        elif beat["kind"] == "explain":
            if step not in tries:
                tries[step] = {**beat, "says": "I tried again", "extra": 0}
                kept.append(tries[step])
            tries[step]["extra"] += 1
            count = tries[step]["extra"]
            tries[step]["text"] = f"Asked to fix it, {beat['agent']} tries {count} more {'time' if count == 1 else 'times'}."
    return kept


def _at_the_start(network: Network, log: list) -> dict[str, int]:
    start = {}
    for entry in log:
        rated = _RATED.match(entry.reason) if entry.action == "rated" else None
        if rated:
            start.setdefault(rated[1], int(rated[2]))
    return {p.name: start.get(p.name, p.reputation) for p in list(network.profiles.values())}


def _beat(entry, rated, last: dict | None) -> dict | None:
    """One entry in plain words, or None if it would only repeat the beat before it."""
    who, content = entry.agent, entry.content

    def beat(text, says=None, tone="", agent=who):
        return {"kind": entry.action, "agent": agent, "says": says, "text": text, "tone": tone}

    if rated:
        name, before, after, why = rated[1], int(rated[2]), int(rated[3]), rated[4]
        if after < before:
            return beat(f"{name} drops from {before} to {after}: {why}.", "Caught!", "bad", name)
        if last and last["kind"] == "rated" and last["task"] == entry.task:
            last["reputation"][name] = after  # the whole team is rewarded in one beat
            return None
        return beat("Understood correctly, so the whole team earns trust.", None, "good", None)
    match entry.action:
        case "joined":
            return beat(f"{who} joins the network, {entry.reason}.", "Hello!")
        case "choose partner":
            partner = content.get("partner")
            chooser = "The front desk" if who == FRONT_DESK else who
            usual = re.fullmatch(r"chose .+ from (\d+): fewest jobs so far, then best reputation", entry.reason)
            if usual:
                why = f"of {usual[1]} trusted agents, the one with the least work so far" if int(usual[1]) > 1 else "the only one the network offered"
                return beat(f"{chooser} picks {partner}: {why}.", f"I choose {partner}")
            return beat(f"{chooser} {entry.reason}.", f"I choose {partner}")
        case "read note":
            return beat(f"{who} reads the prescription.", _facts(content))
        case "explain":
            return beat(f"{who} writes: “{content.get('easy', '')}”", "Here it is in simple words")
        case "read back":
            if last and last["kind"] == "read back" and last["task"] == entry.task:
                return None  # the reader is given two texts, and one of them is a trap
            return beat(f"{who} sees only the simple version, never the prescription.", "Reading it blind…")
        case "trap check":
            reader = last["agent"] if last else None
            trap = "It failed a trick question" if "failed" in entry.reason else "It also passed a trick question"
            return beat(f"{reader} says what it would do. {trap}.", _facts(content.get("heard", {})), "", reader)
        case "check":
            approved = content.get("approved")
            found = "everything matches" if approved else entry.reason
            return beat(f"{who} compares that with the prescription and reports: {found}.", "They match" if approved else "They do not match")
        case "refused":
            return beat(f"Refused: {entry.reason}.", None, "bad", None)
        case "no partner found":
            return beat(f"There is {entry.reason}, so a person must take over.", None, "ask", None)
        case "no answer":
            return beat(f"{entry.reason}. That is not proof of cheating, so it loses no trust.", None, "", None)
        case "starting again":
            return beat(f"A new team starts again, {entry.reason}.", None, "", None)
        case "replaced its key":
            return beat(f"{who} gets a new key, {entry.reason}.", "New key", "good")
        case "gave a second chance":
            return beat(f"A person gives a second chance: {entry.reason}.", None, "", None)
        case "stopped agent":
            if who == "network":
                return beat(f"The network stops {entry.reason}.", None, "bad", None)
            return beat(f"A person stops {entry.reason}.", None, "", None)
        case "sent to a person":
            return beat(f"Left for the pharmacist: {entry.reason}.", None, "ask", None)
    return None


def _facts(facts: dict) -> str:
    amount, times, days = facts.get("amount"), facts.get("times_per_day"), facts.get("days")
    if amount and not amount.endswith("ml") and not amount.startswith("1 "):
        amount += "s"
    return f"{amount or '?'}, {times or '?'}× a day, {days or '?'} days"
