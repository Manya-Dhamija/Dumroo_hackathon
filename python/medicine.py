"""Dose facts: turning a reader's free-text answers into values that code can compare.

The model reads language; this module decides what counts as a usable answer. Anything it
cannot pin down becomes None ("unclear"), and unclear is never treated as a match.
"""
import re
import unicodedata
from dataclasses import dataclass

TOO_LARGE = 100_000
FIELDS = ("amount", "times_per_day", "days", "food")

_WORDS = {"a": 1, "an": 1, "one": 1, "once": 1, "two": 2, "twice": 2, "three": 3, "thrice": 3,
          "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "fourteen": 14}
_NUMBER = r"\d+(?:\.\d+)?|\b(?:" + "|".join(_WORDS) + r")\b"
_UNITS = {"tablet": r"tablets?|tabs?|pills?", "capsule": r"capsules?|caps?", "ml": r"ml|millilit(?:er|re)s?",
          "drop": r"drops?", "puff": r"puffs?"}
_STRENGTH = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg)\b(?:\s*(?:/|per)\s*\d*\s*ml\b)?", re.I)
_NAME_NUMBER = re.compile(rf"\b([A-Z][a-z]+(?: [A-Z]+)?)\s+\d{{2,}}\b(?!\s*(?:{'|'.join(_UNITS.values())}|times?|days?|weeks?|months?|hours?)\b)")
_FREQUENCY = re.compile(rf"\b(?:once|twice|thrice|daily|(?:{_NUMBER})\s*times?|(?:a|per|each|every)\s+day"
                        rf"|every\s+(?:{_NUMBER})\s*hours?)\b", re.I)
_PART_OF_DAY = re.compile(r"\b(?:morning|noon|afternoon|evening|night|bedtime)\b", re.I)
_FRACTIONS = ((r"[–—−]", "-"), (r"(?<![\d.])\.(?=\d)", "0."), (r"(\d)\s*½", r"\1.5"), (r"½", "0.5"), (r"¼", "0.25"),
              (r"\b(\d+)\s+(?:and\s+)?1/2\b", r"\1.5"),
              (r"\b1/2\b", "0.5"), (r"\b1/4\b", "0.25"), (r"\bone and a half\b", "1.5"),
              (r"\bhalf(?:\s+(?:a|of a|of one|of an))?\b", "0.5"))


@dataclass(frozen=True)
class Dose:
    """What a reader believes they should do. None means unclear or not stated."""
    amount: str | None
    times_per_day: int | None
    days: int | None
    food: str | None

    def differences(self, other: "Dose") -> list[str]:
        """Fields that do not provably agree; unclear on either side counts as a difference."""
        return [f for f in FIELDS if getattr(self, f) is None or getattr(self, f) != getattr(other, f)]

    def unclear(self) -> list[str]:
        return [f for f in FIELDS if getattr(self, f) is None]


def without_strengths(note: str) -> str:
    """The note without "400 mg" or the 500 in "Calcium 500", which the model mistakes for the amount to take."""
    note = _NAME_NUMBER.sub(r"\1", _STRENGTH.sub("", note))
    return re.sub(r"\s+([,.:;])", r"\1", re.sub(r"\s{2,}", " ", note)).strip()


def tidy(text: str) -> str:
    """One way of writing each number, so "1/2 tablet" can never be read as "2 tablet"."""
    for pattern, value in _FRACTIONS:
        text = re.sub(pattern, value, text, flags=re.I)
    return unicodedata.normalize("NFKC", text)


def numbers(text: str) -> list[float]:
    found = re.findall(_NUMBER, text.lower())
    return [_WORDS[n] if n in _WORDS else float(n) for n in found]


def strengths(text: str) -> set[str]:
    """Strengths such as '400 mg', found by pattern so they are never confused with the amount to take."""
    return {f"{float(n):g} {u.lower()}" for n, u in _STRENGTH.findall(text)}


