import struct
import tempfile
import unittest
from pathlib import Path

from hx3d_print_toolkit import (
    TriangleMesh, RepairOptions, analyze_mesh, repair_mesh, load_stl,
    encode_binary_stl, repair_stl, find_axis_aligned_build_orientation,
    estimate_wall_thickness, detect_print_risks, export_glb,
)


class TestMeshEngine(unittest.TestCase):
    def test_topology_report_detects_open_single_triangle(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        report = analyze_mesh(mesh)
        self.assertEqual(report.boundary_edges, 3)
        self.assertFalse(report.watertight)
        self.assertEqual(report.connected_components, 1)
        self.assertAlmostEqual(report.surface_area, 0.5)

    def test_repair_welds_duplicate_coordinates_and_removes_degenerate(self):
        mesh = TriangleMesh(
            ((0,0,0),(1,0,0),(0,1,0),(0,0,0),(9,9,9)),
            ((0,1,2),(3,1,2),(0,0,3)),
        )
        result = repair_mesh(mesh)
        self.assertEqual(len(result.mesh.vertices), 3)
        self.assertEqual(len(result.mesh.faces), 1)
        self.assertEqual(result.before.face_count, 3)
        self.assertEqual(result.after.face_count, 1)
        self.assertTrue(result.changed)
        self.assertTrue(any(item.code == "weld_vertices" for item in result.changes))
        self.assertTrue(any(item.code == "remove_degenerate_faces" for item in result.changes))

    def test_closed_disconnected_shells_are_oriented_outward_independently(self):
        base = ((0,2,1),(0,1,3),(1,2,3),(2,0,3))
        vertices = (
            (0,0,0),(1,0,0),(0,1,0),(0,0,1),
            (4,0,0),(5,0,0),(4,1,0),(4,0,1),
        )
        faces = base + tuple((a+4,c+4,b+4) for a,b,c in base)
        repaired = repair_mesh(TriangleMesh(vertices,faces))
        components = __import__("hx3d_print_toolkit").analyze_mesh_components(repaired.mesh)
        self.assertEqual(len(components), 2)
        self.assertTrue(all(item.signed_volume > 0 for item in components))

    def test_repair_does_not_mutate_source(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0),(0,0,0)), ((0,1,2),(3,1,2)))
        original = (mesh.vertices, mesh.faces)
        repair_mesh(mesh)
        self.assertEqual((mesh.vertices, mesh.faces), original)

    def test_opt_in_triangular_hole_fill_requires_neighboring_faces(self):
        tetra = TriangleMesh(
            ((0,0,0),(1,0,0),(0,1,0),(0,0,1)),
            ((0,3,1),(1,3,2),(2,3,0)),
        )
        result = repair_mesh(tetra, RepairOptions(fill_triangular_holes=True, max_hole_perimeter=4))
        self.assertEqual(result.after.boundary_edges, 0)
        self.assertEqual(result.after.face_count, 4)
        self.assertTrue(any(item.code == "fill_triangular_holes" for item in result.changes))

    def test_triangular_sheet_is_not_filled_as_a_hole(self):
        sheet = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        result = repair_mesh(sheet, RepairOptions(fill_triangular_holes=True, max_hole_perimeter=4))
        self.assertEqual(result.after.face_count, 1)
        self.assertEqual(result.after.boundary_edges, 3)

    def test_duplicate_faces_removed_regardless_of_winding(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),(2,1,0)))
        result = repair_mesh(mesh)
        self.assertEqual(len(result.mesh.faces), 1)

    def test_binary_stl_round_trip_and_repair(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        raw = encode_binary_stl(mesh)
        loaded = load_stl(raw)
        self.assertEqual(loaded.faces, ((0,1,2),))
        repaired, report = repair_stl(raw)
        self.assertTrue(repaired.startswith(b"HX3D repaired mesh"))
        self.assertEqual(report.after.face_count, 1)
        self.assertEqual(struct.unpack_from("<I", repaired, 80)[0], 1)

    def test_build_orientation_checks_axis_permutations(self):
        candidates = find_axis_aligned_build_orientation((200,100,50),(100,200,60))
        self.assertEqual(len(candidates), 6)
        self.assertTrue(candidates[0].fits)
        self.assertEqual(candidates[0].oriented_dimensions_mm, (100,200,50))

    def test_wall_thickness_is_sampled_not_claimed_exact(self):
        vertices = (
            (0,0,0),(1,0,0),(1,1,0),(0,1,0),
            (0,0,1),(1,0,1),(1,1,1),(0,1,1),
        )
        faces = (
            (0,2,1),(0,3,2),(4,5,6),(4,6,7),
            (0,1,5),(0,5,4),(1,2,6),(1,6,5),
            (2,3,7),(2,7,6),(3,0,4),(3,4,7),
        )
        result = estimate_wall_thickness(TriangleMesh(vertices,faces), sample_limit=20)
        self.assertGreater(result.sample_count, 0)
        self.assertGreater(result.minimum_mm, 0)
        self.assertEqual(result.method, "sampled_ray_cast")

    def test_print_risk_flags_open_mesh(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        findings = detect_print_risks(mesh)
        self.assertIn("mesh_not_watertight", {item.code for item in findings})

    def test_triangle_quality_reports_skinny_triangles(self):
        mesh = TriangleMesh(((0,0,0),(10,0,0),(0,0.1,0)), ((0,1,2),))
        from hx3d_print_toolkit import analyze_triangle_quality
        result = analyze_triangle_quality(mesh, skinny_aspect_ratio=10)
        self.assertEqual(result.face_count, 1)
        self.assertEqual(result.skinny_face_count, 1)
        self.assertGreater(result.maximum_aspect_ratio, 10)

    def test_face_and_vertex_normals_are_unit_vectors(self):
        from hx3d_print_toolkit import face_normals, vertex_normals
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        self.assertEqual(face_normals(mesh), ((0.0,0.0,1.0),))
        self.assertEqual(vertex_normals(mesh), ((0.0,0.0,1.0),)*3)

    def test_component_analysis_keeps_disconnected_shells(self):
        from hx3d_print_toolkit import analyze_mesh_components, connected_face_components
        mesh = TriangleMesh(
            ((0,0,0),(1,0,0),(0,1,0),(5,0,0),(6,0,0),(5,1,0)),
            ((0,1,2),(3,4,5)),
        )
        self.assertEqual(len(connected_face_components(mesh)), 2)
        self.assertEqual([item.face_count for item in analyze_mesh_components(mesh)], [1,1])

    def test_boundary_loop_extraction_and_surface_centroid(self):
        from hx3d_print_toolkit import extract_boundary_loops, surface_area_centroid
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        self.assertEqual(extract_boundary_loops(mesh), ((0,1,2),))
        self.assertEqual(surface_area_centroid(mesh), (1/3,1/3,0.0))

    def test_glb_has_valid_container_header(self):
        mesh = TriangleMesh(((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),))
        glb = export_glb(mesh)
        magic, version, total = struct.unpack_from("<4sII", glb, 0)
        self.assertEqual(magic, b"glTF")
        self.assertEqual(version, 2)
        self.assertEqual(total, len(glb))

    def test_file_repair_refuses_source_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "source.stl"
            source.write_bytes(encode_binary_stl(TriangleMesh(
                ((0,0,0),(1,0,0),(0,1,0)), ((0,1,2),)
            )))
            from hx3d_print_toolkit import repair_stl_file
            with self.assertRaisesRegex(ValueError, "different files"):
                repair_stl_file(source, source)


if __name__ == "__main__":
    unittest.main()
