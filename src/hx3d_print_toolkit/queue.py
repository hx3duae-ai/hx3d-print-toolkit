"""A transparent single-printer dispatch queue with release and due times."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PrintQueueJob:
    job_id: str
    duration_hours: float
    release_hour: float = 0.0
    due_hour: float | None = None
    priority: int = 3
    material_key: str | None = None


@dataclass(frozen=True)
class ScheduledPrintJob:
    job_id: str
    start_hour: float
    finish_hour: float
    waiting_hours: float
    tardiness_hours: float
    missed_deadline: bool
    material_key: str | None


@dataclass(frozen=True)
class PrintQueueSchedule:
    jobs: tuple[ScheduledPrintJob, ...]
    makespan_hours: float
    total_busy_hours: float
    total_idle_hours: float
    total_tardiness_hours: float
    missed_deadline_jobs: int

    def to_dict(self) -> dict[str, object]:
        return {
            "makespan_hours": self.makespan_hours, "total_busy_hours": self.total_busy_hours,
            "total_idle_hours": self.total_idle_hours,
            "total_tardiness_hours": self.total_tardiness_hours,
            "missed_deadline_jobs": self.missed_deadline_jobs,
            "jobs": [
                {"job_id": x.job_id, "start_hour": x.start_hour, "finish_hour": x.finish_hour,
                 "waiting_hours": x.waiting_hours, "tardiness_hours": x.tardiness_hours,
                 "missed_deadline": x.missed_deadline, "material_key": x.material_key}
                for x in self.jobs
            ],
        }


def _nonnegative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be finite and non-negative.")
    try:
        number = float(value)
    except (ValueError, OverflowError):
        raise ValueError(f"{name} must be finite and non-negative.") from None
    if not math.isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative.")
    return number


def schedule_print_queue(
    jobs: tuple[PrintQueueJob, ...] | list[PrintQueueJob],
    *, initial_hour: float = 0.0,
) -> PrintQueueSchedule:
    """Dispatch one printer by priority then earliest due time among released jobs.

    Jobs cannot be interrupted. If no job is released, the printer waits for
    the next release. The rule is deterministic and explainable, not a
    globally optimal scheduler; setup/changeover durations and printer
    compatibility are not inferred.
    """
    now = _nonnegative("initial_hour", initial_hour)
    if isinstance(jobs, (str, bytes)):
        raise ValueError("jobs must be an iterable of PrintQueueJob.")
    try:
        remaining = list(jobs)
    except TypeError:
        raise ValueError("jobs must be an iterable of PrintQueueJob.") from None
    if not remaining or len(remaining) > 10000:
        raise ValueError("between 1 and 10000 print queue jobs are required.")
    seen: set[str] = set()
    checked = []
    for index, job in enumerate(remaining):
        if not isinstance(job, PrintQueueJob):
            raise ValueError(f"jobs[{index}] must be a PrintQueueJob.")
        if not isinstance(job.job_id, str) or not job.job_id.strip():
            raise ValueError(f"jobs[{index}].job_id must not be empty.")
        key = job.job_id.strip().casefold()
        if key in seen:
            raise ValueError("job IDs must be unique.")
        seen.add(key)
        duration = _nonnegative("duration_hours", job.duration_hours)
        release = _nonnegative("release_hour", job.release_hour)
        if duration <= 0:
            raise ValueError("duration_hours must be greater than zero.")
        if job.due_hour is not None:
            due = _nonnegative("due_hour", job.due_hour)
            if due < release:
                raise ValueError("due_hour cannot precede release_hour.")
        else:
            due = None
        if isinstance(job.priority, bool) or not isinstance(job.priority, int) or not 1 <= job.priority <= 5:
            raise ValueError("priority must be an integer from 1 (lowest) to 5 (highest).")
        if job.material_key is not None and not isinstance(job.material_key, str):
            raise ValueError("material_key must be a string or None.")
        checked.append((job, duration, release, due))

    waiting_idle = 0.0
    schedule: list[ScheduledPrintJob] = []
    busy = 0.0
    while checked:
        available = [row for row in checked if row[2] <= now]
        if not available:
            next_release = min(row[2] for row in checked)
            waiting_idle += next_release - now
            now = next_release
            available = [row for row in checked if row[2] <= now]
        selected = min(
            available,
            key=lambda row: (-row[0].priority, float("inf") if row[3] is None else row[3], row[2], row[0].job_id.casefold()),
        )
        job, duration, release, due = selected
        checked.remove(selected)
        start = now
        finish = start + duration
        if not math.isfinite(finish):
            raise ValueError("schedule finish time exceeds the finite numeric range.")
        tardiness = 0.0 if due is None else max(0.0, finish - due)
        waiting = start - release
        if not all(math.isfinite(x) for x in (tardiness, waiting)):
            raise ValueError("schedule metrics exceed the finite numeric range.")
        schedule.append(ScheduledPrintJob(
            job.job_id.strip(), start, finish, waiting, tardiness,
            tardiness > 0, job.material_key,
        ))
        now = finish
        busy += duration
        if not math.isfinite(busy):
            raise ValueError("total printer busy time exceeds the finite numeric range.")
    total_tardiness = math.fsum(item.tardiness_hours for item in schedule)
    if not math.isfinite(total_tardiness):
        raise ValueError("total tardiness exceeds the finite numeric range.")
    return PrintQueueSchedule(
        tuple(schedule), now - initial_hour, busy, waiting_idle, total_tardiness,
        sum(item.missed_deadline for item in schedule),
    )
