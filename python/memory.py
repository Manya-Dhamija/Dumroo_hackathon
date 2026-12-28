"""Keep scores between restarts, in a signed file, when the dashboard is started with --keep.

Without this, a caught agent could wipe its record by waiting for a restart. The file is signed with the network's key,
so an edited one is refused. Limit: whoever can read this folder can also read the key, or put an old copy back.
"""
import json
import os
import threading
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from teachback.identity import Identity, verify
from teachback.network import Network

_KEPT = ("owner", "skill", "reputation", "stopped", "jobs", "unanswered", "rests_until")


class Memory:
    def __init__(self, folder: Path):
        folder.mkdir(parents=True, exist_ok=True)
        self._scores, key = folder / "scores.json", folder / "network.key"
        if not key.exists():
            if self._scores.exists():
                raise ValueError(f"{self._scores} exists, but the key that signed it is missing")
            key.write_bytes(Ed25519PrivateKey.generate().private_bytes_raw())
        self.identity = Identity(Ed25519PrivateKey.from_private_bytes(key.read_bytes()))
        self._one_at_a_time = threading.Lock()  # a person may press Stop while a card is being saved
        self._agents: dict[str, dict] = {}  # also agents that are not here now, so leaving does not wipe a record

    def restore(self, network: Network) -> int:
        """Give returning agents their old scores. Returns how many came back; raises ValueError if the file was changed."""
        if not self._scores.exists():
            return 0
        saved = json.loads(self._scores.read_text("utf-8"))
        if not isinstance(saved, dict) or not verify(self.identity.public_key, saved.get("scores"), str(saved.get("signature"))):
            raise ValueError(f"{self._scores} was changed by someone else, so it was not used")
        self._agents = saved["scores"]["agents"]
        back = 0
        for name, old in self._agents.items():
            profile = network.profiles.get(name)
            if profile and (profile.owner, profile.skill) == (old["owner"], old["skill"]):
                for field in _KEPT:
                    setattr(profile, field, old[field])
                back += 1
        network.resume_history(saved["scores"]["history"])
        network.record(None, "network", "remembered scores", f"{back} agents, after {saved['scores']['history']['jobs']} jobs")
        return back

    def save(self, network: Network) -> None:
        with self._one_at_a_time:
            self._agents |= {p.name: {field: getattr(p, field) for field in _KEPT} for p in list(network.profiles.values())}
            scores = {"agents": self._agents, "history": network.history()}
            draft = self._scores.with_suffix(".new")  # written in full first, so a crash cannot leave half a file
            draft.write_text(json.dumps({"scores": scores, "signature": self.identity.sign(scores)}, indent=1), "utf-8")
            os.replace(draft, self._scores)
