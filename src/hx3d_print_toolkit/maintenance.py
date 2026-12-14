"""Preventive maintenance due-date and cost planning by printer usage hours."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class MaintenanceInterval:
    task_name: str
    interval_print_hours: float
    last_service_at_print_hours: float
    estimated_cost: float = 0.0
    downtime_hours: float = 0.0


@dataclass(frozen=True)
class MaintenanceDueItem:
    task_name: str
    interval_print_hours: float
    next_service_at_print_hours: float
    current_print_hours: float
    hours_until_due: float
    overdue_hours: float
    estimated_cost: float
    downtime_hours: float
    status: str

    def to_dict(self) -> dict[str, str | float]:
        return {
            "task_name": self.task_name, "interval_print_hours": self.interval_print_hours,
            "next_service_at_print_hours": self.next_service_at_print_hours,
            "current_print_hours": self.current_print_hours, "hours_until_due": self.hours_until_due,
            "overdue_hours": self.overdue_hours, "estimated_cost": self.estimated_cost,
            "downtime_hours": self.downtime_hours, "status": self.status,
        }


@dataclass(frozen=True)
class MaintenancePlan:
    printer_name: str
    current_print_hours: float
    due_items: tuple[MaintenanceDueItem, ...]
    total_estimated_cost: float
    total_downtime_hours: float
    overdue_tasks: int
    tasks_due_now: int

    def to_dict(self) -> dict[str, object]:
        return {
            "printer_name": self.printer_name, "current_print_hours": self.current_print_hours,
            "total_estimated_cost": self.total_estimated_cost,
            "total_downtime_hours": self.total_downtime_hours,
            "overdue_tasks": self.overdue_tasks, "tasks_due_now": self.tasks_due_now,
            "due_items": [item.to_dict() for item in self.due_items],
        }


def _finite(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return number


def plan_preventive_maintenance(
    *, printer_name: str, current_print_hours: float,
    intervals: tuple[MaintenanceInterval, ...] | list[MaintenanceInterval],
) -> MaintenancePlan:
    """Identify due/overdue services based on actual cumulative print-hour readings."""
    if not isinstance(printer_name, str) or not printer_name.strip():
        raise ValueError("printer_name must not be empty.")
    current = _finite("current_print_hours", current_print_hours)
    if isinstance(intervals, (str, bytes)):
        raise ValueError("intervals must be an iterable of MaintenanceInterval.")
    try:
        entries = tuple(intervals)
    except TypeError:
        raise ValueError("intervals must be an iterable of MaintenanceInterval.") from None
    if not entries:
        raise ValueError("at least one maintenance interval is required.")
    if len(entries) > 200:
        raise ValueError("no more than 200 maintenance tasks are supported.")

    seen: set[str] = set()
    items: list[MaintenanceDueItem] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, MaintenanceInterval):
            raise ValueError(f"intervals[{index}] must be a MaintenanceInterval.")
        if not isinstance(entry.task_name, str) or not entry.task_name.strip():
            raise ValueError(f"intervals[{index}].task_name must not be empty.")
        name = entry.task_name.strip()
        if name.casefold() in seen:
            raise ValueError("maintenance task names must be unique.")
        seen.add(name.casefold())
        interval = _finite("interval_print_hours", entry.interval_print_hours)
        last = _finite("last_service_at_print_hours", entry.last_service_at_print_hours)
        cost = _finite("estimated_cost", entry.estimated_cost)
        downtime = _finite("downtime_hours", entry.downtime_hours)
        if interval <= 0:
            raise ValueError("interval_print_hours must be greater than zero.")
        if last > current:
            raise ValueError("last service reading cannot exceed current print hours.")
        next_due = last + interval
        overdue = max(0.0, current - next_due)
        until = max(0.0, next_due - current)
        status = "overdue" if overdue > 0 else "due_now" if until == 0 else "upcoming"
        if not all(math.isfinite(x) for x in (next_due, overdue, until)):
            raise ValueError("maintenance interval exceeds the finite numeric range.")
        items.append(MaintenanceDueItem(
            name, interval, next_due, current, until, overdue, cost, downtime, status,
        ))
    items.sort(key=lambda item: (item.hours_until_due, item.task_name.casefold()))
    try:
        total_cost = math.fsum(item.estimated_cost for item in items if item.status != "upcoming")
        total_downtime = math.fsum(item.downtime_hours for item in items if item.status != "upcoming")
    except OverflowError:
        raise ValueError("maintenance totals exceed the finite numeric range.") from None
    if not math.isfinite(total_cost) or not math.isfinite(total_downtime):
        raise ValueError("maintenance totals exceed the finite numeric range.")
    return MaintenancePlan(
        printer_name.strip(), current, tuple(items), total_cost, total_downtime,
        sum(item.status == "overdue" for item in items),
        sum(item.status == "due_now" for item in items),
    )
