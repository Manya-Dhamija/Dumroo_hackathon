"""After the Explainer has written: did the simple version add, drop or change anything around the dose?

Plain code, so an agent cannot talk its way past it. The rule is "nothing new unless the note supports it". An earlier
version listed dangerous words instead, and our red team walked past it with grapefruit juice, aspirin and "do not stop
if stomach pain occurs". `unsafe_changes` runs every check; each one below returns a list of problems.
"""
import re

from teachback.intake import hidden_characters, split_note
from teachback.medicine import FIELDS, PLAIN_AMOUNT, PLAIN_FACT, numbers, pattern_values, tidy, without_strengths

NOT_MENTIONED = "does not mention"  # reason enough to reject a text, but no proof that anyone cheated

# The only words an explanation may use that the note does not. Round 3 of the red team did harm with a longer list.
_PLAIN = set("""a an and the this that it its of for to in on with by is are you your i please take takes taking use using give giving
have should must will can make sure do continue keep each every time times day days daily once twice thrice week weeks month months
long total amount dose exactly only per medicine medication tablet tablets tab tabs pill pills capsule capsules cap caps ml
millilitre millilitres milliliter milliliters drop drops puff puffs liquid syrup food foods meal meals eat eating before after
empty stomach so them
half zero one two three four five six seven eight nine ten fourteen fifteen twenty thirty sixty ninety""".split())
# Words that say when or how to take a dose, even where they could pass for part of a name.
_DETAILS = re.compile(r"\b(morning|noon|afternoon|evening|night|bedtime|breakfast|lunch|dinner|child|baby|left|right|chew|water)\b")
# Words in a dose that may be dropped, because they add nothing to "take 2 tablets for 5 days".
_FILLER = set("""administer administered commence start course duration given supply patient post taken via oral orally mouth
acid tonic""".split())
# Words that change a dose even when the prescription happens to contain them.
_STEERING = set("every each per after before day week weeks month months time times once twice daily or if between mg mcg x is".split())
# Words that join dose phrases together.
_GLUE = set("""take takes taking it this the a an of and at in on is are keep do please you your should must will need for to use give
have by total medicine medication tablet tablets capsule capsules syrup liquid continue days""".split())

_NUMBER = r"(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|a|an)"
_LENGTH = re.compile(rf"(?:x )?{_NUMBER} (?:days?|weeks?|months?)")
_DOSE_PHRASES = [
    r"(?:before|after) (?:(?:your|a|the|each|every) )?(?:food|meals?|eating|breakfast|lunch|dinner)",
    r"(?:on )?an empty stomach",
    rf"(?:once|twice|thrice|{_NUMBER} times?)(?: a| per| each| every| in a)? (?:day|daily)",
    rf"every {_NUMBER} hours",
    r"(?:every|each) day",
    r"daily",
    rf"{_NUMBER} (?:tablets?|tabs?|pills?|capsules?|caps?|ml|millilit(?:re|er)s?|drops?|puffs?)",
    r"(?:each|at a|every|one) time",
    r"\d+ min(?:ute)?s?",
    _LENGTH.pattern,
]
_ODD_SYMBOL = re.compile(r"[^\w\s.,;:()'’!-]|(?<!\w)-(?=\s*\d)")
_WHO_FOR = re.compile(r"(?:this|it)(?: medicine)? is for (?:the|your) (\w+)")


def unsafe_changes(note: str, easy: str) -> list[str]:
    """Everything the simple version added, dropped or muddled, apart from the four facts themselves."""
    dose, keep = split_note(note)
    rest, changed = _without_copied(easy, keep)
    return [*_strange_characters(note, easy), *changed, *_muddled_facts(rest), *_new_numbers(rest, dose), *_new_words(rest, dose),
            *_missing_details(rest, dose), *_empty_sentences(easy, keep, dose), *_left_over(easy, keep, dose)]


# --- the checks ---

def _strange_characters(note: str, easy: str) -> list[str]:
    problems = ["hidden or look-alike characters"] if hidden_characters(easy) else []
    if symbols := sorted(set(_ODD_SYMBOL.findall(easy)) - set(note)):
        problems.append("symbols that could change the meaning: " + " ".join(symbols))
    return problems


def _without_copied(easy: str, keep: list[str]) -> tuple[str, list[str]]:
    """The text without the sentences it had to copy, and a problem for each one that was not copied exactly."""
    rest, problems = _plain_text(easy), []
    for sentence in keep:
        wanted = _plain_text(sentence)
        if f" {wanted} " in f" {rest} ":
            rest = f" {rest} ".replace(f" {wanted} ", " | ", 1).strip()
        else:
            problems.append(f'left out or changed "{sentence}"')
    return rest, problems


