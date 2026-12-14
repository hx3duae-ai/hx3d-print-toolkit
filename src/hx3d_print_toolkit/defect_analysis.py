"""Pareto analysis of production defects by count and reported loss cost."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class DefectObservation:
    defect_code: str
    occurrences: int
    estimated_cost: float = 0.0


@dataclass(frozen=True)
class DefectParetoItem:
    defect_code: str
    occurrences: int
    occurrence_percent: float
    cumulative_occurrence_percent: float
    estimated_cost: float
    cost_percent: float
    cumulative_cost_percent: float


@dataclass(frozen=True)
class DefectParetoReport:
    total_occurrences: int
    total_estimated_cost: float
    categories: tuple[DefectParetoItem, ...]
    top_defect_code: str | None
    top_cost_defect_code: str | None

    def to_dict(self) -> dict[str, object]:
        return {
            "total_occurrences": self.total_occurrences,
            "total_estimated_cost": self.total_estimated_cost,
            "top_defect_code": self.top_defect_code,
            "top_cost_defect_code": self.top_cost_defect_code,
            "categories": [
                {"defect_code": x.defect_code, "occurrences": x.occurrences,
                 "occurrence_percent": x.occurrence_percent,
                 "cumulative_occurrence_percent": x.cumulative_occurrence_percent,
                 "estimated_cost": x.estimated_cost, "cost_percent": x.cost_percent,
                 "cumulative_cost_percent": x.cumulative_cost_percent}
                for x in self.categories
            ],
        }


def analyze_defect_pareto(
    observations: tuple[DefectObservation, ...] | list[DefectObservation],
) -> DefectParetoReport:
    """Aggregate duplicate defect codes and rank them by occurrences, then cost."""
    if isinstance(observations, (str, bytes)):
        raise ValueError("observations must be an iterable of DefectObservation.")
    try:
        entries = tuple(observations)
    except TypeError:
        raise ValueError("observations must be an iterable of DefectObservation.") from None
    if not entries:
        raise ValueError("at least one defect observation is required.")
    if len(entries) > 10000:
        raise ValueError("no more than 10000 defect observations are supported.")

    groups: dict[str, tuple[str, int, list[float]]] = {}
    for index, item in enumerate(entries):
        if not isinstance(item, DefectObservation):
            raise ValueError(f"observations[{index}] must be a DefectObservation.")
        if not isinstance(item.defect_code, str) or not item.defect_code.strip():
            raise ValueError(f"observations[{index}].defect_code must not be empty.")
        if isinstance(item.occurrences, bool) or not isinstance(item.occurrences, int) or item.occurrences < 0:
            raise ValueError("occurrences must be a non-negative integer.")
        if isinstance(item.estimated_cost, bool) or not isinstance(item.estimated_cost, (int, float)):
            raise ValueError("estimated_cost must be finite and non-negative.")
        try:
            cost = float(item.estimated_cost)
        except (ValueError, OverflowError):
            raise ValueError("estimated_cost must be finite and non-negative.") from None
        if not math.isfinite(cost) or cost < 0:
            raise ValueError("estimated_cost must be finite and non-negative.")
        code = item.defect_code.strip()
        key = code.casefold()
        if key not in groups:
            groups[key] = (code, 0, [])
        name, count, costs = groups[key]
        groups[key] = (name, count + item.occurrences, costs + [cost])

    prepared = []
    for name, count, costs in groups.values():
        try:
            total_cost = math.fsum(costs)
        except OverflowError:
            raise ValueError("defect cost exceeds the finite numeric range.") from None
        if not math.isfinite(total_cost):
            raise ValueError("defect cost exceeds the finite numeric range.")
        prepared.append((name, count, total_cost))
    total_count = sum(item[1] for item in prepared)
    if total_count > 10**15:
        raise ValueError("total defect occurrence count is too large.")
    try:
        total_cost = math.fsum(item[2] for item in prepared)
    except OverflowError:
        raise ValueError("total defect cost exceeds the finite numeric range.") from None
    if not math.isfinite(total_cost):
        raise ValueError("total defect cost exceeds the finite numeric range.")

    by_count = sorted(prepared, key=lambda item: (-item[1], -item[2], item[0].casefold()))
    by_cost = sorted(prepared, key=lambda item: (-item[2], -item[1], item[0].casefold()))
    cost_rank = {item[0].casefold(): item[2] for item in by_cost}
    count_cumulative = cost_cumulative = 0.0
    results = []
    for name, count, cost in by_count:
        occurrence_pct = 0.0 if total_count == 0 else count / total_count * 100
        cost_pct = 0.0 if total_cost == 0 else cost / total_cost * 100
        count_cumulative += occurrence_pct
        cost_cumulative += cost_pct
        results.append(DefectParetoItem(
            name, count, occurrence_pct, count_cumulative, cost,
            cost_pct, cost_cumulative,
        ))
    top_count = by_count[0][0] if by_count and by_count[0][1] else None
    top_cost = by_cost[0][0] if by_cost and by_cost[0][2] > 0 else None
    return DefectParetoReport(total_count, total_cost, tuple(results), top_count, top_cost)
