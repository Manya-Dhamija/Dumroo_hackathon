"""The dashboard: hand in a prescription, watch the agents, stop them, and decide what the family gets.

python -m teachback.server [--offline] [--keep]   then open http://127.0.0.1:8000
--keep remembers scores after a restart, in the folder .teachback in your home folder.
"""
import sys
import threading
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from teachback.attacks import ATTACKS, be_the_bad_agent
from teachback.card import MAX_MEDICINES, Card, Item, fill_card, split_prescription
from teachback.demo import NOTE, PRESCRIPTION, ROSTER, launch
from teachback.logbook import export
from teachback.memory import Memory
from teachback.model import ChatModel, Model, OfflineModel
from teachback.network import MIN_REPUTATION, Network, Refused
from teachback.picture import picture
from teachback.story import attack_story, story

PERSON = "You"
STATIC = Path(__file__).parent / "static"
LATEST = 80  # entries shown on the dashboard; the full record can be saved


class Prescription(BaseModel):
    text: str = Field(min_length=10, max_length=2000)


class Target(BaseModel):
    agent: str | None = None  # None means the whole network


class Decision(BaseModel):
    release: bool


class Challenge(BaseModel):
    text: str = Field(min_length=1, max_length=600)
    whole_team: bool = False


class Board:
    """One network shared by everyone looking at the dashboard. It makes one card at a time."""

    def __init__(self, network: Network, workers: dict, model: Model, memory: Memory | None = None):
        self.network, self.workers, self.model, self.memory = network, workers, model, memory
        self.lock = threading.Lock()
        self.text, self.card, self.busy, self.problem = PRESCRIPTION, Card(), False, None
        self.began = self.ended = len(network.log)  # the log entries around the current card, for the replay

    def start(self, text: str) -> None:
        lines = split_prescription(text)
        if len(lines) > MAX_MEDICINES:
            raise HTTPException(422, f"Enter at most {MAX_MEDICINES} medicines, one per line")
        if any(len(line) > 300 for line in lines):
            raise HTTPException(422, "Each medicine must be under 300 characters")
        with self.lock:
            if self.busy:
                raise HTTPException(409, "The agents are still working on a card")
            self.text, self.busy, self.problem = text, True, None
            self.began, self.ended = len(self.network.log), None
            self.card = Card([Item(line) for line in lines])
        threading.Thread(target=self._work, args=(self.card,), daemon=True).start()

    def _work(self, card: Card) -> None:
        try:
            fill_card(card, self.network, self.workers)
        except Exception as error:  # never leave the dashboard waiting forever
            self.problem = f"The card could not be finished ({type(error).__name__})"
            raise
        finally:
            self.save()
            self.ended, self.busy = len(self.network.log), False

    def save(self) -> None:
        if self.memory:
            self.memory.save(self.network)

    def decide(self, release: bool) -> None:
        with self.lock:
            if self.busy or not self.card.items or self.card.decision or self.problem:
                raise HTTPException(409, "There is no finished card waiting for a decision")
            if release and not any(item.verified for item in self.card.items):
                raise HTTPException(409, "Nothing on this card was verified, so it cannot be released")
            self.card.decision = "released" if release else "rejected"
            self.network.record(None, PERSON, f"{self.card.decision} the card", "decided by a person")

    def undo(self) -> None:
        """A wrong click must not be final. Both the decision and the undo stay in the log."""
        with self.lock:
            if self.busy or not self.card.decision:
                raise HTTPException(409, "There is no decision to undo")
            self.network.record(None, PERSON, "took back a decision", f"the card had been {self.card.decision}")
            self.card.decision = None

    def state(self) -> dict:
        log = list(self.network.log)
        return {
            "model": self.model.name, "offline": isinstance(self.model, OfflineModel), "busy": self.busy, "problem": self.problem,
            "halted": self.network.halted, "key": self.network.identity.public_key[:12], "entries": len(log),
            "text": self.text, "decision": self.card.decision, "example": NOTE,
            "network": picture(self.network), "story": story(self.network, self.began, self.ended),
            "items": [self._item(item, log) for item in self.card.items],
            "agents": [{"name": p.name, "owner": p.owner, "skill": p.skill, "permissions": sorted(p.permissions), "key": p.public_key[:12],
                        "reputation": p.reputation, "jobs": p.jobs, "stopped": p.stopped,
                        "shut_out": p.reputation < MIN_REPUTATION} for p in self.network.profiles.values()],
            "log": [{"number": e.number, "task": e.task, "agent": e.agent, "action": e.action, "reason": e.reason,
                     "signed": bool(e.signature), "candidates": e.content.get("candidates", {})} for e in reversed(log[-LATEST:])],
        }

    @staticmethod
    def _item(item: Item, log: list) -> dict:
        """One medicine and the evidence behind it, taken from the signed log."""
        events = [e for e in log if item.result and item.result.task and e.task == item.result.task]
        latest = {e.action: e.content for e in events}
        trap = latest.get("trap check")
        return {"name": item.name, "original": item.original, "task": item.result.task if item.result else None,
                "last": events[-1].number if events else 0, "verified": item.verified,
                "status": item.result.status if item.result else None, "reason": item.result.reason if item.result else None,
                "easy": item.result.easy if item.result else None, "tries": item.result.tries if item.result else 0,
                "dose": vars(item.dose) if item.dose else None, "hindi": item.hindi,
                "team": list(dict.fromkeys(e.agent for e in events if e.signature)),
                "note_facts": latest.get("check", {}).get("original"),
                # Two readings arrive in random order; the trap record says which one was the real text.
                "heard": trap["heard"] if trap else latest.get("read back"), "altered_text": trap["altered_text"] if trap else None}


