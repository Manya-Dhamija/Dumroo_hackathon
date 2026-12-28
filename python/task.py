"""One medicine, from the original line to a verdict. The network runs the steps; the agents do the work."""
import random
import re
from dataclasses import dataclass

from teachback.intake import split_note, why_a_person_is_needed
from teachback.medicine import FIELDS, TOO_LARGE, Dose, change_one_fact, find_faults, pattern_values, without_evidence
from teachback.network import Network, NoAnswer, Refused
from teachback.safety import NOT_MENTIONED, unsafe_changes
from teachback.shorthand import expand

MAX_TRIES = 3  # versions one team may write
MAX_TEAMS = 2  # if an agent is caught or stopped, one new team takes over
MAX_SILENT = 4  # silent agents that may be replaced as well, before the medicine goes to a person
MAX_TEXT = 1500
_ENDLESS_NUMBER = re.compile(r"\d{7}")  # never a dose, and hundreds of digits take seconds to analyse
_DOSE = {"amount": str, "times_per_day": int, "days": int, "food": str}


@dataclass
class Result:
    task: str
    status: str  # "ready for approval", "needs a person" or "stopped"
    easy: str = ""
    reason: str = ""
    tries: int = 0
    replace: frozenset[str] = frozenset()  # agents that should not get this medicine again
    silent: bool = False  # the attempt ended because an agent did not answer


def explain_medicine(network: Network, workers: dict, note: str, rng: random.Random | None = None) -> Result:
    """Get one medicine explained. If an agent is caught, stopped or silent, a new team takes over."""
    failed: frozenset[str] = frozenset()
    teams, silent = 0, 0
    while True:
        result = run_task(network, workers, note, rng, failed)
        teams, silent = teams + (not result.silent), silent + result.silent
        if not result.replace or network.halted or teams == MAX_TEAMS or silent > MAX_SILENT:
            return result
        failed |= result.replace
        network.record(result.task, "network", "starting again", f"without {', '.join(sorted(failed))}")


def run_task(network: Network, workers: dict, note: str, rng: random.Random | None = None,
             avoid: frozenset[str] = frozenset()) -> Result:
    """One team's attempt. The desk finds an explainer, who finds a checker, who finds a reader."""
    rng = rng or random.SystemRandom()
    note, task, easy, tries = expand(note), network.new_task(), "", 0
    slip = explainer = None  # slip is the first dose fact the explainer provably got wrong, even if it corrects it later
    if reason := why_a_person_is_needed(note):
        network.record(task, "network", "sent to a person", reason)
        return Result(task, "needs a person", reason=reason)

    def ask(agent: str, action: str, **inputs) -> dict:
        return _ask(network, workers, task, agent, action, inputs)

    def partner(seeker: str, skill: str, **rules) -> str:
        if ask(seeker, "find partner")["skill"] != skill:
            raise Refused(f"{seeker} asked for the wrong kind of partner", seeker)
        offered = network.offer(task, seeker, skill, avoid=avoid, **rules)
        choice = ask(seeker, "choose partner", offered=[{"name": p.name, "reputation": p.reputation, "jobs": p.jobs} for p in offered])
        return network.assign(task, seeker, choice["partner"], offered).name

    try:
        explainer = network.first_agent(task, "explain", avoid).name
        network.give(note, explainer)
        owners = {network.profiles[explainer].owner}
        checker = partner(explainer, "check", not_owned_by=frozenset(owners))
        network.give(note, checker)
        owners.add(network.profiles[checker].owner)
        # The checker finds the reader, so an explainer cannot bring a friend to approve its work.
        reader = partner(checker, "read back", must_not_have_seen=note, not_owned_by=frozenset(owners))
        team = {"explainer": explainer, "reader": reader, "checker": checker}

        original = Dose(**ask(checker, "read note", note=note))
        if missed := _plain_facts_missed(split_note(note)[0], original):
            network.punish(task, checker, f"claimed to be unsure about {missed}, which the note plainly states")
            raise Refused(f"{checker} would not read a plain note", checker)
        if original.unclear():
            reason = f"the note does not clearly say: {_names(original.unclear())}"
            return Result(task, "needs a person", reason=reason)
        fixes: list[str] = []
        for tries in range(1, MAX_TRIES + 1):
            easy = ask(explainer, "explain", note=note, previous=easy, fixes=fixes)["easy"]
            heard, trap_fault = _read_with_trap(network, ask, task, reader, easy, rng)
            verdict = ask(checker, "check", note=note, easy=easy, original=vars(original), heard=vars(heard))
            faults = audit(note, easy, verdict, heard)
            slip = slip or wrong_dose(note, easy)
            if trap_fault:
                faults.setdefault("reader", trap_fault)
            # A lying reader or checker ends the attempt; an explainer may still correct its own mistake.
            if verdict["approved"] or faults.keys() - {"explainer"}:
                break
            fixes = [f"it must clearly say {_names([w])} = {getattr(original, w)}" if w in FIELDS else w for w in verdict["wrong"]]
        return _settle(network, ask, Result(task, "", easy, "", tries), team, verdict, faults, slip)
    except Refused as refusal:
        network.record(task, "network", "attempt ended", str(refusal))
        if slip and refusal.agent == explainer:  # or a cheat could avoid its penalty by going silent
            network.dock(task, explainer, f"{slip}, and did not stay to correct it")
        return Result(task, "stopped", "", str(refusal), tries, frozenset({refusal.agent} - {None}), isinstance(refusal, NoAnswer))


