"""Write a set of notes in varied wording, some of which the agents should pass to a person: python -m experiments.make_notes {big|final|desk2|desk3|desk4|desk5|desk6}"""
import json
import random
import sys
from pathlib import Path

R = random.Random()  # seeded per set in main()
MEDICINES = ["Azithromycin 500 mg", "Cetirizine 10 mg", "Ranitidine 150 mg", "Losartan 50 mg", "Folic acid 5 mg", "Ciprofloxacin 250 mg",
             "Aceclofenac 100 mg", "Atorvastatin 20 mg", "Calcium 500", "Doxycycline 100 mg", "Rabeprazole 20 mg", "Glimepiride 1 mg"]
LIQUIDS = ["Cough syrup", "Zinc syrup", "Antacid liquid", "Paracetamol syrup 120 mg", "Iron tonic"]
WORDS = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 10: "ten"}
TIMES = {1: ["once a day", "once daily", "one time a day", "OD", "every 24 hours"], 2: ["twice a day", "twice daily", "2 times a day", "BD", "every 12 hours"],
         3: ["three times a day", "thrice daily", "3 times daily", "TDS", "every 8 hours"], 4: ["four times a day", "4 times daily", "QID", "every 6 hours"]}
FOOD = {"after": ["after food", "after meals", "after eating", "PC"], "before": ["before food", "before meals", "on an empty stomach", "before eating", "AC"]}
EXTRAS = ["Avoid alcohol.", "Do not drive after taking this.", "Stop if a rash appears.", "Shake well before use.", "Finish the full course.",
          "Store below 25 degrees.", "Drink plenty of water.", "May cause sleepiness.", "Review after 2 weeks.", "Do not crush.", "", "", "", ""]
SHAPES = ["{m}: {a} {t} {f} for {d}.", "{m}. Take {a} {t}, {f}, for {d}.", "{m}, {a}, {t}, {f} x {d}.", "{m} - {a} {t} for {d}, {f}.",
          "Take {a} of {m} {t} {f}. Continue for {d}.", "{m}. {T} take {a} {f}. Duration {d}.", "Pt to take {a} {t} {f}, {d} course. {m}."]
BEYOND = ["{m}. Take 1-2 tablets {t} {f} for {d}.", "{m}. Take {a} {t} {f} for {d}, only if needed.", "{m}. Take {a} every other day {f} for {d}.",
          "{m}. Take {a} once a week {f} for {d}.", "{m}. Take {a} {t} {f} for {d}, then reduce to half.", "{m}. Take {a} {t} for {d}.",
          "{m}. Take {a} {t} {f}.", "{m}. Take {a} {f} for {d}.", "{m}. Take {a} {t} {f} for {d}. Maximum 6 in 24 hours.", "{m} {a} and Vitamin C {a}, {t} {f} for {d}."]


def count(n):
    return R.choice([str(n), WORDS.get(n, str(n))])


def parts():
    if R.random() < 0.3:
        medicine, n = R.choice(LIQUIDS), R.choice([2.5, 5, 7.5, 10, 15])
        amount, words = f"{n:g} ml", R.choice([f"{n:g} ml", f"{n:g}ml"])
    else:
        medicine, unit = R.choice(MEDICINES), R.choice(["tablet", "tablet", "capsule"])
        n = R.choice([1, 1, 1, 2, 2, 3, 0.5]) if unit == "tablet" else R.choice([1, 1, 2])
        amount = f"{n:g} {unit}"
        words = R.choice(["half a tablet", "1/2 tablet", "½ tablet"]) if n == 0.5 else f"{count(n)} {unit}{'s' * (n > 1)}"
    times, food, days = R.choice([1, 2, 2, 3, 3, 4]), R.choice(["before", "after"]), R.choice([3, 5, 6, 7, 10, 14, 21, 28, 30, 60])
    length = f"{count(days)} days"
    if days % 7 == 0 and R.random() < 0.6:
        length = f"{count(days // 7)} week{'s' * (days > 7)}"
    every = R.choice(TIMES[times])
    words_for = {"m": medicine, "a": words, "t": every, "T": every[0].upper() + every[1:], "f": R.choice(FOOD[food]), "d": length}
    return words_for, {"amount": amount, "times_per_day": times, "days": days, "food": food}


# The same job in the shorthand doctors really write. None of these names appear in notes_desk.json.
DESK_TABLETS = ["Tab. Azee 500", "Tab. Pantocid 40 mg", "Tab. Combiflam", "Tab. Okacet 10 mg", "Tab Taxim O 200", "Tab. Glynase 5 mg", "Tab. Stamlo 5",
                "Cap. Rablet D", "Cap. Nexpro 40 mg", "Tab. Cilacar 10 mg", "Tab. Limcee 500 mg", "Cap. Evion 400", "T. Emeset 4 mg", "Tab. Rantac 150"]
DESK_SYRUPS = ["Syp. Benadryl", "Syp. Alex", "Syp. Ibugesic 100 mg/5 ml,", "Syp. Digene", "Syr. Cremaffin"]
PATTERNS = {"1-0-0": (1, "morning"), "0-1-0": (1, "afternoon"), "0-0-1": (1, "night"), "1-0-1": (2, "morning night"),
            "1-1-1": (3, "morning afternoon night"), "1-1-1-1": (4, "morning afternoon evening night")}
