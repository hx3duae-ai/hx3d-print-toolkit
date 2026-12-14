"""Greedy earliest-finish dispatch of jobs across compatible printers."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FleetPrinter:
    name: str
    capabilities: tuple[str,...] = ()
    available_from_hour: float = 0.0


@dataclass(frozen=True)
class FleetJob:
    job_id: str
    duration_by_printer: dict[str,float]
    required_capabilities: tuple[str,...] = ()
    release_hour: float = 0.0
    due_hour: float | None = None
    priority: int = 3


@dataclass(frozen=True)
class FleetAssignment:
    job_id: str
    printer_name: str
    start_hour: float
    finish_hour: float
    tardiness_hours: float
    missed_deadline: bool


@dataclass(frozen=True)
class FleetSchedule:
    assignments: tuple[FleetAssignment,...]
    makespan_hours: float
    busy_hours_by_printer: dict[str,float]
    unassigned_job_ids: tuple[str,...]
    missed_deadline_jobs: int

    def to_dict(self) -> dict[str,object]:
        return {"makespan_hours":self.makespan_hours,"busy_hours_by_printer":dict(self.busy_hours_by_printer),
            "unassigned_job_ids":list(self.unassigned_job_ids),"missed_deadline_jobs":self.missed_deadline_jobs,
            "assignments":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.assignments]}


def schedule_fleet_jobs(*, printers: tuple[FleetPrinter,...] | list[FleetPrinter],
    jobs: tuple[FleetJob,...] | list[FleetJob]) -> FleetSchedule:
    """Assign each job to the compatible printer with the earliest finish time.

    This is a deterministic greedy heuristic, not a globally optimal scheduler.
    Duration_by_printer keys are printer names and are supplied by the caller;
    compatibility is based only on the explicit capability tags.
    """
    ps=tuple(printers); js=tuple(jobs)
    if not ps or len(ps)>500: raise ValueError("between 1 and 500 printers are required.")
    if not js or len(js)>10000: raise ValueError("between 1 and 10000 jobs are required.")
    state={}; caps={}; busy={}; seen=set()
    def num(name,v):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        return v
    for p in ps:
        if not isinstance(p,FleetPrinter) or not isinstance(p.name,str) or not p.name.strip(): raise ValueError("invalid fleet printer.")
        key=p.name.strip().casefold()
        if key in seen: raise ValueError("printer names must be unique.")
        seen.add(key); state[p.name.strip()]=num("available_from_hour",p.available_from_hour)
        caps[p.name.strip()]=set(p.capabilities); busy[p.name.strip()]=0.0
    ids=set(); checked=[]
    for j in js:
        if not isinstance(j,FleetJob) or not isinstance(j.job_id,str) or not j.job_id.strip(): raise ValueError("invalid fleet job.")
        if j.job_id.casefold() in ids: raise ValueError("job IDs must be unique.")
        ids.add(j.job_id.casefold())
        if isinstance(j.priority,bool) or not isinstance(j.priority,int) or not 1<=j.priority<=5: raise ValueError("priority must be 1 to 5.")
        release=num("release_hour",j.release_hour); due=None if j.due_hour is None else num("due_hour",j.due_hour)
        if due is not None and due<release: raise ValueError("due_hour cannot precede release_hour.")
        durations={}
        if not isinstance(j.duration_by_printer,dict): raise ValueError("duration_by_printer must be a dictionary.")
        for name,duration in j.duration_by_printer.items():
            if name not in state: continue
            durations[name]=num("duration",duration)
            if durations[name]<=0: raise ValueError("job duration must be greater than zero.")
        required=set(j.required_capabilities)
        eligible=[name for name in durations if required.issubset(caps[name])]
        checked.append((j,release,due,durations,eligible))
    checked.sort(key=lambda row:(-row[0].priority,float("inf") if row[2] is None else row[2],row[1],row[0].job_id.casefold()))
    assignments=[]; unassigned=[]
    for job,release,due,durations,eligible in checked:
        if not eligible:
            unassigned.append(job.job_id); continue
        printer=min(eligible,key=lambda n:(max(state[n],release)+durations[n],state[n],n.casefold()))
        start=max(state[printer],release); finish=start+durations[printer]
        if not math.isfinite(finish): raise ValueError("fleet finish time exceeds finite numeric range.")
        late=0 if due is None else max(0,finish-due)
        assignments.append(FleetAssignment(job.job_id,printer,start,finish,late,late>0))
        state[printer]=finish; busy[printer]+=durations[printer]
        if not math.isfinite(busy[printer]): raise ValueError("printer busy hours exceed finite numeric range.")
    makespan=max(state.values())
    return FleetSchedule(tuple(assignments),makespan,busy,tuple(unassigned),sum(a.missed_deadline for a in assignments))
