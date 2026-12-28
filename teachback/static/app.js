// The dashboard. It only shows what the server reports: every check and every decision is made there.
// map.js draws the network and card.js draws the medicines.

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
const DID = {
  explain: "wrote a simple version",
  "read note": "read the prescription",
  "find partner": "asked the network for a partner",
  "choose partner": "chose its partner",
  "read back": "said what it understood",
  check: "compared the answer with the prescription",
  review: "left a review",
};
const SAMPLE_LIE = "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days.";
const REFRESH_MS = 700;

const byId = (id) => document.getElementById(id);

function button(text, className, onClick) {
  const element = el("button", text, className);
  element.onclick = onClick;
  return element;
}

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
    const parts = [el("strong", released ? "Released to the family" : "You rejected this card")];
    if (released) parts.push(button("Print the card", "main", () => print()));
    return parts;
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

let lastCard = "";

function drawCard(state) {
  const card = JSON.stringify([state.items, state.decision, state.busy]);
  if (card === lastCard) return; // redrawing would close the details a person has opened
  lastCard = card;
  byId("steps").hidden = state.items.length > 0;
  byId("cardbox").hidden = !state.items.length;
  byId("cardnote").textContent = state.decision === "released" ? "Released by a person" : state.busy ? "The agents are working on it" : "Not released yet";
  byId("items").replaceChildren(...state.items.map(medicine));
  const box = byId("decide");
  box.hidden = state.busy;
  box.className = `decide screen ${state.decision ?? ""}`;
  box.replaceChildren(...decision(state));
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

let lastState = "";

function draw(state) {
  const now = JSON.stringify(state);
  if (now === lastState) return;
  if (!lastState) {
    // fill the text boxes once, then leave them to the person
    byId("text").value = state.text;
    byId("example").textContent = state.example;
    byId("mine").value = SAMPLE_LIE;
  }
  lastState = now;
  if (state.problem) byId("problem").textContent = state.problem;
  byId("model").textContent = state.offline ? "Offline mode: scripted, no AI" : `Model: ${state.model}`;
  byId("halt").textContent = state.halted ? "Let agents work again" : "Stop all agents";
  byId("halt").onclick = () => act(state.halted ? "/api/resume" : "/api/stop", {});
  byId("run").disabled = state.busy;
  byId("run").textContent = state.busy ? "Agents are working…" : "Make the medicine card";
  const acted = state.busy ? state.log.find((entry) => DID[entry.action] && state.agents.some((agent) => agent.name === entry.agent)) : null;
  byId("progress").textContent = acted
    ? `${acted.agent} ${DID[acted.action]}`
    : state.halted
      ? "Stopped by a person. No agent can act."
      : "Each ring shows an agent's reputation. Lines show who chose whom.";
  byId("shown").textContent =
    state.entries > state.log.length ? `Latest ${state.log.length} of ${state.entries} entries.` : `${state.entries} entries.`;
  byId("key").textContent = `${state.key}…`;
  drawCard(state);
  byId("map").replaceChildren(networkMap(state.network, acted?.agent));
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

function report(result, { showAttempt, passed }) {
  const [verdict, colour] = outcome(result, passed);
  const whose = result.whose === "Bad agent" ? "Bad agent's reputation" : `Reputation of ${result.whose}`;
  const change = el("p", null, "change", el("span", result.before), el("i", "→"), el("span", result.after, result.after < result.before ? "lost" : ""));
  const box = el("div", null, "report");
  box.append(
    el("div", null, "verdict", el("div", null, "", el("p", result.attack, "soft"), el("h2", verdict, colour)), el("div", null, "", change, el("p", whose, "small soft"))),
  );
  if (showAttempt) box.append(el("h3", "What was tried"), el("p", result.tried));
  box.append(
    el("h3", "What the network did"),
    el("p", `${result.response[0].toUpperCase()}${result.response.slice(1)}.`),
    el("div", null, "stage", el("div", null, "map", networkMap(result.network))),
  );
  return box;
}

function openReport(id) {
  for (const [name, element] of Object.entries(attackButtons)) element.classList.toggle("chosen", name === id);
  byId("reports").replaceChildren(report(attackResults[id], { showAttempt: true, passed: "Got through" }));
}

async function runAttack(id) {
  const element = attackButtons[id];
  const tag = element.querySelector(".tag");
  element.disabled = true;
  tag.textContent = "Running…";
  const result = await call(`/api/attack/${id}`, {});
  element.disabled = false;
  if (!result) return (tag.textContent = "Run");
  attackResults[id] = result;
  const [verdict, colour] = outcome(result, "Got through");
  tag.textContent = verdict;
  tag.className = `tag ${colour}`;
  openReport(id);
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
  for (const id of Object.keys(ATTACKS)) await runAttack(id);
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
