from io import BytesIO
import tempfile
import unittest
from pathlib import Path
import zipfile

from hx3d_print_toolkit import analyze_3mf, analyze_3mf_file


CORE_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_REL = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
MODEL_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"


def make_3mf(model_xml=None, model_part="3D/3dmodel.model"):
    if model_xml is None:
        model_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<model xmlns="{CORE_NS}" unit="millimeter">
  <metadata name="Title">Test tetrahedron</metadata>
  <resources>
    <basematerials id="2">
      <base name="PLA Black" displaycolor="#000000"/>
      <base name="PLA White" displaycolor="#FFFFFF"/>
    </basematerials>
    <object id="1" name="Tetrahedron" type="model">
      <mesh>
        <vertices>
          <vertex x="0" y="0" z="0"/>
          <vertex x="1" y="0" z="0"/>
          <vertex x="0" y="1" z="0"/>
          <vertex x="0" y="0" z="1"/>
        </vertices>
        <triangles>
          <triangle v1="0" v2="1" v3="2"/>
          <triangle v1="0" v2="2" v3="3"/>
          <triangle v1="0" v2="3" v3="1"/>
          <triangle v1="1" v2="2" v3="3"/>
        </triangles>
      </mesh>
    </object>
  </resources>
  <build>
    <item objectid="1"/>
  </build>
</model>""".encode("utf-8")

    relationships = f"""<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="{REL_NS}">
  <Relationship Id="rel0" Type="{MODEL_REL}" Target="/{model_part}"/>
</Relationships>""".encode("utf-8")

    content_types = f"""<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="{CONTENT_TYPES_NS}">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="model" ContentType="{MODEL_TYPE}"/>
  <Override PartName="/{model_part}" ContentType="{MODEL_TYPE}"/>
</Types>""".encode("utf-8")

    stream = BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", relationships)
        archive.writestr(model_part, model_xml)
    return stream.getvalue()


def default_model_xml():
    with zipfile.ZipFile(BytesIO(make_3mf()), "r") as archive:
        return archive.read("3D/3dmodel.model")


class TestThreeMFAnalysis(unittest.TestCase):

    def test_inspects_core_model_and_material_resources(self):
        result = analyze_3mf(make_3mf())

        self.assertEqual(result.model_part_name, "3D/3dmodel.model")
        self.assertEqual(result.unit, "millimeter")
        self.assertEqual(result.object_count, 1)
        self.assertEqual(result.mesh_object_count, 1)
        self.assertEqual(result.component_object_count, 0)
        self.assertEqual(result.build_item_count, 1)
        self.assertEqual(result.vertex_count, 4)
        self.assertEqual(result.triangle_count, 4)
        self.assertEqual(result.base_material_group_count, 1)
        self.assertEqual(result.base_material_count, 2)
        self.assertEqual(result.metadata, (("Title", "Test tetrahedron"),))
        self.assertEqual(result.objects[0].name, "Tetrahedron")

    def test_supports_alternate_model_part_target(self):
        part = "Models/custom.model"
        result = analyze_3mf(make_3mf(model_part=part))
        self.assertEqual(result.model_part_name, part)

    def test_uses_default_millimeter_unit(self):
        model = default_model_xml().decode("utf-8").replace(
            ' unit="millimeter"', ""
        ).encode("utf-8")
        result = analyze_3mf(make_3mf(model_xml=model))
        self.assertEqual(result.unit, "millimeter")

    def test_reports_component_references(self):
        model = f"""<model xmlns="{CORE_NS}">
  <resources>
    <object id="1" name="Part">
      <mesh>
        <vertices>
          <vertex x="0" y="0" z="0"/>
          <vertex x="1" y="0" z="0"/>
          <vertex x="0" y="1" z="0"/>
        </vertices>
        <triangles><triangle v1="0" v2="1" v3="2"/></triangles>
      </mesh>
    </object>
    <object id="2" name="Assembly">
      <components><component objectid="1"/></components>
    </object>
  </resources>
  <build><item objectid="2"/></build>
</model>""".encode("utf-8")
        result = analyze_3mf(make_3mf(model_xml=model))

        self.assertEqual(result.mesh_object_count, 1)
        self.assertEqual(result.component_object_count, 1)
        self.assertEqual(result.component_reference_count, 1)
        self.assertEqual(result.build_item_count, 1)

    def test_rejects_invalid_zip(self):
        with self.assertRaisesRegex(ValueError, "valid 3MF ZIP"):
            analyze_3mf(b"not a zip file")

    def test_rejects_invalid_triangle_index(self):
        model = default_model_xml().decode("utf-8").replace(
            'v1="0" v2="1" v3="2"',
            'v1="0" v2="1" v3="99"',
            1,
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "outside the vertex list"):
            analyze_3mf(make_3mf(model_xml=model))

    def test_rejects_unknown_build_item_object(self):
        model = default_model_xml().decode("utf-8").replace(
            '<item objectid="1"/>', '<item objectid="99"/>'
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "unknown object ID"):
            analyze_3mf(make_3mf(model_xml=model))

    def test_rejects_invalid_model_unit(self):
        model = default_model_xml().decode("utf-8").replace(
            'unit="millimeter"', 'unit="parsec"'
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "Unsupported 3MF model unit"):
            analyze_3mf(make_3mf(model_xml=model))

    def test_rejects_non_finite_vertex(self):
        model = default_model_xml().decode("utf-8").replace(
            'x="1" y="0" z="0"', 'x="nan" y="0" z="0"'
        ).encode("utf-8")
        with self.assertRaisesRegex(ValueError, "Non-finite coordinate"):
            analyze_3mf(make_3mf(model_xml=model))

    def test_reads_3mf_file_from_disk(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.3mf"
            path.write_bytes(make_3mf())
            result = analyze_3mf_file(path)
        self.assertEqual(result.triangle_count, 4)

    def test_returns_json_friendly_report(self):
        report = analyze_3mf(make_3mf()).to_dict()
        self.assertEqual(report["unit"], "millimeter")
        self.assertEqual(report["metadata"]["Title"], "Test tetrahedron")
        self.assertEqual(report["objects"][0]["triangle_count"], 4)


if __name__ == "__main__":
    unittest.main()
