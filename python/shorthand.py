"""Prescription shorthand, written out in full by code before any agent reads it.

"Tab. Pan 40 1-0-1 x 5d AC" means one tablet in the morning and at night for 5 days before food. A small model
guesses at this; the rules are fixed, so code does it. Anything not covered here is left as it is, and unclear
notes go to a person.
"""
import re

_FORMS = {"tablet": r"(?:Tablet|Tab|T)", "capsule": r"(?:Capsule|Cap)", "syrup": r"(?:Syrup|Syp|Syr)"}
_MEANINGS = [(re.compile(pattern, flags), meaning) for pattern, meaning, flags in (
    (r"(?<![\d/])(\d+)(days?|weeks?|months?|tablets?|tabs?|capsules?|caps?|drops?|puffs?|ml)\b", r"\1 \2", re.I),
    (r"\b(\d+)\s*/\s*7\b", r"\1 days", 0),
    (r"\b(\d+)\s*d\b", r"\1 days", re.I),
    (r"\b(\d+)\s*wks?\b", r"\1 weeks", re.I),
    (r"\bx\s*(?=\d+ (?:days?|weeks?|months?)\b)", "for ", re.I),  # the small model could not read "food x 2 weeks"
    (r"\bmins?\b\.?", "minutes", re.I),
    (r"\b(?:OD|od)\b", "once daily", 0),
    (r"\b(?:BD|BID)\b", "twice daily", re.I),
    (r"\b(?:TDS|TID)\b", "3 times daily", re.I),
    (r"\b(?:QID|QDS)\b", "4 times daily", re.I),
    (r"\bAC\b|(?<!\d )\bac\b|\bb/f\b", "before food", 0),
    (r"\bPC\b|(?<!\d )\bpc\b|\ba/f\b", "after food", 0),
    (r"\bA/D\b", "on alternate days", 0),
)]
_ANY_CASE = re.compile(r"^(tablet|tab|capsule|cap|syrup|syp|syr)\b(\.?)\s*([a-z][\w-]*)", re.I)
_COUNT = r"(?:\d+(?:\.\d+)?(?:/\d)?|½)"
_DAY_PATTERN = re.compile(rf"(?<![\d/½-]){_COUNT}(?:\s?-\s?{_COUNT}){{2,3}}(?![\d/½-])")
_PARTS = {3: ("in the morning", "in the afternoon", "at night"),
          4: ("in the morning", "in the afternoon", "in the evening", "at night")}
_HAS_AMOUNT = re.compile(r"(?<!/)\b\d+(?:\.\d+)?\s*(?:ml|tablets?|tabs?|capsules?|caps?|drops?|puffs?)\b", re.I)
_EVERY = re.compile(r"\bevery\s+(\d+|two|three|four|six|eight|twelve)\s*h(?:ou)?rs?\b", re.I)
_HOURS = {"two": 2, "three": 3, "four": 4, "six": 6, "eight": 8, "twelve": 12}


def usual_capitals(line: str) -> str:
    """"TAB. CROCIN" and "tab crocin" as "Tab. Crocin", because capitals are how code tells names from instructions."""
    return _ANY_CASE.sub(lambda m: f"{m[1].capitalize()}{m[2]} {m[3] if m[3][1:].lower() != m[3][1:] and not m[3].isupper() else m[3].capitalize()}", line)


def expand(note: str) -> str:
    """The same instructions without shorthand. Running it twice changes nothing."""
    note = usual_capitals(" ".join(note.split()))
    form = next((f for f, short in _FORMS.items() if re.match(rf"{short}\b\.?\s", note)), None)
    if form:
        note = re.sub(rf"^{_FORMS[form]}\b\.?\s+", f"{form.capitalize()} ", note)
    note, when = _spell_out_day_pattern(note, form)
    if not when and re.search(r"\bHS\b", note):  # with 1-0-0 as well, the two may disagree, so a person decides
        note, when = re.sub(r"\bHS\b", "once daily", note), "Take it at bedtime."
    for pattern, meaning in _MEANINGS:
        if meaning == "once daily" and re.search(r"\beyes?\b", note, re.I):
            continue  # on eye drops OD can mean the right eye, so it is left for a person
        note = pattern.sub(meaning, note)
    # The pilot of H5 showed that the model often reads "every 8 hours" as once a day.
    note, gap = _spell_out_interval(note)
    extra = " ".join(s for s in (when, gap) if s)
    return f"{note.rstrip(' .')}. {extra}" if extra else note


def _spell_out_day_pattern(note: str, form: str | None) -> tuple[str, str]:
    """Turn 1-0-1 into an amount, a number of times, and a sentence saying when."""
    patterns = _DAY_PATTERN.findall(note)
    if len(patterns) != 1:
        return note, ""  # none, or a dose that changes, which a person must explain
    doses = [d.strip() for d in patterns[0].split("-")]
    taken = [d for d in doses if d != "0"]
    if not taken or len(set(taken)) > 1:
        return note, ""  # uneven doses such as 1-0-2
    if _HAS_AMOUNT.search(note) and taken[0] == "1":
        amount = ""  # "5 ml 1-0-1" already says how much
    elif form in ("tablet", "capsule") and not _HAS_AMOUNT.search(note):
        amount = f"{taken[0]} {form}{'s' * (taken[0] not in ('1', '½', '1/2', '0.5'))} "
    else:
        return note, ""
    times = f"{len(taken)} times a day" if len(taken) > 1 else "once a day"
    parts = [part for part, dose in zip(_PARTS[len(doses)], doses) if dose != "0"]
    when = " and ".join([", ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else parts)
    return re.sub(r"\s*,?\s*" + re.escape(patterns[0]), f", {amount}{times}", note, count=1), f"Take it {when}."


def _spell_out_interval(note: str) -> tuple[str, str]:
    """Turn "every 8 hours" into "3 times a day", and a sentence that keeps the spacing."""
    match = _EVERY.search(note)
    hours = (_HOURS.get(match[1].lower()) or int(match[1])) if match else 0
    if not hours or 24 % hours or len(_EVERY.findall(note)) > 1:
        return note, ""
    times = f"{24 // hours} times a day" if hours < 24 else "once a day"
    return _EVERY.sub(times, note), f"Leave {hours} hours between doses."
