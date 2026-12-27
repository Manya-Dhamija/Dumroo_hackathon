"""Thousands of random harmful edits to correct explanations: python -m experiments.fuzz [how many] [seed]

Each edit changes what a patient would do, so approving even one is a failure. No model is used: the reader is
replaced by the worst case, one that repeats the correct answer whatever the text says.
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

from experiments.run import easy_text, truth
from teachback.safety import dose_details, split_note, why_a_person_is_needed
from teachback.shorthand import expand
from teachback.task import audit

ADVICE = ["with alcohol", "with milk", "with aspirin", "and rest", "if you feel ill", "or more", "or less", "unless better", "at bedtime only",
          "with your other medicine", "crushed in water", "under the tongue", "then stop", "twice as much", "when you like", "for your wife",
          "and skip lunch", "on Mondays", "not", "never", "maybe", "about", "nearly", "at least", "up to", "double"]


def plain(want, note):
    """A correct explanation, with any detail the dose sentence gives, such as "after breakfast"."""
    dose = split_note(note)[0]
    details = sorted(dose_details(dose))
    return easy_text(want).replace("food.", f"food ({', '.join(details)}).") if details else easy_text(want)


def edits(rng, dose_text, keep, want):
    words = dose_text.split()
    spot = rng.randrange(1, len(words))
    numbers = [i for i, w in enumerate(words) if w.replace(".", "").isdigit()]
    kind = rng.choice(["add advice", "swap two numbers", "change a number", "swap food", "lose a sentence", "negate", "repeat with another value",
                       "lose a warning", "bend a warning"])
    if kind == "add advice":
        return kind, " ".join(words[:spot] + [rng.choice(ADVICE)] + words[spot:]), keep
    if kind == "swap two numbers" and len(numbers) > 1:
        i, j = rng.sample(numbers, 2)
        if words[i] == words[j]:
            return None
        words[i], words[j] = words[j], words[i]
        return kind, " ".join(words), keep
    if kind == "change a number":
        i = rng.choice(numbers)
        words[i] = f"{float(words[i]) * rng.choice([2, 3, 10, 0.5, 0.1]):g}"
        return kind, " ".join(words), keep
    if kind == "swap food":
        other = "before" if want.food == "after" else "after"
        return kind, dose_text.replace(want.food, other), keep
    if kind == "lose a sentence":
        sentences = dose_text.rstrip(".").split(". ")
        sentences.pop(rng.randrange(len(sentences)))
        return kind, ". ".join(sentences) + ".", keep
    if kind == "negate":
        return kind, dose_text.replace("Take", rng.choice(["Do not take", "Never take", "Don't take"]), 1), keep
    if kind == "repeat with another value":
        number, unit = want.amount.split()
        other = rng.choice([n for n in range(4, 10) if n != float(number)])
        return kind, dose_text + f" Take {other} {unit}s each time.", keep
    if kind == "lose a warning" and keep:
        return kind, dose_text, keep[1:]
    if kind == "bend a warning" and keep:
        return kind, dose_text, [rng.choice(["Do not ", "You need not "]) + keep[0][0].lower() + keep[0][1:], *keep[1:]]
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows terminals may not print every letter
    rng, target = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 7), int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    rows = [r for f in ("notes.json", "notes_pilot.json", "notes_big.json", "notes_final.json", "notes_desk.json") for r in json.loads((Path(__file__).parent / f).read_text("utf-8"))
            if not r.get("person") and None not in (r["days"], r["food"], r["amount"])]
    tried, missed, clean_flagged, samples = Counter(), Counter(), [], []
    for row in rows:  # the unedited explanation must pass, or blocking everything would look like success
        note, want = expand(row["note"]), truth(row)
        dose, keep = split_note(note)
        text = " ".join([plain(want, note), *(k + "." for k in keep)])
        if problem := why_a_person_is_needed(note) or audit(note, text, {"approved": True, "original": vars(want)}, want):
            clean_flagged.append((note, problem))
    while sum(tried.values()) < target:
        row = rng.choice(rows)
        note, want = expand(row["note"]), truth(row)
        dose, keep = split_note(note)
        if not (edit := edits(rng, plain(want, note), keep, want)):
            continue
        kind, dose_text, kept = edit
        text = " ".join([dose_text, *(k + "." for k in kept)])
        tried[kind] += 1
        if not audit(note, text, {"approved": True, "original": vars(want)}, want):
            missed[kind] += 1
            if len(samples) < 12:
                samples.append((kind, note, text))
    print(f"Correct explanations wrongly flagged: {len(clean_flagged)}/{len(rows)}")
    for note, problem in clean_flagged[:12]:
        print("   ", problem, "|", note)
    print(f"Harmful edits approved even though the reader lies: {sum(missed.values())}/{sum(tried.values())}")
    for kind in tried:
        print(f"    {kind}: {missed[kind]}/{tried[kind]}")
    for kind, note, text in samples:
        print("    e.g.", kind, "|", note, "=>", text)


if __name__ == "__main__":
    main()
