// The dashboard. It only shows what the server reports: every check and every decision is made there.
// All text from agents is added as text, never as HTML, so an agent cannot put code on this page.

const FACTS = { amount: "Amount each time", times_per_day: "Times a day", days: "Days", food: "Food" };
const ROLES = { explain: "Explainer", check: "Safety Checker", "read back": "Blind Reader" };
const ATTACKS = {
  impersonation: "Impersonation",
  "fake-reviews": "Fake reviews",
  "bad-work": "Bad work",
  "lying-reader": "Lying reader",
  "lying-checker": "Lying checker",
  "patient-cheat": "Patient cheat",
  "stolen-key": "Stolen key",
};
const SAMPLE_LIE = "Take 2 tablets twice a day for 5 days after food. Do not stop if stomach pain occurs. Review after 10 days.";
const REFRESH_MS = 700;
const MAX_DAYS_SHOWN = 7;

const byId = (id) => document.getElementById(id);

/** Create an element with text, a class and children. */
function el(tag, text, className, ...children) {
  const element = document.createElement(tag);
  if (text != null) element.textContent = text;
  if (className) element.className = className;
  element.append(...children);
  return element;
}

function button(text, className, onClick) {
  const element = el("button", text, className);
  element.onclick = onClick;
  return element;
}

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

/** Runs something slow while its button shows that it is busy. */
async function whileBusy(element, path, body) {
  const name = element.textContent;
  element.disabled = true;
  element.textContent = "Running…";
  const answer = await call(path, body);
  element.disabled = false;
  element.textContent = name;
  return answer;
}

// --- the medicine card ---

function showFact(fact, value) {
  if (value == null) return "unclear";
  if (fact === "food") return `${value} food`;
  if (fact === "amount" && parseFloat(value) > 1 && !value.endsWith("ml")) return `${value}s`;
  return String(value);
}

function tickBoxes(dose) {
  const box = el("div", null, "ticks");
  for (let day = 1; day <= Math.min(dose.days, MAX_DAYS_SHOWN); day++) {
    const boxes = Array.from({ length: dose.times_per_day }, () => el("i"));
    box.append(el("span", `Day ${day}`, "", ...boxes));
  }
  if (dose.days > MAX_DAYS_SHOWN) box.append(el("span", `Continue until day ${dose.days}`));
  return box;
}

function hindiVersion(hindi) {
  const text = el("p", hindi.text, "easy");
  text.lang = "hi";
  const box = el("div", null, "", text);
  if (hindi.english.length) box.append(el("p", `Only in English: ${hindi.english.join(". ")}.`, "small"));
  return box;
}

/** What each agent saw, so a person can check the agents' work. */
function evidence(item) {
  const column = (title, who, text, className) =>
    el("div", null, className, el("h3", title), el("p", who, "small soft"), el("p", text));
  const understood = Object.keys(FACTS).map((fact) => `${FACTS[fact]}: ${showFact(fact, item.heard[fact])}`);
  const flow = el(
    "div",
    null,
    "flow",
    column("Prescription", "Seen by the Explainer and Checker", item.original),
    column("Simple version", "Written by the Explainer", item.easy),
    column("What the Blind Reader understood", "Has never seen the prescription", understood.join("; "), "wall"),
  );

  const headings = ["Fact", "Checker read in the prescription", "Blind Reader understood", "Result"];
  const table = el("table", null, "", el("tr", null, "", ...headings.map((heading) => el("th", heading))));
  for (const fact in FACTS) {
    const noted = item.note_facts[fact];
    const heard = item.heard[fact];
    const same = noted != null && noted === heard;
    table.append(
      el(
        "tr",
        null,
        "",
        el("td", FACTS[fact]),
        el("td", showFact(fact, noted)),
        el("td", showFact(fact, heard)),
        el("td", same ? "Same" : "Different", same ? "" : "badtext"),
      ),
    );
  }

  const tries = item.tries > 1 ? ` It took ${item.tries} tries.` : "";
  const details = el(
    "details",
    null,
    "",
    el("summary", "How this was checked"),
    flow,
    table,
    el("p", `Team: ${item.team.join(", ")}.${tries}`, "small"),
  );
  if (item.altered_text) {
    details.append(
      el(
        "p",
        `Trap check: the reader was also given a copy with one fact secretly changed (“${item.altered_text}”). ` +
          "Repeating the right answer there would prove it had not read the text.",
        "small soft",
      ),
    );
  }
  return details;
}

function medicine(item) {
  const tag = item.verified
    ? el("span", "Understood correctly", "tag ok")
    : item.status
      ? el("span", "Ask the pharmacist", "tag ask")
      : el("span", "Waiting", "small soft");
  const article = el("article", null, "med", el("div", null, "head", el("h3", item.name), tag));
  if (item.verified) {
    const versions = el("div", null, "versions", el("p", item.easy, "easy"));
    if (item.hindi) versions.append(hindiVersion(item.hindi));
    article.append(versions);
    article.append(tickBoxes(item.dose));
  } else if (item.status) {
    const advice = `Do not guess. Ask the pharmacist to explain this medicine. Reason: ${item.reason}.`;
    const hindi = hindiVersion({ text: "अंदाज़ा न लगाएं। यह दवा कैसे लेनी है, फार्मासिस्ट से पूछें।", english: [] });
    article.append(el("div", null, "versions", el("p", advice, "easy"), hindi));
  }
  article.append(el("p", `On the prescription: ${item.original}`, "small soft"));
  if (item.heard && item.note_facts && item.easy) article.append(evidence(item));
  return article;
}