def _muddled_facts(rest: str) -> list[str]:
    values = pattern_values(rest)
    return ([f"two different values for {f.replace('_', ' ')}" for f in FIELDS if len(values[f]) > 1]
            + [f"an unreadable value for {f.replace('_', ' ')}" for f in FIELDS if None in values[f]])


def _new_numbers(rest: str, dose: str) -> list[str]:
    extra = sorted(_numbers(rest) - _allowed_numbers(dose.lower()))
    return ["a number that is not in the note: " + ", ".join(f"{n:g}" for n in extra)] if extra else []


def _new_words(rest: str, dose: str) -> list[str]:
    new = sorted(_words(rest) - _PLAIN - _words(dose.lower()))
    return ["words the note does not support: " + ", ".join(new)] if new else []


def _missing_details(rest: str, dose: str) -> list[str]:
    said = {_stem(w) for w in _words(rest)}
    missing = sorted(w for w in dose_details(dose) if _stem(w) not in said)
    return [f"{NOT_MENTIONED}: " + ", ".join(missing)] if missing else []


def _empty_sentences(easy: str, keep: list[str], dose: str) -> list[str]:
    """Sentences that say nothing about the dose. Permitted words can still do harm: "Take the whole course each day"."""
    for sentence in keep:
        easy = tidy(easy).replace(sentence, "")
    problems = []
    for sentence in _sentences(easy):
        sentence = sentence.strip(" .!?")
        who = _WHO_FOR.fullmatch(sentence.lower())
        names_the_patient = who and who[1] in dose.lower()
        if re.search(r"\w", sentence) and not any(pattern_values(sentence)[f] for f in FIELDS) and not names_the_patient:
            problems.append(f'a sentence with no dose fact: "{sentence}"')
    return problems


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
    odd += ["keep taking it, without saying for how long"] * sum(_open_ended(s, keep) for s in _sentences(easy.lower()))
    for phrase in _DOSE_PHRASES:
        rest = re.sub(rf"(?<![\w.]){phrase}(?![\w.])", " ", rest)
    allowed = _GLUE | (_words(dose.lower()) - _STEERING)
    extra = sorted(set(re.findall(r"[a-z]+|\d+(?:\.\d+)?", rest)) - allowed) + odd
    return ["wording that could change the dose: " + ", ".join(extra)] if extra else []


def _open_ended(sentence: str, keep: list[str]) -> bool:
    """"Keep taking it", for example after a warning to stop."""
    return bool(re.search(r"\b(?:keep|continue)\b", sentence) and not _LENGTH.search(_plain_text(sentence))
                and sentence.strip(" .!?") not in map(str.lower, keep))


# --- helpers ---

def dose_details(dose: str) -> set[str]:
    """Words in the dose that the simple version must repeat: anything unfamiliar that is not a capitalised name."""
    dose = without_strengths(dose)
    unfamiliar = set(re.findall(r"(?<![\w-])[a-z]{3,}\b", dose)) - _PLAIN - _FILLER
    if fact := re.search(PLAIN_FACT, dose.lower()):  # capitals after the dose are abbreviations, not names
        unfamiliar |= {w.lower() for w in re.findall(r"\b[A-Z][A-Z0-9/]+\b", dose[fact.end():])}
    return unfamiliar | set(_DETAILS.findall(dose.lower()))


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+|\n+", text)


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text))


def _stem(word: str) -> str:
    return "min" if word.startswith("min") else word.rstrip("s")


def _plain_text(text: str) -> str:
    """Lower case, with punctuation removed except the decimal point."""
    text = re.sub(r"(\d)(mg|mcg|ml)\b", r"\1 \2", tidy(text).lower().replace("’", "'"))
    return " ".join(re.sub(r"[^a-z0-9.\s]|\.(?!\d)", " ", text).split())


def _numbers(text: str) -> set[float]:
    return set(numbers(re.sub(r"\ban?\b", " ", text)))


def _allowed_numbers(source: str) -> set[float]:
    """Numbers in the note, and the same facts written another way: 2 weeks as 14 days, every 8 hours as 3 times."""
    stated = _numbers(source)
    allowed = stated | {1} | {n / 7 for n in stated if n % 7 == 0}
    allowed |= {n * 7 for n in stated if "week" in source} | {n * 30 for n in stated if "month" in source}
    allowed |= {24 / n for n in stated if n and "hour" in source}
    if parts_of_day := len(re.findall(r"\b(?:morning|noon|afternoon|evening|night|bedtime)\b", source)):
        allowed.add(parts_of_day)
    return allowed
