"""Energy and electricity cost for auxiliary production processes."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class EnergyProcessStep:
    name: str
    power_watts: float
    hours_per_cycle: float
    cycles: int = 1


@dataclass(frozen=True)
class EnergyProcessResult:
    name: str
    total_hours: float
    energy_kwh: float
    electricity_cost: float


@dataclass(frozen=True)
class ProcessEnergyReport:
    steps: tuple[EnergyProcessResult,...]
    total_hours: float
    total_energy_kwh: float
    total_electricity_cost: float

    def to_dict(self) -> dict[str, object]:
        return {"total_hours":self.total_hours,"total_energy_kwh":self.total_energy_kwh,
            "total_electricity_cost":self.total_electricity_cost,
            "steps":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.steps]}


def calculate_process_energy(steps: tuple[EnergyProcessStep,...] | list[EnergyProcessStep], *, electricity_price_per_kwh: float) -> ProcessEnergyReport:
    """Calculate dryers, curing, UV, chamber heating, compressors, or other stages."""
    def num(name,v):
        if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
        try: v=float(v)
        except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
        if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
        return v
    tariff=num("electricity_price_per_kwh",electricity_price_per_kwh); entries=tuple(steps)
    if not entries or len(entries)>500: raise ValueError("between 1 and 500 energy steps are required.")
    seen=set(); result=[]
    for i,s in enumerate(entries):
        if not isinstance(s,EnergyProcessStep): raise ValueError(f"steps[{i}] must be EnergyProcessStep.")
        if not isinstance(s.name,str) or not s.name.strip() or s.name.casefold() in seen: raise ValueError("energy step names must be non-empty and unique.")
        seen.add(s.name.casefold())
        watts=num("power_watts",s.power_watts); hours=num("hours_per_cycle",s.hours_per_cycle)
        if isinstance(s.cycles,bool) or not isinstance(s.cycles,int) or s.cycles<=0: raise ValueError("cycles must be a positive integer.")
        total_hours=hours*s.cycles; energy=watts/1000*total_hours; cost=energy*tariff
        if not all(math.isfinite(x) for x in (total_hours,energy,cost)): raise ValueError("process energy exceeds finite numeric range.")
        result.append(EnergyProcessResult(s.name.strip(),total_hours,energy,cost))
    totals=[math.fsum(getattr(x,f) for x in result) for f in ("total_hours","energy_kwh","electricity_cost")]
    if not all(math.isfinite(x) for x in totals): raise ValueError("process energy totals exceed finite numeric range.")
    return ProcessEnergyReport(tuple(result),*totals)
