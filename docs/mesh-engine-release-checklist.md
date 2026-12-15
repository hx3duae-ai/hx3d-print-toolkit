# Mesh engine release checklist

This checklist records release readiness; it does not authorize a merge or a
PyPI publication.

## Required before release

- [ ] Review the complete diff and dependency changes.
- [ ] Run the full Python test matrix for Python 3.10–3.14.
- [ ] Verify wheel build, typing marker, and source compilation.
- [ ] Validate the 3MF repair JSON Schema against representative reports.
- [ ] Review metadata-preservation fixtures for base materials, texture groups,
      relationships, build items, transforms, and extension payloads.
- [ ] Review mesh topology tests for self-intersections, coplanar overlap,
      vertex links, shells, boundaries, hole fills, and bridge proposals.
- [ ] Review printability estimates against slicer output on representative
      models and printer profiles.
- [ ] Confirm all destructive repair operations require explicit options and
      write to a separate output path.
- [ ] Confirm QA bundles contain source/output hashes and reproducible reports.
- [ ] Review public API compatibility and update the changelog.
- [ ] Obtain explicit maintainer approval to merge the pull request.
- [ ] Obtain separate explicit approval before publishing to PyPI.

## Known limitations to communicate

- Geometry diagnostics and repair do not guarantee successful slicing or a
  physical print.
- Wall thickness is sampled at face centres on eligible closed shells; the
  reported confidence is a coverage proxy, not a calibrated probability.
- Orientation search and plate packing are heuristics, not slicer simulation or
  full 3D collision detection.
- Planar hole triangulation and loop bridging return proposed faces; they do
  not silently mutate the caller's original mesh.
- Self-intersection and containment predicates use floating-point tolerances,
  not exact arithmetic.
- Vendor-specific 3MF extensions are not universally interpreted. Unknown
  extension semantics are retained or the relevant operation is refused.
