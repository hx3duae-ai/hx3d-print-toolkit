"""Estimate end-to-end production lead time from explicit work stages."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class LeadTimeStage:
    name: str
    duration_hours: float


@dataclass(frozen=True)
class LeadTimeReport:
    stages: tuple[LeadTimeStage,...]
    total_processing_hours: float
    queue_wait_hours: float
    non_working_hours: float
    elapsed_hours: float
    working_hours_per_day: float
    estimated_working_days: float
    estimated_calendar_days: float

    def to_dict(self) -> dict[str,object]:
        return {"total_processing_hours":self.total_processing_hours,"queue_wait_hours":self.queue_wait_hours,
            "non_working_hours":self.non_working_hours,"elapsed_hours":self.elapsed_hours,
            "working_hours_per_day":self.working_hours_per_day,"estimated_working_days":self.estimated_working_days,
            "estimated_calendar_days":self.estimated_calendar_days,
            "stages":[{"name":x.name,"duration_hours":x.duration_hours} for x in self.stages]}


def estimate_production_lead_time(stages: tuple[LeadTimeStage,...] | list[LeadTimeStage], *,
    queue_wait_hours: float = 0, non_working_hours: float = 0, working_hours_per_day: float = 8) -> LeadTimeReport:
    """Sum serial processing, queue, and calendar delays into a transparent estimate."""
    values=[]
    for name,v in (("queue_wait_hours",queue_wait_hours),("non_working_hours",non_working_hours),("working_hours_per_day",working_hours_per_day)):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        values.append(v)
    queue,offtime,perday=values
    if perday<=0: raise ValueError("working_hours_per_day must be greater than zero.")
    entries=tuple(stages)
    if not entries or len(entries)>500: raise ValueError("between 1 and 500 lead-time stages are required.")
    seen=set(); clean=[]
    for s in entries:
        if not isinstance(s,LeadTimeStage) or not isinstance(s.name,str) or not s.name.strip(): raise ValueError("invalid lead-time stage.")
        if s.name.casefold() in seen: raise ValueError("stage names must be unique.")
        seen.add(s.name.casefold())
        if isinstance(s.duration_hours,bool) or not isinstance(s.duration_hours,(int,float)): raise ValueError("duration_hours must be finite and non-negative.")
        try: d=float(s.duration_hours)
        except (ValueError,OverflowError): raise ValueError("duration_hours must be finite and non-negative.") from None
        if not math.isfinite(d) or d<0: raise ValueError("duration_hours must be finite and non-negative.")
        clean.append(LeadTimeStage(s.name.strip(),d))
    process=math.fsum(x.duration_hours for x in clean); elapsed=math.fsum((process,queue,offtime))
    working_days=(process+queue)/perday; calendar_days=elapsed/24
    if not all(math.isfinite(x) for x in (process,elapsed,working_days,calendar_days)): raise ValueError("lead-time result exceeds finite numeric range.")
    return LeadTimeReport(tuple(clean),process,queue,offtime,elapsed,perday,working_days,calendar_days)
