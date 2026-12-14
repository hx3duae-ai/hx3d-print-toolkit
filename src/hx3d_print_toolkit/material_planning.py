"""Spool reservation, material substitution, and caller-supplied material footprint utilities."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


def _number(name: str, value: float, *, minimum: float = 0.0) -> float:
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
    if not math.isfinite(result) or result < minimum:
        raise ValueError(f"{name} must be finite and at least {minimum}.")
    return result


def _text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


@dataclass(frozen=True)
class SpoolStock:
    spool_id: str
    material: str
    available_grams: float


@dataclass(frozen=True)
class JobMaterialNeed:
    job_id: str
    material: str
    required_grams: float


@dataclass(frozen=True)
class SpoolUse:
    spool_id: str
    job_id: str
    material: str
    allocated_grams: float


@dataclass(frozen=True)
class JobMaterialCoverage:
    job_id: str
    material: str
    required_grams: float
    allocated_grams: float
    uncovered_grams: float
    covered: bool


@dataclass(frozen=True)
class SpoolAllocationReport:
    allocations: tuple[SpoolUse, ...]
    job_coverage: tuple[JobMaterialCoverage, ...]
    remaining_spool_grams: tuple[tuple[str, float], ...]
    total_uncovered_grams: float
    all_jobs_covered: bool


def allocate_spool_stock(
    *, spools: Sequence[SpoolStock], jobs: Sequence[JobMaterialNeed],
) -> SpoolAllocationReport:
    """Reserve exact-name material from supplied spools in input order; no physical RFID tracking is implied."""
    if not jobs:
        raise ValueError("jobs must contain at least one material need.")
    stock: dict[str, list[list[float | str]]] = {}
    spool_ids = set()
    for spool in spools:
        if not isinstance(spool, SpoolStock):
            raise ValueError("every spool must be a SpoolStock.")
        spool_id = _text(spool.spool_id, "spool_id")
        material = _text(spool.material, "material")
        if spool_id in spool_ids:
            raise ValueError("spool_id values must be unique.")
        spool_ids.add(spool_id)
        stock.setdefault(material, []).append([spool_id, _number("available_grams", spool.available_grams)])
    job_keys = set()
    allocations, coverage = [], []
    for job in jobs:
        if not isinstance(job, JobMaterialNeed):
            raise ValueError("every job must be a JobMaterialNeed.")
        job_id = _text(job.job_id, "job_id")
        material = _text(job.material, "material")
        job_key = (job_id, material)
        if job_key in job_keys:
            raise ValueError("job_id/material combinations must be unique.")
        job_keys.add(job_key)
        required = _number("required_grams", job.required_grams)
        remaining = required
        for spool_row in stock.get(material, []):
            available = float(spool_row[1])
            if available <= 0 or remaining <= 0:
                continue
            take = min(available, remaining)
            allocations.append(SpoolUse(str(spool_row[0]), job_id, material, take))
            spool_row[1] = available - take
            remaining -= take
        allocated = required - remaining
        coverage.append(JobMaterialCoverage(job_id, material, required, allocated, remaining, remaining <= 1e-9))
    balances = tuple((str(row[0]), float(row[1])) for rows in stock.values() for row in rows)
    uncovered = math.fsum(row.uncovered_grams for row in coverage)
    return SpoolAllocationReport(tuple(allocations), tuple(coverage), balances, uncovered, uncovered <= 1e-9)


@dataclass(frozen=True)
class SpoolSufficiencyReport:
    available_grams: float
    required_grams: float
    purge_grams: float
    reserve_percent: float
    reserve_grams: float
    total_required_grams: float
    surplus_grams: float
    sufficient: bool


def assess_spool_sufficiency(
    *, available_grams: float, required_grams: float, purge_grams: float = 0,
    reserve_percent: float = 0,
) -> SpoolSufficiencyReport:
    """Check whether available filament covers job demand, purge, and an explicit reserve."""
    available = _number("available_grams", available_grams)
    required = _number("required_grams", required_grams)
    purge = _number("purge_grams", purge_grams)
    reserve_pct = _number("reserve_percent", reserve_percent)
    if reserve_pct > 10000:
        raise ValueError("reserve_percent is unreasonably large.")
    reserve = (required + purge) * reserve_pct / 100
    total = required + purge + reserve
    surplus = available - total
    if not all(math.isfinite(v) for v in (reserve, total, surplus)):
        raise ValueError("spool sufficiency result exceeds finite numeric range.")
    return SpoolSufficiencyReport(available, required, purge, reserve_pct, reserve, total, surplus, surplus >= -1e-9)


@dataclass(frozen=True)
class MaterialSubstitutionReport:
    base_material: str
    candidate_material: str
    required_grams: float
    base_material_cost: float
    candidate_material_cost: float
    base_process_adjustment: float
    candidate_process_adjustment: float
    base_total_cost: float
    candidate_total_cost: float
    cost_difference: float
    cheaper_option: str


def compare_material_substitution(
    *, base_material: str, candidate_material: str, required_grams: float,
    base_price_per_kg: float, candidate_price_per_kg: float,
    base_process_adjustment: float = 0, candidate_process_adjustment: float = 0,
) -> MaterialSubstitutionReport:
    """Compare caller-entered material and process costs; it does not assert technical interchangeability."""
    base_name, candidate_name = _text(base_material, "base_material"), _text(candidate_material, "candidate_material")
    grams = _number("required_grams", required_grams)
    base_price = _number("base_price_per_kg", base_price_per_kg)
    candidate_price = _number("candidate_price_per_kg", candidate_price_per_kg)
    base_adjust = _number("base_process_adjustment", base_process_adjustment)
    candidate_adjust = _number("candidate_process_adjustment", candidate_process_adjustment)
    base_material_cost = grams * base_price / 1000
    candidate_material_cost = grams * candidate_price / 1000
    base_total = base_material_cost + base_adjust
    candidate_total = candidate_material_cost + candidate_adjust
    difference = candidate_total - base_total
    if not all(math.isfinite(v) for v in (base_material_cost, candidate_material_cost, base_total, candidate_total, difference)):
        raise ValueError("substitution calculation exceeds finite numeric range.")
    cheaper = "base" if base_total <= candidate_total else "candidate"
    return MaterialSubstitutionReport(
        base_name, candidate_name, grams, base_material_cost, candidate_material_cost,
        base_adjust, candidate_adjust, base_total, candidate_total, difference, cheaper)


@dataclass(frozen=True)
class MaterialEmissionInput:
    material: str
    grams_used: float
    kg_co2e_per_kg: float


@dataclass(frozen=True)
class MaterialFootprintLine:
    material: str
    grams_used: float
    kg_co2e: float


@dataclass(frozen=True)
class MaterialCarbonFootprintReport:
    materials: tuple[MaterialFootprintLine, ...]
    material_kg_co2e: float
    electricity_kwh: float
    electricity_factor_kg_co2e_per_kwh: float
    electricity_kg_co2e: float
    total_kg_co2e: float
    good_units: int | None
    kg_co2e_per_good_unit: float | None


def calculate_material_carbon_footprint(
    materials: Sequence[MaterialEmissionInput], *, electricity_kwh: float = 0,
    electricity_factor_kg_co2e_per_kwh: float = 0, good_units: int | None = None,
) -> MaterialCarbonFootprintReport:
    """Estimate material and electricity emissions from explicit caller-supplied factors."""
    if not materials:
        raise ValueError("materials must contain at least one material.")
    if good_units is not None and (isinstance(good_units, bool) or not isinstance(good_units, int) or good_units < 1):
        raise ValueError("good_units must be a positive integer when supplied.")
    lines = []
    for row in materials:
        if not isinstance(row, MaterialEmissionInput):
            raise ValueError("every row must be a MaterialEmissionInput.")
        name = _text(row.material, "material")
        grams = _number("grams_used", row.grams_used)
        factor = _number("kg_co2e_per_kg", row.kg_co2e_per_kg)
        emissions = grams * factor / 1000
        if not math.isfinite(emissions):
            raise ValueError("material emissions exceed finite numeric range.")
        lines.append(MaterialFootprintLine(name, grams, emissions))
    energy = _number("electricity_kwh", electricity_kwh)
    factor = _number("electricity_factor_kg_co2e_per_kwh", electricity_factor_kg_co2e_per_kwh)
    energy_emissions = energy * factor
    material_emissions = math.fsum(row.kg_co2e for row in lines)
    total = material_emissions + energy_emissions
    if not all(math.isfinite(v) for v in (material_emissions, energy_emissions, total)):
        raise ValueError("footprint exceeds finite numeric range.")
    per_unit = total / good_units if good_units is not None else None
    return MaterialCarbonFootprintReport(
        tuple(lines), material_emissions, energy, factor, energy_emissions, total, good_units, per_unit)
