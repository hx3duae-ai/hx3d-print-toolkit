# Advanced 3MF geometry inspection

The advanced geometry API supplements \`analyze_3mf()\`. It reads core 3MF mesh resources, component references, and build items, and returns geometry normalized to millimetres. It does not render 3MF files or interpret extension-defined geometry.

## 50 geometry and quality capabilities

1. Read the 3MF model part selected by the package relationship.
2. Validate the model content-type declaration.
3. Validate the core model XML root.
4. Validate supported model units.
5. Normalize micron, millimetre, centimetre, inch, foot, and metre geometry to millimetres.
6. Count resource objects.
7. Count mesh objects.
8. Count component objects.
9. Count build items.
10. Expand each build item as an individual placed instance.
11. Parse build-item transforms.
12. Parse component transforms.
13. Compose nested component transforms.
14. Apply rotation and axis mixing from affine transforms.
15. Apply translation in the model's declared units.
16. Detect component-reference cycles.
17. Reject unknown component references.
18. Reject unknown build-item references.
19. Report maximum component nesting depth per build instance.
20. Compute transformed world-space bounds for each build instance.
21. Compute overall build bounds.
22. Compute overall X/Y/Z dimensions.
23. Count vertices per mesh object.
24. Count triangles per mesh object.
25. Count vertices actually referenced by triangles.
26. Count unused vertices.
27. Detect duplicate vertex coordinates.
28. Detect degenerate triangles.
29. Detect duplicate faces regardless of triangle winding.
30. Count connected triangle components.
31. Count boundary edges.
32. Count two-face manifold edges.
33. Count non-manifold edges.
34. Detect inconsistent winding across shared edges.
35. Calculate per-object surface area.
36. Calculate per-object signed tetrahedral volume.
37. Report absolute per-object volume magnitude.
38. Calculate minimum edge length.
39. Calculate maximum edge length.
40. Calculate mean edge length.
41. Calculate minimum triangle area.
42. Calculate maximum triangle area.
43. Calculate mean triangle area.
44. Calculate per-object vertex centroid.
45. Report per-object geometry warning codes.
46. Aggregate build-instance surface area.
47. Aggregate build-instance signed volume and absolute mesh-volume magnitudes.
48. Check axis-aligned dimensions against a supplied printer build volume and safety margin.
49. Compare two geometry reports by dimensions, volume, surface area, and triangle-count deltas.
50. Aggregate mesh-quality counts and warning frequencies across objects.

## Public API

\`\`\`python
from hx3d_print_toolkit import (
    analyze_3mf_geometry,
    check_3mf_build_volume,
    compare_3mf_geometry,
    summarize_3mf_mesh_quality,
)

report = analyze_3mf_geometry(open("part.3mf", "rb").read())
fit = check_3mf_build_volume(report, 256, 256, 256, safety_margin_mm=2)
quality = summarize_3mf_mesh_quality(report)
\`\`\`

Use \`analyze_3mf_geometry_file(path)\` to read directly from disk.

## Important interpretation limits

- Build-volume checking is axis-aligned against the report's current bounds. It does not rotate the model to find a better fit, pack multiple models, or verify printer-specific keep-out zones.
- Signed mesh volume is orientation-sensitive. Absolute volume is a magnitude, not proof of a watertight or printable solid. Inspect boundary and non-manifold findings before relying on it.
- Triangle connectivity is based on shared vertex indices. Coincident but separately indexed vertices are not welded.
- The component traversal applies core 3MF affine transforms. It does not resolve extension-defined geometry, textures, slice stacks, beams, lattice structures, or manufacturing instructions.
- Mesh checks are diagnostic. They do not repair geometry or guarantee successful slicing or printing.
