# Mesh repair, printability analysis, and 3D preview

The `mesh_engine` module adds a dependency-free triangle-mesh pipeline for STL
workflows. All repair functions create a new mesh and return a before/after
report. `repair_stl_file` requires a different destination path and never
overwrites its source.

## Current implemented capabilities

1. Load binary STL into indexed triangle geometry.
2. Load ASCII STL into indexed triangle geometry.
3. Detect malformed binary STL record lengths.
4. Detect incomplete ASCII facets.
5. Reject non-finite vertex coordinates.
6. Validate every triangle index.
7. Calculate mesh bounds.
8. Calculate X/Y/Z dimensions.
9. Calculate total surface area.
10. Calculate signed tetrahedral volume.
11. Calculate absolute signed-volume magnitude.
12. Count boundary edges.
13. Count non-manifold edges.
14. Detect inconsistent shared-edge winding.
15. Detect duplicate faces regardless of winding.
16. Detect degenerate/zero-area faces.
17. Count disconnected face components.
18. Count unused vertices.
19. Calculate Euler characteristic for the indexed mesh.
20. Report edge-length minimum, maximum, and mean.
21. Report triangle-area minimum, maximum, and mean.
22. Determine a conservative closed-manifold flag.
23. Weld vertices within an explicit tolerance.
24. Remove collapsed triangles after welding.
25. Remove duplicate triangles.
26. Propagate consistent face winding across manifold adjacency.
27. Reverse a consistently oriented closed mesh when signed volume indicates inward winding.
28. Remove unused vertices and remap indices.
29. Optionally fill small triangular boundary loops with at least three neighboring faces.
30. Refuse to infer-fill a lone open triangle sheet.
31. Produce structured repair-change records.
32. Compare before/after mesh analysis.
33. Mark repairs that still require manual review.
34. Export repaired geometry as binary STL.
35. Write repaired STL to a separate destination.
36. Refuse source/destination path equality.
37. Evaluate six unique axis-aligned dimension permutations against a supplied build volume.
38. Rank candidate axis-aligned orientations by fit and remaining clearance.
39. Estimate wall thickness using sampled bidirectional ray/triangle intersections.
40. Report wall-thickness minimum, mean, maximum, sample count, and limitations.
41. Flag steep downward-facing surfaces as possible support/overhang risks.
42. Flag very small triangle areas.
43. Flag non-watertight meshes as a printability risk.
44. Flag sampled thin-wall estimates against a caller-supplied threshold.
45. Export a minimal glTF 2.0 binary (GLB) preview.
46. Calculate one face normal per triangle.
47. Calculate area-weighted vertex normals.
48. Calculate triangle longest-to-shortest edge ratios.
49. Calculate each triangle's minimum corner angle.
50. Flag skinny triangles using a configurable edge-ratio threshold.
51. Extract edge-connected face components.
52. Analyze each shell independently.
53. Report per-shell vertex/face counts, area, signed volume, bounds, and boundary edges.
54. Extract closed, unbranched boundary loops when edge winding is coherent.
55. Calculate the surface-area-weighted mesh centroid.
56. Compare two meshes by counts, dimensions, area, volume, bounds, and warning deltas.
57. Count unique indexed edges.
58. Count boundary, manifold, and non-manifold edges.
59. Report minimum, maximum, and mean unique-edge lengths.
60. Calculate each vertex's unique-neighbor valence.
61. Translate a mesh by an explicit XYZ offset.
62. Scale a mesh independently on each axis.
63. Rotate a mesh by explicit XYZ Euler angles.
64. Center a mesh's bounding box at the origin.
65. Place the mesh's lowest Z coordinate on a chosen build-plate plane.
66. Reverse all triangle winding without changing vertex coordinates.
67. Calculate a signed-volume centroid only for consistently oriented closed shells.
68. Report bounding-box center, diagonal, and dimension ratios.
69. Classify upward-, downward-, and near-vertical face orientations.
70. Calculate overhang face area and its fraction of total surface area.
71. Count isolated, boundary, and non-manifold vertices.
72. Report vertex-valence histograms.
73. Return exact degenerate face indices.
74. Group duplicate faces by their unordered vertex indices.
75. Return exact unused vertex indices.
76. Return exact boundary-edge index pairs.
77. Return exact non-manifold-edge index pairs.

## Public API

- `TriangleMesh`, `MeshAnalysis`
- `RepairOptions`, `RepairChange`, `MeshRepairReport`
- `load_stl`, `load_binary_stl`, `load_ascii_stl`
- `analyze_mesh`, `repair_mesh`
- `encode_binary_stl`, `repair_stl`, `repair_stl_file`
- `find_axis_aligned_build_orientation`
- `estimate_wall_thickness`, `detect_print_risks`
- `face_normals`, `vertex_normals`, `analyze_triangle_quality`
- `connected_face_components`, `analyze_mesh_components`, `extract_boundary_loops`
- `surface_area_centroid`
- `compare_meshes`, `mesh_edge_summary`, `vertex_valences`
- `translate_mesh`, `scale_mesh`, `rotate_mesh`, `center_mesh_at_origin`
- `place_mesh_on_build_plate`, `flip_mesh_normals`, `mesh_volume_centroid`
- `mesh_geometry_metrics`, `analyze_face_orientations`, `analyze_vertex_topology`
- `find_degenerate_faces`, `find_duplicate_face_groups`, `find_unused_vertices`
- `find_boundary_edges`, `find_non_manifold_edges`
- `export_glb`

Example:

```python
from hx3d_print_toolkit import RepairOptions, repair_stl

repaired_bytes, report = repair_stl(
    open("part.stl", "rb").read(),
    RepairOptions(
        weld_tolerance=0.0001,
        remove_degenerate=True,
        remove_duplicate_faces=True,
        orient_faces=True,
        fill_triangular_holes=False,
    ),
)

with open("part.repaired.stl", "wb") as output:
    output.write(repaired_bytes)

print(report.before.warnings)
print(report.after.warnings)
print(report.requires_manual_review)
```

## Safety and limitations

- Repair is opt-in. The default repair removes degenerate and duplicate faces,
  welds only within the configured tolerance, repairs consistent winding where
  topology permits, and removes unused vertices.
- Triangular hole filling is disabled by default. When enabled, only small
  three-edge loops supported by at least three neighboring faces are considered.
  This heuristic still cannot know the intended CAD surface; inspect the result.
- The implementation does not automatically delete disconnected components,
  bridge arbitrary holes, remesh, smooth, decimate, or alter dimensions.
- STL parsing is capped at 500,000 triangles and 256 MiB input size. Wall-thickness sampling is capped at 200 rays and skipped above 50,000 faces to bound worst-case quadratic work.
- Wall thickness is a sampled ray-cast estimate, not a certified minimum
  thickness calculation. Concave geometry, self-intersections, open surfaces,
  thin features, and coarse sampling can produce missed or misleading results.
- Overhang and small-feature findings are geometry heuristics. They do not
  replace slicer simulation or material-specific process validation.
- Build orientation tests only six axis-aligned permutations. It does not search
  arbitrary-angle rotations, optimize support material, or perform plate packing.
- GLB output is a visualization preview, not a manufacturing source file.
- A successful repair does not prove watertightness, correct dimensions,
  slicer acceptance, or print success. Always inspect and slice the repaired
  copy before manufacturing.
