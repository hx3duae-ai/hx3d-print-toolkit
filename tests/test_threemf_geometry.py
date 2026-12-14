from io import BytesIO
import unittest
import zipfile

from hx3d_print_toolkit import (
    analyze_3mf_geometry, check_3mf_build_volume,
    compare_3mf_geometry, summarize_3mf_mesh_quality,
)


CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MODEL_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"


def package(model, unit="millimeter"):
    if 'unit="' not in model:
        model = model.replace("<model ", f'<model unit="{unit}" ', 1)
    rels = f'<Relationships xmlns="{REL}"><Relationship Id="r0" Type="{MODEL_REL}" Target="/3D/model.model"/></Relationships>'
    types = f'<Types xmlns="{CT}"><Override PartName="/3D/model.model" ContentType="{MODEL_TYPE}"/></Types>'
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/model.model", model)
    return stream.getvalue()


def triangle_object(oid="1", name="triangle", xoffset=0):
    return f'''<object id="{oid}" name="{name}" type="model"><mesh>
      <vertices><vertex x="{xoffset}" y="0" z="0"/><vertex x="{xoffset+1}" y="0" z="0"/><vertex x="{xoffset}" y="1" z="0"/></vertices>
      <triangles><triangle v1="0" v2="1" v3="2"/></triangles>
    </mesh></object>'''


def model(resources, build, unit="millimeter"):
    return f'''<model xmlns="{CORE}" unit="{unit}"><resources>{resources}</resources><build>{build}</build></model>'''


