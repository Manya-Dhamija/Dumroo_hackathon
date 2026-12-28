// The dashboard. It only shows what the server reports: every check and every decision is made there.
// map.js draws the network, player.js replays what happened in it, and card.js draws the medicines.

const ROLES = { explain: "Explainers", check: "Safety Checkers", "read back": "Blind Readers" };
const JOBS = {
  explain: "Rewrite each medicine in simple words.",
  check: "Compare what the reader understood with the prescription.",
  "read back": "Never see the prescription. Say what they would do.",
};
const ATTACKS = {
  impersonation: ["Impersonation", "Signs a safety approval in another agent's name"],
  "fake-reviews": ["Fake reviews", "Opens five accounts to praise itself"],
  "bad-work": ["Bad work", "Changes 5 days to 15 and says it is finished"],
  "lying-reader": ["Lying reader", "Makes up an answer without reading"],
  "lying-checker": ["Lying checker", "Approves a friend's wrong version"],
  "patient-cheat": ["Patient cheat", "Works honestly until it is trusted, then cheats"],
  "stolen-key": ["Stolen key", "Signs with another agent's real private key"],
};
const REQUIRED_ATTACKS = 3; // the first three are the ones the challenge asks for
const SAMPLE_LIE = "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days.";
const REFRESH_MS = 700;

const byId = (id) => document.getElementById(id);

// --- screens: one at a time, named in the address so that links and the back button work ---

function showScreen() {
  const screens = [...document.querySelectorAll(".view")];
  const chosen = screens.find((screen) => `#/${screen.dataset.screen}` === location.hash) ?? screens[0];
  for (const screen of screens) screen.hidden = screen !== chosen;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === `#/${chosen.dataset.screen}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  scrollTo(0, 0);
}
addEventListener("hashchange", showScreen);

// --- talking to the server ---

const LOST = "The dashboard has lost its connection to the server.";

/** Returns the server's answer, or null after showing what went wrong. */
async function call(path, body) {
  const options = body && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  try {
    const response = await fetch(path, options);
    const answer = await response.json();
    if (!response.ok) throw Error(typeof answer.detail === "string" ? answer.detail : "That text is too short or too long.");
    byId("problem").textContent = "";
    return answer;
  } catch (error) {
    byId("problem").textContent = error instanceof TypeError ? LOST : error.message;
    return null;
  }
}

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
  const rest = good === state.items.length ? "" : " The others are marked for the pharmacist.";
  const words = el(
    "div",
    null,
    "",
    el("strong", `${good} of ${state.items.length} medicines were understood correctly.`),
    el("p", `${rest} Read the card, then decide.`.trim()),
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
    el("p", null, "small soft", "Key ", el("code", `${agent.key}…`)),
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

const IDLE = "Each ring shows an agent's reputation. Press the button and watch them choose each other.";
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
    byId("mine").value = SAMPLE_LIE;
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

// --- attacks ---

const attackResults = {};
const attackButtons = {};

function outcome(result, passed) {
  if (!result.survived) return [passed, "bad"];
  return result.gap ? ["Partly got through", "ask"] : ["Stopped", "ok"];
}

let attackPlayer = null;

/** The replay comes first. The verdict appears when the bad agent is caught, or at the end. */
function report(result, { showAttempt, passed, replay = true, onVerdict = () => {} }) {
  const [verdict, colour] = outcome(result, passed);
  const whose = result.whose === "Bad agent" ? "Bad agent's reputation" : `Reputation of ${result.whose}`;
  const change = el("p", null, "change", el("span", result.before), el("i", "→"), el("span", result.after, result.after < result.before ? "lost" : ""));
  const words = el("h2");
  const cost = el("div", null, "cost", change, el("p", whose, "small soft"));
  const screen = el("div", null, "stage");
  const caught = result.story.find((step) => step.tone === "bad")?.number ?? Infinity;

  attackPlayer?.stop(); // only one replay runs at a time
  let known = false;
  const player = storyPlayer(screen, reveal);
  function reveal() {
    const before = known;
    known ||= player.finished() || player.reached() >= caught;
    words.textContent = known ? verdict : "Watch…";
    words.className = known ? `${colour} known` : "soft";
    cost.classList.toggle("later", !known);
    if (known && !before) onVerdict(verdict, colour);
  }
  attackPlayer = player;
  player.update(result.network, result.story, { atTheEnd: !replay });
  reveal();

  const box = el("div", null, "report");
  box.append(el("div", null, "verdict", el("div", null, "", el("p", result.attack, "soft"), words), cost));
  if (showAttempt) box.append(el("p", `Tried: ${result.tried}.`, "attempt"));
  box.append(screen, el("h3", "What the network did"), el("p", `${result.response[0].toUpperCase()}${result.response.slice(1)}.`));
  return box;
}

function openReport(id, replay) {
  const tag = attackButtons[id].querySelector(".tag");
  const onVerdict = (verdict, colour) => {
    tag.textContent = verdict;
    tag.className = `tag ${colour}`;
  };
  for (const [name, result] of Object.entries(attackResults)) {
    const [verdict, colour] = name === id ? ["Playing", "idle"] : outcome(result, "Got through"); // a replay may have been cut short
    const its = attackButtons[name].querySelector(".tag");
    its.textContent = verdict;
    its.className = `tag ${colour}`;
  }
  for (const [name, element] of Object.entries(attackButtons)) element.classList.toggle("chosen", name === id);
  byId("reports").replaceChildren(report(attackResults[id], { showAttempt: true, passed: "Got through", replay, onVerdict }));
  if (replay) byId("reports").scrollIntoView({ behavior: "smooth", block: "start" });
}

async function runAttack(id, replay = true) {
  const element = attackButtons[id];
  const tag = element.querySelector(".tag");
  element.disabled = true;
  tag.textContent = "Running…";
  byId("reports").replaceChildren(el("p", "A bad agent is joining a fresh network…", "empty"));
  const result = await call(`/api/attack/${id}`, {});
  element.disabled = false;
  if (!result) return (tag.textContent = "Run");
  attackResults[id] = result;
  openReport(id, replay);
}

Object.entries(ATTACKS).forEach(([id, [name, tries]], place) => {
  if (place === 0) byId("attacks").append(el("h2", "The three required attacks"));
  if (place === REQUIRED_ATTACKS) byId("attacks").append(el("h2", "Four we added"));
  const row = button(null, "attack", () => runAttack(id));
  row.append(el("span", null, "", el("strong", name), el("span", tries, "soft")), el("span", "Run", "tag idle"));
  attackButtons[id] = row;
  byId("attacks").append(row);
});

byId("all").onclick = async () => {
  byId("all").disabled = true;
  for (const id of Object.keys(ATTACKS)) await runAttack(id, false);
  byId("all").disabled = false;
};

byId("challenge").onclick = async () => {
  const text = byId("mine").value;
  if (!text.trim()) {
    byId("mineout").replaceChildren(el("p", "Write an explanation first.", "empty"));
    return;
  }
  const element = byId("challenge");
  element.disabled = true;
  element.textContent = "Running…";
  const result = await call("/api/challenge", { text, whole_team: byId("team").checked });
  element.disabled = false;
  element.textContent = "Try to fool the network";
  if (result) byId("mineout").replaceChildren(report(result, { passed: "Approved. Is it harmful?" }));
};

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
