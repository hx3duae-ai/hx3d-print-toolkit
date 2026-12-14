"""3MF package and core-model inspection without external dependencies."""

from dataclasses import dataclass
from io import BytesIO
import math
import posixpath
from pathlib import Path
import xml.etree.ElementTree as ET
from urllib.parse import unquote
import zipfile


CORE_NS = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
MODEL_RELATIONSHIP = "http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"
VALID_UNITS = {"micron", "millimeter", "centimeter", "inch", "foot", "meter"}
MAX_MODEL_XML_BYTES = 64 * 1024 * 1024
MAX_RELATIONSHIPS_BYTES = 1024 * 1024
MAX_CONTENT_TYPES_BYTES = 1024 * 1024
MAX_PACKAGE_BYTES = 256 * 1024 * 1024
MAX_PACKAGE_ENTRIES = 4096
CONTENT_TYPES_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
MODEL_CONTENT_TYPE = "application/vnd.ms-package.3dmanufacturing-3dmodel+xml"


def _tag(name: str) -> str:
    return f"{{{CORE_NS}}}{name}"


def _read_required_part(
    archive: zipfile.ZipFile,
    part_name: str,
    *,
    max_bytes: int,
) -> bytes:
    try:
        info = archive.getinfo(part_name)
    except KeyError:
        raise ValueError(f"3MF package is missing required part: {part_name}") from None

    if info.file_size > max_bytes:
        raise ValueError(f"3MF part is too large to inspect: {part_name}")

    try:
        with archive.open(info, "r") as part:
            data = part.read(max_bytes + 1)
    except (OSError, RuntimeError, zipfile.BadZipFile):
        raise ValueError(f"Unable to read 3MF package part: {part_name}") from None

    if len(data) > max_bytes:
        raise ValueError(f"3MF part is too large to inspect: {part_name}")
    return data


def _validate_content_types(
    archive: zipfile.ZipFile,
    model_part_name: str,
) -> None:
    content_types = _read_required_part(
        archive,
        "[Content_Types].xml",
        max_bytes=MAX_CONTENT_TYPES_BYTES,
    )
    try:
        root = ET.fromstring(content_types)
    except ET.ParseError:
        raise ValueError("3MF content types XML is invalid.") from None

    expected_part = "/" + model_part_name
    matching_types = [
        item.get("ContentType")
        for item in root.findall(f"{{{CONTENT_TYPES_NS}}}Override")
        if item.get("PartName") == expected_part
    ]
    if MODEL_CONTENT_TYPE not in matching_types:
        raise ValueError("3MF content types do not declare the model part correctly.")


def _find_model_part(archive: zipfile.ZipFile) -> str:
    relationships = _read_required_part(
        archive,
        "_rels/.rels",
        max_bytes=MAX_RELATIONSHIPS_BYTES,
    )
    try:
        root = ET.fromstring(relationships)
    except ET.ParseError:
        raise ValueError("3MF root relationships XML is invalid.") from None

    targets = [
        relationship.get("Target", "")
        for relationship in root.findall(f"{{{REL_NS}}}Relationship")
        if relationship.get("Type") == MODEL_RELATIONSHIP
    ]
    if len(targets) != 1 or not targets[0]:
        raise ValueError("3MF package must identify exactly one 3D model part.")

    target = unquote(targets[0]).replace("\\", "/")
    model_part = posixpath.normpath(target.lstrip("/"))
    if model_part in ("", ".", "..") or model_part.startswith("../"):
        raise ValueError("3MF model relationship contains an invalid target.")
    return model_part


@dataclass(frozen=True)
class ThreeMFObjectSummary:
    object_id: str
    name: str | None
    kind: str
    vertex_count: int
    triangle_count: int
    component_count: int