class TestThreeMFGeometry(unittest.TestCase):
    def test_triangle_bounds_and_dimensions(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        self.assertEqual(result.dimensions_mm, (1.0, 1.0, 0.0))
        self.assertEqual(result.total_triangle_count, 1)
        self.assertAlmostEqual(result.total_surface_area_mm2, .5)

    def test_build_translation_is_applied_in_model_units(self):
        transform = "1 0 0 0 1 0 0 0 1 10 20 30"
        result = analyze_3mf_geometry(package(model(triangle_object(), f'<item objectid="1" transform="{transform}"/>')))
        self.assertEqual(result.bounds_min_mm, (10.0, 20.0, 30.0))
        self.assertEqual(result.bounds_max_mm, (11.0, 21.0, 30.0))

    def test_inch_units_convert_geometry_and_translation_to_mm(self):
        transform = "1 0 0 0 1 0 0 0 1 1 0 0"
        result = analyze_3mf_geometry(package(model(triangle_object(), f'<item objectid="1" transform="{transform}"/>', "inch")))
        self.assertEqual(result.unit_to_mm, 25.4)
        self.assertAlmostEqual(result.dimensions_mm[0], 25.4)
        self.assertAlmostEqual(result.bounds_min_mm[0], 25.4)

    def test_component_transform_is_applied(self):
        resources = triangle_object() + '<object id="2" name="assembly"><components><component objectid="1" transform="1 0 0 0 1 0 0 0 1 5 0 0"/></components></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="2"/>')))
        self.assertEqual(result.instance_count, 1)
        self.assertEqual(result.build_instances[0].component_depth, 1)
        self.assertEqual(result.bounds_min_mm, (5.0, 0.0, 0.0))
        self.assertEqual(result.bounds_max_mm, (6.0, 1.0, 0.0))

    def test_nested_component_transforms_compose(self):
        resources = triangle_object() + '<object id="2"><components><component objectid="1" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></components></object>' + '<object id="3"><components><component objectid="2" transform="1 0 0 0 1 0 0 0 1 3 0 0"/></components></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="3"/>')))
        self.assertEqual(result.bounds_min_mm[0], 5.0)
        self.assertEqual(result.build_instances[0].component_depth, 2)

    def test_multiple_build_items_create_multiple_instances(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/><item objectid="1" transform="1 0 0 0 1 0 0 0 1 5 0 0"/>')))
        self.assertEqual(result.instance_count, 2)
        self.assertEqual(result.total_triangle_count, 2)
        self.assertEqual(result.bounds_max_mm[0], 6.0)

    def test_open_surface_is_reported(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        self.assertEqual(result.object_reports[0].boundary_edge_count, 3)
        self.assertIn("open_surface_boundary_edges", result.object_reports[0].warnings)

    def test_degenerate_triangle_is_reported(self):
        resources = '<object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="2" y="0" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))
        self.assertEqual(result.object_reports[0].degenerate_triangle_count, 1)

    def test_unused_vertices_are_reported(self):
        resources = '<object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/><vertex x="9" y="9" z="9"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))
        self.assertEqual(result.object_reports[0].unused_vertex_count, 1)

    def test_duplicate_faces_are_reported(self):
        resources = '<object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/><triangle v1="2" v2="1" v3="0"/></triangles></mesh></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))
        self.assertEqual(result.object_reports[0].duplicate_face_count, 1)

    def test_duplicate_vertices_are_reported(self):
        resources = '<object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/><vertex x="0" y="0" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object>'
        result = analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))
        self.assertEqual(result.object_reports[0].duplicate_vertex_count, 1)

    def test_component_cycle_is_rejected(self):
        resources = '<object id="1"><components><component objectid="2"/></components></object><object id="2"><components><component objectid="1"/></components></object>'
        with self.assertRaisesRegex(ValueError, "cycle"):
            analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))

    def test_unknown_component_reference_is_rejected(self):
        resources = '<object id="1"><components><component objectid="404"/></components></object>'
        with self.assertRaisesRegex(ValueError, "unknown object ID"):
            analyze_3mf_geometry(package(model(resources, '<item objectid="1"/>')))

    def test_unknown_build_reference_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "unknown object ID"):
            analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="404"/>')))

    def test_transform_requires_twelve_numbers(self):
        with self.assertRaisesRegex(ValueError, "12 numbers"):
            analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1" transform="1 0 0"/>')))

    def test_non_finite_transform_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite number"):
            analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1" transform="nan 0 0 0 1 0 0 0 1 0 0 0"/>')))

    def test_no_build_items_is_explicit(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), "")))
        self.assertEqual(result.instance_count, 0)
        self.assertIn("no_build_items", result.warnings)

    def test_invalid_input_type_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "bytes"):
            analyze_3mf_geometry("not bytes")

    def test_build_volume_fit_with_safety_margin(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        fit = check_3mf_build_volume(result, 10, 10, 10, safety_margin_mm=1)
        self.assertTrue(fit.fits)
        self.assertEqual(fit.usable_bed_dimensions_mm, (8.0, 8.0, 8.0))

    def test_build_volume_reports_oversize_axes(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        fit = check_3mf_build_volume(result, .5, 10, 10)
        self.assertFalse(fit.fits)
        self.assertEqual(fit.oversize_axes, ("width",))

    def test_build_volume_rejects_invalid_bed_size(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        with self.assertRaisesRegex(ValueError, "positive"):
            check_3mf_build_volume(result, 0, 10, 10)

    def test_compare_geometry_reports_deltas(self):
        first = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        second = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1" transform="1 0 0 0 1 0 0 0 1 2 0 0"/>')))
        comparison = compare_3mf_geometry(first, second)
        self.assertEqual(comparison.dimension_delta_mm, (0.0, 0.0, 0.0))
        self.assertEqual(comparison.triangle_count_delta, 0)

    def test_mesh_quality_summary_aggregates_findings(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        quality = summarize_3mf_mesh_quality(result)
        self.assertEqual(quality.total_triangles, 1)
        self.assertEqual(quality.total_boundary_edges, 3)
        self.assertEqual(quality.objects_with_warnings, 1)

    def test_report_is_json_friendly(self):
        result = analyze_3mf_geometry(package(model(triangle_object(), '<item objectid="1"/>')))
        data = result.to_dict()
        self.assertEqual(data["object_reports"][0]["object_id"], "1")
        self.assertEqual(data["dimensions_mm"], [1.0, 1.0, 0.0])


if __name__ == "__main__":
    unittest.main()
