import unittest

from hx3d_print_toolkit import pack_mesh_instances_on_build_plate, search_build_orientations


class TestMeshPrintability(unittest.TestCase):
    def test_orientation_search_finds_a_fit_for_tall_build_direction(self):
        vertices = [(0,0,0),(10,0,0),(10,1,1),(0,1,1)]
        report = search_build_orientations(
            vertices, [], (2,2,10), angular_step_degrees=90, top_n=10
        )
        self.assertTrue(any(candidate.fits_build_volume for candidate in report.candidates))
        self.assertTrue(report.best_candidate.fits_build_volume)

    def test_orientation_search_is_deterministic(self):
        vertices = [(0,0,0),(3,1,1)]
        first = search_build_orientations(vertices, [], (4,4,4), angular_step_degrees=90)
        second = search_build_orientations(vertices, [], (4,4,4), angular_step_degrees=90)
        self.assertEqual(first, second)

    def test_orientation_search_rejects_excessive_sampling(self):
        with self.assertRaisesRegex(ValueError, "too many samples"):
            search_build_orientations([], [], (1,1,1), angular_step_degrees=1)

    def test_plate_packer_places_rectangles_without_overlap(self):
        report = pack_mesh_instances_on_build_plate(
            [(2,2,1),(2,2,1),(1,3,1)], (5,5,5), spacing=0.2
        )
        self.assertEqual(report.unplaced_indices, ())
        self.assertEqual(len(report.placements), 3)
        for index, left in enumerate(report.placements):
            for right in report.placements[index+1:]:
                separated = (
                    left.position[0] + left.footprint[0] + report.spacing <= right.position[0]
                    or right.position[0] + right.footprint[0] + report.spacing <= left.position[0]
                    or left.position[1] + left.footprint[1] + report.spacing <= right.position[1]
                    or right.position[1] + right.footprint[1] + report.spacing <= left.position[1]
                )
                self.assertTrue(separated)

    def test_plate_packer_reports_unplaced_items(self):
        report = pack_mesh_instances_on_build_plate(
            [(20,20,1),(1,1,10)], (5,5,5)
        )
        self.assertEqual(report.unplaced_indices, (0,1))

    def test_plate_packer_considers_ninety_degree_rotation(self):
        report = pack_mesh_instances_on_build_plate([(4,2,1)], (2.1,4.1,2))
        self.assertEqual(len(report.placements), 1)
        self.assertTrue(report.placements[0].rotated_90_degrees)

    def test_plate_packer_rejects_invalid_spacing(self):
        with self.assertRaisesRegex(ValueError, "finite and non-negative"):
            pack_mesh_instances_on_build_plate([], (1,1,1), spacing=-1)


if __name__ == "__main__":
    unittest.main()
