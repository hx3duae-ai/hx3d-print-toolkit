# HX3D Slicer QA — 100-task roadmap

This roadmap consolidates the original 40 slicer capabilities with 60 additive engineering tasks. A task is marked complete only when its implementation and a focused test exist; CI-only items remain pending until the workflow reports success. Vendor adapters are configurable templates until validated against real installed binaries.

## Baseline capabilities (1–40)
1. [x] Detect the configured slicer version before slicing.
2. [x] Execute slicer commands without a shell.
3. [x] Enforce a configurable slicer timeout.
4. [x] Support caller-supplied command prefixes and CLI argument profiles.
5. [x] Validate model existence and supported extensions.
6. [x] Validate optional slicer profile existence.
7. [x] Refuse to overwrite the source model.
8. [x] Refuse to overwrite the supplied profile.
9. [x] Write G-code to a unique temporary path.
10. [x] Atomically replace requested output only after successful slicing.
11. [x] Preserve existing output when slicing fails.
12. [x] Return structured warnings for non-zero exit codes.
13. [x] Reject missing or empty output.
14. [x] Reject G-code containing no motion commands.
15. [x] Count G0/G1/G2/G3 movement commands.
16. [x] Read common time and filament metadata.
17. [x] Track absolute and relative extrusion modes.
18. [x] Track G92 E resets and per-tool extrusion state.
19. [x] Separate deposited extrusion from travel and retraction.
20. [x] Estimate material volume from filament diameter.
21. [x] Track G20/G21 units and convert to millimetres.
22. [x] Track G90/G91 modal coordinates.
23. [x] Calculate per-tool deposited filament.
24. [x] Track tool changes and tool count.
25. [x] Detect malformed and non-finite axis values.
26. [x] Calculate modal XYZ bounds.
27. [x] Check rectangular build-volume bounds.
28. [x] Compare G-code bounds with expected model bounds.
29. [x] Track start/end markers and layer markers.
30. [x] Report G-code command-family counts.
31. [x] Track retraction debt.
32. [x] Calculate G-code SHA-256.
33. [x] Serialize result reports to JSON.
34. [x] Create atomic QA ZIP bundles.
35. [x] Include source, G-code, report, and checksum manifest.
36. [x] Publish JSON Schema for result and artifact reports.
37. [x] Bound G-code output size.
38. [x] Drain stdout/stderr while retaining bounded logs.
39. [x] Protect source/profile paths from output replacement.
40. [x] Pass the Python 3.10–3.14 package test/build matrix.

## Additive slicer features (41–100)
41. [x] Add a configurable CuraEngine CLI adapter template; verify vendor-specific release flags locally.
42. [x] Add a configurable Bambu Studio CLI adapter template; verify vendor-specific release flags locally.
43. [x] Add a configurable SuperSlicer CLI adapter template.
44. [x] Expose conservative adapter capability flags.
45. [x] Support minimum and maximum slicer-version constraints.
46. [x] Validate caller-supplied printer, profile, and filament compatibility metadata.
47. [x] Validate nozzle and filament diameter values.
48. [x] Validate basic bed-shape metadata structure.
49. [x] Validate extruder-count metadata.
50. [x] Check nozzle temperature against supplied filament ranges.
51. [x] Check bed temperature against supplied printer ranges.
52. [x] Validate common support-generation modes and interface-layer counts.
53. [x] Check layer-height bounds relative to nozzle diameter.
54. [x] Check line-width bounds relative to nozzle diameter.
55. [x] Parse common material-use metadata in grams and cubic centimetres.
56. [x] Detect suspicious Z jumps and backwards Z progression.
57. [x] Normalize common slicer log severity labels.
58. [x] Redact common local paths and secret key/value pairs from logs.
59. [x] Provide CLI commands for slicer detection and slicing.
60. [x] Create deterministic canonical profile snapshots.
61. [x] Compare profile snapshots and report added, removed, and changed keys.
62. [x] Add a cancellable shell-free process runner.
63. [x] Emit live progress percentage callbacks when progress lines are available.
64. [x] Support isolated temporary working directories in the advanced runner.
65. [x] Terminate process groups on POSIX when cancellation or timeout occurs.
66. [~] Add and pass fake-executable integration CI on Windows, Linux, and macOS.
67. [x] Add an opt-in real installed-slicer integration test harness.
68. [x] Map common slicer exceptions and process outcomes to stable failure codes.
69. [x] Check G-code nozzle-temperature limits supplied by the caller.
70. [x] Check G-code bed-temperature limits supplied by the caller.
71. [x] Check G-code feedrate limits supplied by the caller.
72. [x] Accumulate G4 dwell duration and report excessive dwell.
73. [x] Detect repeated consecutive motion lines.
74. [x] Report commands outside a caller-supplied allowlist.
75. [x] Parse JSON, INI, and CFG slicer profile files without executing them.
76. [x] Enforce a configurable profile-file size cap.
77. [x] Compare estimated and actual print time/material using explicit tolerances.
78. [x] Verify QA ZIP structure and checksum manifest without extracting members.
79. [x] Detect checksum mismatches in QA bundles.
80. [x] Check ZIP CRC integrity.
81. [x] Reject absolute and path-traversal archive members.
82. [x] Enforce an uncompressed-size cap when verifying QA bundles.
83. [x] Summarize per-layer motion and positive-extrusion counts.
84. [x] Pin a deterministic FakeSlicer 1.2.3 G-code golden fixture.
85. [x] Add a repeatable G-code inspection benchmark fixture and script.
86. [x] Add a tiny STL fixture for opt-in real-slicer smoke tests.
87. [x] Support wrapper command prefixes in the slicer CLI.
88. [x] Include deterministic G-code hashes in safety reports.
89. [x] Report minimum positive feedrate in safety analysis.
90. [x] Report maximum positive feedrate in safety analysis.
91. [x] Extract maximum nozzle and bed temperatures from common commands.
92. [x] Report accumulated dwell seconds in safety analysis.
93. [x] Report duplicate consecutive motion-line counts.
94. [x] Report unknown command counts when an allowlist is supplied.
95. [x] Reject JSON profile roots that are not objects.
96. [x] Flatten INI profile sections into deterministic section.key fields.
97. [x] Fingerprint canonical profile JSON with SHA-256.
98. [x] Report profile migration drift across slicer versions without rewriting settings.
99. [x] Report benchmark median, minimum, maximum, iteration count, and input bytes.
100. [x] Test QA checksum mismatch detection with a corrupted fixture manifest.

## Open gates

- The three vendor adapter templates have not yet been verified against installed CuraEngine, Bambu Studio, or SuperSlicer versions.
- The opt-in real-slicer test harness has been added, but no real binary was available in ordinary CI.
- The cross-platform CI job is added; it is not marked complete until its Windows, Linux, and macOS jobs pass.
- Real-world 3MF slicing fixtures, vendor-version golden baselines, non-rectangular bed keep-out zones, and exact arc geometry remain future work.

## Validation policy

- Warnings are advisory unless a caller explicitly makes them blocking.
- Slicer process success, model geometry validity, and physical print success are separate outcomes.
- No shell execution, auto-download, or silent profile rewriting is permitted.
- No PR merge or package publication is implied by this roadmap.
