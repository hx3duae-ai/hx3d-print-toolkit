# Worldwide Electricity Rates for Print Costing

The toolkit ships a static ISO 3166-1 alpha-2 catalogue of **249 countries,
territories and geographical areas**. The catalogue contains all 141 values in
the referenced 2026 household electricity-price table. The other 108 entries
remain in the country selector with a null rate so an application can display
an empty editable field instead of guessing a tariff.

## Important rate scope

The embedded values are indicative **household** reference prices in
**USD/kWh**, compiled for 2026. They are not commercial workshop tariffs,
industrial rates, or a promise of what a particular customer pays. Electricity
tariffs can vary by provider, region, usage band, taxes, time of use, and
subsidy eligibility. Always replace the reference with the actual bill rate
when costing commercial prints.

The country list and price data are bundled locally. No network request is
made at runtime and no tariff is silently refreshed.

Sources:
- Electricity references: [Fatmira — Household electricity price by country
  (2026), all 141 countries](https://fatmira.com/data/statistics/household-electricity-price-by-country/all/).
- Country/territory codes: [datasets/country-list — ISO 3166-1 alpha-2
  catalogue](https://github.com/datasets/country-list).

## Select a country and prefill a rate

```python
from hx3d_print_toolkit import (
    get_country_electricity_rate,
    list_country_electricity_rates,
)

rate = get_country_electricity_rate("AE")
print(rate.country_name)       # United Arab Emirates
print(rate.price_per_kwh)      # 0.08 USD/kWh (2026 household reference)
print(rate.rate_kind)          # household_reference
print(rate.to_dict())

# Search all countries and territories. Missing tariffs are None, not zero.
for country in list_country_electricity_rates(query="Congo"):
    print(country.country_code, country.country_name, country.price_per_kwh)
```

## Manual tariff entry and override

A missing country is still selectable and can receive a user-entered tariff.
The returned record marks the value as user-supplied and removes the published
source/year metadata so it cannot be mistaken for a researched value.

```python
from hx3d_print_toolkit import get_country_electricity_rate

# Country with no embedded tariff: fill the blank input manually.
antarctica = get_country_electricity_rate(
    "AQ", override_price_per_kwh=0.22, override_currency_code="USD"
)

# Replace the UAE reference with the exact local bill rate.
uae_actual = get_country_electricity_rate(
    "AE", override_price_per_kwh=0.31, override_currency_code="AED"
)
assert uae_actual.is_user_override
```

No currency conversion is performed. All monetary inputs passed to
`calculate_print_cost` must use one currency. Convert the electricity rate
using an explicit exchange rate before combining it with filament and labor
costs in another currency.

## Filament and electricity inputs

The existing cost calculator already exposes independent inputs for filament
price per kilogram and electricity price per kWh. Multi-material prints accept
a separate price per kilogram for each filament line.

```python
from hx3d_print_toolkit import (
    get_country_electricity_rate,
    calculate_print_cost,
    MaterialPriceProfile,
    calculate_multi_material_cost,
)

electricity = get_country_electricity_rate("AE")
# This example uses USD consistently with the reference rate.
cost = calculate_print_cost(
    filament_grams=120,
    filament_price_per_kg=24.0,  # user-entered spool price
    print_hours=4.0,
    printer_power_watts=180,
    electricity_price_per_kwh=electricity.price_per_kwh,
    currency_code="USD",
)

materials = calculate_multi_material_cost([
    MaterialPriceProfile("PLA Black", 80, 22.0),
    MaterialPriceProfile("PETG White", 40, 28.0),
])
print(cost.to_dict())
print(materials.to_dict())
```

The filament price field is an input, not a global assumed market price.
Enter the actual spool purchase price and net filament weight; for multiple
materials or colours, enter a separate price for each line. Do not mix
currencies within one cost calculation.

## Coverage and missing data

`list_country_electricity_rates()` always returns 249 entries.
`countries_requiring_manual_electricity_rate()` returns the 108 countries or
territories for which this bundled reference table has no value.
`None` means "not available in this dataset"; it never means free electricity.

The embedded dataset is versioned as 2026. Applications should show the
reference year and the household-reference label beside any prefilled value,
and allow the user to save their own tariff separately.
