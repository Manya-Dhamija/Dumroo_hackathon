"""The language model behind the agents: any service that speaks the OpenAI chat format, or a scripted stand-in.

Settings come from the environment, so no key is ever written in a file:
    TEACHBACK_URL    default http://127.0.0.1:8123/v1, a llama.cpp server on this computer
    TEACHBACK_MODEL  the model's name, needed for hosted services
    TEACHBACK_KEY    the API key, needed for hosted services
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from typing import Protocol

from teachback.medicine import pattern_answers

READ_PROMPT = """Read these medicine instructions:
{text}

Say what you would do, using only the instructions:
- amount: how many tablets, capsules, ml or drops are taken each time. This is NOT the strength in mg.
- times_per_day: how many times a day
- days: for how long in total
- food: before food (or on an empty stomach), or after food
Keep each answer to a few words. If something is not in the instructions, write "not stated"."""

EXPLAIN_PROMPT = """Explain this medicine to a grandparent in 4 very short, friendly sentences: first how many {units} \
to take each time, then how many times a day, then for how long, then {food} food. \
Use the exact numbers. Use only plain words. Do not add any advice, greeting or information that is not in the note.

{note}"""

_UNITS = {"tablet": "tablets", "capsule": "capsules", "ml": "ml", "drop": "drops", "puff": "puffs"}

FEEDBACK = """

Your last version was: "{previous}"
It was rejected: {unclear}. Write a new version that fixes this."""


def explain_prompt(note: str) -> str:
    """Ask only about what the note mentions. Shown every option, the 1.5B model wrote "2 tablets" for a syrup."""
    words = note.lower()
    units = [name for unit, name in _UNITS.items() if re.search(rf"\b{unit}s?\b", words)]
    food = re.findall(r"(?:\d+ minutes )?\b(?:before|after)\b", words)
    return EXPLAIN_PROMPT.format(note=note, units=units[0] if len(units) == 1 else "tablets, capsules, ml or drops",
                                 food=food[0] if len(food) == 1 else "before or after")


class Model(Protocol):
    name: str

    def explain(self, note: str, previous: str = "", unclear: tuple[str, ...] = ()) -> str: ...

    def read(self, text: str) -> dict[str, str]: ...


class ChatModel:
    def __init__(self, url: str | None = None, name: str | None = None, key: str | None = None, timeout: int = 60):
        self.url = (url or os.environ.get("TEACHBACK_URL") or "http://127.0.0.1:8123/v1").rstrip("/")
        self._key, self.timeout = key or os.environ.get("TEACHBACK_KEY"), timeout
        self.name = name or os.environ.get("TEACHBACK_MODEL") or self._call("/models")["data"][0]["id"].replace("\\", "/").split("/")[-1]

    def explain(self, note, previous="", unclear=()):
        prompt = explain_prompt(note)
        if unclear:
            prompt += FEEDBACK.format(previous=previous, unclear=", ".join(unclear))
        return self.ask(prompt, ("easy_version",), 0.5 if unclear else 0.0)["easy_version"].strip()

    def read(self, text):
        return self.ask(READ_PROMPT.format(text=text), ("amount", "times_per_day", "days", "food"))

    def ask(self, prompt: str, keys: tuple[str, ...], temperature: float = 0.0) -> dict[str, str]:
        """Ask for a JSON object with the given text fields; a cut-off reply is retried, then left blank."""
        schema = {"type": "object", "properties": {k: {"type": "string"} for k in keys}, "required": list(keys),
                  "additionalProperties": False}
        for attempt_temperature in (temperature, 0.6):
            body = {"model": self.name, "messages": [{"role": "user", "content": prompt}], "temperature": attempt_temperature,
                    "max_tokens": 1200 if self._key else 220,  # hosted models may think first
                    "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}}}
            if not self._key:
                body["chat_template_kwargs"] = {"enable_thinking": False}
            reply = self._call("/chat/completions", body)["choices"][0]["message"]["content"] or ""
            try:
                answers = json.loads(reply)
                return {k: str(answers[k]) for k in keys}
            except (ValueError, KeyError, TypeError):
                continue
        return dict.fromkeys(keys, "")

    def _call(self, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode() if body else None
        headers = {"Content-Type": "application/json", "User-Agent": "teachback/1.0"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        for wait in (2, 8, 20, None):
            try:
                with urllib.request.urlopen(urllib.request.Request(self.url + path, data, headers), timeout=self.timeout) as response:
                    return json.load(response)
            except urllib.error.HTTPError as error:
                if error.code != 429 or wait is None:  # 429 means "too many requests": free plans need patience
                    raise
                asked = error.headers.get("Retry-After") or ""
                time.sleep(min(60, max(wait, int(asked) + 1 if asked.isdigit() else 0)))


class OfflineModel:
    """A scripted stand-in so tests and judges can run everything without a model. It is not AI."""
    name = "offline (scripted, no AI)"

    def explain(self, note, previous="", unclear=()):
        a = self.read(note)
        food = "on an empty stomach" if a["food"] == "empty stomach" else a["food"]
        return (f"Take {a['amount']} each time. Take it {a['times_per_day']} a day. "
                f"Keep taking it for {a['days']}. Take it {food}."
                + "".join(f" This is for the {who}." for who in ("child", "baby") if who in note.lower()))

    def read(self, text):
        return pattern_answers(text)


def choose_model(offline: bool) -> Model:
    return OfflineModel() if offline else ChatModel()
