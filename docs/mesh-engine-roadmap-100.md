# Mesh Engine: 100-capability roadmap

This roadmap separates completed capabilities from work that is not implemented.
The first STL engine milestone currently documents 77 implemented capabilities
in [mesh-repair-analysis.md](mesh-repair-analysis.md). The remaining 23 are
planned engineering tasks, not claims about current functionality.

## Implemented (1–77)

See the numbered list in [mesh-repair-analysis.md](mesh-repair-analysis.md).
That list is the source of truth for what is currently implemented and tested.

## Planned (78–100)

78. Safe 3MF mesh repair while preserving package relationships and metadata.
79. Preserve per-triangle material/property attributes when faces are removed.
80. Remap per-vertex 3MF property indices when vertices are welded.
81. Validate repaired 3MF package structure and required content types.
82. Preserve 3MF component graphs and build transforms during repair.
83. Import indexed OBJ meshes with groups and material references.
84. Import PLY meshes with ASCII and binary encodings.
85. Import GLB/glTF geometry for analysis and repair.
86. Detect triangle self-intersections using a spatial broad phase and exact narrow phase.
87. Detect nested shells and likely internal cavities.
88. Diagnose non-manifold vertices independently from non-manifold edges.
89. Split non-manifold vertices only when a deterministic topology rule exists.
90. Extract arbitrary polygonal boundary loops with branch diagnostics.
91. Fill planar polygonal holes using constrained triangulation.
92. Bridge compatible boundary loops with explicit distance and angle limits.
93. Reconstruct simple planar patches while preserving boundary constraints.
94. Add feature-preserving local remeshing with bounded geometric deviation.
95. Add adaptive remeshing for uneven triangle density.
96. Add controlled smoothing with feature-edge and boundary protection.
97. Add decimation with explicit maximum geometric error.
98. Search arbitrary-angle build orientations with a bounded angular resolution.
99. Produce spatial wall-thickness maps and support-material estimates with stated numerical error bounds.
100. Export a complete QA bundle containing repair history, geometry findings, GLB preview, and machine-readable report.

## Engineering order

The next milestone should prioritize 3MF metadata-safe repair (78–82), then
self-intersection and shell diagnostics (86–89), then robust hole repair (90–93).
Arbitrary-angle orientation and quantitative wall-thickness mapping require
separate algorithm and performance validation before they can be described as
manufacturing-grade.

No planned capability should be advertised as implemented until it has source
code, tests, documentation, and passing CI.
