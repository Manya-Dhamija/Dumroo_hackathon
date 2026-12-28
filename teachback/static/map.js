// A picture of the network: the front desk on the left, then one column for each role. It only draws what the server reports.

const COLUMNS = [
  { title: "", note: "", x: 58 },
  { title: "Explainers", note: "see the prescription", skill: "explain", x: 215 },
  { title: "Safety Checkers", note: "see the prescription", skill: "check", x: 380 },
  { title: "Blind Readers", note: "never see it", skill: "read back", x: 575 },
];
const MAP_WIDTH = 650;
const WALL = 478; // between the agents that see the prescription and those that never do
const TOP = 48; // room for the column titles
const ROW = 88;
const RADIUS = 24;

/** Create an SVG element with attributes and children. Text is added as text, never as HTML. */
function shape(tag, attributes, ...children) {
  const element = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) element.setAttribute(name, value);
  element.append(...children);
  return element;
}

/** Where everyone goes: each role in its own column, spread evenly from top to bottom. */
function places(network, height) {
  const spots = { [network.desk]: { x: COLUMNS[0].x, y: (TOP + height) / 2 } };
  for (const { skill, x } of COLUMNS.slice(1)) {
    const agents = network.agents.filter((agent) => agent.skill === skill);
    const step = (height - TOP) / agents.length;
    agents.forEach((agent, row) => (spots[agent.name] = { x, y: TOP + step * (row + 0.5) }));
  }
  return spots;
}

function agentCircle(agent, { x, y }) {
  const state = agent.stopped ? "stopped" : agent.shut_out ? "shut-out" : "";
  const label = { stopped: `${agent.name} (stopped)`, "shut-out": `${agent.name} (shut out)` }[state] ?? agent.name;
  return shape(
    "g",
    { class: state },
    shape("circle", { cx: x, cy: y - 8, r: RADIUS }),
    shape("text", { x, y: y - 8, class: "score" }, agent.reputation),
    shape("text", { x, y: y + RADIUS + 10 }, label),
  );
}

function networkMap(network, busy = false) {
  const tallest = Math.max(...COLUMNS.slice(1).map(({ skill }) => network.agents.filter((agent) => agent.skill === skill).length));
  const height = TOP + ROW * tallest;
  const spots = places(network, height);
  const team = network.links.filter((link) => link.latest).map((link) => `${link.from} chose ${link.to}`);
  const out = network.agents.filter((agent) => agent.shut_out).map((agent) => agent.name);
  const summary = [team.length ? `Latest job: ${team.join(", ")}.` : "No jobs yet.", out.length ? `Shut out: ${out.join(", ")}.` : ""];

  const lines = [...network.links]
    .sort((a, b) => a.latest - b.latest) // the latest job is drawn on top
    .map((link) => {
      const [start, end] = [spots[link.from], spots[link.to]];
      const line = shape("line", { x1: start.x, y1: start.y - 8, x2: end.x, y2: end.y - 8, class: link.latest ? "latest" : "" });
      line.append(shape("title", {}, `${link.from} chose ${link.to}: ${link.jobs} ${link.jobs === 1 ? "time" : "times"}`));
      return line;
    });
  const desk = spots[network.desk];
  return shape(
    "svg",
    { viewBox: `0 0 ${MAP_WIDTH} ${height}`, role: "img", "aria-label": summary.join(" ").trim(), class: busy ? "busy" : "" },
    ...COLUMNS.map(({ title, x }) => shape("text", { x, y: 16, class: "column" }, title)),
    ...COLUMNS.map(({ note, x }) => shape("text", { x, y: 34, class: "note" }, note)),
    ...[WALL - 3, WALL + 3].map((x) => shape("path", { d: `M${x} 4V${height - 4}`, class: "wall-line" })),
    ...lines,
    shape("rect", { x: desk.x - 50, y: desk.y - 28, width: 100, height: 40, rx: 8 }),
    shape("text", { x: desk.x, y: desk.y - 3 }, "Front desk"),
    ...network.agents.map((agent) => agentCircle(agent, spots[agent.name])),
  );
}
