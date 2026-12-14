"""Dependency-free JSON and CSV export helpers for toolkit reports."""

import csv
from collections.abc import Iterable, Mapping
from dataclasses import fields, is_dataclass
import io
import json


def _plain_data(value: object) -> object:
    if hasattr(value, "to_dict") and callable(value.to_dict):
        return _plain_data(value.to_dict())
    if is_dataclass(value) and not isinstance(value, type):
        return {
            field.name: _plain_data(getattr(value, field.name))
            for field in fields(value)
        }
    if isinstance(value, Mapping):
        return {str(key): _plain_data(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain_data(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise ValueError(f"Unsupported report value type: {type(value).__name__}.")


def export_report_json(report: object, *, indent: int | None = 2) -> str:
    """Serialize dataclass reports, to_dict objects, and JSON-compatible values to JSON text."""
    if indent is not None and (
        isinstance(indent, bool) or not isinstance(indent, int) or indent < 0
    ):
        raise ValueError("indent must be None or a non-negative integer.")
    try:
        return json.dumps(
            _plain_data(report),
            ensure_ascii=False,
            allow_nan=False,
            indent=indent,
        )
    except (TypeError, ValueError, OverflowError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith("Unsupported report"):
            raise
        raise ValueError("Report cannot be represented as valid JSON.") from None


def export_rows_csv(
    rows: Iterable[Mapping[str, object]],
    *,
    fieldnames: Iterable[str] | None = None,
) -> str:
    """Serialize flat mapping rows to CSV; nested values become JSON cells.

    Dataclass instances, objects with to_dict(), mappings, and sequences nested
    in a row are encoded as JSON text in that CSV cell.

    When fieldnames are omitted, columns are discovered in first-seen order
    across the supplied rows. An empty row collection returns an empty string.
    """
    if isinstance(rows, (str, bytes, Mapping)):
        raise ValueError("rows must be an iterable of mapping values.")
    try:
        records = tuple(rows)
    except TypeError:
        raise ValueError("rows must be an iterable of mapping values.") from None
    if not records:
        return ""
    if any(not isinstance(row, Mapping) for row in records):
        raise ValueError("every CSV row must be a mapping.")

    if fieldnames is None:
        columns: list[str] = []
        seen: set[str] = set()
        for row in records:
            for key in row:
                name = str(key)
                if name not in seen:
                    seen.add(name)
                    columns.append(name)
    else:
        if isinstance(fieldnames, (str, bytes)):
            raise ValueError("fieldnames must be an iterable of column names.")
        columns = list(fieldnames)
        if not columns or any(not isinstance(name, str) or not name for name in columns):
            raise ValueError("fieldnames must contain non-empty strings.")
        if len(set(columns)) != len(columns):
            raise ValueError("fieldnames must not contain duplicates.")

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in records:
        normalized = {}
        for key, value in row.items():
            normalized[str(key)] = (
                json.dumps(_plain_data(value), ensure_ascii=False, allow_nan=False)
                if (
                    isinstance(value, (Mapping, list, tuple))
                    or hasattr(value, "to_dict")
                    or (is_dataclass(value) and not isinstance(value, type))
                )
                else value
            )
        writer.writerow(normalized)
    return output.getvalue()
