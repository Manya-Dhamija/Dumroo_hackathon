"""The job a family needs done: a whole discharge prescription in, one medicine card out."""
import random
import re
from dataclasses import dataclass, field

from teachback.hindi import in_hindi
from teachback.medicine import Dose
from teachback.network import Network
from teachback.shorthand import expand, usual_capitals
from teachback.task import Result, explain_medicine

MAX_MEDICINES = 10
_FORM = r"(?:(?:Tablet|Tab|Capsule|Cap|Syrup|Syp|Syr|T)\b\.?\s*)?"
_NAME = re.compile(rf"^{_FORM}([A-Z][\w-]*(?: (?!(?:OD|BD|BID|TDS|TID|QID|HS|SOS|AC|PC|Take|Two|One|Half)\b)[A-Z][\w-]*)*"
                   r"(?: \d+(?:\.\d+)?(?: ?(?i:mg|mcg|g)\b)?(?! ?(?:ml|tab|cap|drop|-)))?)")


@dataclass
class Item:
    """One medicine. The prescription's own words are always shown beside the agents' version."""
    original: str
    result: Result | None = None
    dose: Dose | None = None

    @property
    def name(self) -> str:
        match = _NAME.match(usual_capitals(self.original))
        return match[1].strip() if match else self.original

    @property
    def medicine(self) -> str:
        """The name without its strength: Crocin 500 and Crocin 650 are the same medicine."""
        return re.sub(r" \d.*", "", self.name).lower()

    @property
    def verified(self) -> bool:
        return self.result is not None and self.result.status == "ready for approval"

    @property
    def hindi(self) -> dict | None:
        return in_hindi(self.dose, expand(self.original)) if self.verified and self.dose else None


@dataclass
class Card:
    items: list[Item] = field(default_factory=list)
    decision: str | None = None  # "released" or "rejected", always by a person


def split_prescription(text: str) -> list[str]:
    """One medicine per line. Numbering such as "1." or "-" is dropped."""
    lines = [re.sub(r"^\s*(?:\(?\d+\s*[.)]\s+|[-*•]\s*)", "", line).strip() for line in text.splitlines()]
    return [line for line in lines if line]


def fill_card(card: Card, network: Network, workers: dict, rng: random.Random | None = None) -> Card:
    """Have the network explain each medicine in turn. What it cannot prove safe is left for a pharmacist."""
    names = [item.medicine for item in card.items]
    for item in card.items:
        if network.halted:
            item.result = Result("", "stopped", reason="a person has stopped the network")
        elif names.count(item.medicine) > 1:
            item.result = Result("", "needs a person", reason=f"{item.medicine.capitalize()} is on the prescription more than once")
        else:
            item.result = explain_medicine(network, workers, item.original, rng)
            item.dose = _agreed_dose(network, item.result)
    return card


def _agreed_dose(network: Network, result: Result) -> Dose | None:
    """The four facts the Checker and Reader agreed on, for the tick boxes on the card."""
    if result.status != "ready for approval":
        return None
    report = next(e for e in reversed(network.log) if e.task == result.task and e.action == "check")
    return Dose(**report.content["original"])
