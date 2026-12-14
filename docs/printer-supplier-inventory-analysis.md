# Printer economics, supplier pricing, and inventory planning

All estimates use caller-supplied data. No printer telemetry, supplier feed, purchasing, or inventory database is connected. Monetary values in one comparison must use the same explicit currency.

## Compare printer profitability

Compare one identical job across printer profiles to see how electricity and machine-hour costs affect the estimated profit.

```python
from hx3d_print_toolkit import (
    PrinterProfitabilityJob, PrinterProfitabilityProfile,
    compare_printer_profitability,
)

comparison = compare_printer_profitability(
    job=PrinterProfitabilityJob(
        revenue=120, print_hours=3.5, material_cost=22,
        labor_cost=8, other_costs=2, payment_fee_percent=2.9,
    ),
    printers=[
        PrinterProfitabilityProfile("Printer A", 110, 0.30, 0.55),
        PrinterProfitabilityProfile("Printer B", 180, 0.30, 0.38),
    ],
)
print(comparison.best_printer_name, comparison.best_profit)
```

The job material, labor, other costs, revenue, and payment-fee assumption are shared by every candidate. Each printer contributes its own electricity and machine rate. Machine cost per hour should include depreciation/maintenance and exclude electricity. The comparison does not infer compatibility, speed differences, taxes, downtime, repairs, or quality differences; use equal print duration only when it is a fair assumption.

## Compare supplier offers

The supplier comparison calculates whole spools needed, minimum order quantity, bulk discount, shipping, delivered cash outlay, surplus grams, and landed cost per kg.

```python
from hx3d_print_toolkit import (
    MaterialSupplierOffer, SupplierBulkTier, compare_material_supplier_offers,
)

offers = compare_material_supplier_offers(
    required_grams=1800,
    offers=[
        MaterialSupplierOffer(
            "Supplier A", "PLA Black", 1000, 75, shipping_cost=15,
            bulk_tiers=(SupplierBulkTier(3, 8),), currency_code="AED",
        ),
        MaterialSupplierOffer(
            "Supplier B", "PLA Black", 750, 58, shipping_cost=10,
            free_shipping_minimum_spools=3, currency_code="AED",
        ),
    ],
)
print(offers.recommended_supplier)
for offer in offers.results:
    print(offer.supplier_name, offer.total_purchase_cost, offer.landed_cost_per_kg)
```

All offers must be for the same material and currency. No exchange rates or current supplier prices are fetched. The cheapest landed price per kg may not require the lowest upfront cash outlay; both values are reported. Prorated required-grams cost allocates delivery and discount proportionally across purchased grams.

## Plan filament replenishment

Stock on hand includes reserved grams. Reservations are removed before available stock is tested. The purchase plan covers forecast demand plus safety stock, rounded up to whole spools and subject to minimum order quantity.

```python
from hx3d_print_toolkit import (
    MaterialReplenishmentRequest, plan_filament_replenishment,
)

plan = plan_filament_replenishment([
    MaterialReplenishmentRequest(
        "PLA Black", required_grams=1400, on_hand_grams=900,
        reserved_grams=150, safety_stock_grams=250,
        spool_weight_grams=1000,
    ),
])
print(plan.items[0].spools_to_buy)
print(plan.items[0].projected_stock_after_demand_grams)
```

This is a planning result only. It does not update stock, place purchase orders, or account for supplier delivery lead times, partial spools with different material batches, or scrap unless those are reflected in the provided grams.

## Printer utilization and energy

Report a common period for each printer: period hours, actual print hours, maintenance downtime, power, and electricity tariff. Utilization uses available capacity after maintenance. Over-capacity hours are reported instead of being hidden.

```python
from hx3d_print_toolkit import PrinterUtilizationInput, analyze_printer_utilization

fleet = analyze_printer_utilization([
    PrinterUtilizationInput(
        "Printer A", period_hours=160, actual_print_hours=105,
        maintenance_downtime_hours=8, power_watts=120,
        electricity_price_per_kwh=0.30,
    ),
])
print(fleet.fleet_utilization_percent, fleet.total_electricity_cost)
```

When all period hours are maintenance downtime, utilization percentage is unavailable (`None`) because there is no productive capacity. Print hours beyond productive capacity appear as overrun. Energy is estimated from rated input watts and print hours, not live meter measurements.

## Summarize material and color spend

Use `analyze_order_materials` to collect per-product/per-material breakdowns, then `summarize_order_materials_by_material` to combine matching material names across products. The summary includes product names, line count, filament, waste, total grams, material spend, and effective cost per kg.

```python
from hx3d_print_toolkit import (
    analyze_order_materials, summarize_order_materials_by_material,
)

by_product = analyze_order_materials({
    "Desk stand": stand_material_breakdown,
    "Cable clip": clip_material_breakdown,
})
by_color = summarize_order_materials_by_material(by_product)
for group in by_color.groups:
    print(group.material_name, group.total_grams, group.material_cost)
```

Material names are grouped case-insensitively by their exact text. Similar names are not automatically merged, and different materials are not treated as interchangeable.
