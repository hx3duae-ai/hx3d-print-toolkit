"""Printer reliability, repair-time, availability, and maintenance-cost metrics."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class PrinterReliabilityReport:
    operating_hours: float
    failure_count: int
    downtime_hours: float
    mtbf_hours: float | None
    mttr_hours: float | None
    availability_percent: float
    repair_cost_total: float
    repair_cost_per_operating_hour: float | None
    failures_per_1000_operating_hours: float | None

    def to_dict(self) -> dict[str, int | float | None]:
        return {k:getattr(self,k) for k in self.__dataclass_fields__}


def analyze_printer_reliability(*, operating_hours: float, failure_count: int,
    downtime_hours: float, repair_cost_total: float = 0.0) -> PrinterReliabilityReport:
    """Calculate MTBF/MTTR and time-based availability from recorded data."""
    vals={}
    for name,v in (("operating_hours",operating_hours),("downtime_hours",downtime_hours),("repair_cost_total",repair_cost_total)):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        vals[name]=v
    if isinstance(failure_count,bool) or not isinstance(failure_count,int) or failure_count<0: raise ValueError("failure_count must be a non-negative integer.")
    runtime=vals["operating_hours"]; downtime=vals["downtime_hours"]
    if runtime+downtime<=0: raise ValueError("operating_hours plus downtime_hours must be greater than zero.")
    mtbf=None if failure_count==0 else runtime/failure_count
    mttr=None if failure_count==0 else downtime/failure_count
    avail=runtime/(runtime+downtime)*100
    per_hour=None if runtime==0 else vals["repair_cost_total"]/runtime
    rate=None if runtime==0 else failure_count/runtime*1000
    if not math.isfinite(avail) or any(x is not None and not math.isfinite(x) for x in (mtbf,mttr,per_hour,rate)):
        raise ValueError("reliability metrics exceed finite numeric range.")
    return PrinterReliabilityReport(runtime,failure_count,downtime,mtbf,mttr,avail,vals["repair_cost_total"],per_hour,rate)
