"""Signed identities. An agent's name is only a label; its key is what proves who it is."""
import json
from dataclasses import dataclass, field

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey


def _bytes(content: dict) -> bytes:
    return json.dumps(content, sort_keys=True, ensure_ascii=False).encode()


@dataclass
class Identity:
    _key: Ed25519PrivateKey = field(default_factory=Ed25519PrivateKey.generate, repr=False)

    @property
    def public_key(self) -> str:
        return self._key.public_key().public_bytes_raw().hex()

    def sign(self, content: dict) -> str:
        return self._key.sign(_bytes(content)).hex()


def verify(public_key: str, content: dict, signature: str) -> bool:
    try:
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key)).verify(bytes.fromhex(signature), _bytes(content))
        return True
    except (InvalidSignature, ValueError):
        return False