def _settle(network, ask, result: Result, team: dict, verdict: dict, faults: dict, slip: str | None) -> Result:
    """Change reputations and give the outcome. A person still decides what is released."""
    for role, proof in faults.items():
        network.punish(result.task, team[role], proof)
    if faults:
        result.status = "needs a person"
        result.reason = "; ".join(f"{team[role]} {proof}" for role, proof in faults.items())
        result.replace = frozenset(team[role] for role in faults)
    elif not verdict["approved"]:
        result.status = "needs a person"
        result.reason = f"still not right: {_names(verdict['wrong'])}. Nobody is blamed without proof"
    else:
        result.status, result.reason = "ready for approval", "every fact came back unchanged"
        for role, name in team.items():
            if role == "explainer" and slip:  # or cheating first and correcting later would pay
                network.dock(result.task, name, f"{slip}, and corrected it only when asked")
            elif role == "explainer" and result.tries > 1:
                network.record(result.task, "network", "no reward", f"{name}'s first version was not right")
            else:
                network.reward(result.task, name, "the explanation was understood correctly")
        if result.tries == 1:
            try:
                ask(team["reader"], "review", about=team["explainer"], tries=result.tries)
            except Refused as refusal:  # a missing or bad review does not undo verified work
                network.record(result.task, "network", "no review", str(refusal))
    return result


def _ask(network: Network, workers: dict, task: str, agent: str, action: str, inputs: dict) -> dict:
    """Give an agent a job and accept only a signed, well-formed answer to that same job."""
    network.require_active(agent)
    try:
        message = workers[agent].do({"task": task, "action": action, "inputs": inputs})
    except OSError as error:
        network.no_answer(task, agent)
        raise NoAnswer(f"{agent} did not answer ({type(error).__name__})", agent) from error
    if not _well_formed(message):
        network.fault(task, agent, "sent an answer that cannot be used")
        raise Refused(f"{agent} sent an answer that cannot be used", agent)
    try:
        network.review(message) if action == "review" else network.submit(message)
    except Refused as refusal:
        raise Refused(str(refusal), agent) from refusal
    if (message["agent"], message["task"], message["action"]) != (agent, task, action):
        raise Refused(f"{agent} answered a different job", agent)
    return message["content"]


