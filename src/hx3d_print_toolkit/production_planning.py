"""Practical plate, assembly, process-capacity, and production planning helpers."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


def _num(name: str, value: float, minimum: float = 0.0) -> float:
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


def _label(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string.")
    return value.strip()


@dataclass(frozen=True)
class RectangularPart:
    part_id: str
    width_mm: float
    depth_mm: float
    quantity: int = 1


@dataclass(frozen=True)
class PlatePlacement:
    part_id: str
    instance_number: int
    x_mm: float
    y_mm: float
    width_mm: float
    depth_mm: float
    rotated_90: bool


@dataclass(frozen=True)
class PlatePackingReport:
    bed_width_mm: float
    bed_depth_mm: float
    placed_count: int
    unplaced_count: int
    placements: tuple[PlatePlacement, ...]
    unplaced_part_instances: tuple[str, ...]
    placement_method: str = "sequential_shelf_heuristic"


def pack_rectangular_parts(
    parts: Sequence[RectangularPart], *, bed_width_mm: float, bed_depth_mm: float,
    spacing_mm: float = 0, edge_margin_mm: float = 0, allow_rotation: bool = True,
) -> PlatePackingReport:
    """Place rectangular XY footprints with a simple shelf heuristic, not a mesh collision check."""
    if not parts:
        raise ValueError("parts must contain at least one part type.")
    bed_w = _num("bed_width_mm", bed_width_mm, 1e-12)
    bed_d = _num("bed_depth_mm", bed_depth_mm, 1e-12)
    spacing = _num("spacing_mm", spacing_mm)
    margin = _num("edge_margin_mm", edge_margin_mm)
    if not isinstance(allow_rotation, bool):
        raise ValueError("allow_rotation must be a boolean.")
    usable_w, usable_d = bed_w - 2 * margin, bed_d - 2 * margin
    if usable_w <= 0 or usable_d <= 0:
        raise ValueError("edge margins leave no usable build-plate area.")
    ids = set()
    placements: list[PlatePlacement] = []
    unplaced: list[str] = []
    cursor_x = cursor_y = row_depth = 0.0

    def fit(width: float, depth: float, x: float, y: float, current_depth: float) -> tuple[float, float, bool] | None:
        options = [(width, depth, False)]
        if allow_rotation and not math.isclose(width, depth):
            options.append((depth, width, True))
        valid = [(w, d, r) for w, d, r in options
                 if x + w <= usable_w + 1e-9 and y + max(current_depth, d) <= usable_d + 1e-9]
        if not valid:
            return None
        return min(valid, key=lambda item: (max(current_depth, item[1]), item[0]))

    for part in parts:
        if not isinstance(part, RectangularPart):
            raise ValueError("every part must be a RectangularPart.")
        part_id = _label(part.part_id, "part_id")
        if part_id in ids:
            raise ValueError("part_id values must be unique.")
        ids.add(part_id)
        width = _num("width_mm", part.width_mm, 1e-12)
        depth = _num("depth_mm", part.depth_mm, 1e-12)
        if isinstance(part.quantity, bool) or not isinstance(part.quantity, int) or part.quantity < 1:
            raise ValueError("quantity must be a positive integer.")
        for instance in range(1, part.quantity + 1):
            chosen = fit(width, depth, cursor_x, cursor_y, row_depth)
            if chosen is None and cursor_x > 0:
                cursor_y += row_depth + spacing
                cursor_x, row_depth = 0.0, 0.0
                chosen = fit(width, depth, cursor_x, cursor_y, row_depth)
            if chosen is None:
                unplaced.append(f"{part_id}#{instance}")
                continue
            w, d, rotated = chosen
            placements.append(PlatePlacement(
                part_id, instance, cursor_x + margin, cursor_y + margin, w, d, rotated))
            cursor_x += w + spacing
            row_depth = max(row_depth, d)
    return PlatePackingReport(
        bed_w, bed_d, len(placements), len(unplaced), tuple(placements), tuple(unplaced))


@dataclass(frozen=True)
class PlateAreaUtilizationReport:
    plate_area_mm2: float
    occupied_footprint_area_mm2: float
    unused_area_mm2: float
    utilization_percent: float
    exceeds_plate_area: bool
    limitation: str = "Area-only estimate; ignores spacing, shape, orientation, and collisions."


def calculate_plate_area_utilization(
    parts: Sequence[RectangularPart], *, bed_width_mm: float, bed_depth_mm: float,
    edge_margin_mm: float = 0,
) -> PlateAreaUtilizationReport:
    """Estimate XY footprint-area utilization; it does not prove that parts physically fit."""
    if not parts:
        raise ValueError("parts must contain at least one part.")
    bed_w = _num("bed_width_mm", bed_width_mm, 1e-12)
    bed_d = _num("bed_depth_mm", bed_depth_mm, 1e-12)
    margin = _num("edge_margin_mm", edge_margin_mm)
    area = (bed_w - 2 * margin) * (bed_d - 2 * margin)
    if area <= 0:
        raise ValueError("edge margins leave no usable plate area.")
    occupied = 0.0
    for part in parts:
        if not isinstance(part, RectangularPart):
            raise ValueError("every part must be a RectangularPart.")
        width = _num("width_mm", part.width_mm, 1e-12)
        depth = _num("depth_mm", part.depth_mm, 1e-12)
        if isinstance(part.quantity, bool) or not isinstance(part.quantity, int) or part.quantity < 1:
            raise ValueError("quantity must be a positive integer.")
        occupied += width * depth * part.quantity
    if not math.isfinite(occupied):
        raise ValueError("occupied footprint area exceeds finite numeric range.")
    unused = area - occupied
    return PlateAreaUtilizationReport(area, occupied, unused, occupied / area * 100, unused < -1e-9)


@dataclass(frozen=True)
class AssemblyComponent:
    name: str
    quantity_per_assembly: float
    unit_cost: float


@dataclass(frozen=True)
class AssemblyCostReport:
    assembly_quantity: int
    component_cost_total: float
    labor_cost_total: float
    setup_cost: float
    other_costs: float
    total_batch_cost: float
    cost_per_assembly: float


def calculate_assembly_cost(
    components: Sequence[AssemblyComponent], *, assembly_quantity: int,
    labor_minutes_per_assembly: float = 0, labor_rate_per_hour: float = 0,
    setup_cost: float = 0, other_costs: float = 0,
) -> AssemblyCostReport:
    """Cost an assembled product from caller-supplied component, labor, and setup inputs."""
    if not components:
        raise ValueError("components must contain at least one component.")
    if isinstance(assembly_quantity, bool) or not isinstance(assembly_quantity, int) or assembly_quantity < 1:
        raise ValueError("assembly_quantity must be a positive integer.")
    names = set()
    component_total = 0.0
    for item in components:
        if not isinstance(item, AssemblyComponent):
            raise ValueError("every component must be an AssemblyComponent.")
        name = _label(item.name, "component name")
        if name in names:
            raise ValueError("component names must be unique.")
        names.add(name)
        count = _num("quantity_per_assembly", item.quantity_per_assembly)
        price = _num("unit_cost", item.unit_cost)
        component_total += count * price * assembly_quantity
    minutes = _num("labor_minutes_per_assembly", labor_minutes_per_assembly)
    rate = _num("labor_rate_per_hour", labor_rate_per_hour)
    setup = _num("setup_cost", setup_cost)
    other = _num("other_costs", other_costs)
    labor = minutes * assembly_quantity * rate / 60
    total = math.fsum((component_total, labor, setup, other))
    if not all(math.isfinite(v) for v in (component_total, labor, total)):
        raise ValueError("assembly cost exceeds finite numeric range.")
    return AssemblyCostReport(assembly_quantity, component_total, labor, setup, other, total, total / assembly_quantity)


@dataclass(frozen=True)
class ProcessCapacity:
    stage_name: str
    available_hours: float
    cycle_time_minutes_per_unit: float
    parallel_resources: int = 1
    uptime_percent: float = 100
    yield_percent: float = 100


@dataclass(frozen=True)
class ProcessCapacityResult:
    stage_name: str
    effective_available_hours: float
    theoretical_units: float


@dataclass(frozen=True)
class ProcessBottleneckReport:
    stages: tuple[ProcessCapacityResult, ...]
    bottleneck_stage: str
    maximum_good_units: float
    requested_units: float | None
    shortfall_units: float | None
    capacity_sufficient: bool | None


def analyze_process_bottleneck(
    stages: Sequence[ProcessCapacity], *, requested_units: float | None = None,
) -> ProcessBottleneckReport:
    """Find the lowest estimated good-unit capacity across sequential production stages."""
    if not stages:
        raise ValueError("stages must contain at least one process stage.")
    requested = None if requested_units is None else _num("requested_units", requested_units)
    results = []
    names = set()
    for stage in stages:
        if not isinstance(stage, ProcessCapacity):
            raise ValueError("every stage must be a ProcessCapacity.")
        name = _label(stage.stage_name, "stage_name")
        if name in names:
            raise ValueError("stage names must be unique.")
        names.add(name)
        hours = _num("available_hours", stage.available_hours)
        cycle = _num("cycle_time_minutes_per_unit", stage.cycle_time_minutes_per_unit, 1e-12)
        uptime = _num("uptime_percent", stage.uptime_percent)
        yield_pct = _num("yield_percent", stage.yield_percent)
        if uptime > 100 or yield_pct > 100:
            raise ValueError("uptime_percent and yield_percent cannot exceed 100.")
        if isinstance(stage.parallel_resources, bool) or not isinstance(stage.parallel_resources, int) or stage.parallel_resources < 1:
            raise ValueError("parallel_resources must be a positive integer.")
        effective = hours * stage.parallel_resources * uptime / 100
        capacity = effective * 60 / cycle * yield_pct / 100
        if not all(math.isfinite(v) for v in (effective, capacity)):
            raise ValueError("process capacity exceeds finite numeric range.")
        results.append(ProcessCapacityResult(name, effective, capacity))
    bottleneck = min(results, key=lambda row: row.theoretical_units)
    maximum = bottleneck.theoretical_units
    shortfall = max(0.0, requested - maximum) if requested is not None else None
    sufficient = requested <= maximum if requested is not None else None
    return ProcessBottleneckReport(tuple(results), bottleneck.stage_name, maximum, requested, shortfall, sufficient)


@dataclass(frozen=True)
class ProductionBatchPlan:
    total_units: int
    batch_sizes: tuple[int, ...]
    batch_count: int
    print_hours_per_unit: float
    setup_hours_per_batch: float
    total_estimated_hours: float
    maximum_units_per_batch: int


def plan_production_batches(
    *, total_units: int, maximum_units_per_batch: int, print_hours_per_unit: float,
    setup_hours_per_batch: float = 0, available_hours_per_batch: float | None = None,
) -> ProductionBatchPlan:
    """Split demand into repeatable batches, optionally limited by a per-batch time budget."""
    for name, value in (("total_units", total_units), ("maximum_units_per_batch", maximum_units_per_batch)):
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{name} must be a positive integer.")
    print_hours = _num("print_hours_per_unit", print_hours_per_unit, 1e-12)
    setup = _num("setup_hours_per_batch", setup_hours_per_batch)
    cap = maximum_units_per_batch
    if available_hours_per_batch is not None:
        available = _num("available_hours_per_batch", available_hours_per_batch)
        unit_capacity = math.floor((available - setup) / print_hours)
        cap = min(cap, unit_capacity)
        if cap < 1:
            raise ValueError("available_hours_per_batch cannot fit one unit and batch setup.")
    sizes = []
    left = total_units
    while left:
        current = min(cap, left)
        sizes.append(current)
        left -= current
    total_hours = math.fsum(size * print_hours + setup for size in sizes)
    if not math.isfinite(total_hours):
        raise ValueError("production batch plan exceeds finite numeric range.")
    return ProductionBatchPlan(total_units, tuple(sizes), len(sizes), print_hours, setup, total_hours, cap)


@dataclass(frozen=True)
class DeliveryBufferReport:
    sample_count: int
    average_lead_time_days: float
    median_lead_time_days: float
    selected_percentile: float
    buffered_lead_time_days: float
    recommended_buffer_days: float
    maximum_observed_days: float


def estimate_delivery_buffer(
    historical_lead_times_days: Sequence[float], *, percentile: float = 90,
) -> DeliveryBufferReport:
    """Use a nearest-rank historical percentile as a planning buffer, not a delivery guarantee."""
    if not historical_lead_times_days:
        raise ValueError("historical_lead_times_days must contain at least one value.")
    pct = _num("percentile", percentile)
    if not 0 < pct <= 100:
        raise ValueError("percentile must be above 0 and at most 100.")
    values = sorted(_num("lead_time_days", value) for value in historical_lead_times_days)
    count = len(values)
    rank = max(1, math.ceil(pct / 100 * count))
    average = math.fsum(values) / count
    median = (values[(count - 1) // 2] + values[count // 2]) / 2
    buffered = values[rank - 1]
    return DeliveryBufferReport(count, average, median, pct, buffered, max(0.0, buffered - average), values[-1])


@dataclass(frozen=True)
class SupplierPerformanceReport:
    supplier_name: str
    on_time_delivery_percent: float
    order_fill_percent: float
    accepted_quality_percent: float
    weighted_score_percent: float
    evaluated_orders: int


def analyze_supplier_performance(
    *, supplier_name: str, evaluated_orders: int, on_time_orders: int,
    units_ordered: int, units_received: int, accepted_units: int,
    on_time_weight: float = 0.5, fill_weight: float = 0.25, quality_weight: float = 0.25,
) -> SupplierPerformanceReport:
    """Score supplier history from explicit delivery, quantity, and accepted-unit counts."""
    name = _label(supplier_name, "supplier_name")
    counts = (evaluated_orders, on_time_orders, units_ordered, units_received, accepted_units)
    if any(isinstance(v, bool) or not isinstance(v, int) for v in counts):
        raise ValueError("supplier performance counts must be integers.")
    if evaluated_orders < 1 or units_ordered < 1 or not 0 <= on_time_orders <= evaluated_orders:
        raise ValueError("invalid evaluated order or on-time order counts.")
    if not 0 <= accepted_units <= units_received <= units_ordered:
        raise ValueError("unit counts must satisfy 0 <= accepted <= received <= ordered.")
    weights = [_num("on_time_weight", on_time_weight), _num("fill_weight", fill_weight), _num("quality_weight", quality_weight)]
    if not math.isclose(math.fsum(weights), 1.0, abs_tol=1e-9):
        raise ValueError("supplier score weights must sum to 1.")
    on_time = on_time_orders / evaluated_orders * 100
    fill = units_received / units_ordered * 100
    quality = accepted_units / units_received * 100 if units_received else 0.0
    score = on_time * weights[0] + fill * weights[1] + quality * weights[2]
    return SupplierPerformanceReport(name, on_time, fill, quality, score, evaluated_orders)


@dataclass(frozen=True)
class ProductionOrderPriority:
    order_id: str
    hours_until_due: float
    customer_priority: float


@dataclass(frozen=True)
class OrderPriorityResult:
    order_id: str
    urgency_score: float
    customer_priority: float
    total_score: float
    rank: int


@dataclass(frozen=True)
class OrderPriorityReport:
    orders: tuple[OrderPriorityResult, ...]
    urgency_weight: float
    customer_priority_weight: float


def prioritize_production_orders(
    orders: Sequence[ProductionOrderPriority], *, urgency_weight: float = 0.7,
    customer_priority_weight: float = 0.3,
) -> OrderPriorityReport:
    """Rank orders using transparent due-time and caller-supplied priority weights; does not auto-dispatch work."""
    if not orders:
        raise ValueError("orders must contain at least one order.")
    urgency_w = _num("urgency_weight", urgency_weight)
    priority_w = _num("customer_priority_weight", customer_priority_weight)
    if not math.isclose(urgency_w + priority_w, 1.0, abs_tol=1e-9):
        raise ValueError("priority weights must sum to 1.")
    prepared = []
    seen = set()
    for order in orders:
        if not isinstance(order, ProductionOrderPriority):
            raise ValueError("every order must be a ProductionOrderPriority.")
        order_id = _label(order.order_id, "order_id")
        if order_id in seen:
            raise ValueError("order_id values must be unique.")
        seen.add(order_id)
        if isinstance(order.hours_until_due, bool) or not isinstance(order.hours_until_due, (int, float)):
            raise ValueError("hours_until_due must be a finite number.")
        due = float(order.hours_until_due)
        if not math.isfinite(due):
            raise ValueError("hours_until_due must be finite.")
        priority = _num("customer_priority", order.customer_priority)
        if priority > 100:
            raise ValueError("customer_priority cannot exceed 100.")
        urgency = 100 / (max(due, 0.0) + 1.0) + max(0.0, -due)
        score = urgency * urgency_w + priority * priority_w
        prepared.append((order_id, urgency, priority, score))
    prepared.sort(key=lambda row: (-row[3], row[0]))
    results = tuple(OrderPriorityResult(*row, rank) for rank, row in enumerate(prepared, 1))
    return OrderPriorityReport(results, urgency_w, priority_w)


@dataclass(frozen=True)
class WIPItem:
    job_id: str
    age_hours: float
    expected_cycle_hours: float


@dataclass(frozen=True)
class WIPAgeResult:
    job_id: str
    age_hours: float
    expected_cycle_hours: float
    age_ratio: float
    status: str


@dataclass(frozen=True)
class WIPAgeReport:
    items: tuple[WIPAgeResult, ...]
    watch_threshold_ratio: float
    overdue_threshold_ratio: float
    watch_count: int
    overdue_count: int


def analyze_wip_age(
    items: Sequence[WIPItem], *, watch_threshold_ratio: float = 1.0,
    overdue_threshold_ratio: float = 1.5,
) -> WIPAgeReport:
    """Flag work-in-progress age against supplied cycle-time expectations."""
    if not items:
        raise ValueError("items must contain at least one WIP item.")
    watch = _num("watch_threshold_ratio", watch_threshold_ratio)
    overdue = _num("overdue_threshold_ratio", overdue_threshold_ratio)
    if watch <= 0 or overdue < watch:
        raise ValueError("thresholds must be positive and overdue must be >= watch.")
    results = []
    seen = set()
    for item in items:
        if not isinstance(item, WIPItem):
            raise ValueError("every item must be a WIPItem.")
        job_id = _label(item.job_id, "job_id")
        if job_id in seen:
            raise ValueError("job_id values must be unique.")
        seen.add(job_id)
        age = _num("age_hours", item.age_hours)
        expected = _num("expected_cycle_hours", item.expected_cycle_hours, 1e-12)
        ratio = age / expected
        status = "overdue" if ratio >= overdue else "watch" if ratio >= watch else "normal"
        results.append(WIPAgeResult(job_id, age, expected, ratio, status))
    return WIPAgeReport(tuple(results), watch, overdue,
                        sum(row.status == "watch" for row in results),
                        sum(row.status == "overdue" for row in results))
