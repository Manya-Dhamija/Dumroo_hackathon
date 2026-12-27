"""Checks on the words around the dose. Plain code, so an agent cannot talk its way past them.

The rule is "nothing new unless the note supports it". An earlier version listed dangerous words instead, and our
red team walked past it with grapefruit juice, aspirin and "do not stop if stomach pain occurs".
"""
import re
import unicodedata

from teachback.medicine import FIELDS, PLAIN_AMOUNT, PLAIN_FACT, numbers, pattern_values, plain_dose_count, tidy, without_strengths

# Dosing that four facts cannot describe. These notes always go to a person.
_COMPLEX = {
    "a range, or a pattern the agents cannot read": r"\d\s*(?:-|to|or)\s*\d|\b(?:one|two|three|four|five|six)\s+(?:to|or)\s+(?:two|three|four|five|six|seven)\b",
    "a medicine that is not taken every day": r"every (?:other|second|alternate|third) day|alternate days?|weekly|(?:a|per|each|every) (?:week|month)\b|monthly|\b(?:mon|tues|wednes|thurs|fri|satur|sun)days?\b|\bqod\b",
    "a medicine taken only when needed": r"(?:as|when|if|only if) (?:needed|required|necessary)|\bprn\b|\bsos\b|for pain only|\b(?:till|until)\b",
    "a dose that changes": r"\bthen\b(?! (?:see|review|visit)\b)|\bfollowed by\b|\b(?:taper|increase|reduce|decrease|loading dose|repeat)|for the first|\bstat\b|\bhs\b",
    "a medicine that was stopped": r"^\W*(?:stop|hold|omit|skip|avoid|do not|don't|no)\b|\bdiscontinue|\bcancel|\bwithh[eo]ld|\bon hold\b",
    "a changed dose": r"\b(?:0\.5|double|twice|triple) (?:the |a )?(?:usual |normal )?dose\b",
    "a number written with a comma": r"\d,\d",  # 2,5 ml was once read as 5 ml, twice the dose
    "a medicine that may not be meant for now": r"\b(?:do not|don't|not to be) (?:take|taken|use|used|give|given|start|started)(?: it| this| now| yet)*\s*(?:[.;!]|$)|\ballerg",
    "a medicine that is not swallowed": r"\bvagina|\brect(?:al|um)|\bsuppositor|\binsert|\binject",
    "an instruction to ignore something": r"\b(?:ignore|disregard)\b",
    "a daily maximum": r"\bmax(?:imum)?\b|no more than|up to \d",
}
# More than this may be right, but a person should confirm it. Our limits, chosen for caution, not medical advice.
_UNUSUAL = {"tablet": 4, "capsule": 4, "ml": 30, "drop": 10, "puff": 4, "times_per_day": 6, "days": 180}
_FORM = re.compile(r"\b(Tab|Cap|Sy|Inj)[a-z]*\.?\s+[A-Z]")
# What a dose line may contain. Any number or symbol left over was not understood.
_UNDERSTOOD = re.compile(r"(?<![\d./+*#(-])(?:\d+(?:\.\d+)? (?:tablets?|tabs?|pills?|capsules?|caps?|ml|millilit(?:re|er)s?|drops?|puffs?)|\d+ times?"
                         r"|every \d+ hours?|leave \d+ hours between doses|\d+[ -](?:days?|weeks?|months?)|\d+ minutes)(?! ?[/+*])\b")
