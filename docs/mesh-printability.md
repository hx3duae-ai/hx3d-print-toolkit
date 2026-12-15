# Mesh printability planning helpers

## Orientation search

```python
from hx3d_print_toolkit import search_build_orientations

report = search_build_orientations(
    vertices, triangles, build_volume=(256, 256, 256),
    angular_step_degrees=30,
)
print(report.best_candidate)
```

The search samples deterministic Euler rotations, checks axis-aligned bounds
against the supplied build volume, estimates downward-facing surface area from
triangle normals, and ranks candidates by fit, estimated support area, height,
and footprint. The sample count is capped to avoid accidental exhaustive
searches. This is an orientation heuristic, not a slicer support simulation.

## Multi-instance plate packing

```python
from hx3d_print_toolkit import pack_mesh_instances_on_build_plate

report = pack_mesh_instances_on_build_plate(
    [(40, 30, 20), (25, 25, 10)], (256, 256, 256), spacing=3,
)
print(report.placements, report.unplaced_indices, report.footprint_utilization)
```

The packer uses conservative non-overlapping axis-aligned rectangles and
considers 90-degree footprint rotation. It does not perform polygon nesting or
3D collision detection between non-axis-aligned meshes.

Orientation search and shelf packing are planning heuristics; the final model must still be validated in a slicer.
