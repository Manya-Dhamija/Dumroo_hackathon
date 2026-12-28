// Replays what the agents did, one step at a time, at a speed a person can follow. The steps come from the server's log.

const PACE_MS = { "choose partner": 850, rated: 1500, later: 1600, refused: 1900 };
const USUAL_MS = 1200;
const CAUGHT_MS = 2200;
const QUICK = 0.5; // for later jobs and second tries, which repeat steps already seen

/**
 * Shows a story inside `box`. `onStep` is called after every step, so the page around it can keep up.
 * Call `update` with new steps while the agents are still working.
 */
function storyPlayer(box, onStep = () => {}) {
  let [network, steps, live, idle] = [null, [], false, ""];
  let at = -1;
  let playing = true;
  let timer = null;

  const map = el("div", null, "map");
  map.tabIndex = 0;
  const caption = el("p", null, "caption");
  caption.setAttribute("aria-live", "polite");
  const back = button("‹", "", () => jump(at - 1));
  const pause = button("Pause", "", () => (finished() ? jump(0, true) : toggle()));
  const next = button("›", "", () => jump(at + 1));
  const skip = button("Skip to the end", "", () => jump(steps.length - 1));
  back.setAttribute("aria-label", "One step back");
  next.setAttribute("aria-label", "One step forward");
  const slider = el("input");
  slider.type = "range";
  slider.min = 0;
  slider.setAttribute("aria-label", "Step");
  slider.oninput = () => jump(Number(slider.value));
  const controls = el("div", null, "controls", back, pause, next, slider, skip);
  box.replaceChildren(map, caption, controls);

  const finished = () => !live && at >= steps.length - 1;

  function wait(step) {
    const usual = step.tone === "bad" ? CAUGHT_MS : (PACE_MS[step.kind] ?? USUAL_MS);
    const first = steps.find((one) => one.task)?.task;
    const again = steps.slice(0, at).some((one) => one.kind === step.kind && one.agent === step.agent && one.task === step.task);
    return step.tone !== "bad" && step.task && (again || step.task !== first) ? usual * QUICK : usual;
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
    show(Math.max(0, place));
  }

  function toggle() {
    playing = !playing;
    render();
    schedule();
  }

  function render() {
    const step = steps[at];
    map.replaceChildren(networkMap(step ? atStep(network, steps, at) : network, finished() ? null : step));
    caption.textContent = step ? step.text : idle;
    caption.className = `caption ${step?.tone ?? ""}`;
    controls.hidden = !steps.length;
    slider.max = Math.max(0, steps.length - 1);
    slider.value = Math.max(0, at);
    back.disabled = at <= 0;
    next.disabled = at >= steps.length - 1;
    skip.hidden = finished();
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
      if (restarted) [at, playing] = [options.atTheEnd ? steps.length - 1 : -1, true];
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
    })),
    links: [...earlier, ...team],
  };
}
