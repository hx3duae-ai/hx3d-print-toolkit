"""Business decision, quality-loss, cash milestone, and energy utilities."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


def _number(name: str, value: float, minimum: float = 0.0) -> float:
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
class CostSensitivityScenario:
    price_change_percent: float
    cost_change_percent: float
    adjusted_selling_price: float
    adjusted_cost: float
    estimated_fees: float
    estimated_profit: float
    profit_margin_percent: float | None


@dataclass(frozen=True)
class CostSensitivityReport:
    scenarios: tuple[CostSensitivityScenario, ...]
    best_profit_scenario: CostSensitivityScenario
    worst_profit_scenario: CostSensitivityScenario
    base_selling_price: float
    base_cost: float


def analyze_cost_sensitivity(
    *, base_selling_price: float, base_cost: float,
    price_changes_percent: Sequence[float], cost_changes_percent: Sequence[float],
    variable_fee_percent: float = 0, fixed_fee_per_unit: float = 0,
) -> CostSensitivityReport:
    """Compare a bounded price/cost variation grid using caller-supplied fee assumptions."""
    price = _number("base_selling_price", base_selling_price)
    cost = _number("base_cost", base_cost)
    fee_pct = _number("variable_fee_percent", variable_fee_percent)
    fixed = _number("fixed_fee_per_unit", fixed_fee_per_unit)
    if fee_pct >= 100:
        raise ValueError("variable_fee_percent must be below 100.")
    if not price_changes_percent or not cost_changes_percent:
        raise ValueError("price_changes_percent and cost_changes_percent cannot be empty.")
    if len(price_changes_percent) * len(cost_changes_percent) > 400:
        raise ValueError("sensitivity grid cannot exceed 400 scenarios.")
    prices = [_number("price_change_percent", v, -99.999999) for v in price_changes_percent]
    costs = [_number("cost_change_percent", v, -100) for v in cost_changes_percent]
    scenarios = []
    for price_delta in prices:
        adjusted_price = price * (1 + price_delta / 100)
        for cost_delta in costs:
            adjusted_cost = cost * (1 + cost_delta / 100)
            fees = adjusted_price * fee_pct / 100 + fixed
            profit = adjusted_price - adjusted_cost - fees
            margin = profit / adjusted_price * 100 if adjusted_price > 0 else None
            if not all(math.isfinite(v) for v in (adjusted_price, adjusted_cost, fees, profit)):
                raise ValueError("sensitivity scenario exceeds finite numeric range.")
            scenarios.append(CostSensitivityScenario(
                price_delta, cost_delta, adjusted_price, adjusted_cost, fees, profit, margin))
    best = max(scenarios, key=lambda row: (row.estimated_profit, row.profit_margin_percent or 0))
    worst = min(scenarios, key=lambda row: (row.estimated_profit, row.profit_margin_percent or 0))
    return CostSensitivityReport(tuple(scenarios), best, worst, price, cost)


@dataclass(frozen=True)
class CostOfQualityReport:
    scrap_cost: float
    rework_cost: float
    internal_failure_labor_cost: float
    return_cost: float
    warranty_cost: float
    internal_failure_cost: float
    external_failure_cost: float
    total_cost_of_poor_quality: float
    inspected_or_produced_units: int | None
    cost_per_unit: float | None


def calculate_cost_of_quality(
    *, scrap_units: float = 0, scrap_cost_per_unit: float = 0,
    rework_units: float = 0, rework_cost_per_unit: float = 0,
    internal_failure_labor_hours: float = 0, labor_rate_per_hour: float = 0,
    returned_units: float = 0, cost_per_return: float = 0,
    warranty_claims: float = 0, cost_per_warranty_claim: float = 0,
    inspected_or_produced_units: int | None = None,
) -> CostOfQualityReport:
    """Estimate internal and external failure costs from disjoint caller-entered cost categories."""
    values = {
        "scrap_units": _number("scrap_units", scrap_units),
        "scrap_cost_per_unit": _number("scrap_cost_per_unit", scrap_cost_per_unit),
        "rework_units": _number("rework_units", rework_units),
        "rework_cost_per_unit": _number("rework_cost_per_unit", rework_cost_per_unit),
        "internal_failure_labor_hours": _number("internal_failure_labor_hours", internal_failure_labor_hours),
        "labor_rate_per_hour": _number("labor_rate_per_hour", labor_rate_per_hour),
        "returned_units": _number("returned_units", returned_units),
        "cost_per_return": _number("cost_per_return", cost_per_return),
        "warranty_claims": _number("warranty_claims", warranty_claims),
        "cost_per_warranty_claim": _number("cost_per_warranty_claim", cost_per_warranty_claim),
    }
    if inspected_or_produced_units is not None and (
        isinstance(inspected_or_produced_units, bool) or not isinstance(inspected_or_produced_units, int)
        or inspected_or_produced_units < 1
    ):
        raise ValueError("inspected_or_produced_units must be a positive integer.")
    scrap = values["scrap_units"] * values["scrap_cost_per_unit"]
    rework = values["rework_units"] * values["rework_cost_per_unit"]
    labor = values["internal_failure_labor_hours"] * values["labor_rate_per_hour"]
    returns = values["returned_units"] * values["cost_per_return"]
    warranty = values["warranty_claims"] * values["cost_per_warranty_claim"]
    internal = math.fsum((scrap, rework, labor))
    external = math.fsum((returns, warranty))
    total = math.fsum((internal, external))
    if not all(math.isfinite(v) for v in (scrap, rework, labor, returns, warranty, total)):
        raise ValueError("quality cost exceeds finite numeric range.")
    per_unit = total / inspected_or_produced_units if inspected_or_produced_units is not None else None
    return CostOfQualityReport(scrap, rework, labor, returns, warranty, internal, external,
                               total, inspected_or_produced_units, per_unit)


@dataclass(frozen=True)
class IdleEnergyReport:
    idle_power_watts: float
    idle_hours: float
    energy_kwh: float
    electricity_price_per_kwh: float
    electricity_cost: float
    emission_factor_kg_co2e_per_kwh: float
    estimated_emissions_kg_co2e: float


def calculate_idle_energy(
    *, idle_power_watts: float, idle_hours: float,
    electricity_price_per_kwh: float, emission_factor_kg_co2e_per_kwh: float = 0,
) -> IdleEnergyReport:
    """Estimate standby electricity cost and emissions separately from active print energy."""
    watts = _number("idle_power_watts", idle_power_watts)
    hours = _number("idle_hours", idle_hours)
    price = _number("electricity_price_per_kwh", electricity_price_per_kwh)
    factor = _number("emission_factor_kg_co2e_per_kwh", emission_factor_kg_co2e_per_kwh)
    energy = watts * hours / 1000
    cost = energy * price
    emissions = energy * factor
    if not all(math.isfinite(v) for v in (energy, cost, emissions)):
        raise ValueError("idle energy estimate exceeds finite numeric range.")
    return IdleEnergyReport(watts, hours, energy, price, cost, factor, emissions)


@dataclass(frozen=True)
class PaymentMilestone:
    name: str
    percentage: float
    days_after_order: int


@dataclass(frozen=True)
class PaymentMilestoneResult:
    name: str
    percentage: float
    amount_due: float
    days_after_order: int


@dataclass(frozen=True)
class PaymentMilestonePlan:
    order_total: float
    milestones: tuple[PaymentMilestoneResult, ...]
    scheduled_total: float
    remaining_unallocated_amount: float


def plan_payment_milestones(
    *, order_total: float, milestones: Sequence[PaymentMilestone],
) -> PaymentMilestonePlan:
    """Split a caller-defined order total into named percentage milestones and relative due days."""
    total = _number("order_total", order_total)
    if not milestones:
        raise ValueError("milestones must contain at least one payment milestone.")
    names = set()
    rows = []
    for item in milestones:
        if not isinstance(item, PaymentMilestone):
            raise ValueError("every milestone must be a PaymentMilestone.")
        name = _text(item.name, "milestone name")
        if name in names:
            raise ValueError("milestone names must be unique.")
        names.add(name)
        pct = _number("percentage", item.percentage)
        if pct > 100:
            raise ValueError("milestone percentage cannot exceed 100.")
        if isinstance(item.days_after_order, bool) or not isinstance(item.days_after_order, int) or item.days_after_order < 0:
            raise ValueError("days_after_order must be a non-negative integer.")
        rows.append(PaymentMilestoneResult(name, pct, total * pct / 100, item.days_after_order))
    pct_total = math.fsum(row.percentage for row in rows)
    if not math.isclose(pct_total, 100.0, abs_tol=1e-7):
        raise ValueError("payment milestone percentages must sum to 100.")
    rows.sort(key=lambda row: (row.days_after_order, row.name))
    scheduled = math.fsum(row.amount_due for row in rows)
    return PaymentMilestonePlan(total, tuple(rows), scheduled, total - scheduled)


@dataclass(frozen=True)
class ServiceLevelOrder:
    order_id: str
    promised_days: float
    actual_days: float


@dataclass(frozen=True)
class ServiceLevelOrderResult:
    order_id: str
    promised_days: float
    actual_days: float
    delay_days: float
    on_time: bool


@dataclass(frozen=True)
class ServiceLevelReport:
    orders: tuple[ServiceLevelOrderResult, ...]
    total_orders: int
    on_time_orders: int
    on_time_delivery_percent: float
    average_delay_days: float
    maximum_delay_days: float


def analyze_order_service_level(orders: Sequence[ServiceLevelOrder]) -> ServiceLevelReport:
    """Compare actual fulfillment durations with promised durations from supplied order history."""
    if not orders:
        raise ValueError("orders must contain at least one order.")
    seen = set()
    results = []
    for order in orders:
        if not isinstance(order, ServiceLevelOrder):
            raise ValueError("every order must be a ServiceLevelOrder.")
        order_id = _text(order.order_id, "order_id")
        if order_id in seen:
            raise ValueError("order_id values must be unique.")
        seen.add(order_id)
        promised = _number("promised_days", order.promised_days)
        actual = _number("actual_days", order.actual_days)
        delay = max(0.0, actual - promised)
        results.append(ServiceLevelOrderResult(order_id, promised, actual, delay, delay <= 1e-9))
    on_time = sum(row.on_time for row in results)
    delays = [row.delay_days for row in results]
    return ServiceLevelReport(tuple(results), len(results), on_time, on_time / len(results) * 100,
                              math.fsum(delays) / len(delays), max(delays))


@dataclass(frozen=True)
class EconomicOrderQuantityReport:
    annual_demand_units: float
    order_cost: float
    annual_holding_cost_per_unit: float
    economic_order_quantity: float
    recommended_whole_unit_quantity: int
    orders_per_year: float
    working_days_between_orders: float
    annual_ordering_cost_at_eoq: float
    annual_holding_cost_at_eoq: float
    annual_relevant_inventory_cost: float


def calculate_economic_order_quantity(
    *, annual_demand_units: float, order_cost: float,
    annual_holding_cost_per_unit: float, working_days_per_year: float = 250,
) -> EconomicOrderQuantityReport:
    """Calculate classical EOQ from fixed demand, ordering cost, and annual per-unit holding cost."""
    demand = _number("annual_demand_units", annual_demand_units, 1e-12)
    ordering = _number("order_cost", order_cost)
    holding = _number("annual_holding_cost_per_unit", annual_holding_cost_per_unit, 1e-12)
    days = _number("working_days_per_year", working_days_per_year, 1e-12)
    eoq = math.sqrt(2 * demand * ordering / holding)
    whole = max(1, math.ceil(eoq))
    orders = demand / eoq
    between = days / orders
    ordering_cost = orders * ordering
    holding_cost = eoq / 2 * holding
    relevant = ordering_cost + holding_cost
    if not all(math.isfinite(v) for v in (eoq, orders, between, ordering_cost, holding_cost, relevant)):
        raise ValueError("EOQ result exceeds finite numeric range.")
    return EconomicOrderQuantityReport(demand, ordering, holding, eoq, whole, orders,
                                        between, ordering_cost, holding_cost, relevant)
