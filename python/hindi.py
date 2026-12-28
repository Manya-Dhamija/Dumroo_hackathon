"""The medicine card in Hindi, written by fixed rules from facts the agents have already proved.

No model translates anything, because a small one could change a dose. What these rules do not cover stays in English.
"""
import re

from teachback.intake import split_note
from teachback.medicine import Dose
from teachback.safety import dose_details

_UNITS = {"tablet": "गोली", "capsule": "कैप्सूल", "ml": "एमएल", "drop": "बूंद", "puff": "पफ"}
_FOOD = {"before": "खाने से पहले", "after": "खाने के बाद"}
_PARTS = {"in the morning": "सुबह", "in the afternoon": "दोपहर में", "in the evening": "शाम को", "at night": "रात को", "at bedtime": "सोते समय"}
_WHEN = re.compile(rf"Take it ((?:{'|'.join(_PARTS)}|, | and )+)")
_MINUTES = re.compile(r"\b(\d+) minutes before food\b")
_GAP = re.compile(r"Leave (\d+) hours between doses")
_WARNINGS = {"shake well": "अच्छी तरह हिलाएं", "shake well before use": "इस्तेमाल से पहले अच्छी तरह हिलाएं", "complete the course": "पूरा कोर्स करें",
             "finish the full course": "पूरा कोर्स करें", "avoid alcohol": "शराब न पिएं", "drink plenty of water": "खूब पानी पिएं"}


def in_hindi(dose: Dose, note: str) -> dict | None:
    """The instruction in Hindi, and the sentences left in English. None if the dose says more than these rules know."""
    dose_text, others = split_note(note)
    minutes = _MINUTES.search(dose_text)
    if dose.unclear() or dose_details(_MINUTES.sub("before food", dose_text)):
        return None
    food = _FOOD[dose.food]
    if minutes:
        food = f"खाने से {minutes[1]} मिनट पहले"
    elif "empty stomach" in dose_text.lower():
        food = "खाली पेट"
    number, unit = dose.amount.split()
    amount = "आधी गोली" if dose.amount == "0.5 tablet" else f"{number} {_UNITS[unit]}"
    lines, timing = [f"{amount}, दिन में {dose.times_per_day} बार, {dose.days} दिन तक, {food} लें"], []
    english = []
    for sentence in others:
        if when := _WHEN.fullmatch(sentence):
            *first, last = [_PARTS[part] for part in re.findall("|".join(_PARTS), when[1])]
            timing.append(" और ".join([", ".join(first), last] if first else [last]) + " लें")
        elif gap := _GAP.fullmatch(sentence):
            timing.append(f"दो खुराक के बीच {gap[1]} घंटे का अंतर रखें")
        elif sentence.lower() in _WARNINGS:
            lines.append(_WARNINGS[sentence.lower()])
        else:
            english.append(sentence)
    return {"text": "। ".join([lines[0], *timing, *lines[1:]]) + "।", "english": english}
