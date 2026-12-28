"""The network: who is registered, who may do what, who has seen what, and a signed record of every action."""
import re
from dataclasses import dataclass, field

from teachback.identity import Identity, verify

START_REPUTATION = 50
MIN_REPUTATION = 30  # below this, an agent is shut out
SHUT_OUT_FOR = 10  # jobs; after that it may be given trial jobs, and must earn its way back
GAIN = 5  # halves each time the same partners succeed again, so repeating easy work stops paying
MIN_LOSS = 20  # a proven fault costs this or half of the reputation, whichever is more
OWNER_SHARE = 10  # what a proven fault costs the owner's other agents
REVIEW_GAIN = 1
SHARE_WORK_WITHIN = 10  # agents this close in reputation take turns
TRIAL_EVERY = 5  # one job in this many goes to whoever has worked least, so newcomers can earn trust
REST = 5  # an agent that does not answer is passed over for this many jobs, and longer each time it happens again
# What each skill needs permission for. A reader has no permission to see a note, which is the point of it.
PERMISSIONS = {
    "explain": frozenset({"see the note", "find partner", "choose partner", "explain"}),
    "check": frozenset({"see the note", "find partner", "choose partner", "read note", "check"}),
    "read back": frozenset({"read back", "review"}),
}
FRONT_DESK = "front desk"  # where people hand in work; it belongs to the network, not to an agent


class Refused(Exception):
    """The network would not allow an action. The message says why, and which agent to replace, if any."""

    def __init__(self, reason: str, agent: str | None = None):
        super().__init__(reason)
        self.agent = agent


class NoAnswer(Refused):
    """An agent stayed silent. That is not proof of anything, so it is replaced without blame."""


class Owner:
    """A person or organisation, admitted by a human, that vouches for its agents with its own key."""

    def __init__(self, network: "Network", name: str):
        self.network, self.name, self.identity = network, name, Identity()
        network.admit_owner(name, self.identity.public_key)

    def certify(self, agent: str, skill: str, permissions, public_key: str) -> str:
        return self.identity.sign(_certificate(self.name, agent, skill, permissions, public_key))

    def enrol(self, agent) -> None:
        """Vouch for an agent running in this program and register it."""
        self.enrol_remote(agent.name, agent.skill, agent.identity.public_key)

    def enrol_remote(self, name: str, skill: str, public_key: str) -> None:
        """Vouch for an agent known only by its public key."""
        permissions = PERMISSIONS[skill]
        self.network.join(name, self.name, skill, permissions, public_key, self.certify(name, skill, permissions, public_key))

    def replace_key(self, name: str, public_key: str) -> None:
        """If an agent's key was stolen, vouch for a new one. The old key stops working at once."""
        profile = self.network.profiles[name]
        self.network.replace_key(name, public_key, self.certify(name, profile.skill, profile.permissions, public_key))


def _certificate(owner, agent, skill, permissions, public_key) -> dict:
    return {"owner": owner, "agent": agent, "skill": skill, "permissions": sorted(permissions), "key": public_key}


@dataclass
class Profile:
    name: str
    owner: str
    skill: str
    permissions: frozenset[str]
    public_key: str
    reputation: int = START_REPUTATION
    stopped: bool = False
    jobs: int = 0  # how often it was chosen
    unanswered: int = 0  # how many times in a row it did not answer
    rests_until: int = 0  # the number of the job after which it is offered again
    old_keys: tuple[str, ...] = ()  # replaced, so refused from now on; kept to check what was signed before


@dataclass
class Event:
    number: int
    task: str | None
    agent: str
    action: str
    reason: str
    content: dict = field(default_factory=dict)
    signature: str = ""
    message_number: int | None = None  # the agent's own count, needed to check its signature again


