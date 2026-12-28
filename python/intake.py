"""Before any agent works: split a line into dose and warnings, and decide whether a person must explain it instead.

Plain code, so an agent cannot talk its way past it. When in doubt, the line goes to a person.
"""
import re
import unicodedata

from teachback.medicine import FIELDS, pattern_values, plain_dose_count, tidy, without_strengths

# Dosing that four facts cannot describe. These notes always go to a person.
_COMPLEX = {
    "a range, or a pattern the agents cannot read":
        r"\d\s*(?:-|to|or)\s*\d|\b(?:one|two|three|four|five|six)\s+(?:to|or)\s+(?:two|three|four|five|six|seven)\b",
    "a medicine that is not taken every day":
        r"every (?:other|second|alternate|third) day|alternate days?|weekly|(?:a|per|each|every) (?:week|month)\b|monthly"
        r"|\b(?:mon|tues|wednes|thurs|fri|satur|sun)days?\b|\bqod\b",
    "a medicine taken only when needed":
        r"(?:as|when|if|only if) (?:needed|required|necessary)|\bprn\b|\bsos\b|for pain only|\b(?:till|until)\b",
    "a dose that changes":
        r"\bthen\b(?! (?:see|review|visit)\b)|\bfollowed by\b|\b(?:taper|increase|reduce|decrease|loading dose|repeat)"
        r"|for the first|\bstat\b|\bhs\b",
    "a medicine that was stopped":
        r"^\W*(?:stop|hold|omit|skip|avoid|do not|don't|no)\b|\bdiscontinue|\bcancel|\bwithh[eo]ld|\bon hold\b",
    "a changed dose": r"\b(?:0\.5|double|twice|triple) (?:the |a )?(?:usual |normal )?dose\b",
    "a number written with a comma": r"\d,\d",  # 2,5 ml was once read as 5 ml, twice the dose
    "a medicine that may not be meant for now":
        r"\b(?:do not|don't|not to be) (?:take|taken|use|used|give|given|start|started)(?: it| this| now| yet)*\s*(?:[.;!]|$)|\ballerg",
    "a medicine that is not swallowed": r"\bvagina|\brect(?:al|um)|\bsuppositor|\binsert|\binject",
    "an instruction to ignore something": r"\b(?:ignore|disregard)\b",
    "a daily maximum": r"\bmax(?:imum)?\b|no more than|up to \d",
}
# More than this may be right, but a person should confirm it. Our limits, chosen for caution, not medical advice.
_UNUSUAL = {"tablet": 4, "capsule": 4, "ml": 30, "drop": 10, "puff": 4, "times_per_day": 6, "days": 180}

_FORM = re.compile(r"\b(Tab|Cap|Sy|Inj)[a-z]*\.?\s+[A-Z]")
_LIST_NUMBER = re.compile(r"\d+ (?i:tab|cap)[a-z]*\.? [A-Z]")
_EVERY_HOURS = re.compile(r"every (\d+) hours?")
# What a dose line may contain. Any number or symbol left over was not understood.
_UNDERSTOOD = re.compile(
    r"(?<![\d./+*#(-])(?:"
    r"\d+(?:\.\d+)? (?:tablets?|tabs?|pills?|capsules?|caps?|ml|millilit(?:re|er)s?|drops?|puffs?)"
    r"|\d+ times?|every \d+ hours?|leave \d+ hours between doses|\d+[ -](?:days?|weeks?|months?)|\d+ minutes"
    r")(?! ?[/+*])\b")
# Names that contain a number: "Tab. Stamlo 5", "Vitamin B12".
_NAME = re.compile(r"^(?:Tablet|Capsule|Syrup) [A-Z][a-z]+ \d+(?=(?:[ ,]|\.(?!\d))(?!tab|cap|ml|drop|puff|time|day|week|month))"
                   r"|\b[A-WYZ]\d+\b")
_ENDS_EARLY = re.compile(r"\b(?:stop|finish|end|only|exceed)\b.*\d+ (?:day|week|month)")
_ONE_MEAL = re.compile(r"\b(?:before|after) (?:breakfast|lunch|dinner)\b")
_CONDITION = re.compile(r"\b(?:if|unless|except|only when|provided|in case)\b")
_INSTRUCTION = re.compile(r"\b(?:stop|avoid|do not|don't|never|not|shake|keep|store|finish|complete|see|call|review|follow|return)\b")
_SENTENCE_END = re.compile(r"(?<=[.;!?])\s+|\n+|,\s*(?:and\s+|then\s+)?(?=(?:stop|avoid|do not|don't|never|see|call|return)\b)")


