"""Weighted-average and FIFO valuation of material stock lots."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class InventoryLot:
    lot_id: str
    quantity_grams: float
    cost_per_kg: float


@dataclass(frozen=True)
class InventoryValuationReport:
    total_quantity_grams: float
    weighted_average_cost_per_kg: float
    total_stock_value: float
    issue_quantity_grams: float
    fifo_issue_cost: float
    remaining_fifo_value: float
    remaining_lots: tuple[InventoryLot,...]

    def to_dict(self) -> dict[str, object]:
        return {"total_quantity_grams":self.total_quantity_grams,"weighted_average_cost_per_kg":self.weighted_average_cost_per_kg,
            "total_stock_value":self.total_stock_value,"issue_quantity_grams":self.issue_quantity_grams,
            "fifo_issue_cost":self.fifo_issue_cost,"remaining_fifo_value":self.remaining_fifo_value,
            "remaining_lots":[{"lot_id":x.lot_id,"quantity_grams":x.quantity_grams,"cost_per_kg":x.cost_per_kg} for x in self.remaining_lots]}


def value_material_inventory(lots: tuple[InventoryLot,...] | list[InventoryLot], *, issue_quantity_grams: float = 0) -> InventoryValuationReport:
    """Value available material by weighted average and estimate FIFO issue cost."""
    entries=tuple(lots)
    if not entries or len(entries)>10000: raise ValueError("between 1 and 10000 inventory lots are required.")
    if isinstance(issue_quantity_grams,bool) or not isinstance(issue_quantity_grams,(int,float)) or not math.isfinite(float(issue_quantity_grams)) or issue_quantity_grams<0:
        raise ValueError("issue_quantity_grams must be finite and non-negative.")
    issue=float(issue_quantity_grams); seen=set(); prepared=[]
    for i,lot in enumerate(entries):
        if not isinstance(lot,InventoryLot): raise ValueError(f"lots[{i}] must be InventoryLot.")
        if not isinstance(lot.lot_id,str) or not lot.lot_id.strip() or lot.lot_id.casefold() in seen: raise ValueError("lot IDs must be non-empty and unique.")
        seen.add(lot.lot_id.casefold())
        for name,value in (("quantity_grams",lot.quantity_grams),("cost_per_kg",lot.cost_per_kg)):
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(float(value)) or value<0: raise ValueError(f"{name} must be finite and non-negative.")
        prepared.append(InventoryLot(lot.lot_id.strip(),float(lot.quantity_grams),float(lot.cost_per_kg)))
    total_qty=math.fsum(x.quantity_grams for x in prepared)
    total_value=math.fsum(x.quantity_grams*x.cost_per_kg/1000 for x in prepared)
    if issue>total_qty: raise ValueError("issue quantity cannot exceed stock.")
    weighted=0.0 if total_qty==0 else total_value/total_qty*1000
    remaining=[]; left=issue; fifo_cost=0.0
    for lot in prepared:
        used=min(left,lot.quantity_grams); fifo_cost+=used*lot.cost_per_kg/1000; left-=used
        remain=lot.quantity_grams-used
        if remain>0: remaining.append(InventoryLot(lot.lot_id,remain,lot.cost_per_kg))
    remaining_value=math.fsum(x.quantity_grams*x.cost_per_kg/1000 for x in remaining)
    if not all(math.isfinite(x) for x in (total_qty,total_value,weighted,fifo_cost,remaining_value)): raise ValueError("inventory valuation exceeds finite numeric range.")
    return InventoryValuationReport(total_qty,weighted,total_value,issue,fifo_cost,remaining_value,tuple(remaining))
