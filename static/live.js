// The online version. GitHub Pages cannot run Python, so the project's own Python code runs inside the visitor's browser (Pyodide).
// Requests that normally go to the local server are answered here by the same Board, Network and attacks.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/";
const MODULES = ["__init__.py", "agents.py", "attacks.py", "card.py", "demo.py", "hindi.py", "identity.py", "intake.py", "logbook.py", "medicine.py", "memory.py", "model.py", "network.py", "picture.py", "safety.py", "server.py", "shorthand.py", "story.py", "task.py", "worker.py"];
const BRIDGE = `
import sys, types, json

class HTTPException(Exception):
    def __init__(self, status_code, detail=""):
        self.status_code, self.detail = status_code, detail

class _Anything:
    def __init__(self, *a, **k): pass

# The web server is not needed here: this file calls the board directly.
for name, parts in {"fastapi": ["FastAPI"], "fastapi.responses": ["FileResponse", "JSONResponse", "HTMLResponse"],
                    "fastapi.staticfiles": ["StaticFiles"], "fastapi.middleware": [], "fastapi.middleware.trustedhost": ["TrustedHostMiddleware"],
                    "starlette": [], "starlette.middleware": [], "starlette.middleware.trustedhost": ["TrustedHostMiddleware"],
                    "pydantic": ["BaseModel"], "uvicorn": []}.items():
    module = sys.modules[name] = types.ModuleType(name)
    for part in parts:
        setattr(module, part, _Anything)
sys.modules["fastapi"].HTTPException = HTTPException
sys.modules["pydantic"].Field = lambda *a, **k: None

from teachback import server
from teachback.attacks import ATTACKS, be_the_bad_agent
from teachback.demo import NOTE, ROSTER, build
from teachback.logbook import export
from teachback.model import OfflineModel
from teachback.network import Refused
from teachback.picture import picture
from teachback.story import attack_story

class _Now:  # a browser page has no threads, so the work is done at once
    def __init__(self, target, args=(), daemon=None): self.run = lambda: target(*args)
    def start(self): self.run()
server.threading = types.SimpleNamespace(Thread=_Now, Lock=server.threading.Lock, RLock=server.threading.RLock)

model = OfflineModel()
network, workers = build(model)
board = server.Board(network, workers, model, None)

def _attack(run, *arguments):
    report = vars(run(*arguments))
    return {**report, "network": picture(report["network"]), "story": attack_story(report["network"], {n for n, _, _ in ROSTER})}

def _known(agent):
    if agent and agent not in network.profiles:
        raise HTTPException(404, "No such agent")

def _route(path, body):
    if path == "record": return export(network)
    if path.startswith("attack/"): return _attack(ATTACKS[path[7:]], model)
    if path == "challenge":
        if len(body["text"]) > 600: raise HTTPException(422, "That text is too short or too long.")
        return _attack(be_the_bad_agent, model, body["text"], NOTE, body["whole_team"])
    agent = body.get("agent")
    _known(agent)
    if path == "run":
        if not 10 <= len(body["text"]) <= 2000: raise HTTPException(422, "That text is too short or too long.")
        board.start(body["text"])
    elif path == "stop": network.stop(agent, server.PERSON) if agent else network.stop_all(server.PERSON)
    elif path == "resume": network.resume(server.PERSON, agent)
    elif path == "second-chance": network.second_chance(agent, server.PERSON)
    elif path == "decide": board.decide(body["release"])
    elif path == "undo": board.undo()
    return board.state()

def answer(path, body):
    try:
        return json.dumps([200, _route(path, json.loads(body))])
    except HTTPException as error:
        return json.dumps([error.status_code, {"detail": error.detail}])
    except Refused as error:
        return json.dumps([409, {"detail": str(error)}])
`;

const cover = document.createElement("div");
cover.id = "cover";
cover.innerHTML = "<div><h2>Starting the agents in your browser…</h2><p>The first visit can take up to a minute. Nothing is installed.<br>In a hurry? <a href='https://github.com/Manya-Dhamija/Dumroo_hackathon/blob/main/docs/demo.mp4'>Watch the demo video</a>.</p></div>";
document.body.append(cover);

const ready = (async () => {
  await new Promise((done, failed) => {
    const script = document.createElement("script");
    script.src = `${PYODIDE}pyodide.js`;
    script.onload = done;
    script.onerror = failed;
    document.head.append(script);
  });
  const python = await loadPyodide({ indexURL: PYODIDE, packages: ["cryptography"] });
  python.FS.mkdir("teachback");
  await Promise.all(MODULES.map(async (name) => python.FS.writeFile(`teachback/${name}`, await (await realFetch(`python/${name}`)).text())));
  python.runPython("import sys; sys.path.insert(0, '.')");
  python.runPython(BRIDGE);
  cover.remove();
  return python.globals.get("answer");
})();
ready.catch((error) => {
  console.error(error);
  cover.innerHTML = '<div><h2>The online version could not start</h2><p>Please watch the <a href="https://github.com/Manya-Dhamija/Dumroo_hackathon/blob/main/docs/demo.mp4">demo video</a>, or run <code>python start.py</code> from the project.</p></div>';
});

const realFetch = window.fetch.bind(window);
let state = null; // the board changes only when a button is pressed, so its state is kept until then
window.fetch = async (path, options) => {
  if (!String(path).startsWith("/api/")) return realFetch(path, options);
  const answer = await ready;
  await new Promise((painted) => setTimeout(painted, 30)); // let the page show "Running…" first
  const name = path.slice(5);
  if (name === "state" && state) return new Response(state);
  const [status, body] = JSON.parse(answer(name, options?.body ?? "{}"));
  if (status === 200 && !/^(attack|challenge|record)/.test(name)) state = JSON.stringify(body);
  return new Response(JSON.stringify(body), { status });
};

document.querySelector("a[download]").onclick = async (event) => {
  event.preventDefault();
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await (await fetch("/api/record")).blob());
  link.download = "record.json";
  link.click();
};
