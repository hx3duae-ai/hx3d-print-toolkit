# Package quality, typing, and report exports

## Report serialization

The public helpers \`export_report_json\` and \`export_rows_csv\` support the report structures returned by the toolkit.

JSON export recursively handles:

- Dataclass instances, including nested dataclasses.
- Objects that expose a callable \`to_dict()\` method.
- Mappings, lists, and tuples.
- Standard JSON scalar values.

CSV export accepts an iterable of mapping rows. Nested dataclasses, custom \`to_dict()\` objects, mappings, lists, and tuples are stored as JSON text inside the relevant cell. CSV column order is either first-seen key order or the explicit \`fieldnames\` sequence.

Unsupported arbitrary Python objects are rejected instead of being silently stringified. Non-finite floating-point values are rejected so the JSON output remains standards-compatible.

Example:

\`\`\`python
from hx3d_print_toolkit import (
    SpoolSufficiencyReport,
    export_report_json,
    export_rows_csv,
)

report = SpoolSufficiencyReport(
    available_grams=120,
    required_grams=100,
    purge_grams=5,
    reserve_percent=10,
    reserve_grams=10.5,
    total_required_grams=115.5,
    surplus_grams=4.5,
    sufficient=True,
)

json_text = export_report_json(report)
csv_text = export_rows_csv([
    {"material": "PLA", "inspection": report},
])
\`\`\`

## Typing metadata

The package includes \`hx3d_print_toolkit/py.typed\` and declares it as package data in \`pyproject.toml\`. This follows PEP 561's marker-file convention and allows compatible static type checkers to inspect the inline annotations shipped with the installed wheel.

The marker does not imply that every public function has complete or strict static typing. Type coverage can be expanded incrementally without changing runtime behavior.

## Distribution verification

The GitHub Actions matrix runs on Python 3.10 through 3.14 and performs these steps:

1. Build a wheel from \`pyproject.toml\`.
2. Install the wheel artifact, rather than relying on an editable checkout.
3. Confirm that \`py.typed\` is present in the installed package.
4. Compile package source and tests.
5. Run the full standard-library unittest suite.

The workflow does not publish to PyPI, create a release, or upload a distribution artifact. It validates packaging only.

## Public API contract

The public import surface is defined by \`hx3d_print_toolkit.__all__\`. Tests assert that every listed name exists and that the list contains no duplicates. New public types and functions should be exported there and covered by a usage or behavior test.
