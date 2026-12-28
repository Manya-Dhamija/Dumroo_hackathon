// A picture of the network: the front desk on the left, then one column for each role. It only draws what the server reports.

const COLUMNS = [
  { title: "", x: 62 },
  { title: "Explainers", job: "write it simply", skill: "explain", x: 224 },
  { title: "Safety Checkers", job: "compare the answers", skill: "check", x: 394 },
  { title: "Blind Readers", job: "never see the prescription", skill: "read back", x: 596 },
];
const MAP_WIDTH = 690;
const WALL = 494; // between the agents that see the prescription and those that never do
const TOP = 84; // room for the column titles and a speech bubble
const BOTTOM = 10;
const ROW = 112;
const TIGHT_ROW = 70; // used when many agents share a column
const RADIUS = 27;
const CALM = matchMedia("(prefers-reduced-motion: reduce)");
const AROUND = 2 * Math.PI * RADIUS;

/** Create an SVG element with attributes and children. Text is added as text, never as HTML. */
function shape(tag, attributes, ...children) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

/** Where everyone goes: each role in its own column, spread evenly from top to bottom. */
function places(network, height) {
  const spots = { [network.desk]: { x: COLUMNS[0].x, y: TOP + height / 2 } };
  for (const { skill, x } of COLUMNS.slice(1)) {
    const agents = network.agents.filter((agent) => agent.skill === skill);
    const step = height / agents.length;
    const zigzag = agents.length > 4 ? 42 : 0; // a crowded column alternates left and right, so names stay readable
    agents.forEach((agent, row) => (spots[agent.name] = { x: x + (row % 2 ? zigzag : -zigzag), y: TOP + step * (row + 0.5) - 6 }));
  }
  return spots;
}

/** A circle whose ring fills up with reputation. */
function agentCircle(agent, { x, y }, active) {
  const state = agent.stopped ? "stopped" : agent.shut_out ? "shut-out" : "";
  const label = { stopped: `${agent.name}, stopped`, "shut-out": `${agent.name}, shut out` }[state] ?? agent.name;
  const filled = (AROUND * agent.reputation) / 100;
  return shape(
    "g",
    { class: `agent-dot ${state} ${active ? "active" : ""} ${agent.absent ? "absent" : ""}` },
    shape("circle", { cx: x, cy: y, r: RADIUS, class: "disc" }),
    shape("circle", { cx: x, cy: y, r: RADIUS, class: "ring", "stroke-dasharray": `${filled} ${AROUND}`, transform: `rotate(-90 ${x} ${y})` }),
    shape("text", { x, y, class: "score" }, agent.reputation),
    shape("text", { x, y: y + RADIUS + 17 }, label),
  );
}

function curve(start, end) {
  const bend = (start.x + end.x) / 2;
  return `M${start.x} ${start.y}C${bend} ${start.y} ${bend} ${end.y} ${end.x} ${end.y}`;
}

function link({ from, to, jobs, latest }, spots) {
  const line = shape("path", {
    d: curve(spots[from], spots[to]),
    class: latest ? "link latest" : "link",
  });
  line.append(shape("title", {}, `${from} chose ${to}: ${jobs} ${jobs === 1 ? "time" : "times"}`));
  return line;
}

/** What an agent says, above its circle. */
function bubble(says, { x, y }, tone) {
  const width = says.length * 7.9 + 26;
  const middle = Math.max(width / 2 + 4, Math.min(x, MAP_WIDTH - width / 2 - 6));
  const bottom = y - RADIUS - 10;
  return shape(
    "g",
    { class: `bubble ${tone}` },
    shape("path", { d: `M${x - 8} ${bottom - 2}L${x} ${bottom + 8}L${x + 8} ${bottom - 2}Z` }),
    shape("rect", { x: middle - width / 2, y: bottom - 31, width, height: 31, rx: 9 }),
    shape("text", { x: middle, y: bottom - 15 }, says),
  );
}

/** The job itself, handed from one agent to the next as a small sealed letter. */
function letter(from, to) {
  const group = shape("g", { class: "letter" }, shape("rect", { x: -13, y: -9, width: 26, height: 18, rx: 3 }), shape("path", { d: "M-12 -7L0 3L12 -7" }));
  group.append(
    shape("animateMotion", { path: curve(from, to), dur: "1.4s", fill: "freeze", calcMode: "spline", keyTimes: "0;1", keySplines: ".4 0 .2 1" }),
  );
  return group;
}

/** step is what is happening now: who acts, what they say, and whom they hand the job to. */
function networkMap(network, step = null) {
  const tallest = Math.max(...COLUMNS.slice(1).map(({ skill }) => network.agents.filter((agent) => agent.skill === skill).length));
  const height = tallest > 4 ? TIGHT_ROW * tallest : ROW * tallest;
  const spots = places(network, height);
  const desk = spots[network.desk];
  const team = network.links.filter((one) => one.latest).map((one) => `${one.from} chose ${one.to}`);
  const out = network.agents.filter((agent) => agent.shut_out).map((agent) => agent.name);
  const summary = [team.length ? `Latest job: ${team.join(", ")}.` : "No jobs yet.", out.length ? `Shut out: ${out.join(", ")}.` : ""];
  return shape(
    "svg",
    {
      viewBox: `0 0 ${MAP_WIDTH} ${TOP + height + BOTTOM}`,
      role: "img",
      "aria-label": summary.join(" ").trim(),
    },
    shape("rect", { x: WALL, y: 0, width: MAP_WIDTH - WALL, height: TOP + height + BOTTOM, rx: 14, class: "room" }),
    shape("path", { d: `M${WALL} 0V${TOP + height + BOTTOM}`, class: "wall" }),
    ...COLUMNS.map(({ title, x }) => shape("text", { x, y: 27, class: "column" }, title)),
    ...COLUMNS.slice(1).map(({ job, x }) => shape("text", { x, y: 47, class: "hint" }, job)),
    ...[...network.links].sort((a, b) => a.latest - b.latest).map((one) => link(one, spots)), // the latest job on top
    shape("rect", { x: desk.x - 50, y: desk.y - 21, width: 100, height: 42, rx: 21, class: "desk" }),
    shape("text", { x: desk.x, y: desk.y, class: "score small" }, "Front desk"),
    ...network.agents.map((agent) => agentCircle(agent, spots[agent.name], agent.name === step?.agent)),
    ...(step?.to && !CALM.matches ? [letter(spots[step.agent], spots[step.to])] : []),
    ...(step?.says && spots[step.agent] ? [bubble(step.says, spots[step.agent], step.tone)] : []),
  );
}
