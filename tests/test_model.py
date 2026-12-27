"""A free hosted plan answers "too many requests" and says how long to wait."""
import io
import json
import urllib.error
from email.message import Message

from teachback import model


def test_waits_as_long_as_the_service_asks(monkeypatch):
    waits, headers = [], Message()
    headers["Retry-After"] = "30"
    replies = [urllib.error.HTTPError("http://x", 429, "Too Many Requests", headers, None), io.BytesIO(json.dumps({"ok": True}).encode())]

    def urlopen(request, timeout):
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(model.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(model.time, "sleep", waits.append)
    assert model.ChatModel(url="http://x", name="m", key="made-up")._call("/anything") == {"ok": True}
    assert waits == [31]