def create_app(network: Network, workers: dict, model: Model, memory: Memory | None = None) -> FastAPI:
    app, board = FastAPI(title="Teach-Back Network"), Board(network, workers, model, memory)
    app.state.board = board
    # Without this, a website could point its own name at this computer and press Release for the person.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.mount("/static", StaticFiles(directory=STATIC))

    @app.middleware("http")
    async def always_fresh(request, call_next):
        """Without this, a browser may mix old and new files after an update."""
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/")
    def page():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/state")
    def state():
        return board.state()

    @app.get("/api/record")
    def record():
        return JSONResponse(export(network), headers={"Content-Disposition": "attachment; filename=record.json"})

    @app.post("/api/run")
    def run(body: Prescription):
        board.start(body.text)
        return board.state()

    @app.post("/api/stop")
    def stop(body: Target):
        _known(body.agent)
        network.stop(body.agent, PERSON) if body.agent else network.stop_all(PERSON)
        board.save()
        return board.state()

    @app.post("/api/resume")
    def resume(body: Target):
        _known(body.agent)
        network.resume(PERSON, body.agent)
        board.save()
        return board.state()

    @app.post("/api/second-chance")
    def second_chance(body: Target):
        if not body.agent:
            raise HTTPException(422, "Name one agent")
        _known(body.agent)
        try:
            network.second_chance(body.agent, PERSON)
        except Refused as refusal:
            raise HTTPException(409, str(refusal)) from refusal
        board.save()
        return board.state()

    @app.post("/api/decide")
    def decide(body: Decision):
        board.decide(body.release)
        return board.state()

    @app.post("/api/undo")
    def undo():
        board.undo()
        return board.state()

    @app.post("/api/attack/{name}")
    def attack(name: str):
        if name not in ATTACKS:
            raise HTTPException(404, "No such attack")
        return _attack(ATTACKS[name], model)

    @app.post("/api/challenge")
    def challenge(body: Challenge):
        return _attack(be_the_bad_agent, model, body.text, NOTE, body.whole_team)

    def _attack(run_attack, *arguments) -> dict:
        try:
            report = vars(run_attack(*arguments))  # on its own fresh network
            insiders = {name for name, _, _ in ROSTER}
            return {**report, "network": picture(report["network"]), "story": attack_story(report["network"], insiders)}
        except OSError as error:
            raise HTTPException(503, "The AI model did not answer") from error

    def _known(agent: str | None):
        if agent and agent not in network.profiles:
            raise HTTPException(404, "No such agent")

    return app


def main():
    offline = "--offline" in sys.argv
    try:
        model: Model = OfflineModel() if offline else ChatModel()
    except OSError:
        print("No AI model found, so this is running in offline mode (scripted, no AI). See README.md to add a model.")
        model, offline = OfflineModel(), True
    memory = Memory(Path.home() / ".teachback") if "--keep" in sys.argv else None
    network, workers, processes = launch(offline, memory.identity if memory else None)
    print(f"Started {len(processes)} agents, each in its own process. Open http://127.0.0.1:8000")
    try:
        if memory:
            print(f"Remembered the scores of {memory.restore(network)} agents")
        uvicorn.run(create_app(network, workers, model, memory), host="127.0.0.1", port=8000, log_level="warning")
    except ValueError as problem:
        sys.exit(f"Not started: {problem}")
    finally:
        for process in processes:
            process.close()


if __name__ == "__main__":
    main()
