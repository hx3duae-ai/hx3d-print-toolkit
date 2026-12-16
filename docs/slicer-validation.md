# External slicer validation

HX 3D Print Toolkit can optionally invoke a locally installed PrusaSlicer- or
OrcaSlicer-compatible command-line executable. The toolkit does not bundle a
slicer and does not download profiles or models.

## Example

```python
from hx3d_print_toolkit import ExternalSlicerConfig, slice_model

config = ExternalSlicerConfig(
    command=("/usr/bin/prusa-slicer",),
    timeout_seconds=900,
)
result = slice_model(
    "part.3mf",
    config,
    output_path="qa/part.gcode",
    profile_path="profiles/printer.ini",
)
if not result.success:
    raise RuntimeError(result.warnings)

print(result.slicer_version)
print(result.artifact.motion_command_count)
print(result.artifact.extrusion_move_count)
print(result.artifact.layer_count)
print(result.artifact.bounds_min_xyz, result.artifact.bounds_max_xyz)
```

On Windows, set `command` to the full executable path. A command tuple may
also include a wrapper executable and fixed arguments, for example
`(sys.executable, "fake_slicer.py")` in tests.

## Safety and result semantics

- Commands are passed as an argument vector with `shell=False`; no shell
  interpolation is performed.
- Version detection runs before slicing.
- The configured timeout bounds both version detection and slicing.
- G-code output size is configurable, and stdout/stderr are drained concurrently while only a bounded prefix is retained in memory.
- Only explicitly supported model extensions are accepted.
- The input model and profile are never used as output destinations.
- G-code is first written to a temporary file. A requested destination is
  replaced atomically only after the slicer exits successfully and emits
  non-empty G-code containing motion commands.
- Without an output path, the result is kept at a unique system temporary path;
  the caller is responsible for deleting it after use.
- The G-code inspector tracks G20/G21 units, G90/G91 positioning, M82/M83 extrusion modes, G92 resets, tool changes, per-tool extrusion length, travel moves, command counts, layer markers, modal XYZ bounds, estimated time, and filament metadata. It also reports missing start/end markers and malformed or non-finite axis values.
- A successful slicer process is not a guarantee of physical print success.
  The adapter does not simulate thermal behavior, adhesion, material quality,
  calibration, or mechanical printer condition.

Optional ExternalSlicerConfig fields let callers provide build_volume_mm,
expected_tool_count, filament_diameter_mm, and expected_bounds_mm. The
inspector then reports out-of-bounds toolpath moves, unexpected tool usage,
deposited material volume estimates, retraction debt, and whether sliced bounds
match the caller's pre-slice geometry bounds.

Use SlicerResult.to_json() for machine-readable output. Use
build_slicer_qa_bundle(model_path, result, bundle_path) to create an atomic
ZIP containing the original model, G-code, JSON result, and SHA-256 checksums.

The default argument flags target PrusaSlicer/OrcaSlicer-style CLIs. Other
slicers can be supported by explicitly configuring their version, export,
output, and profile argument tuples.