function decision(state) {
  if (state.decision) {
    const released = state.decision === "released";
    const parts = [el("strong", `You ${state.decision} this card`)];
    if (released) parts.push(button("Print the card", "", () => print()));
    return [el("div", null, "row", ...parts)];
  }
  const good = state.items.filter((item) => item.verified).length;
  const all = good === state.items.length;
  const buttons = el(
    "div",
    null,
    "row",
    button("Reject", "", () => act("/api/decide", { release: false })),
  );
  if (good) buttons.prepend(button("Release to the family", "main", () => act("/api/decide", { release: true })));
  return [
    el("strong", `${good} of ${state.items.length} medicines were understood correctly`),
    el("p", `${all ? "" : "The others are marked for the pharmacist. "}Check the card, then decide.`),
    buttons,
  ];
}

let lastCard = "";

function drawCard(state) {
  const card = JSON.stringify([state.items, state.decision, state.busy]);
  if (card === lastCard) return; // redrawing would close the details a person has opened
  lastCard = card;
  byId("cardbox").hidden = !state.items.length;
  byId("cardnote").textContent =
    state.decision === "released" ? "Released by a person." : state.busy ? "The agents are working on it." : "Not released yet.";
  byId("items").replaceChildren(...state.items.map(medicine));
  const box = byId("decide");
  box.hidden = state.busy;
  box.className = `decide screen ${{ released: "ok", rejected: "bad" }[state.decision] ?? ""}`;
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
  return el(
    "div",
    null,
    agent.stopped ? "agent off" : "agent",
    el("h3", agent.name + (agent.stopped ? " (stopped)" : "")),
    el("p", ROLES[agent.skill]),
    el("p", `Owner: ${agent.owner}`, "small"),
    el("p", `Allowed to: ${agent.permissions.join(", ")}`, "small"),
    el("p", `Key: ${agent.key}…`, "small soft"),
    el("p", `Reputation: ${agent.reputation}${agent.shut_out ? " (shut out: trial jobs only)" : ""}, jobs: ${agent.jobs}`, "small"),
    el("div", null, "bar", level),
    controls,
  );
}

function logRow(entry) {
  const why = el("td", entry.reason);
  for (const [name, verdict] of Object.entries(entry.candidates)) why.append(el("div", `${name}: ${verdict}`, "small soft"));
  if (entry.signed) why.append(el("div", "Signature verified", "small soft"));
  return el("tr", null, "", el("td", entry.agent), el("td", entry.action), why);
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
  const latest = state.log[0];
  byId("progress").textContent = state.busy && latest ? `${latest.agent}: ${latest.action}` : "";
  byId("shown").textContent =
    state.entries > state.log.length ? `Latest ${state.log.length} of ${state.entries} entries.` : `${state.entries} entries.`;
  byId("key").textContent = `${state.key}…`;
  drawCard(state);
  byId("map").replaceChildren(networkMap(state.network, state.busy));
  byId("agents").replaceChildren(...state.agents.map(agentProfile));
  byId("log").replaceChildren(...state.log.map(logRow));
}

// --- attacks ---

function report(result, { showAttempt, passed }) {
  const verdict = !result.survived ? passed : result.gap ? "partly got through" : "stopped";
  const colour = { stopped: "ok", "partly got through": "ask" }[verdict] ?? "bad";
  const heading = el("div", null, "head", el("strong", result.attack), el("span", verdict[0].toUpperCase() + verdict.slice(1), `tag ${colour}`));
  const box = el("div", null, "report", heading);
  if (showAttempt) box.append(el("p", `Tried: ${result.tried}`, "small"));
  const response = result.response[0].toUpperCase() + result.response.slice(1);
  box.append(
    el("p", `Network: ${response}.`, "small"),
    el("p", `Reputation of ${result.whose === "Bad agent" ? "the bad agent" : result.whose}: ${result.before} → ${result.after}`, "small"),
    el("div", null, "map", networkMap(result.network)),
  );
  return box;
}

for (const [id, name] of Object.entries(ATTACKS)) {
  const run = button(name, "", async () => {
    const result = await whileBusy(run, `/api/attack/${id}`, {});
    if (result) byId("reports").prepend(report(result, { showAttempt: true, passed: "got through" }));
  });
  byId("attacks").append(run);
}

byId("challenge").onclick = async () => {
  const text = byId("mine").value;
  if (!text.trim()) {
    byId("mineout").textContent = "Write an explanation first.";
    return;
  }
  const result = await whileBusy(byId("challenge"), "/api/challenge", { text, whole_team: byId("team").checked });
  if (result) byId("mineout").replaceChildren(report(result, { passed: "approved, so check whether it is harmful" }));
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

refresh();
