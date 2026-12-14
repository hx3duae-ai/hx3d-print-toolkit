import math
import struct
import tempfile
import unittest
from pathlib import Path

from hx3d_print_toolkit import analyze_stl, analyze_stl_file


def tetrahedron_ascii():
    faces = [
        ((0, 0, 0), (1, 0, 0), (0, 1, 0)),
        ((0, 0, 0), (0, 1, 0), (0, 0, 1)),
        ((0, 0, 0), (0, 0, 1), (1, 0, 0)),
        ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
    ]
    lines = ["solid tetrahedron"]
    for face in faces:
        lines.extend([
            "facet normal 0 0 0",
            "outer loop",
            *(f"vertex {x} {y} {z}" for x, y, z in face),
            "endloop",
            "endfacet",
        ])
    lines.append("endsolid tetrahedron")
    return ("\n".join(lines) + "\n").encode("ascii")


def single_triangle_binary():
    header = b"HX 3D binary STL test".ljust(80, b" ")
    count = struct.pack("<I", 1)
    triangle = struct.pack(
        "<12fH",
        0, 0, 1,
        0, 0, 0,
        1, 0, 0,
        0, 1, 0,
        0,
    )
    return header + count + triangle


class TestSTLAnalysis(unittest.TestCase):

    def test_analyzes_ascii_tetrahedron_geometry(self):
        result = analyze_stl(tetrahedron_ascii())

        self.assertEqual(result.format, "ascii")
        self.assertEqual(result.triangle_count, 4)
        self.assertEqual(result.degenerate_triangle_count, 0)
        self.assertAlmostEqual(result.surface_area, 1.5 + math.sqrt(3) / 2)
        self.assertAlmostEqual(result.volume, 1 / 6)
        self.assertEqual(result.bounding_box_min, (0, 0, 0))
        self.assertEqual(result.bounding_box_max, (1, 1, 1))
        self.assertEqual(result.bounding_box_size, (1, 1, 1))

    def test_analyzes_binary_stl(self):
        result = analyze_stl(single_triangle_binary())

        self.assertEqual(result.format, "binary")
        self.assertEqual(result.triangle_count, 1)
        self.assertEqual(result.degenerate_triangle_count, 0)
        self.assertAlmostEqual(result.surface_area, 0.5)
        self.assertEqual(result.volume, 0)
        self.assertEqual(result.bounding_box_size, (1, 1, 0))

    def test_detects_degenerate_triangles(self):
        data = (
            b"solid line\n"
            b"vertex 0 0 0\n"
            b"vertex 1 0 0\n"
            b"vertex 2 0 0\n"
            b"endsolid line\n"
        )
        result = analyze_stl(data)

        self.assertEqual(result.triangle_count, 1)
        self.assertEqual(result.degenerate_triangle_count, 1)
        self.assertEqual(result.surface_area, 0)

    def test_rejects_incomplete_ascii_triangle(self):
        data = (
            b"solid bad\n"
            b"vertex 0 0 0\n"
            b"vertex 1 0 0\n"
            b"endsolid bad\n"
        )
        with self.assertRaisesRegex(ValueError, "complete triangles"):
            analyze_stl(data)

    def test_rejects_non_finite_vertex_coordinates(self):
        data = (
            b"solid bad\n"
            b"vertex nan 0 0\n"
            b"vertex 1 0 0\n"
            b"vertex 0 1 0\n"
            b"endsolid bad\n"
        )
        with self.assertRaisesRegex(ValueError, "finite coordinates"):
            analyze_stl(data)

    def test_rejects_extreme_geometry_overflow(self):
        data = (
            b"solid huge\n"
            b"vertex -1e308 0 0\n"
            b"vertex 1e308 0 0\n"
            b"vertex 0 1 0\n"
            b"endsolid huge\n"
        )
        with self.assertRaisesRegex(ValueError, "too large to analyze"):
            analyze_stl(data)

    def test_analyzes_stl_file_from_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "triangle.stl"
            path.write_bytes(single_triangle_binary())

            result = analyze_stl_file(path)

        self.assertEqual(result.format, "binary")
        self.assertEqual(result.triangle_count, 1)

    def test_rejects_missing_stl_file(self):
        with self.assertRaisesRegex(ValueError, "Unable to read"):
            analyze_stl_file("this-file-does-not-exist.stl")

    def test_returns_json_friendly_geometry_report(self):
        result = analyze_stl(tetrahedron_ascii())
        report = result.to_dict()

        self.assertEqual(report["format"], "ascii")
        self.assertEqual(report["triangle_count"], 4)
        self.assertEqual(report["bounding_box_size"], [1, 1, 1])


if __name__ == "__main__":
    unittest.main()