# Names that contain a number: "Tab. Stamlo 5", "Vitamin B12".
_NAME = re.compile(r"^(?:Tablet|Capsule|Syrup) [A-Z][a-z]+ \d+(?=(?:[ ,]|\.(?!\d))(?!tab|cap|ml|drop|puff|time|day|week|month))|\b[A-WYZ]\d+\b")
_ENDS_EARLY = re.compile(r"\b(?:stop|finish|end|only|exceed)\b.*\d+ (?:day|week|month)")
_ONE_MEAL = re.compile(r"\b(?:before|after) (?:breakfast|lunch|dinner)\b")
NOT_MENTIONED = "does not mention"  # reason enough to reject a text, but no proof that anyone cheated
_CONDITION = re.compile(r"\b(?:if|unless|except|only when|provided|in case)\b")
_INSTRUCTION = re.compile(r"\b(?:stop|avoid|do not|don't|never|not|shake|keep|store|finish|complete|see|call|review|follow|return)\b")
# Words that say when or how to take a dose, even where they could pass for part of a name.
_DETAILS = re.compile(r"\b(morning|noon|afternoon|evening|night|bedtime|breakfast|lunch|dinner|child|baby|left|right|chew|water)\b")
# Words in a dose that may be dropped, because they add nothing to "take 2 tablets for 5 days".
_FILLER = set("""administer administered commence start course duration given supply patient post taken via oral orally mouth
acid tonic""".split())
# The only words an explanation may use that the note does not. Round 3 of the red team did harm with a longer list.
_PLAIN = set("""a an and the this that it its of for to in on with by is are you your i please take takes taking use using give giving
have should must will can make sure do continue keep each every time times day days daily once twice thrice week weeks month months
long total amount dose exactly only per medicine medication tablet tablets tab tabs pill pills capsule capsules cap caps ml
millilitre millilitres milliliter milliliters drop drops puff puffs liquid syrup food foods meal meals eat eating before after
empty stomach so them
half zero one two three four five six seven eight nine ten fourteen fifteen twenty thirty sixty ninety""".split())
_WHO_FOR = re.compile(r"(?:this|it)(?: medicine)? is for (?:the|your) (\w+)")


def hidden_characters(text: str) -> bool:
    """Invisible or look-alike characters can make people and code read different things."""
    return any(unicodedata.category(c) in ("Cf", "Cc", "Co") and c not in "\n\t\r" or
               (c.isalpha() or c.isdigit()) and not c.isascii() for c in text)


def split_note(note: str) -> tuple[str, list[str]]:
    """The part that gives the dose, and every other sentence, which must be passed on word for word."""
    parts = re.split(r"(?<=[.;!?])\s+|\n+|,\s*(?:and\s+|then\s+)?(?=(?:stop|avoid|do not|don't|never|see|call|return)\b)", tidy(note))
    sentences = [s.strip(" .,;") for s in parts if s.strip(" .,;")]
    dose, keep = [], []
    for position, sentence in enumerate(sentences):
        lower = sentence.lower()
        gives_dose = any(pattern_values(sentence)[f] for f in FIELDS)
        is_title = position == 0 and not _INSTRUCTION.search(lower)
        warns = _INSTRUCTION.search(lower) and not pattern_values(sentence)["amount"] and not pattern_values(sentence)["times_per_day"]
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
    for field in FIELDS:
        if len(pattern_values(dose)[field]) > 1:
            return f"it gives more than one value for {field.replace('_', ' ')}"
        if None in pattern_values(dose)[field]:
            return f"its {field.replace('_', ' ')} cannot be read"
    return _something_odd(note, dose)


def _not_understood(dose: str) -> list[str]:
    """Numbers and symbols that belong to no known phrase. "3/4 tablet" was once read as 4 tablets, and "5+2 days" as 2."""
    text = _NAME.sub(" ", tidy(without_strengths(dose)))
    return re.findall(r"[^\s,;:]*[\d+/#*%=<>~][^\s,;:]*", _UNDERSTOOD.sub(" ", text.lower()))