@dataclass(frozen=True)
class ThreeMFAnalysis:
    model_part_name: str
    unit: str
    object_count: int
    mesh_object_count: int
    component_object_count: int
    build_item_count: int
    vertex_count: int
    triangle_count: int
    component_reference_count: int
    base_material_group_count: int
    base_material_count: int
    metadata: tuple[tuple[str, str], ...]
    objects: tuple[ThreeMFObjectSummary, ...]
    package_file_count: int
    file_size_bytes: int
    required_extensions: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-friendly 3MF inspection report."""
        return {
            "model_part_name": self.model_part_name,
            "unit": self.unit,
            "object_count": self.object_count,
            "mesh_object_count": self.mesh_object_count,
            "component_object_count": self.component_object_count,
            "build_item_count": self.build_item_count,
            "vertex_count": self.vertex_count,
            "triangle_count": self.triangle_count,
            "component_reference_count": self.component_reference_count,
            "base_material_group_count": self.base_material_group_count,
            "base_material_count": self.base_material_count,
            "metadata": dict(self.metadata),
            "objects": [
                {
                    "object_id": item.object_id,
                    "name": item.name,
                    "kind": item.kind,
                    "vertex_count": item.vertex_count,
                    "triangle_count": item.triangle_count,
                    "component_count": item.component_count,
                }
                for item in self.objects
            ],
            "package_file_count": self.package_file_count,
            "file_size_bytes": self.file_size_bytes,
            "required_extensions": list(self.required_extensions),
        }


def _parse_model(model_xml: bytes, model_part_name: str, file_size: int, entry_count: int) -> ThreeMFAnalysis:
    try:
        root = ET.fromstring(model_xml)
    except ET.ParseError:
        raise ValueError("3MF model XML is invalid.") from None

    if root.tag != _tag("model"):
        raise ValueError("3MF model XML has an unexpected root element.")

    unit = root.get("unit", "millimeter")
    if unit not in VALID_UNITS:
        raise ValueError(f"Unsupported 3MF model unit: {unit}")

    resources = root.find(_tag("resources"))
    build = root.find(_tag("build"))
    if resources is None or build is None:
        raise ValueError("3MF model must contain resources and build elements.")

    object_elements = resources.findall(_tag("object"))
    object_ids: set[str] = set()
    summaries: list[ThreeMFObjectSummary] = []
    component_refs: list[str] = []

    mesh_object_count = 0
    component_object_count = 0
    total_vertices = 0
    total_triangles = 0
    total_component_refs = 0

    for index, obj in enumerate(object_elements):
        object_id = obj.get("id", "")
        if not object_id or object_id in object_ids:
            raise ValueError(f"3MF object at index {index} has a missing or duplicate ID.")
        object_ids.add(object_id)

        name = obj.get("name")
        mesh = obj.find(_tag("mesh"))
        components = obj.find(_tag("components"))
        vertex_count = 0
        triangle_count = 0
        component_count = 0
        kinds: list[str] = []

        if mesh is not None:
            kinds.append("mesh")
            mesh_object_count += 1
            vertices_element = mesh.find(_tag("vertices"))
            triangles_element = mesh.find(_tag("triangles"))
            if vertices_element is None or triangles_element is None:
                raise ValueError(f"3MF mesh object {object_id} is incomplete.")

            vertex_elements = vertices_element.findall(_tag("vertex"))
            vertex_count = len(vertex_elements)
            for vertex_index, vertex in enumerate(vertex_elements):
                for axis in ("x", "y", "z"):
                    try:
                        coordinate = float(vertex.attrib[axis])
                    except (KeyError, ValueError):
                        raise ValueError(
                            f"Invalid coordinate in object {object_id}, vertex {vertex_index}."
                        ) from None
                    if not math.isfinite(coordinate):
                        raise ValueError(
                            f"Non-finite coordinate in object {object_id}, vertex {vertex_index}."
                        )

            for triangle_index, triangle in enumerate(
                triangles_element.findall(_tag("triangle"))
            ):
                indices: list[int] = []
                for attribute in ("v1", "v2", "v3"):
                    try:
                        vertex_index = int(triangle.attrib[attribute])
                    except (KeyError, ValueError):
                        raise ValueError(
                            f"Invalid triangle index in object {object_id}, triangle {triangle_index}."
                        ) from None
                    if vertex_index < 0 or vertex_index >= vertex_count:
                        raise ValueError(
                            f"Triangle index is outside the vertex list in object {object_id}."
                        )
                    indices.append(vertex_index)
                triangle_count += 1

        if components is not None:
            kinds.append("components")
            component_object_count += 1
            component_elements = components.findall(_tag("component"))
            component_count = len(component_elements)
            total_component_refs += component_count
            for component in component_elements:
                reference = component.get("objectid", "")
                if not reference:
                    raise ValueError(f"Component in object {object_id} has no object ID.")
                component_refs.append(reference)

        if not kinds:
            kinds.append("empty")

        summaries.append(
            ThreeMFObjectSummary(
                object_id=object_id,
                name=name,
                kind="+".join(kinds),
                vertex_count=vertex_count,
                triangle_count=triangle_count,
                component_count=component_count,
            )
        )
        total_vertices += vertex_count
        total_triangles += triangle_count

    for reference in component_refs:
        if reference not in object_ids:
            raise ValueError(f"3MF component references unknown object ID: {reference}")

    build_items = build.findall(_tag("item"))
    for item in build_items:
        reference = item.get("objectid", "")
        if reference not in object_ids:
            raise ValueError(f"3MF build item references unknown object ID: {reference}")

    base_material_groups = resources.findall(_tag("basematerials"))
    base_material_count = sum(
        len(group.findall(_tag("base")))
        for group in base_material_groups
    )

    metadata = tuple(
        (element.get("name", ""), element.text or "")
        for element in root.findall(_tag("metadata"))
        if element.get("name")
    )
    required_extensions = tuple(
        root.get("requiredextensions", "").split()
    )

    return ThreeMFAnalysis(
        model_part_name=model_part_name,
        unit=unit,
        object_count=len(summaries),
        mesh_object_count=mesh_object_count,
        component_object_count=component_object_count,
        build_item_count=len(build_items),
        vertex_count=total_vertices,
        triangle_count=total_triangles,
        component_reference_count=total_component_refs,
        base_material_group_count=len(base_material_groups),
        base_material_count=base_material_count,
        metadata=metadata,
        objects=tuple(summaries),
        package_file_count=entry_count,
        file_size_bytes=file_size,
        required_extensions=required_extensions,
    )


def analyze_3mf(data: bytes | bytearray | memoryview) -> ThreeMFAnalysis:
    """Inspect the package structure and core mesh counts of in-memory 3MF data.

    This is a structural inspector, not a full 3MF renderer. It counts mesh
    resources and references but does not apply build/component transforms,
    resolve extension-defined geometry, or calculate world-space dimensions.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("data must be bytes, bytearray, or memoryview.")

    raw_data = bytes(data)
    if len(raw_data) > MAX_PACKAGE_BYTES:
        raise ValueError("3MF package is too large to inspect safely.")
    try:
        with zipfile.ZipFile(BytesIO(raw_data), "r") as archive:
            entries = archive.infolist()
            if len(entries) > MAX_PACKAGE_ENTRIES:
                raise ValueError("3MF package contains too many entries.")
            entry_names = [entry.filename for entry in entries]
            if len(set(entry_names)) != len(entry_names):
                raise ValueError("3MF package contains duplicate part names.")
            model_part_name = _find_model_part(archive)
            _validate_content_types(archive, model_part_name)
            model_xml = _read_required_part(
                archive,
                model_part_name,
                max_bytes=MAX_MODEL_XML_BYTES,
            )
            return _parse_model(
                model_xml,
                model_part_name,
                len(raw_data),
                len(entries),
            )
    except zipfile.BadZipFile:
        raise ValueError("Input is not a valid 3MF ZIP package.") from None


def analyze_3mf_file(path: str | Path) -> ThreeMFAnalysis:
    """Read and inspect a 3MF package from disk."""
    try:
        file_path = Path(path)
        file_size = file_path.stat().st_size
    except (OSError, TypeError, ValueError):
        raise ValueError("Unable to read the requested 3MF file.") from None

    if file_size > MAX_PACKAGE_BYTES:
        raise ValueError("3MF package is too large to inspect safely.")

    try:
        data = file_path.read_bytes()
    except (OSError, TypeError, ValueError):
        raise ValueError("Unable to read the requested 3MF file.") from None
    return analyze_3mf(data)