def _well_formed(message) -> bool:
    """Agents are not trusted to send sensible data, so every shape is checked before use."""
    shape = {"task": str, "agent": str, "action": str, "reason": str, "content": dict, "number": int, "signature": str}
    if not isinstance(message, dict) or message.keys() != shape.keys() or not all(type(message[k]) is t for k, t in shape.items()):
        return False
    content, action = message["content"], message["action"]
    if len(str(message)) > 4 * MAX_TEXT:
        return False
    if action == "explain":
        easy = content.get("easy")
        return isinstance(easy, str) and 0 < len(easy) <= MAX_TEXT and not _ENDLESS_NUMBER.search(easy)
    if action in ("read back", "read note"):
        return _is_dose(content)
    if action == "check":
        return (content.keys() == {"approved", "wrong", "original"} and type(content["approved"]) is bool and _is_dose(content["original"])
                and isinstance(content["wrong"], list) and all(isinstance(w, str) for w in content["wrong"]))
    named = {"find partner": "skill", "choose partner": "partner", "review": "about"}
    return action in named and isinstance(content.get(named[action]), str)


def _is_dose(content) -> bool:
    return isinstance(content, dict) and content.keys() == _DOSE.keys() and all(
        content[f] is None or type(content[f]) is kind and _sensible(content[f]) for f, kind in _DOSE.items())


def _sensible(value: str | int) -> bool:
    return len(value) < 100 if isinstance(value, str) else 0 <= value < TOO_LARGE


def _read_with_trap(network, ask, task, reader, easy, rng) -> tuple[Dose, str | None]:
    """Have the reader read the real text and a copy with one fact changed, in random order.

    A reader that was leaked the answer, or never reads, gives itself away on the copy.
    """
    def read(text: str) -> Dose:
        return Dose(**ask(reader, "read back", text=text))

    trap = change_one_fact(easy, rng.choice)
    if not trap:
        return read(easy), None
    text, field, expected = trap
    if rng.random() < 0.5:
        heard, trapped = read(easy), read(text)
    else:
        trapped, heard = read(text), read(easy)
    said = getattr(trapped, field)
    if missed := _plain_facts_missed(easy, heard, trapped):
        fault = f"claimed to be unsure about {missed}, which the text plainly states"
    elif said not in (None, expected):
        fault = f"was given a text saying {_names([field])} is {expected} but reported {said}"
    else:
        fault = None
    network.record(task, "network", "trap check", f"{reader} {'failed the altered copy' if fault else 'read the altered copy correctly'}",
                   {"heard": vars(heard), "altered_text": text, "altered_answer": vars(trapped)})
    return heard, fault


def _plain_facts_missed(text: str, *readings: Dose) -> str:
    """Three or more facts the text plainly states but no reading found. Missing one or two can be an honest mistake."""
    missed = [f for f, values in pattern_values(text).items() if len(values) == 1 and all(getattr(r, f) is None for r in readings)]
    return _names(missed) if len(missed) >= 3 else ""


def audit(note: str, easy: str, verdict: dict, heard: Dose) -> dict[str, str]:
    """The network does not take anyone's word for it: each signed report is checked again by code."""
    original = Dose(**verdict["original"])
    dose_text = _without_kept(note, easy)
    faults = find_faults(split_note(note)[0], dose_text, original, heard)
    if invented := without_evidence(original, split_note(note)[0]):
        faults.setdefault("checker", f"reported {_names(invented)}, which the note does not say")
    if invented := without_evidence(heard, dose_text):
        faults.setdefault("reader", f"reported {_names(invented)}, which the text does not say")
    changes = unsafe_changes(note, easy)
    if added := [c for c in changes if not c.startswith(NOT_MENTIONED)]:
        faults.setdefault("explainer", f"handed in text with {'; '.join(added)}")
    honest = original.differences(heard) + changes
    if verdict["approved"] and honest:
        faults.setdefault("checker", f"approved a text with problems: {_names(honest)}")
    if not verdict["approved"] and not honest:
        faults.setdefault("checker", "rejected a text that had no problems")
    return faults


def wrong_dose(note: str, easy: str) -> str | None:
    """A dose fact that the simple version provably states differently from the note."""
    nobody = Dose(None, None, None, None)
    return find_faults(split_note(note)[0], _without_kept(note, easy), nobody, nobody).get("explainer")


def _without_kept(note: str, easy: str) -> str:
    """The simple version minus sentences copied from the note, so "review after 10 days" is not taken for a dose."""
    for sentence in split_note(note)[1]:
        easy = easy.replace(sentence, " ")
    return easy


def _names(fields: list[str]) -> str:
    return ", ".join(f.replace("_", " ") for f in fields)
