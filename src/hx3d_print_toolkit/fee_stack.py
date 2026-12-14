"""Calculate combined payment gateway and marketplace fee layers."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class FeeLayer:
    name: str
    percent: float = 0.0
    fixed_per_transaction: float = 0.0


@dataclass(frozen=True)
class FeeLayerResult:
    name: str
    percent_fee: float
    fixed_fee: float
    total_fee: float


@dataclass(frozen=True)
class FeeStackReport:
    transaction_amount: float
    transaction_count: int
    layers: tuple[FeeLayerResult,...]
    total_fees: float
    net_after_fees: float
    effective_fee_percent: float

    def to_dict(self) -> dict[str,object]:
        return {"transaction_amount":self.transaction_amount,"transaction_count":self.transaction_count,
            "total_fees":self.total_fees,"net_after_fees":self.net_after_fees,
            "effective_fee_percent":self.effective_fee_percent,
            "layers":[{k:getattr(x,k) for k in x.__dataclass_fields__} for x in self.layers]}


def calculate_fee_stack(*, transaction_amount: float, transaction_count: int,
    layers: tuple[FeeLayer,...] | list[FeeLayer]) -> FeeStackReport:
    """Apply each percentage to transaction_amount and each fixed fee per transaction."""
    if isinstance(transaction_count,bool) or not isinstance(transaction_count,int) or transaction_count<=0: raise ValueError("transaction_count must be a positive integer.")
    if isinstance(transaction_amount,bool) or not isinstance(transaction_amount,(int,float)) or not math.isfinite(float(transaction_amount)) or transaction_amount<0:
        raise ValueError("transaction_amount must be finite and non-negative.")
    entries=tuple(layers)
    if not entries or len(entries)>100: raise ValueError("between 1 and 100 fee layers are required.")
    seen=set(); results=[]
    amount=float(transaction_amount)
    for layer in entries:
        if not isinstance(layer,FeeLayer) or not isinstance(layer.name,str) or not layer.name.strip(): raise ValueError("invalid fee layer.")
        if layer.name.casefold() in seen: raise ValueError("fee layer names must be unique.")
        seen.add(layer.name.casefold()); vals=[]
        for name,v in (("percent",layer.percent),("fixed_per_transaction",layer.fixed_per_transaction)):
            if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(float(v)) or v<0: raise ValueError(f"{name} must be finite and non-negative.")
            vals.append(float(v))
        if vals[0]>100: raise ValueError("fee percent cannot exceed 100.")
        pct=amount*vals[0]/100; fixed=vals[1]*transaction_count; total=math.fsum((pct,fixed))
        if not math.isfinite(total): raise ValueError("fee total exceeds finite numeric range.")
        results.append(FeeLayerResult(layer.name.strip(),pct,fixed,total))
    fees=math.fsum(x.total_fee for x in results); net=amount-fees
    effective=0 if amount==0 else fees/amount*100
    if not all(math.isfinite(x) for x in (fees,net,effective)): raise ValueError("fee stack exceeds finite numeric range.")
    return FeeStackReport(amount,transaction_count,tuple(results),fees,net,effective)