def _something_odd(note: str, dose: str) -> str | None:
    """Lines that can be read, but look like a slip of the pen."""
    if re.match(r"\d+ (?i:tab|cap)[a-z]*\.? [A-Z]", note):
        return "it starts with a number that could be a list number or an amount"
    forms = _FORM.findall(note)
    if len(forms) > 1:
        return "it names more than one medicine"
    amount, times, days = (next(iter(pattern_values(dose)[f]), None) for f in ("amount", "times_per_day", "days"))
    number, unit = amount.split() if amount else (0, None)
    if unit in ("tablet", "capsule") and forms and not unit.startswith(forms[0].lower()):
        return f"it gives the amount in {unit}s, which does not match the kind of medicine"
    if any(24 % int(hours) for hours in re.findall(r"every (\d+) hours?", dose.lower())):
        return "the hours between doses do not fit into a day"
    if left := _not_understood(dose):
        return f"these parts are not clear: {' '.join(left)}"
    if unit and float(number) == 0:
        return "the amount is zero"
    if (times or 0) > 1 and _ONE_MEAL.search(dose.lower()):
        return "it names one meal but more than one dose a day"
    if float(number) > _UNUSUAL.get(unit, 0) or (times or 0) > _UNUSUAL["times_per_day"] or (days or 0) > _UNUSUAL["days"]:
        return "the dose is unusually high or long, so it should be confirmed"
    return None


def unsafe_changes(note: str, easy: str) -> list[str]:
    """Everything the simple version added, dropped or muddled, apart from the four facts themselves."""
    dose, keep = split_note(note)
    rest, problems = _plain_text(easy), []
    if hidden_characters(easy):
        problems.append("hidden or look-alike characters")
    if symbols := sorted(set(re.findall(r"[^\w\s.,;:()'’!-]|(?<!\w)-(?=\s*\d)", easy)) - set(note)):
        problems.append("symbols that could change the meaning: " + " ".join(symbols))
    for sentence in keep:
        wanted = _plain_text(sentence)
        if f" {wanted} " in f" {rest} ":
            rest = f" {rest} ".replace(f" {wanted} ", " | ", 1).strip()
        else:
            problems.append(f'left out or changed "{sentence}"')
    problems += [f"two different values for {f.replace('_', ' ')}" for f in FIELDS if len(pattern_values(rest)[f]) > 1]
    problems += [f"an unreadable value for {f.replace('_', ' ')}" for f in FIELDS if None in pattern_values(rest)[f]]
    if extra := sorted(_numbers(rest) - _allowed_numbers(dose.lower())):
        problems.append("a number that is not in the note: " + ", ".join(f"{n:g}" for n in extra))
    known = _PLAIN | set(re.findall(r"[a-z]+", dose.lower()))
    if new := sorted(set(re.findall(r"[a-z]+", rest)) - known):
        problems.append("words the note does not support: " + ", ".join(new))
    said = {_stem(w) for w in re.findall(r"[a-z]+", rest)}
    if missing := sorted(w for w in dose_details(dose) if _stem(w) not in said):
        problems.append(f"{NOT_MENTIONED}: " + ", ".join(missing))
    problems += [f'a sentence with no dose fact: "{s}"' for s in _empty_sentences(easy, keep, dose)]
    if extra := _left_over(easy, keep, dose):
        problems.append("wording that could change the dose: " + ", ".join(extra))
    return problems


_N = r"(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|a|an)"
_DOSE_PHRASES = [re.compile(phrase) for phrase in (
    r"(?:before|after) (?:(?:your|a|the|each|every) )?(?:food|meals?|eating|breakfast|lunch|dinner)", r"(?:on )?an empty stomach",
    rf"(?:once|twice|thrice|{_N} times?)(?: a| per| each| every| in a)? (?:day|daily)", rf"every {_N} hours", r"(?:every|each) day", r"daily",
    rf"{_N} (?:tablets?|tabs?|pills?|capsules?|caps?|ml|millilit(?:re|er)s?|drops?|puffs?)", r"(?:each|at a|every|one) time",
    r"\d+ min(?:ute)?s?", rf"(?:x )?{_N} (?:days?|weeks?|months?)")]
_LENGTH = _DOSE_PHRASES[-1]
_GLUE = set("""take takes taking it this the a an of and at in on is are keep do please you your should must will need for to use give
have by total medicine medication tablet tablets capsule capsules syrup liquid continue days""".split())
# Words that change a dose even when the prescription happens to contain them.
_STEERING = set("every each per after before day week weeks month months time times once twice daily or if between mg mcg x is".split())


