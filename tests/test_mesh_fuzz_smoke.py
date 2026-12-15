import random
import unittest

from hx3d_print_toolkit import analyze_vertex_links, find_self_intersections
from hx3d_print_toolkit.threemf_repair import repair_3mf


class TestMeshFuzzSmoke(unittest.TestCase):
    def test_random_malformed_package_bytes_fail_cleanly(self):
        generator = random.Random(20261216)
        for length in range(1, 128, 7):
            payload = bytes(generator.randrange(256) for _ in range(length))
            with self.subTest(length=length):
                with self.assertRaises(ValueError):
                    repair_3mf(payload)

    def test_random_valid_mesh_inputs_do_not_crash_diagnostics(self):
        generator = random.Random(42)
        for _ in range(30):
            vertices = [
                (generator.random(), generator.random(), generator.random())
                for _ in range(12)
            ]
            triangles = [(0,1,2),(3,4,5),(6,7,8),(9,10,11)]
            find_self_intersections(vertices, triangles)
            analyze_vertex_links(vertices, triangles)

    def test_invalid_mesh_indices_raise_controlled_errors(self):
        with self.assertRaises(ValueError):
            find_self_intersections([(0,0,0)], [(0,1,2)])
        with self.assertRaises(ValueError):
            analyze_vertex_links([(0,0,0)], [(0,1,2)])


if __name__ == "__main__":
    unittest.main()
