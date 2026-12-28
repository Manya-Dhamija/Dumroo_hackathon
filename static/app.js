// The dashboard. It only shows what the server reports: every check and every decision is made there.
// page.js has the shared tools, map.js draws the network, player.js replays it, card.js draws the medicines and attacks.js runs the attacks.

const ROLES = { explain: "Explainers", check: "Safety Checkers", "read back": "Blind Readers" };
const JOBS = {
  explain: "Rewrite each medicine in simple words.",
  check: "Compare what the reader understood with the prescription.",
  "read back": "Never see the prescription. Say what they would do.",
};
const REFRESH_MS = 700;

async function act(path, body) {
  const state = await call(path, body);
  if (state) draw(state);
}

// --- the person's decision ---

function decision(state) {
  if (state.decision) {
    const released = state.decision === "released";
    const words = el(
      "div",
      null,
      "",
      el("strong", released ? "Released to the family" : "You rejected this card"),
      el("p", released ? "Print it, or undo if that was a mistake." : "The family gets nothing. Undo if that was a mistake."),
    );
    const undo = button("Undo", "", () => act("/api/undo", {}));
    return [words, el("div", null, "row", undo, ...(released ? [button("Print the card", "main", () => print())] : []))];
  }
  const good = state.items.filter((item) => item.verified).length;
  const all = state.items.length;
  const headline = good ? `${good} of ${all} ${all === 1 ? "medicine was" : "medicines were"} understood correctly.` : "Nothing here could be proved safe.";
  const rest = good === all ? "" : good ? "The rest is marked for the pharmacist." : "It is all marked for the pharmacist, so there is nothing to release.";
  const words = el(
    "div",
    null,
    "",
    el("strong", headline),
    el("p", `${rest} ${good ? "Read the card, then decide." : ""}`.trim()),
  );
  const reject = button("Reject", "", () => act("/api/decide", { release: false }));
  const release = button("Release to the family", "main", () => act("/api/decide", { release: true }));
  return [words, el("div", null, "row", reject, ...(good ? [release] : []))];
}

let shownCard = "";
let shownPad = "";

/** The card keeps pace with the replay: a medicine stays blank until its last step has been shown. */
function drawCard() {
  const state = current;
  const done = !state.busy && stage.finished();
  const items = state.items.map((item) => (item.last <= stage.reached() ? item : { name: item.name, original: item.original }));
  drawPad(items, done);
  const card = JSON.stringify([items, state.decision, done]);
  if (card === shownCard) return; // redrawing would close the details a person has opened
  shownCard = card;
  byId("steps").hidden = items.length > 0;
  byId("cardbox").hidden = !items.length;
  byId("cardnote").textContent = !done ? "The agents are working on it" : state.decision === "released" ? "Released by a person" : "Not released yet";
  byId("items").replaceChildren(...items.map(medicine));
  byId("run").disabled = !done;
  byId("run").textContent = done ? (items.length ? "Make it again" : "Make the medicine card") : "Agents are working…";
  byId("see").hidden = !done || !items.length;
  const box = byId("decide");
  box.hidden = !done;
  box.className = `decide screen ${state.decision ?? ""}`;
  box.replaceChildren(...decision(state));
}

/** While the agents work, the prescription shows which line they are on. */
function drawPad(items, done) {
  const working = current.items.findIndex((item) => item.task && item.task === stage.task());
  const place = working >= 0 ? working : items.findIndex((item) => !item.status);
  const pad = JSON.stringify([place, done, items]);
  if (pad === shownPad) return; // redrawing would start the highlighter again
  shownPad = pad;
  byId("text").hidden = !done;
  byId("lines").hidden = done;
  byId("lines").replaceChildren(
    ...items.map((item, row) => {
      const line = el("li", null, row === place ? "now" : item.status ? "done" : "", el("mark", item.original));
      if (item.status && row !== place) line.append(el("span", item.verified ? "✓" : "Ask", item.verified ? "ok" : "ask"));
      return line;
    }),
  );
}