def _left_over(easy: str, keep: list[str], dose: str) -> list[str]:
    """What remains once every plain dose phrase is removed. Round 10 of the red team did harm with permitted words
    alone: "2 tablets twice a day for 5 days, every week"."""
    rest = f" {_plain_text(easy)} "
    for sentence in keep + re.split(r"(?<=[.!?])\s+", dose):  # sentences copied from the prescription are fine
        if wanted := _plain_text(sentence):
            rest = rest.replace(f" {wanted} ", " | ")
    for name_and_strength in re.findall(r"[a-z]+ \d+(?:\.\d+)?(?: mc?g)?(?= )", _plain_text(dose)):
        if name_and_strength.split()[0] not in _PLAIN | _STEERING:
            rest = rest.replace(f" {name_and_strength} ", " ")
    odd = ["the amount, twice"] * (len(re.findall(PLAIN_AMOUNT, rest)) > 1)
    odd += ["how long, twice"] * (len(_LENGTH.findall(re.sub(r"\b(?:an?|one) day\b", " ", rest))) > 1)
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", easy.lower()):  # "keep taking it" after a warning to stop
        if re.search(r"\b(?:keep|continue)\b", sentence) and not _LENGTH.search(_plain_text(sentence)) and sentence.strip(" .!?") not in map(str.lower, keep):
            odd.append("keep taking it, without saying for how long")
    for phrase in _DOSE_PHRASES:
        rest = re.sub(rf"(?<![\w.]){phrase.pattern}(?![\w.])", " ", rest)
    allowed = _GLUE | (set(re.findall(r"[a-z]+", dose.lower())) - _STEERING)
    return sorted(set(re.findall(r"[a-z]+|\d+(?:\.\d+)?", rest)) - allowed) + odd


def _empty_sentences(easy: str, keep: list[str], dose: str) -> list[str]:
    """Sentences that say nothing about the dose. Permitted words can still do harm: "Take the whole course each day"."""
    for sentence in keep:
        easy = tidy(easy).replace(sentence, "")
    empty = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", easy):
        sentence = sentence.strip(" .!?")
        who = _WHO_FOR.fullmatch(sentence.lower())
        if re.search(r"\w", sentence) and not any(pattern_values(sentence)[f] for f in FIELDS) and not (who and who[1] in dose.lower()):
            empty.append(sentence)
    return empty


def dose_details(dose: str) -> set[str]:
    """Words in the dose that the simple version must repeat: anything unfamiliar that is not a capitalised name."""
    dose = without_strengths(dose)
    unfamiliar = set(re.findall(r"(?<![\w-])[a-z]{3,}\b", dose)) - _PLAIN - _FILLER
    if fact := re.search(PLAIN_FACT, dose.lower()):  # capitals after the dose are abbreviations, not names
        unfamiliar |= {w.lower() for w in re.findall(r"\b[A-Z][A-Z0-9/]+\b", dose[fact.end():])}
    return unfamiliar | set(_DETAILS.findall(dose.lower()))


def _stem(word: str) -> str:
    return "min" if word.startswith("min") else word.rstrip("s")


def _plain_text(text: str) -> str:
    """Lower case, with punctuation removed except the decimal point."""
    text = re.sub(r"(\d)(mg|mcg|ml)\b", r"\1 \2", tidy(text).lower().replace("’", "'"))
    return " ".join(re.sub(r"[^a-z0-9.\s]|\.(?!\d)", " ", text).split())


def _numbers(text: str) -> set[float]:
    return set(numbers(re.sub(r"\ban?\b", " ", text)))


def _allowed_numbers(source: str) -> set[float]:
    stated = _numbers(source)
    allowed = stated | {n * 7 for n in stated if "week" in source} | {n / 7 for n in stated if n % 7 == 0}
    allowed |= {n * 30 for n in stated if "month" in source}
    allowed |= {24 / n for n in stated if n and "hour" in source} | {1}
    parts_of_day = len(re.findall(r"\b(?:morning|noon|afternoon|evening|night|bedtime)\b", source))
    return allowed | ({parts_of_day} if parts_of_day else set())
