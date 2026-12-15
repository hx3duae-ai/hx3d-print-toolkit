from io import BytesIO
from pathlib import Path
import tempfile
import unittest
import json
from unittest.mock import patch
import zipfile
import xml.etree.ElementTree as ET

from hx3d_print_toolkit import (
    ThreeMFRepairOptions, repair_3mf, repair_3mf_file, preview_3mf_repair, get_3mf_repair_profile, build_3mf_qa_bundle,
)

CORE = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MODEL_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"


def make_package(resources, build='<item objectid="1"/>', extra_parts=None):
    model = f'<model xmlns="{CORE}" unit="millimeter"><metadata name="Title">Keep me</metadata><resources>{resources}</resources><build>{build}</build></model>'
    rels = f'<Relationships xmlns="{REL}"><Relationship Id="r0" Type="{MODEL_REL}" Target="/3D/model.model"/></Relationships>'
    types = f'<Types xmlns="{CT}"><Override PartName="/3D/model.model" ContentType="{MODEL_TYPE}"/></Types>'
    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("3D/model.model", model)
        for name, value in (extra_parts or {}).items():
            archive.writestr(name, value)
    return stream.getvalue()


def object_with_faces(triangles):
    return ('<object id="1" name="part" type="model"><mesh><vertices>'
            '<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
            '<vertex x="0" y="1" z="0"/><vertex x="2" y="0" z="0"/>'
            '</vertices><triangles>' + triangles +
            '</triangles></mesh></object>')


def model_triangles(data):
    with zipfile.ZipFile(BytesIO(data)) as archive:
        root = ET.fromstring(archive.read("3D/model.model"))
    triangles = root.find(f".//{{{CORE}}}triangles")
    return [dict(item.attrib) for item in triangles]