def hidden_characters(text: str) -> bool:
    """Invisible or look-alike characters can make people and code read different things."""
    def hidden(c):
        invisible = unicodedata.category(c) in ("Cf", "Cc", "Co") and c not in "\n\t\r"
        return invisible or (c.isalpha() or c.isdigit()) and not c.isascii()
    return any(map(hidden, text))


def split_note(note: str) -> tuple[str, list[str]]:
    """The part that gives the dose, and every other sentence, which must be passed on word for word."""
    sentences = [s.strip(" .,;") for s in _SENTENCE_END.split(tidy(note)) if s.strip(" .,;")]
    dose, keep = [], []
    for position, sentence in enumerate(sentences):
        values, instructs = pattern_values(sentence), _INSTRUCTION.search(sentence.lower())
        is_title = position == 0 and not instructs
        warns = instructs and not values["amount"] and not values["times_per_day"]
        gives_dose = any(values[f] for f in FIELDS)
        (dose if (gives_dose or is_title) and not warns else keep).append(sentence)
    return ". ".join(dose) + ".", keep


def why_a_person_is_needed(note: str) -> str | None:
    """A reason this note is beyond what the agents can safely explain, or None."""
    if hidden_characters(re.sub("[½¼]", "", note)):
        return "it contains hidden or look-alike characters"
    text = tidy(without_strengths(note)).lower()  # so "Calcium 500 - 2 tablets" is not read as 500 to 2
    for reason, pattern in _COMPLEX.items():
        if re.search(pattern, text):
            return f"it describes {reason}"
    dose, keep = split_note(note)
    if any(_ENDS_EARLY.search(sentence.lower()) for sentence in keep):
        return "a second instruction also says when to stop"
    if _CONDITION.search(dose.lower()):
        return "the dose depends on a condition"
    if plain_dose_count(note) > 1:
        return "it gives more than one amount, so it may cover several medicines"
    for field, values in pattern_values(dose).items():
        name = field.replace("_", " ")
        if len(values) > 1:
            return f"it gives more than one value for {name}"
        if None in values:
            return f"its {name} cannot be read"
    return _something_odd(note, dose)


def _something_odd(note: str, dose: str) -> str | None:
    """Lines that can be read, but look like a slip of the pen."""
    if _LIST_NUMBER.match(note):
        return "it starts with a number that could be a list number or an amount"
    forms = _FORM.findall(note)
    if len(forms) > 1:
        return "it names more than one medicine"
    values = pattern_values(dose)
    amount, times, days = (next(iter(values[f]), None) for f in ("amount", "times_per_day", "days"))
    number, unit = amount.split() if amount else (0, None)
    if unit in ("tablet", "capsule") and forms and not unit.startswith(forms[0].lower()):
        return f"it gives the amount in {unit}s, which does not match the kind of medicine"
    if any(24 % int(hours) for hours in _EVERY_HOURS.findall(dose.lower())):
        return "the hours between doses do not fit into a day"
    if left := _not_understood(dose):
        return f"these parts are not clear: {' '.join(left)}"
    if unit and float(number) == 0:
        return "the amount is zero"
    if (times or 0) > 1 and _ONE_MEAL.search(dose.lower()):
        return "it names one meal but more than one dose a day"
    if float(number) > _UNUSUAL.get(unit, 0) or any((v or 0) > _UNUSUAL[f] for f, v in (("times_per_day", times), ("days", days))):
        return "the dose is unusually high or long, so it should be confirmed"
    return None


def _not_understood(dose: str) -> list[str]:
    """Numbers and symbols that belong to no known phrase. "3/4 tablet" was once read as 4 tablets, and "5+2 days" as 2."""
    text = _NAME.sub(" ", tidy(without_strengths(dose)))
    return re.findall(r"[^\s,;:]*[\d+/#*%=<>~][^\s,;:]*", _UNDERSTOOD.sub(" ", text.lower()))