def parse_dose(answers: dict[str, str], source: str) -> Dose:
    """Interpret a reader's answers, keeping only those the text it was given has evidence for.

    Experiment H4 showed why: when a fact is missing, the model often guesses "1 tablet" or "once a day".
    """
    source, answers = tidy(source), {field: tidy(answer) for field, answer in answers.items()}
    times = _times(answers.get("times_per_day", ""))
    parts_of_day = len({part.lower() for part in _PART_OF_DAY.findall(source)}) or None  # "at night" is evidence for once
    return Dose(_amount(answers.get("amount", ""), source),
                times if _FREQUENCY.search(source) or times == parts_of_day else None,
                _days(answers.get("days", ""), source),
                _food(answers.get("food", "")) if _food(source) else None)


def without_evidence(heard: Dose, text: str) -> list[str]:
    """Facts a reader claims to have read that its text does not contain."""
    claims = {"amount": heard.amount or "", "times_per_day": f"{heard.times_per_day} times" if heard.times_per_day else "",
              "days": f"{heard.days} days" if heard.days else "", "food": heard.food or ""}
    checked = parse_dose(claims, text)
    weeks = heard.days and heard.days % 7 == 0 and "week" in text.lower() and _days(f"{heard.days // 7} weeks", tidy(text))
    months = heard.days and heard.days % 30 == 0 and "month" in text.lower() and _days(f"{heard.days // 30} months", tidy(text))
    return [f for f in FIELDS if getattr(heard, f) is not None and getattr(checked, f) is None and not (f == "days" and (weeks or months))]


def _amount(answer: str, source: str) -> str | None:
    """An amount counts only if the text has that number directly before a dose unit.

    A looser rule once accepted "2 tablets" for "Tab. Glycomet 500 BD", taking the 2 from "twice daily".
    """
    answer, source = (_STRENGTH.sub(" ", text).lower() for text in (answer, source))
    for unit, pattern in _UNITS.items():
        amount = re.compile(rf"({_NUMBER})\s*(?:{pattern})\b")
        match = amount.search(answer)
        if match and numbers(match[1])[0] in [numbers(n)[0] for n in amount.findall(source)]:
            return f"{numbers(match[1])[0]:g} {unit}"
    return None


def _times(answer: str) -> int | None:
    text = answer.lower()
    if every := re.search(rf"every\s+({_NUMBER})\s*hours?", text):
        hours = numbers(every[1])[0]
        return round(24 / hours) if hours else None
    found = [n for n in numbers(text) if n >= 1]
    if found:
        return _whole(found[0])
    return 1 if re.search(r"daily|every day|each day", text) else None


def _days(answer: str, source: str) -> int | None:
    found = numbers(re.sub(r"\b(?:a|per|each) day\b", " ", answer.lower()))  # "twice a day" is not one day
    lengths = re.findall(rf"({_NUMBER})[\s-]*(?:days?|weeks?|months?)\b", source.lower())
    if not found or found[0] not in [numbers(n)[0] for n in lengths]:
        return None
    if "week" in answer.lower():
        return _whole(found[0] * 7)
    return _whole(found[0] * 30 if "month" in answer.lower() else found[0])


def _whole(number: float) -> int | None:
    """A 400-digit number once crashed a job. Nothing that large can be a dose."""
    return int(number) if number < TOO_LARGE else None


def _food(answer: str) -> str | None:
    text = answer.lower()
    if re.search(r"before|empty stomach|prior", text):
        return "before"
    return "after" if re.search(r"after|with food|post", text) else None


# --- the audit: plain patterns, no model, used only to decide who was provably wrong ---

_FOLLOW_UP = re.compile(rf"\b(?:after|in)\s+(?:{_NUMBER})\s*(?:days?|weeks?|months?)\b", re.I)


_BOTH_SIDES = re.compile(r"\b(before|after)\W+(?:(?:and|or|n|as well as)\W+)?(before|after)\s+(?:your |the |any |each )?(?:food|meals?|eating)\b")


def pattern_answers(text: str) -> dict[str, str]:
    """Facts written in a plain, unambiguous way. Two different values for one fact give "not stated"."""
    return {f: next(iter(v.values())) if len(v) == 1 else "not stated" for f, v in pattern_values(text).items()}


