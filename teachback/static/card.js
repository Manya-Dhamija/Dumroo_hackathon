// The medicine card: what the family gets, and how each line was checked.
// All text from agents is added as text, never as HTML, so an agent cannot put code on this page.

const FACTS = { amount: "Amount each time", times_per_day: "Times a day", days: "Days", food: "Food" };
const MAX_DAYS_SHOWN = 7;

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

function showFact(fact, value) {
  if (value == null) return "unclear";
  if (fact === "food") return `${value} food`;
  if (fact === "amount" && parseFloat(value) > 1 && !value.endsWith("ml")) return `${value}s`;
  return String(value);
}

/** The four facts a family needs, as large as possible. */
function bigFacts(dose) {
  const [amount, unit] = showFact("amount", dose.amount).split(" ");
  const times = dose.times_per_day === 1 ? "time a day" : "times a day";
  const facts = [
    [amount, `${unit ?? ""} each time`],
    [dose.times_per_day, times],
    [dose.days, dose.days === 1 ? "day" : "days"],
    [dose.food[0].toUpperCase() + dose.food.slice(1), "food"],
  ];
  return el("dl", null, "facts", ...facts.map(([value, name]) => el("div", null, "", el("dt", name), el("dd", value))));
}

/** One space for every dose, like a strip of tablets. A family ticks them off on paper. */
function strip(dose) {
  const box = el("div", null, "strip");
  for (let day = 1; day <= Math.min(dose.days, MAX_DAYS_SHOWN); day++) {
    const doses = Array.from({ length: dose.times_per_day }, () => el("i"));
    box.append(el("span", null, "", el("b", `Day ${day}`), ...doses));
  }
  if (dose.days > MAX_DAYS_SHOWN) box.append(el("span", `Continue until day ${dose.days}`, "more"));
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
  const [status, colour] = item.verified ? ["Understood correctly", "ok"] : item.status ? ["Ask the pharmacist", "ask"] : ["Waiting", "idle"];
  const article = el("article", null, `med ${colour}`);
  article.append(el("div", null, "head", el("h3", item.name), el("span", status, `tag ${colour}`)));
  article.append(el("p", item.original, "hand small-hand"));
  if (item.verified) {
    article.append(bigFacts(item.dose), el("p", item.easy, "easy"));
    if (item.hindi) article.append(hindiVersion(item.hindi));
    article.append(strip(item.dose));
  } else if (item.status) {
    article.append(el("p", "Do not guess. Ask the pharmacist to explain this medicine.", "easy strong"));
    article.append(hindiVersion({ text: "अंदाज़ा न लगाएं। यह दवा कैसे लेनी है, फार्मासिस्ट से पूछें।", english: [] }));
    article.append(el("p", `Why: ${item.reason}.`, "soft"));
  } else {
    article.append(el("div", null, "blank", el("i"), el("i"), el("i")));
  }
  if (item.heard && item.note_facts && item.easy) article.append(evidence(item));
  return article;
}
