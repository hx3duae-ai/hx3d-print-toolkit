"""Compare filament supplier offers using delivered, bulk-adjusted purchase costs."""
from __future__ import annotations

from dataclasses import dataclass
import math

from .currencies import get_currency


@dataclass(frozen=True)
class SupplierBulkTier:
    minimum_spools: int
    discount_percent: float


@dataclass(frozen=True)
class MaterialSupplierOffer:
    supplier_name: str
    material_name: str
    spool_weight_grams: float
    spool_price: float
    shipping_cost: float = 0.0
    minimum_order_spools: int = 1
    bulk_tiers: tuple[SupplierBulkTier, ...] = ()
    free_shipping_minimum_spools: int | None = None
    currency_code: str = "AED"


@dataclass(frozen=True)
class SupplierOfferResult:
    supplier_name: str
    material_name: str
    currency_code: str
    spools_to_buy: int
    purchased_grams: float
    required_grams: float
    surplus_grams: float
    merchandise_cost: float
    bulk_discount: float
    shipping_cost: float
    total_purchase_cost: float
    landed_cost_per_kg: float
    allocated_cost_for_required_grams: float
    purchase_coverage_percent: float

    def to_dict(self) -> dict[str, str | int | float]:
        return {
            "supplier_name": self.supplier_name, "material_name": self.material_name,
            "currency_code": self.currency_code, "spools_to_buy": self.spools_to_buy,
            "purchased_grams": self.purchased_grams, "required_grams": self.required_grams,
            "surplus_grams": self.surplus_grams, "merchandise_cost": self.merchandise_cost,
            "bulk_discount": self.bulk_discount, "shipping_cost": self.shipping_cost,
            "total_purchase_cost": self.total_purchase_cost,
            "landed_cost_per_kg": self.landed_cost_per_kg,
            "allocated_cost_for_required_grams": self.allocated_cost_for_required_grams,
            "purchase_coverage_percent": self.purchase_coverage_percent,
        }


@dataclass(frozen=True)
class SupplierOfferComparison:
    required_grams: float
    material_name: str
    currency_code: str
    results: tuple[SupplierOfferResult, ...]
    recommended_supplier: str

    def to_dict(self) -> dict[str, object]:
        return {
            "required_grams": self.required_grams, "material_name": self.material_name,
            "currency_code": self.currency_code, "recommended_supplier": self.recommended_supplier,
            "results": [item.to_dict() for item in self.results],
        }


