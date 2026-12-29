# Advanced slicer adapters and profile QA

The optional advanced helpers are available from
`hx3d_print_toolkit.slicer_advanced`. They do not replace the base
`ExternalSlicerConfig` API.

## Vendor adapter profiles

`make_slicer_adapter(name, executable, ...)` builds a configured adapter for
CuraEngine, Bambu Studio, or SuperSlicer. The executable is supplied by the
caller; the toolkit never downloads or installs a slicer. Command prefixes
support wrappers such as Wine. CLI flags differ between vendor releases, so
these profiles are explicit starting points rather than a guarantee that every
release accepts every option. Override the returned config for a known local
version when required.

Use `check_adapter_version(adapter, detected_version)` to enforce optional
minimum and maximum versions. Unparseable versions are reported as warnings,
not silently treated as compatible.

## Profile validation

`validate_profile_compatibility(profile, printer=..., filament=...)` checks
caller-supplied values for nozzle/layer/line-width relationships, filament
diameter, extruder count, nozzle and bed temperature ranges, bed-shape
structure, and support settings. Findings are advisory structured records;
callers decide whether a warning or error blocks their workflow. Missing
metadata is not invented.

`snapshot_profile` creates deterministic canonical JSON and a SHA-256
fingerprint. `compare_profile_snapshots` reports added, removed, and changed
top-level keys. This is a deterministic change report, not an automatic
vendor-specific profile migration.

## G-code and logs

- `parse_material_usage` reads common comments containing grams and cm³.
- `analyze_z_progression` reports unusually large upward Z changes and
  backwards progression. It is a heuristic and does not model every firmware
  macro or multi-axis printer.
- `parse_slicer_log` extracts common INFO/WARNING/ERROR/FATAL/DEBUG labels.
- `redact_slicer_log` masks common secret key/value pairs and local path
  prefixes before logs are shared. Review output before external disclosure;
  vendor-specific secrets may use other formats.

## CLI

Run `python -m hx3d_print_toolkit.slicer_cli --help` for commands.
`detect` reports the configured executable version. `slice` accepts a model,
executable, optional profile/output, timeout, maximum output size, and optional
build-volume/tool/filament checks. The command exits with code 0 only on
success and 2 on validation or process failure. The base adapter remains
shell-free.

## Remaining integration gates

The adapters are configurable and the test suite uses fake executables. A
real installed CuraEngine, Bambu Studio, or SuperSlicer binary has not been
run as part of ordinary CI. Vendor-specific golden output baselines, process
group cancellation, live progress parsing, isolated working directories,
benchmark fixtures, and real STL/3MF slicing regression fixtures remain
separate work. Do not interpret a successful G-code parse as proof of physical
print success.