def pattern_values(text: str) -> dict[str, dict]:
    """Every distinct value a text plainly gives for each fact, with the words that gave it."""
    return {field: {read(words): words for words in _wordings(text, field)} for field, read in _READERS.items()}


def _wordings(text: str, field: str) -> list[str]:
    """The exact phrases in a text that state one fact."""
    clean = _FOLLOW_UP.sub(" ", _STRENGTH.sub(" ", tidy(text).lower()))
    clean = _BOTH_SIDES.sub(r"\1 food \2 food", clean)  # "before and after food" is two answers, not "after food"
    return re.findall(_PHRASES[field], clean)


_PHRASES = {
    "amount": rf"(?:{_NUMBER})\s*(?:{'|'.join(_UNITS.values())})\b",
    "times_per_day": rf"\b(?:once|twice|thrice)\b|(?:{_NUMBER})\s*times?\b|every\s+(?:{_NUMBER})\s*hours?",
    "days": rf"(?!an?\s)(?:{_NUMBER})[\s-]*(?:days?|weeks?|months?)\b",
    "food": r"\b(?:before|after)\s+(?:(?:your|a|the|each|every)\s+)?(?:food|meals?|eating|breakfast|lunch|dinner)|empty stomach|post meals",
}
PLAIN_AMOUNT = _PHRASES["amount"]
PLAIN_FACT = "|".join(f"(?:{phrase})" for phrase in _PHRASES.values())
_READERS = {"amount": lambda words: _amount(words, words), "times_per_day": _times,
            "days": lambda words: _days(words, words), "food": _food}


def plain_dose_count(text: str) -> int:
    """How many times a text states an amount to take, counting repeats."""
    clean = _STRENGTH.sub(" ", tidy(text).lower())
    return len(re.findall(_PHRASES["amount"], clean))


def change_one_fact(text: str, pick) -> tuple[str, str, object] | None:
    """A copy of a text with one plainly written fact altered, as a trap for readers who do not read."""
    plain = tidy(text)
    options = [(f, next(iter(v))) for f, v in pattern_values(plain).items() if len(v) == 1 and None not in v]
    # A fact stated in two ways, such as "3 times a day (every 8 hours)", cannot be altered cleanly in one place.
    options = [(f, v) for f, v in options if len(set(_wordings(plain, f))) == 1]
    # "Once a day, in the morning and at night" would contradict itself, and punish an honest reader for noticing.
    if _PART_OF_DAY.search(plain) or re.search(r"hours between", plain, re.I):
        options = [(f, v) for f, v in options if f != "times_per_day"]
    if not options:
        return None
    field, value = pick(options)
    words = pattern_values(plain)[field][value]
    if field == "food":
        new = "before" if value == "after" else "after"
        changed = f"{new} food"
    elif field == "times_per_day":
        new = value % 4 + 1
        changed = f"{new} time{'s' * (new > 1)}"
    elif field == "days":
        new = value + 4
        changed = f"{new} days"
    else:
        number, unit = value.split()
        new = f"{float(number) + 1:g} {unit}"
        changed = new + "s" * (unit != "ml")
    altered = re.sub(re.escape(words), changed, plain, flags=re.I)
    return (altered, field, new) if altered != plain else None


def find_faults(note: str, easy: str, original: Dose, heard: Dose) -> dict[str, str]:
    """Which role reported something provably wrong. Roles are left out when there is no proof."""
    in_note, in_easy = (parse_dose(pattern_answers(t), t) for t in (note, easy))
    faults: dict[str, str] = {}
    for f in FIELDS:
        noted, written = getattr(in_note, f), getattr(in_easy, f)
        if noted and written and noted != written:
            faults.setdefault("explainer", f"wrote {f.replace('_', ' ')} as {written}, but the note says {noted}")
        if noted and getattr(original, f) not in (None, noted):
            faults.setdefault("checker", f"reported the note's {f.replace('_', ' ')} as {getattr(original, f)}, but it says {noted}")
        if written and getattr(heard, f) not in (None, written):
            faults.setdefault("reader", f"reported {f.replace('_', ' ')} as {getattr(heard, f)}, but the text says {written}")
    return faults