def _non_negative(name: str, value: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative number.")
    try:
        result = float(value)
    except (OverflowError, ValueError):
        raise ValueError(f"{name} must be a finite non-negative number.") from None
    if not math.isfinite(result) or result < 0:
        raise ValueError(f"{name} must be a finite non-negative number.")
    return result


def _positive_integer(name: str, value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(f"{name} must be a positive integer.")
    return value


def compare_material_supplier_offers(
    *, required_grams: float,
    offers: tuple[MaterialSupplierOffer, ...] | list[MaterialSupplierOffer],
) -> SupplierOfferComparison:
    """Rank supplier quotes by landed cost per kg after shipping and bulk discounts.

    Every offer must describe the same material and currency. Full purchase
    outlay and prorated cost for the required grams are both reported, so MOQ
    surplus is not hidden. All prices are supplied by the caller.
    """
    required = _non_negative("required_grams", required_grams)
    if required <= 0:
        raise ValueError("required_grams must be greater than zero.")
    if isinstance(offers, (str, bytes)):
        raise ValueError("offers must be an iterable of MaterialSupplierOffer.")
    try:
        entries = tuple(offers)
    except TypeError:
        raise ValueError("offers must be an iterable of MaterialSupplierOffer.") from None
    if not entries:
        raise ValueError("at least one supplier offer is required.")
    if len(entries) > 200:
        raise ValueError("no more than 200 supplier offers are supported.")

    prepared: list[SupplierOfferResult] = []
    reference_material: str | None = None
    reference_currency: str | None = None
    supplier_names: set[str] = set()
    for index, offer in enumerate(entries):
        if not isinstance(offer, MaterialSupplierOffer):
            raise ValueError(f"offers[{index}] must be a MaterialSupplierOffer.")
        if not isinstance(offer.supplier_name, str) or not offer.supplier_name.strip():
            raise ValueError(f"offers[{index}].supplier_name must not be empty.")
        if not isinstance(offer.material_name, str) or not offer.material_name.strip():
            raise ValueError(f"offers[{index}].material_name must not be empty.")
        supplier = offer.supplier_name.strip()
        supplier_key = supplier.casefold()
        if supplier_key in supplier_names:
            raise ValueError("supplier names must be unique within one comparison.")
        supplier_names.add(supplier_key)
        material = offer.material_name.strip()
        currency = get_currency(offer.currency_code).code
        if reference_material is None:
            reference_material = material
            reference_currency = currency
        elif material.casefold() != reference_material.casefold():
            raise ValueError("all offers must describe the same material.")
        elif currency != reference_currency:
            raise ValueError("all offers must use the same currency; no exchange rates are inferred.")

        spool_weight = _non_negative(f"offers[{index}].spool_weight_grams", offer.spool_weight_grams)
        spool_price = _non_negative(f"offers[{index}].spool_price", offer.spool_price)
        shipping = _non_negative(f"offers[{index}].shipping_cost", offer.shipping_cost)
        if spool_weight <= 0:
            raise ValueError("spool_weight_grams must be greater than zero.")
        minimum = _positive_integer(f"offers[{index}].minimum_order_spools", offer.minimum_order_spools)
        free_shipping = offer.free_shipping_minimum_spools
        if free_shipping is not None:
            _positive_integer(f"offers[{index}].free_shipping_minimum_spools", free_shipping)
        coverage_ratio = required / spool_weight
        if not math.isfinite(coverage_ratio) or coverage_ratio > 10**9:
            raise ValueError("required spool count is too large.")
        quantity_needed = math.ceil(coverage_ratio)
        spools = max(quantity_needed, minimum)
        if spools > 10**9:
            raise ValueError("required spool count is too large.")
        purchased = spools * spool_weight
        merchandise = spools * spool_price
        if not all(math.isfinite(v) for v in (purchased, merchandise)):
            raise ValueError("supplier purchase amount exceeds the finite numeric range.")

        tiers = tuple(offer.bulk_tiers)
        previous = 0
        matched_discount = 0.0
        for tier_index, tier in enumerate(tiers):
            if not isinstance(tier, SupplierBulkTier):
                raise ValueError(f"offers[{index}].bulk_tiers[{tier_index}] must be a SupplierBulkTier.")
            threshold = _positive_integer("minimum_spools", tier.minimum_spools)
            if threshold <= previous:
                raise ValueError("bulk tier thresholds must be strictly increasing.")
            previous = threshold
            rate = _non_negative("discount_percent", tier.discount_percent)
            if rate > 100:
                raise ValueError("bulk discount cannot exceed 100 percent.")
            if spools >= threshold:
                matched_discount = rate
        discount = merchandise * matched_discount / 100
        if not math.isfinite(discount):
            raise ValueError("bulk discount exceeds the finite numeric range.")
        actual_shipping = 0.0 if free_shipping is not None and spools >= free_shipping else shipping
        total = math.fsum((merchandise, -discount, actual_shipping))
        if not math.isfinite(total) or total < 0:
            raise ValueError("total supplier purchase cost is invalid or too large.")
        landed_per_kg = total / purchased * 1000
        allocated = total * required / purchased
        if not all(math.isfinite(v) for v in (landed_per_kg, allocated)):
            raise ValueError("landed cost result exceeds the finite numeric range.")
        coverage_percent = purchased / required * 100
        if not math.isfinite(coverage_percent):
            raise ValueError("purchase coverage percentage exceeds the finite numeric range.")
        prepared.append(SupplierOfferResult(
            supplier, material, currency, spools, purchased, required,
            purchased - required, merchandise, discount, actual_shipping, total,
            landed_per_kg, allocated, coverage_percent,
        ))

    prepared.sort(key=lambda item: (
        item.landed_cost_per_kg, item.total_purchase_cost, item.supplier_name.casefold()
    ))
    best = prepared[0]
    return SupplierOfferComparison(required, reference_material or "", reference_currency or "",
                                   tuple(prepared), best.supplier_name)
