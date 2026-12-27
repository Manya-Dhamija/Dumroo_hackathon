"""H8: how often would two agents invent the same missing fact? Uses saved H4 results: python -m experiments.compare_models"""
import json
from itertools import combinations
from pathlib import Path

RESULTS = Path(__file__).parent / "results"


def main():
    said = {}
    for file in sorted(RESULTS.glob("h4_final_*.json")):
        record = json.loads(file.read_text("utf-8"))
        said[record["model"]] = {(d["easy"], d["missing"]): d["blind_said"] for d in record["details"]}
    for model, answers in said.items():
        wrong = sum(a is not None for a in answers.values())
        print(f"two agents on {model}: share {wrong}/{len(answers)} invented facts")
    for one, two in combinations(said, 2):
        cases = said[one].keys() & said[two].keys()
        shared = sum(said[one][c] is not None and said[one][c] == said[two][c] for c in cases)
        print(f"{one} with {two}: share {shared}/{len(cases)}")


if __name__ == "__main__":
    main()
