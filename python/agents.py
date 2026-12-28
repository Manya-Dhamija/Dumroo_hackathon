"""The agents. Each holds its own private key and knows nothing about the network's insides.

An agent receives a job and returns a signed message. It can run in this program (tests) or as a separate process
(worker.py); either way, a signed message is the only thing it can hand back.
"""
from teachback.identity import Identity
from teachback.intake import split_note
from teachback.medicine import Dose, parse_dose, without_strengths
from teachback.model import Model
from teachback.safety import unsafe_changes
from teachback.shorthand import expand

NEXT_SKILL = {"explain": "check", "check": "read back"}  # who each agent needs to find


class Agent:
    def __init__(self, name: str, skill: str, model: Model):
        self.name, self.skill, self.model = name, skill, model
        self.identity = Identity()
        self._sent = 0

    def do(self, job: dict) -> dict:
        """Carry out one job and return the signed result."""
        reason, content = getattr(self, job["action"].replace(" ", "_"))(**job["inputs"])
        self._sent += 1
        message = {"task": job["task"], "agent": self.name, "action": job["action"], "reason": reason,
                   "content": content, "number": self._sent}
        return {**message, "signature": self.identity.sign(message)}

    def find_partner(self) -> tuple[str, dict]:
        skill = NEXT_SKILL[self.skill]
        return f"needs someone who can {skill}", {"skill": skill}

    def choose_partner(self, offered: list[dict]) -> tuple[str, dict]:
        """Choose from the partners the network offers. A fixed rule, not AI: share work, then prefer the best reputation."""
        best = min(offered, key=lambda p: (p["jobs"], -p["reputation"], p["name"]))
        return f"chose {best['name']} from {len(offered)}: fewest jobs so far, then best reputation", {"partner": best["name"]}

    # --- Explainer ---

    def explain(self, note: str, previous: str, fixes: list[str]) -> tuple[str, dict]:
        """Rewrite the dose simply. Warnings are copied word for word, never rewritten by the model."""
        dose, keep = split_note(note)
        for sentence in keep:  # these are added back below; shown its old copies, the model repeats them
            previous = previous.replace(f"{sentence}.", "").strip()
        simple = expand(self.model.explain(without_strengths(dose), previous, tuple(fixes)))
        reason = f"rewrote it to fix: {'; '.join(fixes)}" if fixes else "first simple version"
        return reason, {"easy": " ".join([simple, *(f"{sentence}." for sentence in keep)])}

    # --- Blind Reader ---

    def read_back(self, text: str) -> tuple[str, dict]:
        """Say what it would do. It is never told which texts are traps."""
        return "said what it would do, without seeing the original", vars(parse_dose(self.model.read(text), text))

    def review(self, about: str, tries: int) -> tuple[str, dict]:
        return f"understood {about}'s explanation at the first try", {"about": about}

    # --- Safety Checker ---

    def read_note(self, note: str) -> tuple[str, dict]:
        dose = without_strengths(split_note(note)[0])
        return "read the original", vars(parse_dose(self.model.read(dose), dose))

    def check(self, note: str, easy: str, original: dict, heard: dict) -> tuple[str, dict]:
        """Compare what the note says with what the reader understood. The comparison is code, not opinion."""
        wrong = Dose(**original).differences(Dose(**heard)) + unsafe_changes(note, easy)
        reason = f"problems: {'; '.join(wrong)}" if wrong else "every fact came back unchanged"
        return reason, {"approved": not wrong, "wrong": wrong, "original": original}
