// What every part of the page uses: making elements, changing screens and talking to the server.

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
