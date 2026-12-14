"""Allocate shared overhead across products using an explicit activity driver."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class OverheadDriver:
    product_name: str
    driver_units: float


@dataclass(frozen=True)
class OverheadAllocation:
    product_name: str
    driver_units: float
    allocation_percent: float
    allocated_overhead: float


@dataclass(frozen=True)
class OverheadAllocationReport:
    total_overhead: float
    total_driver_units: float
    allocations: tuple[OverheadAllocation,...]

    def to_dict(self) -> dict[str,object]:
        return {"total_overhead":self.total_overhead,"total_driver_units":self.total_driver_units,
            "allocations":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.allocations]}


def allocate_overhead(*, total_overhead: float, drivers: tuple[OverheadDriver,...] | list[OverheadDriver]) -> OverheadAllocationReport:
    """Allocate rent, software, admin, or shared costs by units, machine hours, or labor hours."""
    if isinstance(total_overhead,bool) or not isinstance(total_overhead,(int,float)) or not math.isfinite(float(total_overhead)) or total_overhead<0:
        raise ValueError("total_overhead must be finite and non-negative.")
    entries=tuple(drivers)
    if not entries or len(entries)>5000: raise ValueError("between 1 and 5000 overhead drivers are required.")
    seen=set(); valid=[]
    for d in entries:
        if not isinstance(d,OverheadDriver) or not isinstance(d.product_name,str) or not d.product_name.strip(): raise ValueError("invalid overhead driver.")
        if d.product_name.casefold() in seen: raise ValueError("product names must be unique.")
        seen.add(d.product_name.casefold())
        if isinstance(d.driver_units,bool) or not isinstance(d.driver_units,(int,float)) or not math.isfinite(float(d.driver_units)) or d.driver_units<0:
            raise ValueError("driver_units must be finite and non-negative.")
        valid.append((d.product_name.strip(),float(d.driver_units)))
    total_driver=math.fsum(x[1] for x in valid)
    if total_driver<=0: raise ValueError("total driver units must be greater than zero.")
    overhead=float(total_overhead); result=[]
    for name,units in valid:
        share=units/total_driver; amount=overhead*share
        if not math.isfinite(amount): raise ValueError("overhead allocation exceeds finite numeric range.")
        result.append(OverheadAllocation(name,units,share*100,amount))
    return OverheadAllocationReport(overhead,total_driver,tuple(result))
