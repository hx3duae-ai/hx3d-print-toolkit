"""Compare caller-supplied delivery quotes and surcharges."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ShippingServiceOffer:
    provider_name: str
    base_price: float
    fuel_surcharge: float = 0.0
    remote_area_surcharge: float = 0.0
    insurance_cost: float = 0.0
    delivery_days: float = 0.0
    tracking_included: bool = False


@dataclass(frozen=True)
class ShippingOfferResult:
    provider_name: str
    total_cost: float
    delivery_days: float
    tracking_included: bool


@dataclass(frozen=True)
class ShippingQuoteComparison:
    offers: tuple[ShippingOfferResult,...]
    lowest_cost_provider: str
    fastest_provider: str

    def to_dict(self) -> dict[str,object]:
        return {"lowest_cost_provider":self.lowest_cost_provider,"fastest_provider":self.fastest_provider,
            "offers":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.offers]}


def compare_shipping_offers(offers: tuple[ShippingServiceOffer,...] | list[ShippingServiceOffer]) -> ShippingQuoteComparison:
    """Compare exact quote inputs; no carrier rates, coverage, or delivery promises are looked up."""
    entries=tuple(offers)
    if not entries or len(entries)>200: raise ValueError("between 1 and 200 shipping offers are required.")
    seen=set(); results=[]
    for i,o in enumerate(entries):
        if not isinstance(o,ShippingServiceOffer) or not isinstance(o.provider_name,str) or not o.provider_name.strip(): raise ValueError(f"offers[{i}] is invalid.")
        if o.provider_name.casefold() in seen: raise ValueError("provider names must be unique.")
        seen.add(o.provider_name.casefold()); vals=[]
        for name in ("base_price","fuel_surcharge","remote_area_surcharge","insurance_cost","delivery_days"):
            v=getattr(o,name)
            if isinstance(v,bool) or not isinstance(v,(int,float)): raise ValueError(f"{name} must be finite and non-negative.")
            try: v=float(v)
            except (ValueError,OverflowError): raise ValueError(f"{name} must be finite and non-negative.") from None
            if not math.isfinite(v) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
            vals.append(v)
        total=math.fsum(vals[:4])
        if not math.isfinite(total): raise ValueError("shipping quote exceeds finite numeric range.")
        results.append(ShippingOfferResult(o.provider_name.strip(),total,vals[4],bool(o.tracking_included)))
    cost=min(results,key=lambda x:(x.total_cost,x.delivery_days,x.provider_name.casefold()))
    speed=min(results,key=lambda x:(x.delivery_days,x.total_cost,x.provider_name.casefold()))
    return ShippingQuoteComparison(tuple(sorted(results,key=lambda x:(x.total_cost,x.delivery_days,x.provider_name.casefold()))),cost.provider_name,speed.provider_name)
