# Mesh engine next milestone: 60 engineering tasks

This is an executable engineering backlog, not a claim that every item is
already implemented. A task is complete only when implementation, focused
tests, documentation, and CI evidence exist.

## Completed in this branch

1. Validate the input 3MF package before changing geometry.
2. Remove degenerate triangles with repeated indices or area below a caller threshold.
3. Remove exact duplicate triangles only when their per-corner property assignments also match.
4. Preserve vertex tables and their indices so per-vertex property references are not invalidated.
5. Preserve triangle property attributes, model metadata, build items, component graphs, transforms, and non-model package parts.
6. Produce before/after geometry reports and SHA-256 hashes for source and output.
7. Keep source bytes untouched and refuse source/destination path equality for file repair.
8. Write file output through a same-directory temporary file and atomic replacement.
9. Keep unresolved geometry warnings visible and require manual review when findings remain.
14. Record package-part manifests before and after repair.
15. Validate internal package relationship targets and reject unsafe relationship paths before and after writing.\n16. Revalidate the selected model relationship target and content-type declaration after writing.
17. Verify every output ZIP entry with CRC testing.
18. Enforce per-part, total uncompressed-size, and compression-ratio limits.
19. Provide a preview API that returns proposed changes without returning or writing a package.
20. Support per-object include and exclude filters with conflict validation.

## Remaining engineering tasks

### 3MF correctness and repair

10. Add fixture coverage for base-material groups and per-triangle material IDs.
11. Add fixture coverage for texture-coordinate groups and texture references.
12. Preserve 3MF production extension data with namespace-aware round-trip tests.
13. Detect XML extension constructs that cannot be safely round-tripped and refuse mutation.
15. Verify every internal relationship target after writing.
21. Add a deterministic repair policy profile with explicit tolerances.
22. Add an opt-in vertex weld that remaps every supported per-vertex property index.
23. Reject vertex welding when property groups cannot be mapped losslessly.
24. Add per-object triangle winding correction while permuting corner properties in lockstep.
25. Add a topology proof before applying winding changes.
26. Preserve object IDs, names, types, part numbers, and build-item order.
27. Add atomic 3MF file repair tests for interrupted writes and existing destinations.
28. Add repair idempotence tests: a second run must not change geometry again.

### Mesh topology and intersection

29. Add a BVH broad phase for triangle-pair candidates.
30. Add robust triangle-triangle intersection tests for non-coplanar pairs.
31. Add coplanar triangle overlap tests.
32. Exclude adjacent faces and shared-edge contacts from self-intersection findings.
33. Return intersecting face-index pairs with reproducible witnesses.
34. Add scale-aware geometric tolerances.
35. Add non-manifold vertex link analysis.
36. Distinguish bow-tie vertices from valid boundary vertices.
37. Diagnose duplicate coincident shells.
38. Diagnose nested shells using containment tests.
39. Report shell orientation and signed volume independently.
40. Add genus estimates only when manifold and orientability preconditions hold.

### Boundary reconstruction and remeshing

41. Extract branched boundary graphs without silently forcing loops.
42. Classify boundary loops as planar or non-planar.
43. Measure loop planarity residuals.
44. Triangulate planar holes with constrained boundary edges.
45. Report fill deviation and normal deviation.
46. Bridge boundary loops only under explicit distance and tangent-angle limits.
47. Add local remeshing with a maximum Hausdorff-style deviation target.
48. Add adaptive triangle sizing from curvature and edge length.
49. Add feature-edge preservation during remeshing.
50. Add Taubin-style smoothing with boundary and feature constraints.
51. Add quadric-error decimation with a caller-specified error budget.
52. Compare volume, area, bounds, and sampled surface deviation before accepting remesh output.

### Printability, orientation, and QA

53. Add arbitrary-angle orientation search with deterministic angular sampling.
54. Rank orientations by support estimate, height, footprint, and bed clearance.
55. Add collision-aware build-plate placement for multiple instances.
56. Add a spatial wall-thickness field rather than a single sampled summary.
57. Add confidence and coverage metrics to wall-thickness estimates.
58. Add material/profile-specific minimum-wall checks from user-supplied profiles.
59. Add a slicer adapter contract with explicit executable/version detection and timeouts.
60. Run slicer integration tests against generated fixtures and inspect layer/toolpath output.
61. Export a reproducible QA bundle containing repaired 3MF, GLB preview, JSON report, repair log, and checksums.
62. Add regression fixtures from real-world anonymized defective meshes with known expected outcomes.
63. Add fuzzing for STL/3MF parsers and repair options.
64. Add performance benchmarks and memory ceilings for large meshes.
65. Add cancellation and progress callbacks for long-running analyses.
66. Add structured error codes and stable warning identifiers.
67. Add a CLI command for inspect, repair-preview, repair, and QA-bundle.
68. Add JSON Schema for repair reports.
69. Add API compatibility tests for every existing public symbol.
70. Add release documentation and a migration guide without publishing a package.

## Acceptance gates

- No source file is overwritten by repair.
- Every changed mesh is reopened and independently re-analyzed.
- Per-triangle and per-vertex property assignments are either preserved exactly
  or the operation is rejected.
- Every repair records the operation, object, count, and input/output hashes.
- A successful repair does not imply slicer acceptance or physical print success.
- Slicer validation is reported separately from geometric validation.
- No item is marked complete based on documentation alone.