class TestThreeMFRepair(unittest.TestCase):
    def test_removes_degenerate_triangle_from_new_package(self):
        faces = '<triangle v1="0" v2="1" v3="2"/><triangle v1="0" v2="0" v3="1"/>'
        source = make_package(object_with_faces(faces))
        repaired, report = repair_3mf(source)
        self.assertEqual(len(model_triangles(repaired)), 1)
        self.assertEqual(report.before.total_triangle_count, 2)
        self.assertEqual(report.after.total_triangle_count, 1)
        self.assertTrue(report.changed)
        self.assertEqual(report.changes[0].code, "remove_degenerate_triangles")

    def test_removes_exact_duplicate_faces(self):
        faces = '<triangle v1="0" v2="1" v3="2"/><triangle v1="2" v2="1" v3="0"/>'
        repaired, report = repair_3mf(make_package(object_with_faces(faces)))
        self.assertEqual(len(model_triangles(repaired)), 1)
        self.assertEqual(report.changes[0].code, "remove_duplicate_triangles")

    def test_keeps_faces_with_different_material_assignment(self):
        faces = ('<triangle v1="0" v2="1" v3="2" pid="5" p1="0" p2="0" p3="0"/>'
                 '<triangle v1="2" v2="1" v3="0" pid="5" p1="1" p2="0" p3="0"/>')
        repaired, report = repair_3mf(make_package(object_with_faces(faces)))
        self.assertEqual(len(model_triangles(repaired)), 2)
        self.assertFalse(report.changed)

    def test_removes_duplicate_faces_with_identical_material_properties(self):
        faces = ('<triangle v1="0" v2="1" v3="2" pid="5" p1="0" p2="1" p3="2"/>'
                 '<triangle v1="2" v2="1" v3="0" pid="5" p1="2" p2="1" p3="0"/>')
        repaired, report = repair_3mf(make_package(object_with_faces(faces)))
        self.assertEqual(len(model_triangles(repaired)), 1)
        self.assertEqual(report.changes[0].code, "remove_duplicate_triangles")

    def test_keeps_degenerate_triangle_with_extension_payload(self):
        faces = '<triangle v1="0" v2="0" v3="1" custom="keep"><ext:tag xmlns:ext="urn:vendor">data</ext:tag></triangle>'
        repaired, report = repair_3mf(make_package(object_with_faces(faces)))
        self.assertEqual(len(model_triangles(repaired)), 1)
        self.assertIn("extension_triangle_not_modified", report.warnings[0])

    def test_preserves_unknown_children_in_triangle_container(self):
        faces = ('<triangle v1="0" v2="0" v3="1"/>'
                 '<vendor:note xmlns:vendor="urn:vendor">keep</vendor:note>')
        repaired, report = repair_3mf(make_package(object_with_faces(faces)))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        triangles = root.find(f".//{{{CORE}}}triangles")
        self.assertEqual(len(triangles.findall(f"{{{CORE}}}triangle")), 0)
        self.assertEqual(len(triangles), 1)
        self.assertTrue(report.changed)

    def test_preserves_core_base_material_group_and_triangle_assignment(self):
        resources = ('<basematerials id="5"><base name="red" '
                     'displaycolor="#FF0000"/></basematerials>' +
                     object_with_faces('<triangle v1="0" v2="1" v3="2" '
                                       'pid="5" p1="0" p2="0" p3="0"/>'))
        repaired, _ = repair_3mf(make_package(resources))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        base = root.find(f".//{{{CORE}}}basematerials")
        triangle = root.find(f".//{{{CORE}}}triangle")
        self.assertEqual(base.find(f"{{{CORE}}}base").get("displaycolor"), "#FF0000")
        self.assertEqual(triangle.get("pid"), "5")

    def test_preserves_texture_group_extension_and_relationship(self):
        texture_ns = "http://schemas.microsoft.com/3dmanufacturing/texture/2017/06"
        texture_group = (f'<t:texture2dgroup xmlns:t="{texture_ns}" id="8" texid="7">'
                         '<t:tex2coord u="0" v="0"/><t:tex2coord u="1" v="0"/>'
                         '<t:tex2coord u="0" v="1"/></t:texture2dgroup>')
        resources = texture_group + object_with_faces(
            '<triangle v1="0" v2="1" v3="2" pid="8" p1="0" p2="1" p3="2"/>')
        rels = (f'<Relationships xmlns="{REL}"><Relationship Id="texture" '
                'Type="urn:3mf:texture" Target="Textures/texture.png"/></Relationships>')
        extra = {"3D/_rels/model.model.rels": rels,
                 "3D/Textures/texture.png": b"texture-payload"}
        repaired, _ = repair_3mf(make_package(resources, extra_parts=extra))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
            self.assertEqual(archive.read("3D/Textures/texture.png"), b"texture-payload")
        group = root.find(f".//{{{texture_ns}}}texture2dgroup")
        self.assertEqual(group.get("texid"), "7")
        self.assertEqual(len(group.findall(f"{{{texture_ns}}}tex2coord")), 3)

    def test_repair_is_idempotent_for_supported_operations(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'
            '<triangle v1="2" v2="1" v3="0"/>'))
        first_bytes, first_report = repair_3mf(source)
        second_bytes, second_report = repair_3mf(first_bytes)
        self.assertTrue(first_report.changed)
        self.assertFalse(second_report.changed)
        self.assertEqual(second_report.after.total_triangle_count, 1)

    def test_welds_core_xyz_vertices_and_removes_collapsed_duplicates(self):
        resources = ('<object id="1"><mesh><vertices>'
                     '<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
                     '<vertex x="0" y="1" z="0"/><vertex x="0" y="0" z="0"/>'
                     '</vertices><triangles>'
                     '<triangle v1="0" v2="1" v3="2"/>'
                     '<triangle v1="3" v2="1" v3="2"/>'
                     '</triangles></mesh></object>')
        repaired, report = repair_3mf(
            make_package(resources), ThreeMFRepairOptions(weld_tolerance_mm=0.001))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        vertices = root.findall(f".//{{{CORE}}}vertex")
        triangles = root.findall(f".//{{{CORE}}}triangle")
        self.assertEqual(len(vertices), 3)
        self.assertEqual(len(triangles), 1)
        self.assertIn("weld_core_vertices", {change.code for change in report.changes})

    def test_welding_refuses_unknown_vertex_properties(self):
        resources = ('<object id="1"><mesh><vertices>'
                     '<vertex x="0" y="0" z="0" vendor="keep"/>'
                     '<vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/>'
                     '</vertices><triangles><triangle v1="0" v2="1" v3="2"/>'
                     '</triangles></mesh></object>')
        with self.assertRaisesRegex(ValueError, "XYZ vertices"):
            repair_3mf(make_package(resources),
                       ThreeMFRepairOptions(weld_tolerance_mm=0.01))

    def test_orients_shared_faces_and_swaps_corner_properties(self):
        resources = ('<object id="1"><mesh><vertices>'
                     '<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
                     '<vertex x="1" y="1" z="0"/><vertex x="0" y="1" z="0"/>'
                     '</vertices><triangles>'
                     '<triangle v1="0" v2="1" v3="2" pid="5" p1="10" p2="11" p3="12"/>'
                     '<triangle v1="0" v2="3" v3="2" pid="5" p1="20" p2="21" p3="22"/>'
                     '</triangles></mesh></object>')
        repaired, report = repair_3mf(
            make_package(resources),
            ThreeMFRepairOptions(orient_triangle_winding=True))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        faces = root.findall(f".//{{{CORE}}}triangle")
        self.assertEqual(faces[1].get("v2"), "2")
        self.assertEqual(faces[1].get("v3"), "3")
        self.assertEqual(faces[1].get("p2"), "22")
        self.assertEqual(faces[1].get("p3"), "21")
        self.assertEqual(report.after.object_reports[0].inconsistent_winding_edge_count, 0)
        self.assertIn("orient_triangle_winding", {change.code for change in report.changes})

    def test_skips_winding_repair_for_non_manifold_edge(self):
        resources = ('<object id="1"><mesh><vertices>'
                     '<vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/>'
                     '<vertex x="0" y="1" z="0"/><vertex x="0" y="-1" z="0"/>'
                     '<vertex x="0" y="0" z="1"/>'
                     '</vertices><triangles>'
                     '<triangle v1="0" v2="1" v3="2"/>'
                     '<triangle v1="1" v2="0" v3="3"/>'
                     '<triangle v1="0" v2="1" v3="4"/>'
                     '</triangles></mesh></object>')
        repaired, report = repair_3mf(
            make_package(resources),
            ThreeMFRepairOptions(orient_triangle_winding=True))
        self.assertFalse(report.changed)
        self.assertTrue(any(item.endswith("orientation_skipped_non_manifold_edges") for item in report.warnings))

    def test_preserves_triangle_property_attributes(self):
        faces = '<triangle v1="0" v2="1" v3="2" pid="9" p1="4" p2="5" p3="6"/>'
        repaired, _ = repair_3mf(make_package(object_with_faces(faces)))
        self.assertEqual(model_triangles(repaired)[0],
                         {"v1": "0", "v2": "1", "v3": "2", "pid": "9",
                          "p1": "4", "p2": "5", "p3": "6"})

    def test_preserves_all_vertices_and_property_indices(self):
        faces = '<triangle v1="0" v2="1" v3="2"/>'
        source = make_package(object_with_faces(faces))
        repaired, _ = repair_3mf(source)
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        vertices = root.findall(f".//{{{CORE}}}vertex")
        self.assertEqual(len(vertices), 4)

    def test_preserves_non_model_package_parts_byte_for_byte(self):
        extra = {"Metadata/custom.xml": b"<custom><x>preserve</x></custom>",
                 "3D/Textures/texture.png": b"not-a-real-image-but-preserved"}
        repaired, _ = repair_3mf(make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'), extra_parts=extra))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            for name, expected in extra.items():
                self.assertEqual(archive.read(name), expected)

    def test_preserves_build_items_and_component_relationships(self):
        resources = (object_with_faces('<triangle v1="0" v2="1" v3="2"/>')
                     .replace('</resources>', '') +
                     '<object id="2"><components><component objectid="1" '
                     'transform="1 0 0 0 1 0 0 0 1 4 0 0"/></components></object>')
        source = make_package(resources, '<item objectid="2"/>')
        repaired, report = repair_3mf(source)
        self.assertEqual(report.after.instance_count, 1)
        self.assertEqual(report.after.bounds_min_mm[0], 4.0)

    def test_preserves_model_metadata(self):
        repaired, _ = repair_3mf(make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>')))
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        metadata = root.find(f"{{{CORE}}}metadata")
        self.assertEqual(metadata.text, "Keep me")

    def test_does_not_mutate_input_bytes(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/><triangle v1="0" v2="0" v3="1"/>'))
        original = bytes(source)
        repair_3mf(source)
        self.assertEqual(source, original)

    def test_can_disable_degenerate_removal(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="0" v3="1"/>'))
        repaired, report = repair_3mf(
            source, ThreeMFRepairOptions(remove_degenerate_triangles=False))
        self.assertEqual(len(model_triangles(repaired)), 1)
        self.assertFalse(report.changed)

    def test_can_disable_duplicate_removal(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/><triangle v1="2" v2="1" v3="0"/>'))
        repaired, report = repair_3mf(
            source, ThreeMFRepairOptions(remove_duplicate_triangles=False))
        self.assertEqual(len(model_triangles(repaired)), 2)
        self.assertFalse(report.changed)

    def test_preview_reports_proposed_changes_without_returning_package(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="0" v3="1"/>'))
        original = bytes(source)
        report = preview_3mf_repair(source)
        self.assertTrue(report.changed)
        self.assertNotEqual(report.source_sha256, report.output_sha256)
        self.assertEqual(source, original)

    def test_object_allowlist_limits_repair_scope(self):
        first = object_with_faces('<triangle v1="0" v2="0" v3="1"/>')
        second = first.replace('id="1"', 'id="2"')
        source = make_package(first + second, '<item objectid="1"/><item objectid="2"/>')
        repaired, report = repair_3mf(
            source, ThreeMFRepairOptions(include_object_ids=("1",)))
        self.assertEqual(report.changes[0].object_id, "1")
        self.assertEqual(report.after.total_triangle_count, 1)

    def test_object_denylist_limits_repair_scope(self):
        first = object_with_faces('<triangle v1="0" v2="0" v3="1"/>')
        second = first.replace('id="1"', 'id="2"')
        source = make_package(first + second, '<item objectid="1"/><item objectid="2"/>')
        repaired, report = repair_3mf(
            source, ThreeMFRepairOptions(exclude_object_ids=("1",)))
        self.assertTrue(report.changed)
        self.assertEqual(report.changes[0].object_id, "2")
        self.assertEqual(report.after.total_triangle_count, 1)

    def test_object_cannot_be_both_included_and_excluded(self):
        with self.assertRaisesRegex(ValueError, "both included and excluded"):
            ThreeMFRepairOptions(include_object_ids=("1",), exclude_object_ids=("1",))

    def test_named_repair_profiles_are_deterministic(self):
        safe = get_3mf_repair_profile("safe-default")
        oriented = get_3mf_repair_profile("manifold-orientation")
        self.assertFalse(safe.options.orient_triangle_winding)
        self.assertTrue(oriented.options.orient_triangle_winding)
        self.assertEqual(safe.options.weld_tolerance_mm, 0.0)
        self.assertEqual(get_3mf_repair_profile("safe-default"), safe)

    def test_unknown_repair_profile_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown 3MF repair profile"):
            get_3mf_repair_profile("guess")

    def test_invalid_area_threshold_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "finite and non-negative"):
            ThreeMFRepairOptions(minimum_triangle_area_mm2=float("nan"))

    def test_validates_internal_relationship_targets(self):
        relationships = (f'<Relationships xmlns="{REL}">'
                         '<Relationship Id="texture" Type="urn:vendor:texture" '
                         'Target="Textures/texture.png"/></Relationships>')
        extra = {"3D/_rels/model.model.rels": relationships,
                 "3D/Textures/texture.png": b"texture-data"}
        repaired, report = repair_3mf(make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'), extra_parts=extra))
        self.assertFalse(report.changed)

    def test_rejects_missing_internal_relationship_target(self):
        relationships = (f'<Relationships xmlns="{REL}">'
                         '<Relationship Id="missing" Type="urn:vendor:missing" '
                         'Target="missing.bin"/></Relationships>')
        extra = {"3D/_rels/model.model.rels": relationships}
        with self.assertRaisesRegex(ValueError, "target is missing"):
            repair_3mf(make_package(object_with_faces(
                '<triangle v1="0" v2="1" v3="2"/>'), extra_parts=extra))

    def test_reports_package_manifests_and_preserves_other_part_crc(self):
        extra = {"Metadata/custom.xml": b"<custom>retained</custom>"}
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="0" v3="1"/>'), extra_parts=extra)
        repaired, report = repair_3mf(source)
        before = {part.name: part for part in report.package_manifest_before}
        after = {part.name: part for part in report.package_manifest_after}
        self.assertEqual(before.keys(), after.keys())
        self.assertEqual(before["Metadata/custom.xml"].crc32,
                         after["Metadata/custom.xml"].crc32)
        self.assertEqual(before["Metadata/custom.xml"].uncompressed_size,
                         after["Metadata/custom.xml"].uncompressed_size)
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            self.assertIsNone(archive.testzip())

    def test_rejects_excessive_package_compression_ratio(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'),
            extra_parts={"3D/large.txt": b"0" * (2 * 1024 * 1024)})
        with self.assertRaisesRegex(ValueError, "compression ratio"):
            repair_3mf(source)

    def test_invalid_input_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "bytes"):
            repair_3mf("not bytes")

    def test_rejects_dtd_and_entity_declarations(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'))
        stream = BytesIO()
        with zipfile.ZipFile(BytesIO(source)) as original:
            with zipfile.ZipFile(stream, "w") as rewritten:
                for info in original.infolist():
                    payload = original.read(info.filename)
                    if info.filename == "3D/model.model":
                        payload = b'<!DOCTYPE model [<!ENTITY test "value">]>\n' + payload
                    rewritten.writestr(info, payload)
        with self.assertRaisesRegex(ValueError, "DTD and entity declarations"):
            repair_3mf(stream.getvalue())

    def test_invalid_zip_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "valid 3MF ZIP"):
            repair_3mf(b"not a zip")

    def test_repair_warnings_have_stable_structured_codes(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'))
        _, report = repair_3mf(source)
        self.assertEqual(len(report.warning_details), len(report.warnings))
        self.assertTrue(all(item.code for item in report.warning_details))
        self.assertTrue(all(item.message in report.warnings for item in report.warning_details))

    def test_reports_hashes_and_remaining_manual_review(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="1" v3="2"/>'))
        repaired, report = repair_3mf(source)
        self.assertEqual(len(report.source_sha256), 64)
        self.assertEqual(len(report.output_sha256), 64)
        self.assertTrue(report.requires_manual_review)
        self.assertTrue(report.warnings)

    def test_builds_reproducible_qa_bundle_with_checksums(self):
        source = make_package(object_with_faces(
            '<triangle v1="0" v2="0" v3="1"/>'))
        bundle = build_3mf_qa_bundle(source)
        with zipfile.ZipFile(BytesIO(bundle)) as archive:
            names = set(archive.namelist())
            self.assertEqual(names, {
                "original.3mf", "repaired.3mf", "repair-report.json",
                "package-manifest.json", "checksums.sha256",
            })
            self.assertEqual(archive.read("original.3mf"), source)
            report = json.loads(archive.read("repair-report.json"))
            self.assertTrue(report["changed"])
            checksums = archive.read("checksums.sha256").decode("ascii")
            self.assertIn(report["source_sha256"], checksums)
            self.assertIn(report["output_sha256"], checksums)

    def test_file_repair_writes_separate_destination(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.3mf"
            target = Path(directory) / "fixed" / "result.3mf"
            source.write_bytes(make_package(object_with_faces(
                '<triangle v1="0" v2="0" v3="1"/>')))
            report = repair_3mf_file(source, target)
            self.assertTrue(target.exists())
            self.assertEqual(report.after.total_triangle_count, 0)
            self.assertTrue(source.exists())

    def test_preserves_object_metadata_and_build_item_order(self):
        first = ('<object id="1" name="first" type="model" partnumber="PN-01">'
                 '<mesh><vertices><vertex x="0" y="0" z="0"/>'
                 '<vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/>'
                 '</vertices><triangles><triangle v1="0" v2="1" v3="2"/>'
                 '</triangles></mesh></object>')
        second = object_with_faces('<triangle v1="0" v2="1" v3="2"/>').replace(
            'id="1"', 'id="2"')
        source = make_package(first + second, '<item objectid="2"/><item objectid="1"/>')
        repaired, _ = repair_3mf(source)
        with zipfile.ZipFile(BytesIO(repaired)) as archive:
            root = ET.fromstring(archive.read("3D/model.model"))
        objects = root.findall(f".//{{{CORE}}}object")
        first_after = next(item for item in objects if item.get("id") == "1")
        build = root.find(f"{{{CORE}}}build")
        self.assertEqual(first_after.get("name"), "first")
        self.assertEqual(first_after.get("type"), "model")
        self.assertEqual(first_after.get("partnumber"), "PN-01")
        self.assertEqual([item.get("objectid") for item in build], ["2", "1"])

    def test_atomic_file_repair_preserves_existing_destination_on_replace_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.3mf"
            target = Path(directory) / "target.3mf"
            source.write_bytes(make_package(object_with_faces(
                '<triangle v1="0" v2="0" v3="1"/>')))
            target.write_bytes(b"existing-destination")
            with patch("hx3d_print_toolkit.threemf_repair.os.replace",
                       side_effect=OSError("simulated interruption")):
                with self.assertRaisesRegex(ValueError, "Unable to repair"):
                    repair_3mf_file(source, target)
            self.assertEqual(target.read_bytes(), b"existing-destination")
            self.assertEqual(list(Path(directory).glob(".target.3mf.*.tmp")), [])

    def test_file_repair_refuses_source_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.3mf"
            source.write_bytes(make_package(object_with_faces(
                '<triangle v1="0" v2="1" v3="2"/>')))
            with self.assertRaisesRegex(ValueError, "different files"):
                repair_3mf_file(source, source)


if __name__ == "__main__":
    unittest.main()
