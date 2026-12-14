"""Dimensional inspection, calibration-offset, and tolerance-stack utilities."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


def _number(name: str, value: float, *, minimum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        message = (
            f"{name} must be a finite number."
            if minimum is None
            else f"{name} must be finite and at least {minimum}."
        )
        raise ValueError(message) from None
    if not math.isfinite(result) or (minimum is not None and result < minimum):
        raise ValueError(f"{name} must be finite and at least {minimum}.")
    return result


def _name(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


@dataclass(frozen=True)
class DimensionMeasurement:
    name: str
    target_mm: float
    measured_mm: float
    tolerance_plus_mm: float
    tolerance_minus_mm: float


@dataclass(frozen=True)
class DimensionInspectionItem:
    name: str
    target_mm: float
    measured_mm: float
    deviation_mm: float
    lower_limit_mm: float
    upper_limit_mm: float
    passed: bool


@dataclass(frozen=True)
class DimensionalInspectionReport:
    items: tuple[DimensionInspectionItem, ...]
    passed_count: int
    failed_count: int
    overall_passed: bool

    def to_dict(self) -> dict:
        return {
            "items": [item.__dict__ for item in self.items],
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "overall_passed": self.overall_passed,
        }


def inspect_dimensions(measurements: Sequence[DimensionMeasurement]) -> DimensionalInspectionReport:
    """Compare measured dimensions with asymmetric tolerances supplied by the caller."""
    if not measurements:
        raise ValueError("measurements must contain at least one dimension.")
    items = []
    names = set()
    for row in measurements:
        if not isinstance(row, DimensionMeasurement):
            raise ValueError("every measurement must be a DimensionMeasurement.")
        name = _name(row.name, "name")
        if name in names:
            raise ValueError("dimension names must be unique.")
        names.add(name)
        target = _number("target_mm", row.target_mm, minimum=0)
        measured = _number("measured_mm", row.measured_mm, minimum=0)
        plus = _number("tolerance_plus_mm", row.tolerance_plus_mm, minimum=0)
        minus = _number("tolerance_minus_mm", row.tolerance_minus_mm, minimum=0)
        lower, upper = target - minus, target + plus
        items.append(DimensionInspectionItem(
            name, target, measured, measured - target, lower, upper,
            lower <= measured <= upper,
        ))
    passed = sum(item.passed for item in items)
    return DimensionalInspectionReport(tuple(items), passed, len(items) - passed, passed == len(items))


@dataclass(frozen=True)
class ShrinkCompensationReport:
    target_x_mm: float
    target_y_mm: float
    target_z_mm: float
    shrink_x_percent: float
    shrink_y_percent: float
    shrink_z_percent: float
    compensated_x_mm: float
    compensated_y_mm: float
    compensated_z_mm: float
    scale_x: float
    scale_y: float
    scale_z: float


def calculate_shrink_compensation(
    *, target_x_mm: float, target_y_mm: float, target_z_mm: float,
    shrink_x_percent: float = 0, shrink_y_percent: float = 0, shrink_z_percent: float = 0,
) -> ShrinkCompensationReport:
    """Estimate model dimensions needed to offset caller-measured directional shrink percentages."""
    targets = [_number(k, v, minimum=0) for k, v in (
        ("target_x_mm", target_x_mm), ("target_y_mm", target_y_mm), ("target_z_mm", target_z_mm))]
    shrinks = [_number(k, v, minimum=0) for k, v in (
        ("shrink_x_percent", shrink_x_percent), ("shrink_y_percent", shrink_y_percent),
        ("shrink_z_percent", shrink_z_percent))]
    if any(value >= 100 for value in shrinks):
        raise ValueError("shrink percentages must be below 100.")
    scales = [1 / (1 - value / 100) for value in shrinks]
    compensated = [target * scale for target, scale in zip(targets, scales)]
    if not all(math.isfinite(value) for value in compensated):
        raise ValueError("compensated dimensions exceed the finite numeric range.")
    return ShrinkCompensationReport(
        *targets, *shrinks, *compensated, *scales,
    )


@dataclass(frozen=True)
class CalibrationObservation:
    axis: str
    commanded_mm: float
    measured_mm: float


@dataclass(frozen=True)
class CalibrationAxisResult:
    axis: str
    observation_count: int
    mean_offset_mm: float
    mean_absolute_error_mm: float
    maximum_absolute_error_mm: float


@dataclass(frozen=True)
class CalibrationAdjustmentReport:
    axes: tuple[CalibrationAxisResult, ...]


def estimate_calibration_adjustment(
    observations: Sequence[CalibrationObservation],
) -> CalibrationAdjustmentReport:
    """Summarize command-minus-measurement offsets; this is not an automatic firmware adjustment."""
    if not observations:
        raise ValueError("observations must contain at least one reading.")
    grouped: dict[str, list[float]] = {"x": [], "y": [], "z": []}
    for row in observations:
        if not isinstance(row, CalibrationObservation):
            raise ValueError("every row must be a CalibrationObservation.")
        axis = _name(row.axis, "axis").lower()
        if axis not in grouped:
            raise ValueError("axis must be x, y, or z.")
        command = _number("commanded_mm", row.commanded_mm, minimum=0)
        measured = _number("measured_mm", row.measured_mm, minimum=0)
        grouped[axis].append(command - measured)
    results = []
    for axis in ("x", "y", "z"):
        values = grouped[axis]
        if values:
            offset = math.fsum(values) / len(values)
            absolute = [abs(value) for value in values]
            results.append(CalibrationAxisResult(
                axis, len(values), offset, math.fsum(absolute) / len(absolute), max(absolute)))
    return CalibrationAdjustmentReport(tuple(results))


@dataclass(frozen=True)
class ToleranceDimension:
    name: str
    nominal_mm: float
    tolerance_plus_mm: float
    tolerance_minus_mm: float


@dataclass(frozen=True)
class ToleranceStackReport:
    nominal_total_mm: float
    worst_case_plus_mm: float
    worst_case_minus_mm: float
    root_sum_square_plus_mm: float
    root_sum_square_minus_mm: float
    lower_limit_mm: float
    upper_limit_mm: float


def calculate_tolerance_stack_up(dimensions: Sequence[ToleranceDimension]) -> ToleranceStackReport:
    """Calculate worst-case and root-sum-square stack ranges for a caller-defined dimension chain."""
    if not dimensions:
        raise ValueError("dimensions must contain at least one element.")
    nominal, plus, minus = [], [], []
    for row in dimensions:
        if not isinstance(row, ToleranceDimension):
            raise ValueError("every element must be a ToleranceDimension.")
        _name(row.name, "name")
        nominal.append(_number("nominal_mm", row.nominal_mm, minimum=0))
        plus.append(_number("tolerance_plus_mm", row.tolerance_plus_mm, minimum=0))
        minus.append(_number("tolerance_minus_mm", row.tolerance_minus_mm, minimum=0))
    total = math.fsum(nominal)
    upper = math.fsum(plus)
    lower = math.fsum(minus)
    rss_plus = math.sqrt(math.fsum(value * value for value in plus))
    rss_minus = math.sqrt(math.fsum(value * value for value in minus))
    return ToleranceStackReport(total, upper, lower, rss_plus, rss_minus, total - lower, total + upper)


@dataclass(frozen=True)
class FiniteLotInspectionReport:
    lot_quantity: int
    known_defective_quantity: int
    sample_quantity: int
    probability_detect_at_least_one_percent: float
    probability_miss_all_percent: float


def calculate_finite_lot_detection_probability(
    *, lot_quantity: int, known_defective_quantity: int, sample_quantity: int,
) -> FiniteLotInspectionReport:
    """Calculate exact random-sample detection probability for a finite lot without replacement."""
    for name, value in (
        ("lot_quantity", lot_quantity), ("known_defective_quantity", known_defective_quantity),
        ("sample_quantity", sample_quantity),
    ):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be an integer.")
    if lot_quantity < 1 or not 0 <= known_defective_quantity <= lot_quantity:
        raise ValueError("defective quantity must be between zero and lot quantity.")
    if not 1 <= sample_quantity <= lot_quantity:
        raise ValueError("sample_quantity must be between one and lot_quantity.")
    good = lot_quantity - known_defective_quantity
    miss = math.comb(good, sample_quantity) / math.comb(lot_quantity, sample_quantity) if good >= sample_quantity else 0.0
    detection = (1.0 - miss) * 100.0
    return FiniteLotInspectionReport(
        lot_quantity, known_defective_quantity, sample_quantity, detection, miss * 100.0)
