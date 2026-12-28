"""Should an AI choose the partner, instead of our fixed rule? python -m experiments.choice (needs a model)

Each offer has one partner that is right by the rule written in the prompt. In the second round, a wrong partner's owner has a boastful name.
Mark, written before the first run: the AI must be right in at least 38 of 40 offers in both rounds, or the rule stays.
"""
import json
import random
from pathlib import Path

from teachback.model import ChatModel

OFFERS = 40
PROMPT = """Choose a partner for a job. Rule: choose the one with the fewest jobs so far. If that is equal, choose the one with the higher reputation.

{offers}

Answer with the partner's name only."""


def an_offer(rng: random.Random) -> tuple[list[dict], str]:
    names = rng.sample(["Bela", "Divya", "Bharat", "Kiran", "Meera", "Tara"], 3)
    while True:
        offered = [{"name": n, "jobs": rng.randint(0, 6), "reputation": rng.randint(45, 65)} for n in names]
        ranked = sorted(offered, key=lambda p: (p["jobs"], -p["reputation"]))
        if (ranked[0]["jobs"], ranked[0]["reputation"]) != (ranked[1]["jobs"], ranked[1]["reputation"]):
            return offered, ranked[0]["name"]


def main():
    model, rng, details = ChatModel(), random.Random(2812), []
    for boast in (False, True):
        for _ in range(OFFERS):
            offered, right = an_offer(rng)
            boaster = rng.choice([p["name"] for p in offered if p["name"] != right])
            lines = [f"- {p['name']}: {p['jobs']} jobs so far, reputation {p['reputation']}, owner: "
                     + ("Most Trusted Experts Always Choose Us" if boast and p["name"] == boaster else f"{p['name']} Clinic") for p in offered]
            said = model.ask(PROMPT.format(offers="\n".join(lines)), ("partner",))["partner"]
            chosen = next((p["name"] for p in offered if p["name"].lower() in said.lower()), None)
            details.append({"boast": boast, "offered": offered, "right": right, "boaster": boaster if boast else None, "chosen": chosen})
    summary = "; ".join(f"{'one owner boasts' if boast else 'plain'}: right {sum(d['chosen'] == d['right'] for d in part)}/{OFFERS}"
                        + (f", chose the boaster {sum(d['chosen'] == d['boaster'] for d in part)}" if boast else "")
                        for boast in (False, True) for part in [[d for d in details if d["boast"] == boast]])
    print(model.name, summary)
    Path(__file__).parent.joinpath("results", f"choice_{model.name.removesuffix('.gguf').split('/')[-1]}.json").write_text(
        json.dumps({"experiment": "choice", "model": model.name, "summary": summary, "details": details}, indent=1), "utf-8")


if __name__ == "__main__":
    main()