class Network:
    def __init__(self, identity: Identity | None = None):
        self.profiles: dict[str, Profile] = {}
        self.log: list[Event] = []
        self.halted = False
        self.identity = identity or Identity()  # signs jobs, so agents can tell them from requests by strangers
        self._owners: dict[str, str] = {}  # name -> public key
        self._teams: dict[str, set[str]] = {}  # task -> agents working on it
        self._seen: dict[str, set[str]] = {}  # document -> agents that were given it
        self._scored: set[tuple[str, str]] = set()  # (task, agent) pairs already rated
        self._successes: dict[tuple[str, frozenset[str]], int] = {}  # how often an agent succeeded with these partners
        self._praised: set[tuple[str, str]] = set()  # (reviewer, subject), counted once ever
        self._key_since: dict[str, int] = {}  # the log entry at which an agent got a new key
        self._last_number: dict[str, int] = {}  # each agent numbers its messages, so none can be replayed
        self._jobs = 0

    # --- joining and proving identity ---

    def admit_owner(self, name: str, public_key: str) -> None:
        _check_name(name, self._owners)
        self._owners[name] = public_key

    def join(self, name: str, owner: str, skill: str, permissions, public_key: str, certificate: str) -> Profile:
        """Register an agent only if its owner really vouched for it."""
        _check_name(name, self.profiles)
        if owner not in self._owners or not verify(self._owners[owner], _certificate(owner, name, skill, permissions, public_key), certificate):
            self.record(None, "network", "refused", f"{name} claimed to belong to {owner} without proof")
            raise Refused(f"{owner} did not vouch for {name}")
        # A new agent starts no higher than its owner's worst one, so rejoining does not wipe a bad record.
        start = min([START_REPUTATION] + [p.reputation for p in self._agents_of(owner)])
        self.profiles[name] = Profile(name, owner, skill, frozenset(permissions), public_key, start)
        self.record(None, name, "joined", f"vouched for by {owner}")
        return self.profiles[name]

    def replace_key(self, name: str, public_key: str, certificate: str) -> None:
        """Only the agent's owner can do this, by signing for the new key. Reputation stays, or cheats would swap keys to escape theirs."""
        p = self.profiles[name]
        if not verify(self._owners[p.owner], _certificate(p.owner, name, p.skill, p.permissions, public_key), certificate):
            self._refuse(None, f"{p.owner} did not sign the new key for {name}")
        if any(public_key in (other.public_key, *other.old_keys) for other in self.profiles.values()):
            self._refuse(None, f"the new key for {name} was used before")
        p.old_keys, p.public_key = (*p.old_keys, p.public_key), public_key
        self._last_number.pop(name, None)  # the new key starts its own count; messages signed with the old one no longer pass
        self._key_since[name] = self.record(None, name, "replaced its key", f"signed for by {p.owner}; the old key is refused from now on").number

    def new_task(self) -> str:
        self._jobs += 1
        task = f"task-{self._jobs}"
        self._teams[task] = set()
        return task

    def submit(self, message: dict) -> Event:
        """Accept an action only from an active member of the task's team that is allowed to do it and signed it itself."""
        self._authenticate(message)
        agent, task = message["agent"], message["task"]
        if agent not in self._teams.get(task, ()):
            self._refuse(task, f"{agent} is not part of {task}")
        return self._accept(message)

    def _authenticate(self, message: dict) -> None:
        signed = {k: v for k, v in message.items() if k != "signature"}
        task, agent, action, number, signature = (message[k] for k in ("task", "agent", "action", "number", "signature"))
        self.require_active(agent)
        profile = self.profiles[agent]
        if not verify(profile.public_key, signed, signature):
            self.record(task, "network", "refused", f"the signature on '{action}' does not belong to {agent}")
            self._punish_forger(task, agent, signed, signature)
            raise Refused(f"signature check failed: this message is not from {agent}")
        if number <= self._last_number.get(agent, 0):
            self._look_for_a_copied_key(message)
            self._refuse(task, f"replayed message: {agent} already sent number {number}")
        if action not in profile.permissions:
            self._refuse(task, f"{agent} is not allowed to {action}")

    def _look_for_a_copied_key(self, message: dict) -> None:
        """An agent never uses a number twice. Two different messages with one number, both truly signed, mean that two parties hold the key."""
        agent = message["agent"]
        first = next((e for e in reversed(self.log) if e.agent == agent and e.message_number == message["number"]), None)
        if not first or first.signature == message["signature"] or first.number <= self._key_since.get(agent, 0):
            return  # unknown, sent again unchanged, or signed with a key that has been replaced
        self.profiles[agent].stopped = True
        problem = f"two different messages from {agent} have number {message['number']}, so someone else holds its key"
        self.record(message["task"], "network", "stopped agent", f"{agent}: {problem}. Its owner must sign for a new key")
        raise Refused(problem, agent)

    def _refuse(self, task: str | None, problem: str) -> None:
        self.record(task, "network", "refused", problem)
        raise Refused(problem)

    def _accept(self, message: dict) -> Event:
        self._last_number[message["agent"]] = message["number"]
        self.profiles[message["agent"]].unanswered = 0
        return self.record(*(message[k] for k in ("task", "agent", "action", "reason", "content", "signature", "number")))

    # --- documents: the network remembers who has seen what ---

    def give(self, document: str, agent: str) -> None:
        self.require_active(agent)
        if "see the note" not in self.profiles[agent].permissions:
            self._refuse(None, f"{agent} is not allowed to see the note")
        self._seen.setdefault(document, set()).add(agent)

    def has_seen(self, document: str, agent: str) -> bool:
        return agent in self._seen.get(document, set())

    # --- discovery ---

    def offer(self, task: str, seeker: str, skill: str, *, must_not_have_seen: str | None = None,
              not_owned_by: frozenset[str] = frozenset(), avoid: frozenset[str] = frozenset()) -> list[Profile]:
        """The partners an agent may choose from, recording why every candidate is on the list or not."""
        trusted, returning, shut_out, verdicts = [], [], [], {}
        for p in self.profiles.values():
            if p.name == seeker or p.skill != skill:
                continue
            if problem := self._why_not(p, skill, must_not_have_seen, not_owned_by, avoid):
                verdicts[p.name] = problem
            elif p.reputation >= MIN_REPUTATION:
                verdicts[p.name] = f"suitable, reputation {p.reputation}, {p.jobs} jobs so far"
                trusted.append(p)
            elif self._jobs > p.rests_until:
                verdicts[p.name] = f"reputation {p.reputation}, so trial jobs only"
                returning.append(p)
            else:
                verdicts[p.name] = f"reputation too low ({p.reputation}), shut out until job {p.rests_until}"
                shut_out.append(p)
        if awake := [p for p in trusted if self._jobs > p.rests_until]:  # if all are resting, try them anyway
            verdicts |= {p.name: f"did not answer last time, so it rests until job {p.rests_until}" for p in trusted if p not in awake}
            trusted = awake
        if not trusted + returning + shut_out:
            self.record(task, "network", "no partner found", f"no suitable agent to {skill} for {seeker}", {"candidates": verdicts})
            raise Refused(f"no suitable agent to {skill}")
        offered, why = _shortlist(trusted, returning, shut_out)
        names = ", ".join(p.name for p in offered)
        self.record(task, "network", "offered partners", f"{names} to {skill} for {seeker}: {why}", {"candidates": verdicts})
        return offered

    def _why_not(self, p: Profile, skill: str, must_not_have_seen: str | None, not_owned_by, avoid) -> str | None:
        """A rule that keeps this agent off the job, whatever its reputation."""
        if p.stopped:
            return "stopped by a person"
        if p.name in avoid:
            return "failed on this job already"
        if skill not in p.permissions:
            return f"not permitted to {skill}"
        if must_not_have_seen and self.has_seen(must_not_have_seen, p.name):
            return "has seen the original note"
        if p.owner in not_owned_by:
            return f"same owner as another team member ({p.owner})"
        return None

    def assign(self, task: str, seeker: str, name: str, offered: list[Profile]) -> Profile:
        """Add the chosen partner to the team. Choosing anyone who was not offered is an attempt to bring in a friend."""
        partner = next((p for p in offered if p.name == name), None)
        if not partner:
            self.fault(task, seeker, f"chose {name[:30]!r}, who was not offered")
            raise Refused(f"{seeker} chose a partner who was not offered", seeker)
        partner.jobs += 1
        self._teams[task].add(partner.name)
        return partner

    def first_agent(self, task: str, skill: str, avoid: frozenset[str] = frozenset()) -> Profile:
        """The front desk starts a job by giving it to the trusted agent that has worked least."""
        offered = self.offer(task, FRONT_DESK, skill, avoid=avoid)
        chosen = min(offered, key=_least_worked)
        self.record(task, FRONT_DESK, "choose partner", f"chose {chosen.name} from {len(offered)}: fewest jobs so far, then best reputation",
                    {"partner": chosen.name})
        return self.assign(task, FRONT_DESK, chosen.name, offered)

    # --- trust: only the network changes scores, once per agent per finished task ---

    def reward(self, task: str, agent: str, reason: str) -> None:
        if (task, agent) in self._scored:
            return
        self._scored.add((task, agent))
        partners = (agent, frozenset(self._teams[task] - {agent}))
        times = self._successes.get(partners, 0)
        self._successes[partners] = times + 1
        gain = GAIN // 2 ** times
        if self.profiles[agent].reputation < START_REPUTATION:  # good work can always repair trust, but not build it for ever
            gain = max(1, gain)
        self._change_reputation(task, agent, gain, reason)

    def dock(self, task: str, agent: str, proof: str) -> None:
        """A proven mistake that was put right in time costs what one good job earns, and nothing for the owner."""
        if (task, agent) not in self._scored:
            self._scored.add((task, agent))
            self._change_reputation(task, agent, -GAIN, proof)

    def punish(self, task: str, agent: str, proof: str) -> None:
        if (task, agent) in self._scored:
            return
        self._scored.add((task, agent))
        self.fault(task, agent, proof)

    def review(self, message: dict) -> None:
        """Praise counts once ever per pair, between agents of different owners who finished a verified task together."""
        self._authenticate(message)
        task, reviewer, subject = message["task"], message["agent"], message["content"].get("about")
        if subject not in self.profiles:
            self._refuse(task, "review of an unknown agent")
        together = {(task, reviewer), (task, subject)} <= self._scored
        related = self.profiles[reviewer].owner == self.profiles[subject].owner
        if not together or related:
            why = "same owner" if related else "they never finished this task together"
            # Only the reviewer pays. Punishing the subject would let enemies harm it with fake praise.
            self.fault(task, reviewer, f"fake review of {subject}: {why}")
            raise Refused(f"review rejected: {why}")
        self._accept(message)
        if (reviewer, subject) not in self._praised:
            self._praised.add((reviewer, subject))
            self._change_reputation(task, subject, REVIEW_GAIN, f"reviewed by {reviewer}")

    def _punish_forger(self, task: str, victim: str, signed: dict, signature: str) -> None:
        """If the forged message was signed with another member's key, that member did it."""
        for p in list(self.profiles.values()):
            if p.name != victim and verify(p.public_key, signed, signature):
                self.fault(task, p.name, f"signed a message pretending to be {victim}")

    def fault(self, task: str | None, agent: str, proof: str) -> None:
        """Take reputation for something the agent provably did."""
        profile = self.profiles[agent]
        self._change_reputation(task, agent, -max(MIN_LOSS, profile.reputation // 2), proof)
        for sibling in self._agents_of(profile.owner):
            if sibling.name != agent:
                self._change_reputation(task, sibling.name, -OWNER_SHARE, f"same owner as {agent}, which was caught")

    def _change_reputation(self, task: str | None, agent: str, change: int, reason: str) -> None:
        profile = self.profiles[agent]
        before = profile.reputation
        profile.reputation = max(0, min(100, before + change))
        if change < 0 and profile.reputation < MIN_REPUTATION:
            profile.rests_until = self._jobs + SHUT_OUT_FOR
        self.record(task, "network", "rated", f"{agent} {before} -> {profile.reputation}: {reason}")

    def _agents_of(self, owner: str) -> list[Profile]:
        return [p for p in self.profiles.values() if p.owner == owner]

    def no_answer(self, task: str, agent: str) -> None:
        """Silence is not proof of cheating, so it costs no reputation. The agent is only passed over for a while."""
        profile = self.profiles[agent]
        profile.unanswered += 1
        profile.rests_until = self._jobs + REST * profile.unanswered
        self.record(task, "network", "no answer", f"{agent} did not answer, so it rests until job {profile.rests_until}")

    def history(self) -> dict:
        """What must survive a restart besides the profiles, or old partners could earn full rewards again."""
        return {"jobs": self._jobs, "halted": self.halted, "praised": sorted(list(self._praised)),
                "successes": [[agent, sorted(partners), times] for (agent, partners), times in list(self._successes.items())]}

    def resume_history(self, history: dict) -> None:
        self._jobs, self.halted = history["jobs"], history["halted"]
        self._praised = {tuple(pair) for pair in history["praised"]}
        self._successes = {(agent, frozenset(partners)): times for agent, partners, times in history["successes"]}

    # --- human control ---

    def stop(self, agent: str, person: str) -> None:
        self.profiles[agent].stopped = True
        self.record(None, person, "stopped agent", agent)

    def stop_all(self, person: str) -> None:
        self.halted = True
        self.record(None, person, "stopped network", "no agent may act")

    def resume(self, person: str, agent: str | None = None) -> None:
        """Let one agent, or the whole network, act again."""
        if agent:
            self.profiles[agent].stopped = False
        else:
            self.halted = False
        self.record(None, person, "resumed", agent or "network")

    def second_chance(self, agent: str, person: str) -> None:
        """A person may let an agent that lost its reputation work again. It returns with the lowest score that gets work."""
        profile = self.profiles[agent]
        if profile.reputation >= MIN_REPUTATION:
            raise Refused(f"{agent} does not need a second chance")
        profile.reputation, profile.rests_until = MIN_REPUTATION, 0
        self.record(None, person, "gave a second chance", f"{agent} may work again, with reputation {MIN_REPUTATION}")

    def require_active(self, agent: str) -> None:
        if self.halted:
            raise Refused("a person has stopped the network")
        if agent not in self.profiles:
            raise Refused(f"{agent} is not registered")
        if self.profiles[agent].stopped:
            raise Refused(f"a person has stopped {agent}", agent)

    def record(self, task, agent, action, reason, content=None, signature="", message_number=None) -> Event:
        event = Event(len(self.log) + 1, task, agent, action, reason, content or {}, signature, message_number)
        self.log.append(event)
        return event


def _least_worked(profile: Profile) -> tuple:
    return profile.jobs, -profile.reputation, profile.name


def _shortlist(trusted: list[Profile], returning: list[Profile], shut_out: list[Profile]) -> tuple[list[Profile], str]:
    """Who is offered the job, and why. A low score is safe here, because every job is checked however high the score."""
    if not trusted + returning:
        return [min(shut_out, key=lambda p: (p.rests_until, p.name))], "a trial job, because nobody trusted is left"
    if not trusted or sum(p.jobs for p in trusted + returning) % TRIAL_EVERY == TRIAL_EVERY - 1:
        return [min(trusted + returning, key=_least_worked)], "a trial job, for whoever has worked least"
    top = max(p.reputation for p in trusted)
    return [p for p in trusted if p.reputation >= top - SHARE_WORK_WITHIN], "the most trusted"


def _check_name(name: str, taken) -> None:
    """Plain letters only, and unique ignoring case and spacing, so look-alike names cannot join."""
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:[ -][A-Za-z0-9]+)*", name) or len(name) > 30:
        raise Refused(f"{name!r} is not a plain name")
    def plain(n):
        return re.sub(r"[ -]", "", n).lower().translate(str.maketrans("013457", "oleast")).replace("i", "l")
    if plain(name) in {plain(t) for t in taken}:
        raise Refused(f"{name} looks like a name that is already taken")
