import json
from pathlib import Path
import unittest

from hx3d_print_toolkit import (
    analyze_vertex_links, find_self_intersections, extract_boundary_graph,
    analyze_boundary_loops, triangulate_planar_boundary_loop, analyze_shells,
    find_duplicate_coincident_shells, find_nested_shells, estimate_wall_thickness_field, bridge_boundary_loops,
)


class TestAdvancedMeshTopology(unittest.TestCase):
    def test_finds_non_adjacent_intersecting_triangles(self):
        vertices = [
            (0, 0, 0), (2, 0, 0), (0, 2, 0),
            (0.5, 0.5, -1), (0.5, 0.5, 1), (1.5, 0.5, 0),
        ]
        report = find_self_intersections(vertices, [(0, 1, 2), (3, 4, 5)])
        self.assertEqual(report.intersection_pairs, ((0, 1),))
        self.assertEqual(report.candidate_pair_count, 1)

    def test_finds_coplanar_triangle_overlap(self):
        vertices = [
            (0, 0, 0), (2, 0, 0), (0, 2, 0),
            (0.5, 0.5, 0), (2, 0.5, 0), (0.5, 2, 0),
        ]
        report = find_self_intersections(vertices, [(0, 1, 2), (3, 4, 5)])
        self.assertEqual(report.intersection_pairs, ((0, 1),))

    def test_does_not_report_disjoint_coplanar_triangles(self):
        vertices = [
            (0, 0, 0), (1, 0, 0), (0, 1, 0),
            (3, 3, 0), (4, 3, 0), (3, 4, 0),
        ]
        report = find_self_intersections(vertices, [(0, 1, 2), (3, 4, 5)])
        self.assertEqual(report.intersection_pairs, ())
        self.assertEqual(report.candidate_pair_count, 0)

    def test_excludes_adjacent_faces_by_default(self):
        vertices = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, -1, 0)]
        faces = [(0, 1, 2), (1, 0, 3)]
        self.assertEqual(find_self_intersections(vertices, faces).intersection_pairs, ())
        self.assertEqual(
            find_self_intersections(vertices, faces, include_adjacent=True).intersection_pairs,
            ((0, 1),),
        )

    def test_skips_degenerate_triangles(self):
        vertices = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (2, 0, 0)]
        report = find_self_intersections(vertices, [(0, 0, 1), (0, 1, 2)])
        self.assertEqual(report.skipped_degenerate_triangles, (0,))
        self.assertEqual(report.intersection_pairs, ())

    def test_uses_scale_aware_default_tolerance(self):
        small = [(x * 1e-4, y * 1e-4, z * 1e-4)
                 for x, y, z in [(0,0,0),(2,0,0),(0,2,0),(0.5,0.5,-1),(0.5,0.5,1),(1.5,0.5,0)]]
        large = [(x * 1e4, y * 1e4, z * 1e4)
                 for x, y, z in [(0,0,0),(2,0,0),(0,2,0),(0.5,0.5,-1),(0.5,0.5,1),(1.5,0.5,0)]]
        small_report = find_self_intersections(small, [(0,1,2),(3,4,5)])
        large_report = find_self_intersections(large, [(0,1,2),(3,4,5)])
        self.assertEqual(small_report.intersection_pairs, ((0, 1),))
        self.assertEqual(large_report.intersection_pairs, ((0, 1),))
        self.assertGreater(large_report.effective_tolerance, small_report.effective_tolerance)

    def test_bvh_partitions_large_mesh_without_false_candidates(self):
        vertices = []
        faces = []
        for index in range(20):
            offset = index * 10
            start = len(vertices)
            vertices.extend([(offset,0,0),(offset+1,0,0),(offset,1,0)])
            faces.append((start,start+1,start+2))
        report = find_self_intersections(vertices, faces)
        self.assertEqual(report.candidate_pair_count, 0)
        self.assertEqual(report.intersection_pairs, ())

    def test_bvh_finds_intersection_inside_large_mesh(self):
        vertices = [
            (0,0,0),(2,0,0),(0,2,0),
            (0.5,0.5,-1),(0.5,0.5,1),(1.5,0.5,0),
        ]
        faces = [(0,1,2),(3,4,5)]
        for index in range(18):
            offset = 10 + index * 3
            start = len(vertices)
            vertices.extend([(offset,0,0),(offset+1,0,0),(offset,1,0)])
            faces.append((start,start+1,start+2))
        report = find_self_intersections(vertices, faces)
        self.assertEqual(report.intersection_pairs, ((0,1),))
        self.assertGreater(report.candidate_pair_count, 0)

    def test_extracts_closed_boundary_graph_component(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0)]
        components = extract_boundary_graph(vertices, [(0,1,2)])
        self.assertEqual(len(components), 1)
        self.assertTrue(components[0].is_closed_loop)
        self.assertEqual(components[0].vertices, (0,1,2))

    def test_preserves_branched_boundary_graph_without_forcing_loop(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(-1,0,0),(0,-1,0)]
        components = extract_boundary_graph(vertices, [(0,1,2),(0,3,4)])
        self.assertEqual(len(components), 1)
        self.assertFalse(components[0].is_closed_loop)
        self.assertEqual(components[0].branch_vertices, (0,))

    def test_measures_planar_boundary_loop(self):
        vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0.5,0.5,0)]
        faces = [(0,1,4),(1,2,4),(2,3,4),(3,0,4)]
        report = analyze_boundary_loops(vertices, faces)
        self.assertEqual(len(report.loops), 1)
        self.assertTrue(report.loops[0].is_planar)
        self.assertAlmostEqual(report.loops[0].perimeter, 4.0)
        self.assertAlmostEqual(report.loops[0].projected_area, 1.0)

    def test_classifies_non_planar_boundary_loop(self):
        vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0.1),(0.5,0.5,0)]
        faces = [(0,1,4),(1,2,4),(2,3,4),(3,0,4)]
        report = analyze_boundary_loops(vertices, faces, planarity_tolerance=1e-4)
        self.assertEqual(len(report.loops), 1)
        self.assertFalse(report.loops[0].is_planar)
        self.assertGreater(report.loops[0].maximum_planarity_deviation, 1e-4)

    def test_triangulates_planar_square_hole(self):
        vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0)]
        report = triangulate_planar_boundary_loop(vertices, (0,1,2,3))
        self.assertEqual(len(report.triangles), 2)
        self.assertAlmostEqual(report.projected_area, 1.0)
        self.assertAlmostEqual(report.maximum_planarity_deviation, 0.0)

    def test_triangulates_concave_planar_hole(self):
        vertices = [(0,0,0),(2,0,0),(2,2,0),(1,1,0),(0,2,0)]
        report = triangulate_planar_boundary_loop(vertices, (0,1,2,3,4))
        self.assertEqual(len(report.triangles), 3)
        self.assertAlmostEqual(report.projected_area, 3.0)

    def test_refuses_non_planar_hole_fill(self):
        vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0.1)]
        with self.assertRaisesRegex(ValueError, "planarity tolerance"):
            triangulate_planar_boundary_loop(vertices, (0,1,2,3), planarity_tolerance=1e-4)

    def test_ignores_unrelated_far_vertices_when_scaling_loop_tolerance(self):
        vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(1e9,1e9,1e9),(0.5,0.5,0)]
        faces = [(0,1,5),(1,2,5),(2,3,5),(3,0,5)]
        report = analyze_boundary_loops(vertices, faces)
        self.assertTrue(report.loops[0].is_planar)

    def test_refuses_self_intersecting_boundary_polygon(self):
        vertices = [(0,0,0),(1,1,0),(0,1,0),(1,0,0)]
        with self.assertRaises(ValueError):
            triangulate_planar_boundary_loop(vertices, (0,1,2,3))

    def test_analyzes_closed_tetrahedron_shell_and_genus(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
        faces = [(0,2,1),(0,1,3),(1,2,3),(2,0,3)]
        shell = analyze_shells(vertices, faces).shells[0]
        self.assertTrue(shell.is_closed)
        self.assertTrue(shell.is_manifold)
        self.assertTrue(shell.is_orientable)
        self.assertEqual(shell.genus, 0)
        self.assertEqual(shell.euler_characteristic, 2)
        self.assertIn(shell.orientation, ("outward", "inward"))

    def test_open_shell_has_no_genus_estimate(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0)]
        shell = analyze_shells(vertices, [(0,1,2)]).shells[0]
        self.assertFalse(shell.is_closed)
        self.assertIsNone(shell.genus)

    def test_finds_duplicate_coincident_shells_with_separate_vertex_indices(self):
        tetra = [(0,2,1),(0,1,3),(1,2,3),(2,0,3)]
        vertices = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)] * 2
        faces = tetra + [tuple(index + 4 for index in face) for face in tetra]
        report = find_duplicate_coincident_shells(vertices, faces)
        self.assertEqual(report.duplicate_groups, ((0,1),))

    def test_detects_inner_tetrahedron_shell(self):
        outer = [(0,0,0),(10,0,0),(0,10,0),(0,0,10)]
        inner = [(1,1,1),(2,1,1),(1,2,1),(1,1,2)]
        vertices = outer + inner
        tetra = [(0,2,1),(0,1,3),(1,2,3),(2,0,3)]
        faces = tetra + [tuple(index + 4 for index in face) for face in tetra]
        report = find_nested_shells(vertices, faces)
        self.assertEqual(report.nested_pairs, ((1,0),))
        self.assertEqual(report.uncertain_pairs, ())

    def test_genus_is_withheld_for_non_manifold_shell(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(0,-1,0),(0,0,1)]
        faces = [(0,1,2),(1,0,3),(0,1,4)]
        shell = analyze_shells(vertices, faces).shells[0]
        self.assertFalse(shell.is_manifold)
        self.assertIsNone(shell.genus)

    def test_estimates_cube_wall_thickness_and_profile_threshold(self):
        vertices = [
            (0,0,0),(1,0,0),(1,1,0),(0,1,0),
            (0,0,1),(1,0,1),(1,1,1),(0,1,1),
        ]
        faces = [
            (0,2,1),(0,3,2),(4,5,6),(4,6,7),
            (0,1,5),(0,5,4),(3,7,6),(3,6,2),
            (0,4,7),(0,7,3),(1,2,6),(1,6,5),
        ]
        report = estimate_wall_thickness_field(
            vertices, faces, minimum_wall_thickness=1.1
        )
        self.assertEqual(report.eligible_face_count, 12)
        self.assertEqual(report.hit_count, 12)
        self.assertAlmostEqual(report.coverage, 1.0)
        self.assertAlmostEqual(report.confidence, 1.0)
        self.assertLess(report.minimum_thickness, 1.0)
        self.assertEqual(len(report.thin_face_indices), 12)

    def test_wall_thickness_skips_open_components(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0)]
        report = estimate_wall_thickness_field(vertices, [(0,1,2)])
        self.assertEqual(report.eligible_face_count, 0)
        self.assertEqual(report.coverage, 0.0)
        self.assertEqual(report.skipped_components, (0,))

    def test_wall_thickness_rejects_invalid_profile_threshold(self):
        with self.assertRaisesRegex(ValueError, "finite and positive"):
            estimate_wall_thickness_field([], [], minimum_wall_thickness=0)

    def test_bridges_equal_boundary_loops_within_limits(self):
        vertices = [
            (0,0,0),(1,0,0),(1,1,0),(0,1,0),
            (0,0,1),(1,0,1),(1,1,1),(0,1,1),
        ]
        report = bridge_boundary_loops(
            vertices, (0,1,2,3), (4,5,6,7), maximum_bridge_distance=1.1
        )
        self.assertEqual(len(report.triangles), 8)
        self.assertAlmostEqual(report.maximum_bridge_distance, 1.0)
        self.assertAlmostEqual(report.normal_angle_degrees, 0.0)

    def test_refuses_boundary_bridge_exceeding_distance(self):
        vertices = [
            (0,0,0),(1,0,0),(1,1,0),(0,1,0),
            (0,0,3),(1,0,3),(1,1,3),(0,1,3),
        ]
        with self.assertRaisesRegex(ValueError, "maximum bridge distance"):
            bridge_boundary_loops(
                vertices, (0,1,2,3), (4,5,6,7), maximum_bridge_distance=1.0
            )

    def test_refuses_boundary_bridge_with_incompatible_normals(self):
        vertices = [
            (0,0,0),(1,0,0),(1,1,0),(0,1,0),
            (0,0,0),(0,1,0),(0,1,1),(0,0,1),
        ]
        with self.assertRaisesRegex(ValueError, "normal angle"):
            bridge_boundary_loops(
                vertices, (0,1,2,3), (4,5,6,7),
                maximum_bridge_distance=2.0, maximum_normal_angle_degrees=30,
            )

    def test_named_regression_fixture_suite(self):
        fixture_path = Path(__file__).parent / "fixtures" / "mesh_regression_cases.json"
        cases = json.loads(fixture_path.read_text(encoding="utf-8"))["cases"]
        for case in cases:
            with self.subTest(case=case["id"]):
                vertices, triangles = case["vertices"], case["triangles"]
                if case["kind"] == "intersection":
                    report = find_self_intersections(vertices, triangles)
                    self.assertEqual([list(pair) for pair in report.intersection_pairs],
                                     case["expected_pairs"])
                elif case["kind"] == "vertex-link":
                    report = analyze_vertex_links(vertices, triangles)
                    self.assertEqual(list(report.bow_tie_vertices), case["expected_bow_ties"])
                elif case["kind"] == "boundary":
                    report = analyze_boundary_loops(vertices, triangles)
                    self.assertEqual(len(report.loops), case["expected_loop_count"])
                    self.assertAlmostEqual(report.loops[0].projected_area, case["expected_area"])
                elif case["kind"] == "shell":
                    report = analyze_shells(vertices, triangles)
                    self.assertEqual(report.shells[0].genus, case["expected_genus"])
                else:
                    self.fail(f"Unknown regression fixture kind: {case['kind']}")

    def test_self_intersection_progress_callback_reports_completed_work(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(0.2,0.2,-1),(0.2,0.2,1),(0.8,0.2,0)]
        progress = []
        report = find_self_intersections(
            vertices, [(0,1,2),(3,4,5)],
            progress_callback=lambda completed, total: progress.append((completed,total)),
        )
        self.assertEqual(report.intersection_pairs, ((0,1),))
        self.assertEqual(progress, [(1,2),(2,2)])

    def test_self_intersection_analysis_can_be_cancelled(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(2,0,0),(3,0,0),(2,1,0)]
        with self.assertRaisesRegex(InterruptedError, "cancelled"):
            find_self_intersections(vertices, [(0,1,2),(3,4,5)],
                                    cancel_check=lambda: True)

    def test_progress_callback_can_cancel_analysis(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(2,0,0),(3,0,0),(2,1,0)]
        with self.assertRaisesRegex(InterruptedError, "progress callback"):
            find_self_intersections(vertices, [(0,1,2),(3,4,5)],
                                    progress_callback=lambda completed, total: False)

    def test_rejects_invalid_triangle_indices(self):
        with self.assertRaisesRegex(ValueError, "outside the vertex array"):
            find_self_intersections([(0,0,0)], [(0,1,2)])

    def test_rejects_invalid_tolerance(self):
        with self.assertRaisesRegex(ValueError, "finite and non-negative"):
            find_self_intersections([], [], tolerance=float("nan"))

    def test_detects_bow_tie_vertex(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(-1,0,0),(0,-1,0)]
        report = analyze_vertex_links(vertices, [(0,1,2),(0,3,4)])
        self.assertEqual(report.bow_tie_vertices, (0,))
        self.assertEqual(report.non_manifold_vertices, (0,))
        self.assertEqual(report.issues[0].kind, "bow_tie")

    def test_accepts_single_triangle_boundary_links(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0)]
        report = analyze_vertex_links(vertices, [(0,1,2)])
        self.assertEqual(report.issues, ())
        self.assertEqual(report.non_manifold_vertices, ())

    def test_accepts_closed_tetrahedron_vertex_links(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
        faces = [(0,2,1),(0,1,3),(1,2,3),(2,0,3)]
        report = analyze_vertex_links(vertices, faces)
        self.assertEqual(report.issues, ())

    def test_detects_branching_vertex_link(self):
        vertices = [(0,0,0),(1,0,0),(0,1,0),(-1,0,0),(0,-1,0),(0,0,1)]
        faces = [(0,1,2),(0,3,1),(0,4,1),(0,1,5)]
        report = analyze_vertex_links(vertices, faces)
        self.assertIn(0, report.non_manifold_vertices)

    def test_rejects_repeated_indices_in_vertex_link_analysis(self):
        with self.assertRaisesRegex(ValueError, "distinct"):
            analyze_vertex_links([(0,0,0),(1,0,0)], [(0,0,1)])


if __name__ == "__main__":
    unittest.main()
