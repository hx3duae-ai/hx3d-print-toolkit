"""Validated cumulative energy-meter readings for print-job costing.

The core package never connects to a meter. Callers supply timestamped readings
from a plug-in meter or printer telemetry adapter.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import math


@dataclass(frozen=True)
class EnergyMeterReading:
    """A cumulative energy-counter reading, expressed explicitly in watt-hours."""

    value_wh: float
    recorded_at: datetime
    source: str = "metered"

    def __post_init__(self) -> None:
        if isinstance(self.value_wh, bool) or not isinstance(self.value_wh, (int, float)):
            raise ValueError("value_wh must be a finite non-negative number.")
        try:
            value = float(self.value_wh)
        except (ValueError, OverflowError):
            raise ValueError("value_wh must be a finite non-negative number.") from None
        if not math.isfinite(value) or value < 0:
            raise ValueError("value_wh must be a finite non-negative number.")
        if not isinstance(self.recorded_at, datetime):
            raise ValueError("recorded_at must be a datetime.")
        if self.recorded_at.tzinfo is None or self.recorded_at.utcoffset() is None:
            raise ValueError("recorded_at must include a timezone.")
        if not isinstance(self.source, str) or self.source not in {"metered", "device_reported"}:
            raise ValueError("source must be 'metered' or 'device_reported'.")
        object.__setattr__(self, "value_wh", value)


@dataclass(frozen=True)
class EnergyMeterReport:
    """Energy measured between two cumulative readings."""

    start_wh: float
    end_wh: float
    energy_wh: float
    energy_kwh: float
    duration_hours: float
    average_power_watts: float
    reading_quality: str
    counter_wrapped: bool
    baseline_kwh: float | None = None
    baseline_variance_kwh: float | None = None
    baseline_variance_percent: float | None = None

    def to_dict(self) -> dict[str, float | str | bool | None]:
        return {
            "start_wh": self.start_wh,
            "end_wh": self.end_wh,
            "energy_wh": self.energy_wh,
            "energy_kwh": self.energy_kwh,
            "duration_hours": self.duration_hours,
            "average_power_watts": self.average_power_watts,
            "reading_quality": self.reading_quality,
            "counter_wrapped": self.counter_wrapped,
            "baseline_kwh": self.baseline_kwh,
            "baseline_variance_kwh": self.baseline_variance_kwh,
            "baseline_variance_percent": self.baseline_variance_percent,
        }


def compare_energy_meter_readings(
    start: EnergyMeterReading,
    end: EnergyMeterReading,
    *,
    counter_rollover_wh: float | None = None,
    baseline_kwh: float | None = None,
) -> EnergyMeterReport:
    """Calculate measured energy from two cumulative Wh readings.

    If the ending counter is lower than the starting counter, a rollover
    boundary must be supplied. A reset is otherwise ambiguous and rejected.
    A baseline is optional and is never substituted for missing measurements.
    """
    if not isinstance(start, EnergyMeterReading) or not isinstance(end, EnergyMeterReading):
        raise ValueError("start and end must be EnergyMeterReading instances.")
    if end.recorded_at <= start.recorded_at:
        raise ValueError("end reading must be later than start reading.")
    duration_seconds = (end.recorded_at - start.recorded_at).total_seconds()
    duration_hours = duration_seconds / 3600.0
    if not math.isfinite(duration_hours) or duration_hours <= 0:
        raise ValueError("reading duration must be finite and greater than zero.")

    wrapped = end.value_wh < start.value_wh
    if wrapped:
        if counter_rollover_wh is None:
            raise ValueError("counter decreased; provide counter_rollover_wh only for a known rollover.")
        if isinstance(counter_rollover_wh, bool) or not isinstance(counter_rollover_wh, (int, float)):
            raise ValueError("counter_rollover_wh must be a finite positive number.")
        try:
            rollover = float(counter_rollover_wh)
        except (ValueError, OverflowError):
            raise ValueError("counter_rollover_wh must be a finite positive number.") from None
        if not math.isfinite(rollover) or rollover <= 0:
            raise ValueError("counter_rollover_wh must be a finite positive number.")
        if start.value_wh >= rollover or end.value_wh >= rollover:
            raise ValueError("readings must be below the counter rollover boundary.")
        energy_wh = (rollover - start.value_wh) + end.value_wh
    else:
        if counter_rollover_wh is not None:
            if isinstance(counter_rollover_wh, bool) or not isinstance(counter_rollover_wh, (int, float)):
                raise ValueError("counter_rollover_wh must be a finite positive number.")
            rollover = float(counter_rollover_wh)
            if not math.isfinite(rollover) or rollover <= 0:
                raise ValueError("counter_rollover_wh must be a finite positive number.")
            if start.value_wh >= rollover or end.value_wh >= rollover:
                raise ValueError("readings must be below the counter rollover boundary.")
        energy_wh = end.value_wh - start.value_wh

    energy_kwh = energy_wh / 1000.0
    average_power_watts = energy_wh / duration_hours
    if not all(math.isfinite(value) for value in (energy_wh, energy_kwh, average_power_watts)):
        raise ValueError("measured energy exceeds the finite numeric range.")

    if start.source == end.source == "metered":
        quality = "metered"
    elif start.source == end.source == "device_reported":
        quality = "device_reported"
    else:
        quality = "mixed_sources"

    baseline = variance = variance_percent = None
    if baseline_kwh is not None:
        if isinstance(baseline_kwh, bool) or not isinstance(baseline_kwh, (int, float)):
            raise ValueError("baseline_kwh must be a finite non-negative number.")
        try:
            baseline = float(baseline_kwh)
        except (ValueError, OverflowError):
            raise ValueError("baseline_kwh must be a finite non-negative number.") from None
        if not math.isfinite(baseline) or baseline < 0:
            raise ValueError("baseline_kwh must be a finite non-negative number.")
        variance = energy_kwh - baseline
        variance_percent = None if baseline == 0 else variance / baseline * 100.0
        if not math.isfinite(variance) or (variance_percent is not None and not math.isfinite(variance_percent)):
            raise ValueError("baseline variance exceeds the finite numeric range.")

    return EnergyMeterReport(
        start_wh=start.value_wh,
        end_wh=end.value_wh,
        energy_wh=energy_wh,
        energy_kwh=energy_kwh,
        duration_hours=duration_hours,
        average_power_watts=average_power_watts,
        reading_quality=quality,
        counter_wrapped=wrapped,
        baseline_kwh=baseline,
        baseline_variance_kwh=variance,
        baseline_variance_percent=variance_percent,
    )
