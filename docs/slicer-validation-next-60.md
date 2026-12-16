# Slicer validation and production QA: next 60 tasks

A task is complete only when code, tests, documentation, and CI evidence exist.
This list is intentionally separate from the earlier 70-task mesh-engine
milestone.

## Implemented in this branch

1. Detect the configured slicer version before slicing.
2. Execute the slicer without a shell using a fixed argument vector.
3. Bound the slicer process with a configurable timeout.
4. Support caller-supplied command prefixes and CLI argument profiles.
5. Validate model file existence and supported extensions.
6. Validate optional slicer profile existence.
7. Refuse to overwrite the input model.
8. Refuse to overwrite the supplied slicer profile.
9. Write G-code to a unique temporary output file.
10. Atomically replace the requested output only after successful slicing.
11. Preserve existing output when the slicer fails before replacement.
12. Reject failed slicer exit codes with structured result warnings.
13. Reject missing or empty slicer output.
14. Reject non-empty G-code with no motion commands.
15. Count G0/G1/G2/G3 movement commands.
16. Count positive extrusion moves, layer markers, and XYZ coordinate bounds; read time and filament metadata when present.

55. Enforce a configurable maximum G-code output size.
56. Drain slicer output pipes while retaining only a bounded amount of stdout/stderr in memory.
62. Publish a JSON Schema for slicer result and G-code artifact reports.

31. Parse absolute and relative extrusion modes, including per-tool G92 E resets.
32. Track G92 E resets and per-tool extrusion state.
33. Track G20/G21 unit changes and convert coordinates/extrusion to millimetres.
34. Track G90/G91 coordinate modes and modal XYZ positions for bounds.
35. Compute positive deposited filament length separately for each tool.
37. Distinguish positive-extrusion moves from travel/retraction moves.
38. Parse estimated print-time comments expressed in hours, minutes, and seconds.
40. Detect end-of-print markers and report when one is absent.
41. Detect start-of-print initialization markers and report when one is absent.
42. Flag malformed and non-finite X/Y/Z/E values.
43. Compute sliced G-code XYZ bounds with modal coordinate tracking.
49. Report G-code command counts by command family.

36. Estimate deposited material volume from filament diameter, excluding retraction recovery.
44. Compare modal G-code bounds against the selected printer build volume.
45. Count toolpath moves that leave the configured build volume.
47. Detect tool usage exceeding the configured extruder count.
48. Track retractions and report unrecovered retraction debt.
50. Record a SHA-256 checksum for the sliced G-code artifact and include checksums in the QA bundle manifest.
61. Compare sliced G-code bounds against caller-supplied pre-slice model bounds.
64. Serialize slicer validation results as JSON with machine-readable failure codes.
70. Create an atomic QA bundle containing original model, sliced G-code, JSON report, and checksums.

## Remaining tasks

17. Add support for CuraEngine's distinct CLI and machine-definition model.
18. Add explicit adapters for Bambu Studio CLI variants.
19. Add explicit adapters for SuperSlicer CLI variants.
20. Add slicer capability discovery and feature flags.
21. Add slicer version range constraints to profiles.
22. Add machine/profile compatibility validation before invoking the slicer.
23. Validate nozzle diameter and filament diameter in profile metadata.
24. Validate bed shape and build-volume constraints from profile metadata.
25. Validate extruder count and tool mapping.
26. Validate material temperature ranges against caller-supplied filament profiles.
27. Validate bed temperature ranges against caller-supplied printer profiles.
28. Validate support-generation mode and support interface settings.
29. Validate layer-height bounds against nozzle diameter.
30. Validate line width bounds against nozzle diameter.
39. Parse slicer material usage expressed in grams and cubic centimetres.
46. Detect suspicious Z jumps and non-monotonic layer progression.
51. Add structured slicer log severity parsing.
52. Add redaction controls for machine paths and profile secrets in logs.
53. Add cancellation support with process-group termination.
54. Add progress events from slicer output where supported.
57. Add optional isolated working directories for slicer invocations.
58. Add Windows, Linux, and macOS fake-executable integration tests.
59. Add opt-in integration tests against a real installed slicer binary.
60. Add a curated set of tiny real-world STL/3MF slicing regression fixtures.
63. Add CLI commands for slicer detection and slicing.
65. Add machine-readable failure codes for all adapter failure paths.
66. Add per-slicer golden output tests pinned to known slicer versions.
67. Add deterministic profile snapshots with checksums.
68. Add profile migration diagnostics across slicer versions.
69. Add benchmark fixtures for slicing latency and output size.

## Acceptance gates

- A non-zero slicer exit code is never presented as success.
- Empty or motionless G-code is never presented as a valid slice.
- The original model and caller profile are never modified.
- No shell execution is used.
- Slicer success, geometry validity, and physical print success remain separate
  statuses.
- Real slicer integration tests are opt-in and record the exact slicer version.
