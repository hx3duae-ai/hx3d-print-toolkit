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
10. Preserve core base-material groups and per-triangle material assignments in fixtures.
11. Preserve texture-coordinate groups and referenced texture package parts in fixtures.
12. Exercise namespace-aware round trips for 3MF texture extension data.
13. Reject DTD and entity declarations before any 3MF model mutation.
14. Record package-part manifests before and after repair.
15. Validate internal package relationship targets and reject unsafe relationship paths before and after writing.
16. Revalidate the selected model-part relationship target and content-type declaration after writing.
17. Verify every output ZIP entry with CRC testing.
18. Enforce per-part, total uncompressed-size, and compression-ratio limits.
19. Provide a preview API that returns proposed changes without returning or writing a package.
20. Support per-object include and exclude filters with conflict validation.
21. Provide stable named repair profiles with explicit thresholds and opt-in operations.
24. Correct face winding per mesh component while swapping per-corner property indices in lockstep.
25. Prove manifold adjacency and orientability before changing face winding; skip unsafe components.
22. Add opt-in welding for core XYZ-only vertices and remap every triangle reference.
23. Reject welding when vertex extensions or property-bearing vertices cannot be preserved losslessly.
28. Verify supported repair operations are idempotent on a second run.
29. Build a BVH broad phase for triangle-pair candidates.
30. Add triangle separating-axis narrow-phase intersection tests.
31. Detect coplanar triangle overlap using in-plane separating axes.
32. Exclude adjacent faces by shared vertex index unless explicitly requested.
33. Return reproducible intersecting face-index pairs and degenerate-face skips.
34. Derive default geometric tolerance from mesh scale.
35. Analyze per-vertex link graphs for manifoldness.
36. Detect disconnected bow-tie vertex links.
41. Extract boundary graph components without forcing branched components into loops.
42. Classify closed boundary loops as planar or non-planar.
43. Measure loop perimeter, projected area, and maximum planarity residual.
44. Triangulate simple planar boundary loops with deterministic ear clipping.
45. Report projected fill area and maximum planarity deviation before accepting fill faces.
46. Bridge equal-sized boundary loops with explicit distance and normal-angle limits.
27. Test atomic file repair against interrupted replacement and existing destinations.
61. Export a reproducible QA bundle containing original/repaired 3MF, report, manifest, and checksums.
62. Add named regression fixtures for known defective mesh topologies.
63. Add deterministic fuzz-smoke coverage for malformed packages and mesh inputs.
64. Add a dependency-free performance benchmark for topology analysis.
65. Add progress and cancellation callbacks to long-running BVH analysis.
66. Provide stable structured warning codes alongside readable messages.
67. Add a CLI for inspect, preview, repair, and QA-bundle workflows.
68. Publish a JSON Schema for 3MF repair reports.
69. Guard declared public exports and legacy API symbols with compatibility tests.
70. Add a release checklist documenting limitations and approval gates.
53. Search deterministic arbitrary Euler orientations against the supplied build volume.
54. Rank orientation candidates by fit, support-area estimate, height, and footprint.
55. Place multiple mesh footprints with non-overlapping AABBs and report unplaced instances.
56. Add face-centre inward ray samples for a wall-thickness field on eligible closed shells.
57. Report sample coverage and a clearly labelled confidence proxy.
58. Compare estimated thickness with an explicit user-supplied minimum-wall threshold.
37. Detect duplicate coincident shells using coordinate-based face signatures.
38. Detect containment between eligible closed shells with ray-parity tests.
39. Report per-shell signed volume and orientation independently.
40. Estimate genus only for closed, manifold, orientable components.

## Remaining engineering tasks

### 3MF correctness and repair


26. Preserve object IDs, names, types, part numbers, and build-item order.

### Mesh topology and intersection


### Boundary reconstruction and remeshing

47. Add local remeshing with a maximum Hausdorff-style deviation target.
48. Add adaptive triangle sizing from curvature and edge length.
49. Add feature-edge preservation during remeshing.
50. Add Taubin-style smoothing with boundary and feature constraints.
51. Add quadric-error decimation with a caller-specified error budget.
52. Compare volume, area, bounds, and sampled surface deviation before accepting remesh output.

### Printability, orientation, and QA

59. Add a slicer adapter contract with explicit executable/version detection and timeouts.
60. Run slicer integration tests against generated fixtures and inspect layer/toolpath output.

## Acceptance gates

- No source file is overwritten by repair.
- Every changed mesh is reopened and independently re-analyzed.
- Per-triangle and per-vertex property assignments are either preserved exactly
  or the operation is rejected.
- Every repair records the operation, object, count, and input/output hashes.
- A successful repair does not imply slicer acceptance or physical print success.
- Slicer validation is reported separately from geometric validation.
- No item is marked complete based on documentation alone.
