# HX 3D Print Toolkit

Open-source tools for 3D printing developers.

HX 3D Print Toolkit is a Python library designed to help makers, developers, and 3D printing enthusiasts calculate printing costs and build useful tools for their 3D printing workflows.

## Features

- **Print Cost Calculator:** Calculate material, electricity, labor, and additional costs.
- **Markup Calculation:** Add a percentage-based markup to estimate the final price.
- **Input Validation:** Reject negative, invalid, boolean, NaN, and infinite numeric values.
- **Overflow Protection:** Reject calculations whose intermediate or final results exceed the finite range supported by Python floats.
- **More Accurate Cost Summation:** Use accurate floating-point summation for subtotals and final totals.
- **Automated Tests:** Run unit tests automatically through GitHub Actions on the main branch and feature branches.

## Requirements

- Python 3.10 or newer.
- pip.

## Installation

Clone the repository:

```bash
git clone https://github.com/hx3duae-ai/hx3d-print-toolkit.git
cd hx3d-print-toolkit
```

Install the package:

```bash
python -m pip install -e .
```

## Usage

```python
from hx3d_print_toolkit import calculate_print_cost

result = calculate_print_cost(
    filament_grams=100,
    filament_price_per_kg=80,
    print_hours=2,
    printer_power_watts=100,
    electricity_price_per_kwh=0.30,
    labor_minutes=30,
    labor_rate_per_hour=20,
    other_costs=2,
    markup_percent=10,
)

print(f"Material: {result.material_cost:.2f}")
print(f"Electricity: {result.electricity_cost:.2f}")
print(f"Labor: {result.labor_cost:.2f}")
print(f"Subtotal: {result.subtotal:.2f}")
print(f"Final cost: {result.total:.2f}")
```

All monetary inputs must use the same currency.

The **markup_percent** value is a cost-plus markup applied to the subtotal. It is **not** a profit margin calculated from the final selling price. For example, a 10% markup on a cost of 100 produces a final price of 110.

The calculator uses Python floating-point arithmetic and does not automatically round results to a currency's minor unit. Round values when formatting them for display or when applying your own pricing rules.

## Running Tests

Run the test suite from the project root:

```bash
python -m unittest discover -s tests -v
```

GitHub Actions also runs automated tests when changes are pushed to the main branch or a feature/** branch, and when pull requests target the main branch.

## Project Roadmap

Planned improvements include:

- Filament usage analysis.
- STL file analysis utilities.
- More detailed 3D printing cost reports.
- Additional material and printer utilities.
- More automated tests and documentation.

Features listed in the roadmap are planned and may not be available yet.

## Contributing

Contributions are welcome!

1. Fork the repository.
2. Create a feature branch.
3. Make your changes.
4. Add or update tests.
5. Submit a pull request.

Please keep contributions focused, documented, and tested.

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

---

**HX 3D Print Toolkit**  
Open-source tools for the 3D printing community.
