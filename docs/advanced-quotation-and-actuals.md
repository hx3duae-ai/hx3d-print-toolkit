# Advanced quotation and production workflows

These APIs are additive and have no database or runtime service dependency. The caller owns quote references, dates, status transitions, and actual production records.

## Customer quotation

Build a customer-safe view from an internal `PrintOrderReport`. The quote includes product descriptions, quantities, unit prices, line totals, merchandise subtotal, discount, tax, customer total, terms, and notes. It deliberately excludes unit production costs, total business cost, and profit.

```python
from datetime import date
from hx3d_print_toolkit import create_customer_quote

quote = create_customer_quote(
    order_report,
    reference="HX-2026-001",
    issue_date=date(2026, 12, 14),
    valid_until=date(2026, 12, 21),
    status="draft",
    terms="50% deposit; balance before dispatch",
)
customer_payload = quote.to_dict()
```

Status is a caller-maintained value (`draft`, `sent`, `accepted`, or `expired`); no persistence, email delivery, payment collection, or automatic expiry job is provided. The report must have an explicit ISO currency code.

## Quantity discount tiers

Tiers are ordered by strictly increasing minimum quantity. The highest qualifying tier applies; tiers do not stack. The returned discount can be passed into `calculate_print_order` as `fixed_discount` when using the returned amount, or used independently by a caller's pricing workflow.

```python
from hx3d_print_toolkit import QuantityDiscountTier, calculate_quantity_discount

discount = calculate_quantity_discount(
    quantity=30,
    subtotal=300,
    tiers=[
        QuantityDiscountTier(5, discount_percent=2),
        QuantityDiscountTier(20, discount_percent=7),
        QuantityDiscountTier(50, discount_percent=10),
    ],
)
```

The function rejects duplicate/out-of-order quantity thresholds and any discount greater than the subtotal. Tax is not included in the discount base.

## Planned versus actual

Supply planned and actual cost dictionaries with identical metric names, plus planned and actual revenue. Positive cost variance means overspend; negative means underspend. Percentage variance is `None` when the planned amount is zero.

```python
from hx3d_print_toolkit import compare_production_actuals

variance = compare_production_actuals(
    planned_costs={"material": 20, "labor": 10, "energy": 2},
    actual_costs={"material": 24, "labor": 8, "energy": 3},
    planned_revenue=80,
    actual_revenue=90,
)
```

This is an arithmetic comparison, not an accounting ledger. The library does not infer actuals from a printer, slicer, bank, or order system.

## Per-product and per-material breakdown

Reuse existing `MultiMaterialCostBreakdown` reports and aggregate them by product name. Each color/material line remains visible with grams, waste, total grams, and material cost.

```python
from hx3d_print_toolkit import analyze_order_materials

analysis = analyze_order_materials({
    "Desk stand": stand_material_report,
    "Cable clip": clip_material_report,
})
```

This aggregation does not recalculate prices, merge unlike material names, or infer material usage. All inputs must use the same monetary currency and costing basis.
