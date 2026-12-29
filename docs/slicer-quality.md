# G-code safety and QA verification

The `hx3d_print_toolkit.slicer_quality` module adds independent QA helpers.
They are advisory and do not replace the base slicer success/failure result.

## G-code safety report

`analyze_gcode_safety(path, ...)` reports:
- Maximum nozzle and bed temperatures seen in common M104/M109/M140/M190 commands.
- Minimum and maximum positive feedrates.
- Accumulated G4 dwell time.
- Repeated consecutive motion lines.
- Optional commands outside a caller-supplied allowlist.
- Layer Z comments and a SHA-256 of the exact file bytes.

Caller-supplied thresholds produce stable warning codes. The helper does not
assume a material's safe temperature; pass limits from a trusted material and
printer profile. It does not execute G-code or send commands to a printer.

## Profile file parsing

`parse_slicer_profile_file` reads JSON, INI, or CFG text with a configurable
file-size cap. It does not execute profile content. INI sections are flattened
to `section.key` names. Use the parsed mapping with
`validate_profile_compatibility` after adapting vendor-specific field names.

## Estimate comparisons

`compare_slicer_estimates` compares caller-supplied time and material
estimates against actual values with explicit percentage tolerances. Missing
pairs remain unknown rather than being treated as zero.

## QA bundle verification

`verify_slicer_qa_bundle` checks ZIP CRCs, duplicate/unsafe member paths,
uncompressed-size limits, and each SHA-256 line in the checksum manifest.
It does not extract archive members. A valid bundle means its included
checksums match; it does not prove the original model or G-code is printable.

## Layer statistics

`analyze_layer_statistics` counts G0/G1 and positive-E commands between
explicit layer markers. It is a lightweight diagnostic and does not reconstruct
every firmware-specific layer transition or extrusion mode.
