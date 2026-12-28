// Replays what the agents did, one step at a time, at a speed a person can follow. The steps come from the server's log.

// Each step stays long enough to look at the picture and read its sentence.
const LOOK_MS = 1500;
const READ_MS = 24; // for each letter
const CAUGHT_MS = 1500; // extra time for the moment that matters most
const QUICK = 0.7; // for later jobs and second tries, which repeat steps already seen
const SPEEDS = [1, 2, 0.5];
let speed = SPEEDS[0]; // one choice for every replay on the page

/**
 * Shows a story inside `box`. `onStep` is called after every step, so the page around it can keep up.
 * Call `update` with new steps while the agents are still working.
 */
function storyPlayer(box, onStep = () => {}) {
  let [network, steps, live, idle] = [null, [], false, ""];
  let at = -1;
  let playing = true;
  let following = false; // after Skip: stay at the newest step while the agents work
  let timer = null;

  const map = el("div", null, "map");
  map.tabIndex = 0;
  const caption = el("p", null, "caption");
  caption.setAttribute("aria-live", "polite");
  const pause = button("Pause", "", () => (finished() ? jump(0, true) : toggle()));
  const skip = button("Skip", "", () => {
    jump(steps.length - 1);
    following = true;
  });
  const pace = button("", "", () => {
    speed = SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length];
    render();
    schedule();
  });
  const slider = el("input");
  slider.type = "range";
  slider.min = 0;
  slider.setAttribute("aria-label", "Step: use the arrow keys to go back or forward");
  slider.oninput = () => jump(Number(slider.value));
  const controls = el("div", null, "controls", pause, slider, pace, skip);
  box.replaceChildren(map, caption, controls);

  const finished = () => !live && at >= steps.length - 1;

  function wait(step) {
    const time = LOOK_MS + READ_MS * step.text.length;
    if (step.tone === "bad") return (time + CAUGHT_MS) / speed;
    const first = steps.find((one) => one.task)?.task;
    const again = steps.slice(0, at).some((one) => one.kind === step.kind && one.agent === step.agent && one.task === step.task);
    return (step.task && (again || step.task !== first) ? time * QUICK : time) / speed;
  }

  function schedule() {
    clearTimeout(timer);
    timer = null;
    if (!playing || at >= steps.length - 1) return;
    timer = setTimeout(() => show(at + 1), at < 0 ? 200 : wait(steps[at]));
  }

  function show(place) {
    at = Math.max(-1, Math.min(place, steps.length - 1));
    render();
    schedule();
    onStep();
  }

  function jump(place, play = false) {
    playing = play;
    following = false;
    show(Math.max(0, place));
  }

  function toggle() {
    following = false;
    playing = !playing;
    render();
    schedule();
  }

  function render() {
    const step = steps[at];
    map.replaceChildren(networkMap(step && !finished() ? atStep(network, steps, at) : network, finished() ? null : step));
    caption.textContent = step ? step.text : idle;
    caption.className = `caption ${step?.tone ?? ""}`;
    controls.hidden = !steps.length;
    slider.max = Math.max(0, steps.length - 1);
    slider.value = Math.max(0, at);
    skip.hidden = finished();
    pace.textContent = `Speed ${speed}×`;
    pause.textContent = finished() ? "Replay" : playing ? "Pause" : "Play";
  }

  return {
    finished,
    /** The log number of the last step shown: anything later has not been seen yet. */
    reached: () => (finished() ? Infinity : (steps[at]?.number ?? 0)),
    task: () => (finished() ? null : steps[at]?.task),
    update(newNetwork, newSteps, options = {}) {
      const restarted = newSteps[0]?.number !== steps[0]?.number;
      [network, steps, live, idle] = [newNetwork, newSteps, options.live ?? false, options.idle ?? ""];
      if (restarted) [at, playing, following] = [options.atTheEnd ? steps.length - 1 : -1, true, false];
      if (following) at = steps.length - 1;
      render();
      if (restarted || !timer) schedule(); // news from the server must not restart the wait for the next step
    },
    stop: () => clearTimeout(timer),
  };
}

/** The network as it was at one step: that moment's reputation, and only the choices made so far. */
function atStep(network, steps, at) {
  const step = steps[at];
  const team = step.team.map(([from, to]) => ({ from, to, jobs: 1, latest: true }));
  const later = new Set(steps.slice(at + 1).flatMap((one) => (one.kind === "joined" ? [one.agent] : [])));
  const chosen = new Set(steps.slice(0, at).flatMap((one) => one.team.map((pair) => pair.join())));
  for (const pair of step.team) chosen.delete(pair.join());
  const earlier = [...chosen].map((pair) => pair.split(",")).map(([from, to]) => ({ from, to, jobs: 1, latest: false }));
  return {
    ...network,
    agents: network.agents.map((agent) => ({
      ...agent,
      reputation: step.reputation[agent.name] ?? agent.reputation,
      shut_out: step.out.includes(agent.name),
      stopped: false,
      absent: later.has(agent.name), // it keeps its place, but nobody has met it yet
    })),
    links: [...earlier, ...team],
  };
}
