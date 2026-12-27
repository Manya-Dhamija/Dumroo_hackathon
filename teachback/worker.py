"""One agent running as its own process, so its private key never leaves it.

    python -m teachback.worker NAME SKILL NETWORK_KEY [--offline]

It prints its public key and address, then waits for jobs. It accepts only jobs signed by the network; otherwise
any program on this computer could ask an honest agent to sign something for it.
"""
import http.client
import json
import os
import subprocess
import sys
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from teachback.agents import Agent
from teachback.identity import Identity, verify
from teachback.model import choose_model

MAX_BYTES = 20_000


def serve(agent: Agent, network_key: str) -> ThreadingHTTPServer:
    one_at_a_time = threading.Lock()  # keeps message numbers in order

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            try:
                request = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), MAX_BYTES)))
                job, signature = request["job"], request["signature"]
                if job["to"] != agent.name or not verify(network_key, job, signature):
                    return self._answer(403, {"error": "this job was not sent by the network"})
                with one_at_a_time:
                    self._answer(200, agent.do(job))
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                self._answer(400, {"error": f"bad job: {type(error).__name__}"})
            except OSError:
                self._answer(503, {"error": "the AI model did not answer"})

        def _answer(self, status: int, body: dict):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass  # the network keeps the log that matters

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


class RemoteAgent:
    """The network's side of the connection to one agent process."""

    def __init__(self, name: str, url: str, network_identity: Identity, timeout: int = 120):
        self.name, self.url, self.timeout, self._identity = name, url, timeout, network_identity

    def do(self, job: dict) -> dict:
        job = {**job, "to": self.name}
        body = json.dumps({"job": job, "signature": self._identity.sign(job)}).encode()
        request = urllib.request.Request(self.url, body, {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return json.loads(response.read(MAX_BYTES))
        except (ValueError, http.client.HTTPException) as error:
            raise OSError("unreadable answer") from error


class AgentProcess:
    """Starts an agent and stops it when this program ends, however it ends."""

    def __init__(self, name: str, skill: str, network_identity: Identity, offline: bool):
        command = [sys.executable, "-m", "teachback.worker", name, skill, network_identity.public_key]
        self.process = subprocess.Popen(command + ["--offline"] * offline, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.name, self.skill, self._network_identity = name, skill, network_identity

    def ready(self) -> tuple[str, RemoteAgent]:
        """Wait for the agent to start. Returns its public key and a way to reach it."""
        hello = json.loads(self.process.stdout.readline())
        return hello["key"], RemoteAgent(self.name, hello["url"], self._network_identity)

    def close(self) -> None:
        self.process.stdin.close()  # the agent exits when this pipe closes


def main():
    name, skill, network_key = sys.argv[1:4]
    agent = Agent(name, skill, choose_model("--offline" in sys.argv))
    server = serve(agent, network_key)
    print(json.dumps({"key": agent.identity.public_key, "url": f"http://127.0.0.1:{server.server_port}"}), flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.read()  # returns when the program that started this agent goes away
    os._exit(0)


if __name__ == "__main__":
    main()
