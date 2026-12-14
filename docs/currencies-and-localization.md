# Currencies and Arabic/English localization

The toolkit includes an offline catalog of all 178 current ISO 4217 List One codes (currency, funds, metals and special codes), with English and Arabic names. It follows the list published 17 September 2026 and excludes withdrawn historical codes. Codes without an ISO minor-unit precision (such as precious-metal and reserved codes) remain searchable but cannot be formatted as ordinary payment amounts. Bulgaria's BGN was withdrawn in favour of EUR from 1 January 2026; Curaçao and Sint Maarten's ANG was replaced by XCG in 2025. See the [ISO 4217 overview](https://www.iso.org/iso-4217-currency-codes.html) and [current code table](https://en.wikipedia.org/wiki/ISO_4217#Active_codes_(list_one)). Currency search accepts either language regardless of the selected interface language, and matches ISO codes such as `AED`, `USD`, and `EUR`.

```python
from hx3d_print_toolkit import search_currencies, format_currency_amount

for currency in search_currencies("درهم", language="ar"):
    print(currency.code, currency.display_name("ar"))

print(format_currency_amount(1250.5, "AED", language="ar"))
# ١٬٢٥٠٫٥٠ AED
```

## Language and report presentation

```python
from hx3d_print_toolkit import get_calculator_labels, format_cost_report

labels = get_calculator_labels("ar")
presentation = format_cost_report(cost_report, "AED", language="ar")
# presentation["direction"] is "rtl"; English returns "ltr".
```

The core calculator also accepts optional `currency_code="AED"` and `language="ar"` arguments. These are stored as result metadata without changing numeric calculations. The package is a Python library, not a graphical application. These APIs provide translated labels, localized number formatting, currency search, and a direction hint for applications that build a UI. The underlying calculation values are not changed by language or formatting.

## Currency conversion

Selecting a currency changes the reporting/display currency; it does not silently reinterpret existing inputs. If actual conversion is required, supply a rate table from a trusted source:

```python
from hx3d_print_toolkit import convert_currency_amount

aed = convert_currency_amount(
    100, "USD", "AED",
    exchange_rates={"USD": 1, "AED": 3.6725},
)
```

Rates are expressed as units of each currency per one common base unit. The toolkit does not fetch live exchange rates, make assumptions about rates, or require internet access. The caller is responsible for rate source, timestamp, and refresh policy.
