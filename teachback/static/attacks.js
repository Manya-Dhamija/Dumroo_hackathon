// The attack lab and "Be the bad agent": each runs on the server, then its replay and verdict are shown here.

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

byId("mine").value = SAMPLE_LIE;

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

const moreAttacks = el("details", null, "more", el("summary", "Four more attacks we added"));
Object.entries(ATTACKS).forEach(([id, [name, tries]], place) => {
  if (place === 0) byId("attacks").append(el("h2", "The three required attacks"));
  const row = button(null, "attack", () => runAttack(id));
  row.append(el("span", null, "", el("strong", name), el("span", tries, "soft")), el("span", "Run", "tag idle"));
  attackButtons[id] = row;
  (place < REQUIRED_ATTACKS ? byId("attacks") : moreAttacks).append(row);
});

byId("attacks").append(moreAttacks);

byId("all").onclick = async () => {
  moreAttacks.open = true;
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
