# Legacy slicer validation ledger (superseded by the 100-task roadmap)

A task is complete only when code, tests, documentation, and CI evidence exist.
This ledger's original title/count was inconsistent: it contains 40 baseline
items plus 30 additional numbered items. The consolidated 100-task target is
tracked in [slicer-validation-roadmap-100.md](slicer-validation-roadmap-100.md).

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

## Remaining tasks (legacy ledger)

17. [x] Add a configurable CuraEngine CLI adapter profile and machine-definition argument template. Vendor release differences still require caller verification.
18. [x] Add a configurable Bambu Studio CLI adapter profile; release-specific flag compatibility remains caller-verified.
19. [x] Add a configurable SuperSlicer CLI adapter profile.
20. [x] Expose conservative adapter capability flags; dynamic binary capability probing remains open.
21. [x] Add minimum/maximum version constraints and diagnostics.
22. [x] Add preflight profile compatibility findings for caller-supplied machine and material metadata; caller must enforce blocking policy.
23. [x] Validate nozzle and filament diameter values when supplied.
24. [x] Validate bed-shape structure; geometric bed-shape/build-volume containment remains open.
25. [x] Validate extruder-count metadata; detailed tool mapping remains open.
26. [x] Validate nozzle temperature against caller-supplied filament ranges.
27. [x] Validate bed temperature against caller-supplied printer ranges.
28. [x] Validate common support-mode values and support-interface layer counts.
29. [x] Add conservative layer-height/nozzle ratio validation.
30. [x] Add conservative line-width/nozzle ratio diagnostics.
39. [x] Parse common grams and cm³ material-usage comments.
46. [x] Add modal absolute/relative Z progression checks for large jumps and backwards steps.
51. [x] Normalize common INFO/WARNING/ERROR/FATAL/DEBUG log labels.
52. [x] Add configurable local-path and common secret key/value redaction.
53. [x] Add cancellation polling and process-group termination on POSIX (process termination on Windows) in the advanced runner.
54. [x] Parse common percentage progress lines and emit live callback events.
57. [x] Add a temporary isolated working-directory option to the advanced process runner.
58. [x] Add a dedicated fake-slicer test job across Ubuntu, Windows, and macOS.
59. [x] Add an opt-in test enabled by HX3D_REAL_SLICER; no real binary is installed or claimed in CI.
60. Add a curated set of tiny real-world STL/3MF slicing regression fixtures.
63. [x] Add Python module CLI commands for detection and slicing.
65. [x] Expose structured cancellation/process failure codes alongside the existing slice-result warning codes.
66. Add a deterministic FakeSlicer 1.2.3 golden G-code regression; real vendor-version golden baselines remain open.
67. [x] Add deterministic canonical JSON profile snapshots and SHA-256 fingerprints.
68. [x] Compare deterministic profile snapshots and report slicer-version/profile drift without auto-migrating settings.
69. [x] Add a repeatable standard-library G-code inspection benchmark with a committed fixture.

## Additional implementation notes

Advanced helpers live in `slicer_advanced.py`, with the command-line module in `slicer_cli.py` and details in `docs/slicer-advanced.md`. Vendor adapter templates are conservative and are not represented as verified against real vendor binaries. Profile checks return structured findings; callers retain control over blocking policy.

## Acceptance gates

- A non-zero slicer exit code is never presented as success.
- Empty or motionless G-code is never presented as a valid slice.
- The original model and caller profile are never modified.
- No shell execution is used.
- Slicer success, geometry validity, and physical print success remain separate
  statuses.
- Real slicer integration tests are opt-in and record the exact slicer version.
