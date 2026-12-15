# Advanced mesh topology diagnostics

The advanced topology module adds two independent, read-only analyses.

## Self-intersection detection

```python
from hx3d_print_toolkit import find_self_intersections

report = find_self_intersections(vertices, triangles)
print(report.intersection_pairs)
print(report.candidate_pair_count)
print(report.skipped_degenerate_triangles)
print(report.effective_tolerance)
```

The broad phase uses a bounding-volume hierarchy (BVH). Candidate pairs are
then tested with triangle separating axes. Coplanar pairs receive in-plane
edge-normal axes. Contact counts as intersection. By default, face pairs that
share any vertex index are excluded; pass `include_adjacent=True` to include
them. A scale-aware tolerance is selected from the mesh bounds unless an
explicit finite non-negative tolerance is supplied.

The result reports triangle-index pairs, not repaired geometry. Predicates use
floating-point arithmetic and a tolerance; they are not exact-arithmetic CAD
predicates. Very close or ill-conditioned configurations should be reviewed.

## Vertex-link topology

```python
from hx3d_print_toolkit import analyze_vertex_links

report = analyze_vertex_links(vertices, triangles)
print(report.bow_tie_vertices)
print(report.non_manifold_vertices)
print(report.issues)
```

For each used vertex, the analyzer builds its link graph from incident faces.
Disconnected links are reported as bow-tie vertices. Branching links and
invalid boundary-degree patterns are reported as non-manifold. Isolated
vertices are not classified as non-manifold by this analysis.

Both APIs are diagnostic only. They do not modify the mesh or guarantee that
a model will slice or print successfully.

The BVH broad phase bounds pair generation; the SAT stage remains a floating-point tolerance-based predicate.

The BVH regression fixtures include both large separated meshes and a known intersecting pair.

## Boundary graphs and planar hole fills

```python
from hx3d_print_toolkit import (
    extract_boundary_graph, analyze_boundary_loops,
    triangulate_planar_boundary_loop,
)

components = extract_boundary_graph(vertices, triangles)
boundary_report = analyze_boundary_loops(vertices, triangles)
fill = triangulate_planar_boundary_loop(vertices, boundary_report.loops[0].vertex_indices)
print(fill.triangles, fill.projected_area, fill.maximum_planarity_deviation)
```

Boundary graph components retain branch vertices rather than being forced into
closed loops. Closed loops receive perimeter, projected area, normal, and
maximum planarity-deviation measurements. Hole triangulation uses deterministic
ear clipping and rejects loops outside the requested planarity tolerance.
The returned faces are a proposal; callers must append them to a copy of the
mesh and independently validate the resulting topology.

Planar hole-fill faces are returned as proposals and must be validated after insertion into a mesh copy.

## Shell analysis

```python
from hx3d_print_toolkit import (
    analyze_shells, find_duplicate_coincident_shells, find_nested_shells,
)

shells = analyze_shells(vertices, triangles)
duplicates = find_duplicate_coincident_shells(vertices, triangles)
containment = find_nested_shells(vertices, triangles)
```

Per-shell reports include closure, manifoldness, orientability, Euler
characteristic, signed volume, surface area, orientation, and genus when the
closed-manifold-orientable preconditions hold. Duplicate shell grouping uses
quantized coordinates, while nested-shell detection uses ray parity and reports
ambiguous boundary contacts separately. These are floating-point diagnostics,
not exact CAD predicates.

Shell topology results are reported per connected face component, not inferred from visual appearance.

## Wall-thickness field estimate

```python
from hx3d_print_toolkit import estimate_wall_thickness_field

report = estimate_wall_thickness_field(
    vertices, triangles, minimum_wall_thickness=0.8,
)
print(report.minimum_thickness, report.coverage, report.confidence)
print(report.thin_face_indices)
```

The estimator casts inward rays from face centres and samples only closed,
manifold, consistently wound shells. `coverage` is the fraction of eligible
faces with an opposing-surface hit; `confidence` currently mirrors this
coverage ratio and is a heuristic, not a calibrated probability. Components
that fail the topology preconditions or exceed the face-count limit are skipped.
The minimum-wall threshold is supplied explicitly by the caller.

## Constrained boundary bridging

```python
from hx3d_print_toolkit import bridge_boundary_loops

bridge = bridge_boundary_loops(
    vertices, first_loop, second_loop,
    maximum_bridge_distance=2.0,
    maximum_normal_angle_degrees=30,
)
print(bridge.triangles, bridge.maximum_bridge_distance)
```

This proposes a triangle strip only for equal-sized loops. It chooses a
deterministic cyclic alignment and refuses bridges exceeding the supplied
distance or normal-angle limits. The caller must add the faces to a mesh copy
and validate intersections and topology before accepting them.
