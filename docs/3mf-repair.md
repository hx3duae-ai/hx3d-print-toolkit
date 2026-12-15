# Conservative 3MF repair

The first 3MF repair stage operates on a copy of a 3MF package and returns a
new package plus an audit report. It never edits the source byte sequence.
The file helper refuses to use the same resolved source and destination path
and writes through a temporary file followed by an atomic replace.

## In-memory API

```python
from pathlib import Path
from hx3d_print_toolkit import ThreeMFRepairOptions, repair_3mf_file

report = repair_3mf_file(
    Path("part.3mf"),
    Path("output/part.repaired.3mf"),
    ThreeMFRepairOptions(
        remove_degenerate_triangles=True,
        remove_duplicate_triangles=True,
        minimum_triangle_area_mm2=1e-12,
    ),
)

print(report.changes)
print(report.before.warnings)
print(report.after.warnings)
print(report.requires_manual_review)
print(report.source_sha256, report.output_sha256)
```

Use `get_3mf_repair_profile("safe-default")` for the stable default policy or
`get_3mf_repair_profile("manifold-orientation")` to opt into topology-checked
winding correction. Pass the profile's `.options` into the repair call.

For byte-oriented workflows, use `repair_3mf(data, options)`; it returns
`(repaired_bytes, report)`. Use `preview_3mf_repair(data, options)` to inspect
proposed changes without receiving or writing the repaired package. The options
also support `include_object_ids` and `exclude_object_ids` filters.

The report includes before/after package manifests, SHA-256 hashes, and a CRC
verification of the output archive. Untrusted archives are bounded by per-part,
total-uncompressed-size, and compression-ratio limits.

## What is repaired

- Triangles with repeated vertex indices.
- Triangles whose computed area in normalized millimetres is at or below the
  configured threshold.
- Exact duplicate triangles, including reversed winding, only when their
  material/property assignment at each corresponding vertex is identical.

## What is deliberately preserved

- All vertex coordinates and vertex indices.
- Per-triangle `pid`, `p1`, `p2`, and `p3` property assignments.
- Component object references and transforms.
- Build items and their transforms.
- Core model metadata.
- Package entries other than the selected model XML, preserved by uncompressed content and ZIP compression method.
- Extension-bearing triangle elements and unknown child elements in the
  triangle container; such triangles are retained and flagged instead of
  being removed speculatively.

## Not yet implemented

This stage does not weld vertices, remap per-vertex property indices, reorient
faces, fill arbitrary holes, remesh, smooth, decimate, or validate every
vendor-specific 3MF extension. Arbitrary remeshing and property-aware vertex welding require additional metadata
and topology proofs. Opt-in welding is currently limited to core XYZ-only vertex
tables; any unknown per-vertex attributes or extension children cause the repair
to stop rather than discard them. The millimetre tolerance is explicit and all
triangle vertex references are remapped. See [the next 70-task backlog](mesh-engine-next-60.md).

The regression suite covers base materials, texture-coordinate groups, package relationships, CRC verification, compression limits, repair idempotence, object filters, and source-file safety. CI is configured across Python 3.10–3.14.

A repaired package is reopened and passed through the existing 3MF geometry
analyzer. Remaining warnings set `requires_manual_review`. A clean geometry
report does not guarantee slicer acceptance or a successful physical print.


This document is versioned with the repair implementation and its regression suite.

The mesh-winding repair path is opt-in and refuses non-manifold or unsupported extension-bearing components.

Welding is opt-in; the default policy leaves the vertex table unchanged.

Profiles are immutable policy objects; changing thresholds requires constructing an explicit options instance.
