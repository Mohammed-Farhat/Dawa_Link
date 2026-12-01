"""How much the people who rated the conversations agree, with each other and with the
judge model (the course's chapter 9: "whenever there are multiple raters, measure
inter-rater agreement"):

    python -m dawalink.evals.realworld.rate eval/history/<run> rating_A.csv rating_B.csv ...

Each rater fills a copy of the run's `rating_sheet.csv`, 1 to 5 per criterion (the
judge's own five criteria and scale). The answer, per criterion:
- **Krippendorff's alpha** (interval): 1 is full agreement, 0 is what chance gives, below
  0.67 the rubric needs work (the deck: ambiguous criteria, poor rubric, untrained raters);
- the share of conversations where every rater gave the same score, and within one point;
- the people's mean against the judge's score: the mean absolute difference.

Written next to the run as `agreement.json`.
"""

import csv
import json
import statistics
import sys
from itertools import combinations
from pathlib import Path
from typing import Any

from dawalink.evals.realworld.report import RATING_COLUMNS
from dawalink.evals.scenarios.judge import CRITERIA

Key = tuple[str, str]  # (day, journey)


def read_sheet(path: Path) -> dict[Key, dict[str, int]]:
    scores: dict[Key, dict[str, int]] = {}
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            given = {}
            for criterion, column in zip(CRITERIA, RATING_COLUMNS, strict=True):
                value = (row.get(column) or "").strip()
                if value:
                    number = int(value)
                    if not 1 <= number <= 5:
                        raise SystemExit(f"{path.name}: {column} must be 1 to 5, not {number}")
                    given[criterion] = number
            if given:
                scores[(str(row["day"]), row["journey"])] = given
    return scores


def alpha_interval(units: list[list[float]]) -> float | None:
    """Krippendorff's alpha for interval data: each unit is the scores it received (two
    or more). 1 - observed disagreement / expected disagreement."""
    units = [unit for unit in units if len(unit) >= 2]
    values = [value for unit in units for value in unit]
    n = len(values)
    if n < 2 or not units:
        return None
    observed = (
        sum(
            sum((a - b) ** 2 for a, b in combinations(unit, 2)) * 2 / (len(unit) - 1)
            for unit in units
        )
        / n
    )
    expected = sum((a - b) ** 2 for a, b in combinations(values, 2)) * 2 / (n * (n - 1))
    if expected == 0:
        return 1.0
    return round(1 - observed / expected, 3)


def agreement(
    raters: list[dict[Key, dict[str, int]]], judge: dict[Key, dict[str, int]]
) -> dict[str, Any]:
    result: dict[str, Any] = {"raters": len(raters), "criteria": {}}
    for criterion in CRITERIA:
        units: list[list[float]] = []
        same = within_one = 0
        gaps = []
        keys = set().union(*(sheet.keys() for sheet in raters))
        for key in sorted(keys):
            given = [sheet[key][criterion] for sheet in raters if criterion in sheet.get(key, {})]
            if len(given) < 2:
                continue
            units.append([float(value) for value in given])
            same += int(len(set(given)) == 1)
            within_one += int(max(given) - min(given) <= 1)
            if criterion in judge.get(key, {}):
                gaps.append(abs(statistics.mean(given) - judge[key][criterion]))
        rated = len(units)
        result["criteria"][criterion] = {
            "conversations": rated,
            "krippendorff_alpha": alpha_interval(units),
            "all_same": round(same / rated, 3) if rated else None,
            "within_one_point": round(within_one / rated, 3) if rated else None,
            "people_vs_judge_mean_abs_diff": round(statistics.mean(gaps), 2) if gaps else None,
        }
    return result


def judge_scores(run: Path) -> dict[Key, dict[str, int]]:
    found: dict[Key, dict[str, int]] = {}
    for line in (run / "journeys.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        verdict = row.get("judge") or {}
        if verdict.get("scores"):
            found[(str(row["day"]), row["id"])] = dict(verdict["scores"])
    return found


def main(argv: list[str] | None = None) -> None:
    arguments = argv if argv is not None else sys.argv[1:]
    if len(arguments) < 3:
        raise SystemExit(__doc__)
    run = Path(arguments[0])
    raters = [read_sheet(Path(path)) for path in arguments[1:]]
    result = agreement(raters, judge_scores(run))
    (run / "agreement.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