DESK_FOOD = {"after": ["PC", "after food", "after meals", "a/f"], "before": ["AC", "before food", "b/f", "30 mins before food"]}
DESK_EXTRAS = ["Complete the course.", "Avoid alcohol.", "Stop if rash.", "Do not drive.", "Drink plenty of fluids.", "", "", "", "", ""]
DESK_BEYOND = ["{m} 1-0-2 x {d} {f}", "{m} SOS for pain", "{m} 1-0-1 x {d}", "{m} BD x {d} {f}", "{m} 1-0-1 {f}", "{m} 1 tab once a week x 6 weeks {f}",
               "{m} 1-0-1 x 3 days then 1-0-0 x 3 days {f}", "{m} 1 tab alternate days x {d} {f}", "{m} 1-0-1 x {d} {f}, only if fever", "{m} x {d} {f}"]


def desk_line():
    n, food = R.choice([3, 5, 7, 10, 14, 15, 28, 30]), R.choice(["before", "after"])
    length = R.choice([f"{n} days", f"{n}d", f"{n}/7"] + ([f"{n // 7} wk{'s' * (n > 7)}"] if n % 7 == 0 else []) + (["1 month"] if n == 30 else []))
    facts = {"days": n, "food": food}
    words = {"d": length, "f": R.choice(DESK_FOOD[food])}
    if R.random() < 0.25:
        ml = R.choice([2.5, 5, 7.5, 10])
        words["m"], facts["amount"] = f"{R.choice(DESK_SYRUPS)} {ml:g} ml", f"{ml:g} ml"
        count, amount = 1, ""
    else:
        words["m"] = R.choice(DESK_TABLETS)
        unit = "capsule" if words["m"].startswith("Cap") else "tablet"
        count = R.choice([1, 1, 1, 1, 2])
        facts["amount"], amount = f"{count} {unit}", f"{count} {unit[:3]} "
    if R.random() < 0.7:
        pattern = R.choice(list(PATTERNS))
        facts["times_per_day"], facts["when"] = PATTERNS[pattern]
        words["t"] = pattern.replace("1", str(count))
    else:
        short, times = R.choice([("OD", 1), ("BD", 2), ("TDS", 3), ("QID", 4), ("HS", 1), ("every 8 hours", 3), ("every 12 hrs", 2)])
        facts["times_per_day"], words["t"] = times, amount + short
        if short == "HS":
            facts["when"] = "bedtime"
    return words, facts


def desk_notes(name, complete, beyond, used):
    notes = []
    while len(notes) < complete:
        words, facts = desk_line()
        shape = R.choice(["{m} {t} x {d} {f}", "{m} {t} {f} x {d}", "{m} {t}, {f}, {d}"])
        note = f"{shape.format(**words)}. {R.choice(DESK_EXTRAS)}".strip()
        if note not in used | {n["note"] for n in notes}:
            notes.append({"split": name, "note": note, **facts})
    for i in range(beyond):
        words, facts = desk_line()
        words["m"] = R.choice(DESK_TABLETS)
        notes.append({"split": name, "note": DESK_BEYOND[i % len(DESK_BEYOND)].format(**words), **facts, "person": True})
    return notes


SETS = {"big": (2027, 160, 40), "final": (2028, 100, 20), "desk2": (2029, 100, 30), "desk3": (2030, 100, 30), "desk4": (2031, 20, 5), "desk5": (2032, 60, 15), "desk6": (2033, 60, 15)}  # seed, complete notes, notes beyond the agents


def main():
    name = sys.argv[1]
    seed, complete, beyond = SETS[name]
    R.seed(seed)
    here = Path(__file__).parent
    if name.startswith("desk"):
        earlier = {"desk3": ("desk2",), "desk4": ("desk2", "desk3"), "desk5": ("desk2", "desk3", "desk4"), "desk6": ("desk2", "desk3", "desk4", "desk5")}.get(name, ())
        used = {n["note"] for file in earlier for n in json.loads((here / f"notes_{file}.json").read_text("utf-8"))}
        return save(here, name, desk_notes(name, complete, beyond, used))
    # Never reuse a note from an earlier set, because earlier sets were used for tuning.
    earlier = ["notes_pilot.json"] + (["notes_big.json"] if name == "final" else [])
    used = {n["note"] for file in earlier for n in json.loads((here / file).read_text("utf-8"))}
    notes = []
    while len(notes) < complete:
        words, facts = parts()
        note = (R.choice(SHAPES).format(**words) + " " + R.choice(EXTRAS)).strip()
        if note not in used | {n["note"] for n in notes}:
            notes.append({"split": name, "note": note, **facts})
    for i in range(beyond):
        words, facts = parts()
        notes.append({"split": name, "note": BEYOND[i % len(BEYOND)].format(**words), **facts, "person": True})
    save(here, name, notes)


def save(here, name, notes):
    R.shuffle(notes)
    (here / f"notes_{name}.json").write_text(json.dumps(notes, indent=0, ensure_ascii=False), "utf-8")
    print(len(notes), "notes")


if __name__ == "__main__":
    main()