// --- agents and the log ---

function agentProfile(agent) {
  const level = el("i");
  level.style.width = `${agent.reputation}%`;
  const control = agent.stopped
    ? button(`Let ${agent.name} work`, "", () => act("/api/resume", { agent: agent.name }))
    : button(`Stop ${agent.name}`, "stop", () => act("/api/stop", { agent: agent.name }));
  const controls = el("div", null, "row", control);
  if (agent.shut_out) controls.append(button("Second chance", "", () => act("/api/second-chance", { agent: agent.name })));
  const status = agent.stopped ? "Stopped by a person" : agent.shut_out ? "Shut out: trial jobs only" : `${agent.jobs} ${agent.jobs === 1 ? "job" : "jobs"} so far`;
  return el(
    "article",
    null,
    `agent ${agent.stopped ? "off" : ""} ${agent.shut_out ? "out" : ""}`,
    el("div", null, "head", el("div", null, "", el("h3", agent.name), el("p", `Owner: ${agent.owner}`, "soft")), el("span", agent.reputation, "big")),
    el("div", null, "level", level),
    el("p", status, "small soft"),
    el("p", "Allowed to", "small label"),
    el("ul", null, "chips", ...agent.permissions.map((permission) => el("li", permission))),
    controls,
  );
}

function agentsByRole(agents) {
  return Object.entries(ROLES).map(([skill, role]) =>
    el("div", null, "role", el("h2", role), el("p", JOBS[skill], "soft"), ...agents.filter((agent) => agent.skill === skill).map(agentProfile)),
  );
}

function logRow(entry) {
  const why = el("td", entry.reason);
  for (const [name, verdict] of Object.entries(entry.candidates)) why.append(el("div", `${name}: ${verdict}`, "small soft"));
  if (entry.signed) why.append(el("div", "Signature verified", "small signed"));
  return el("tr", null, entry.signed ? "by-agent" : "", el("td", entry.agent), el("td", entry.action), why);
}

// --- drawing everything ---

const IDLE = "Press “Make the medicine card” to start.";
const HALTED = "Stopped by a person. No agent can act.";

let current = null;
let lastState = "";
const stage = storyPlayer(byId("stage"), () => drawCard());

function draw(state) {
  const now = JSON.stringify(state);
  if (now === lastState) return;
  const first = !lastState;
  if (first) {
    // fill the text boxes once, then leave them to the person
    byId("text").value = state.text;
    byId("example").textContent = state.example;
  }
  lastState = now;
  current = state;
  if (state.problem) byId("problem").textContent = state.problem;
  byId("model").textContent = state.offline ? "Offline mode: scripted, no AI" : `Model: ${state.model}`;
  byId("halt").textContent = state.halted ? "Let agents work again" : "Stop all agents";
  byId("halt").onclick = () => act(state.halted ? "/api/resume" : "/api/stop", {});
  byId("shown").textContent =
    state.entries > state.log.length ? `Latest ${state.log.length} of ${state.entries} entries.` : `${state.entries} entries.`;
  byId("key").textContent = `${state.key}…`;
  byId("halted").textContent = state.halted ? HALTED : "";
  stage.update(state.network, state.story, { live: state.busy, idle: IDLE, atTheEnd: first && !state.busy });
  drawCard();
  byId("agents").replaceChildren(...agentsByRole(state.agents));
  byId("log").replaceChildren(...state.log.map(logRow));
}

byId("see").onclick = () => byId("cardbox").scrollIntoView({ behavior: "smooth" });
byId("run").onclick = () => act("/api/run", { text: byId("text").value });

async function refresh() {
  try {
    draw(await (await fetch("/api/state")).json());
    if (byId("problem").textContent === LOST) byId("problem").textContent = "";
  } catch {
    byId("problem").textContent = LOST;
  }
  setTimeout(refresh, REFRESH_MS);
}

showScreen();
refresh();
