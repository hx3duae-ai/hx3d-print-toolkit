"""Metadata-preserving, conservative 3MF mesh repair.

This conservative 3MF repair stage supports core XYZ-only vertex welding and
property-preserving face winding correction. Unknown vertex or triangle
extension semantics are retained or rejected rather than discarded. Package
parts other than the selected model XML retain their uncompressed content.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
from io import BytesIO
import json
import math
import os
import posixpath
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from urllib.parse import unquote, urlsplit

from .threemf import (
    CORE_NS, REL_NS, MAX_MODEL_XML_BYTES, MAX_RELATIONSHIPS_BYTES, MAX_PACKAGE_BYTES, MAX_PACKAGE_ENTRIES,
    _find_model_part, _read_required_part, _tag, _validate_content_types,
)
from .threemf_geometry import ThreeMFGeometryReport, analyze_3mf_geometry


@dataclass(frozen=True)
class ThreeMFRepairOptions:
    remove_degenerate_triangles: bool = True
    remove_duplicate_triangles: bool = True
    orient_triangle_winding: bool = False
    weld_tolerance_mm: float = 0.0
    minimum_triangle_area_mm2: float = 1e-15
    include_object_ids: tuple[str, ...] | None = None
    exclude_object_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not all(isinstance(value, bool) for value in (
            self.remove_degenerate_triangles, self.remove_duplicate_triangles,
            self.orient_triangle_winding,
        )):
            raise ValueError("repair toggles must be boolean.")
        for label, values in (("include_object_ids", self.include_object_ids),
                              ("exclude_object_ids", self.exclude_object_ids)):
            if values is None and label == "include_object_ids":
                continue
            if not isinstance(values, tuple) or any(not isinstance(value, str) or not value for value in values):
                raise ValueError(f"{label} must be a tuple of non-empty object IDs.")
            if len(values) != len(set(values)):
                raise ValueError(f"{label} must not contain duplicate object IDs.")
        if self.include_object_ids is not None and set(self.include_object_ids) & set(self.exclude_object_ids):
            raise ValueError("an object ID cannot be both included and excluded.")
        if isinstance(self.minimum_triangle_area_mm2, bool):
            raise ValueError("minimum_triangle_area_mm2 must be finite and non-negative.")
        try:
            value = float(self.minimum_triangle_area_mm2)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("minimum_triangle_area_mm2 must be finite and non-negative.") from None
        if not math.isfinite(value) or value < 0:
            raise ValueError("minimum_triangle_area_mm2 must be finite and non-negative.")
        object.__setattr__(self, "minimum_triangle_area_mm2", value)
        try:
            weld_tolerance = float(self.weld_tolerance_mm)
        except (TypeError, ValueError, OverflowError):
            raise ValueError("weld_tolerance_mm must be finite and non-negative.") from None
        if isinstance(self.weld_tolerance_mm, bool) or not math.isfinite(weld_tolerance) or weld_tolerance < 0:
            raise ValueError("weld_tolerance_mm must be finite and non-negative.")
        object.__setattr__(self, "weld_tolerance_mm", weld_tolerance)


@dataclass(frozen=True)
class ThreeMFRepairProfile:
    profile_id: str
    options: ThreeMFRepairOptions
    description: str

    def __post_init__(self) -> None:
        if not self.profile_id or not isinstance(self.options, ThreeMFRepairOptions):
            raise ValueError("A repair profile requires an ID and valid repair options.")


def get_3mf_repair_profile(profile_id: str = "safe-default") -> ThreeMFRepairProfile:
    """Return a deterministic built-in 3MF repair policy by stable ID."""
    if profile_id == "safe-default":
        return ThreeMFRepairProfile(
            "safe-default",
            ThreeMFRepairOptions(
                remove_degenerate_triangles=True,
                remove_duplicate_triangles=True,
                orient_triangle_winding=False,
                weld_tolerance_mm=0.0,
                minimum_triangle_area_mm2=1e-15,
            ),
            "Remove only degenerate and exact duplicate faces; do not weld or reorient.",
        )
    if profile_id == "manifold-orientation":
        return ThreeMFRepairProfile(
            "manifold-orientation",
            ThreeMFRepairOptions(
                remove_degenerate_triangles=True,
                remove_duplicate_triangles=True,
                orient_triangle_winding=True,
                weld_tolerance_mm=0.0,
                minimum_triangle_area_mm2=1e-15,
            ),
            "Safe cleanup plus winding correction on proven manifold components.",
        )
    raise ValueError(f"Unknown 3MF repair profile: {profile_id}")


@dataclass(frozen=True)
class ThreeMFRepairChange:
    object_id: str
    code: str
    count: int
    detail: str


@dataclass(frozen=True)
class ThreeMFPackagePart:
    name: str
    uncompressed_size: int
    compressed_size: int
    crc32: int
    compression_method: int


@dataclass(frozen=True)
class ThreeMFRepairWarning:
    code: str
    object_id: str | None
    message: str


@dataclass(frozen=True)
class ThreeMFRepairReport:
    before: ThreeMFGeometryReport
    after: ThreeMFGeometryReport
    changes: tuple[ThreeMFRepairChange, ...]
    package_manifest_before: tuple[ThreeMFPackagePart, ...]
    package_manifest_after: tuple[ThreeMFPackagePart, ...]
    source_sha256: str
    output_sha256: str
    changed: bool
    requires_manual_review: bool
    warnings: tuple[str, ...]
    warning_details: tuple[ThreeMFRepairWarning, ...]


_MAX_TOTAL_UNCOMPRESSED_BYTES = 512 * 1024 * 1024
_MAX_SINGLE_PART_BYTES = 256 * 1024 * 1024
_MAX_COMPRESSION_RATIO = 250.0


def _validate_relationship_targets(archive):
    names = set(archive.namelist())
    for relationship_part in (name for name in names if name.endswith(".rels")):
        try:
            root = ET.fromstring(_read_required_part(archive, relationship_part, max_bytes=MAX_RELATIONSHIPS_BYTES))
        except ET.ParseError:
            raise ValueError(f"Invalid package relationships XML: {relationship_part}") from None
        if root.tag != f"{{{REL_NS}}}Relationships":
            raise ValueError(f"Unexpected package relationships root: {relationship_part}")
        if relationship_part == "_rels/.rels":
            source_directory = ""
        else:
            marker = "/_rels/"
            if marker not in relationship_part:
                raise ValueError(f"Invalid package relationships part name: {relationship_part}")
            directory, leaf = relationship_part.split(marker, 1)
            if not leaf.endswith(".rels"):
                raise ValueError(f"Invalid package relationships part name: {relationship_part}")
            source_directory = posixpath.dirname(posixpath.join(directory, leaf[:-5]))
        relationship_ids = set()
        for relationship in root.findall(f"{{{REL_NS}}}Relationship"):
            relationship_id = relationship.get("Id", "")
            target = relationship.get("Target", "")
            if not relationship_id or relationship_id in relationship_ids or not target:
                raise ValueError(f"Invalid relationship entry in {relationship_part}")
            relationship_ids.add(relationship_id)
            if relationship.get("TargetMode") == "External":
                continue
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc:
                raise ValueError(f"Internal relationship uses an external URI: {relationship_part}")
            target_path = unquote(parsed.path).replace("\\", "/")
            resolved = posixpath.normpath(
                target_path.lstrip("/") if target_path.startswith("/")
                else posixpath.join(source_directory, target_path)
            )
            if resolved in ("", ".", "..") or resolved.startswith("../") or resolved not in names:
                raise ValueError(f"Package relationship target is missing or escapes the package: {target}")


def _reject_unsafe_model_declarations(data):
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as archive:
            model_part = _find_model_part(archive)
            model_xml = _read_required_part(archive, model_part, max_bytes=MAX_MODEL_XML_BYTES)
    except zipfile.BadZipFile:
        raise ValueError("Input is not a valid 3MF ZIP package.") from None
    if b"<!DOCTYPE" in model_xml.upper() or b"<!ENTITY" in model_xml.upper():
        raise ValueError("DTD and entity declarations are not supported for safe 3MF repair.")


def _package_manifest(data):
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if any(name.startswith("/") or "\\" in name or ".." in name.split("/") for name in names):
                raise ValueError("3MF package contains an unsafe part path.")
            if len(entries) > MAX_PACKAGE_ENTRIES:
                raise ValueError("3MF package contains too many entries.")
            if len(names) != len(set(names)):
                raise ValueError("3MF package contains duplicate part names.")
            total_size = sum(entry.file_size for entry in entries)
            if total_size > _MAX_TOTAL_UNCOMPRESSED_BYTES:
                raise ValueError("3MF package expands beyond the safe uncompressed-size limit.")
            manifest = []
            for entry in entries:
                if entry.file_size > _MAX_SINGLE_PART_BYTES:
                    raise ValueError(f"3MF package part is too large: {entry.filename}")
                ratio = entry.file_size / max(entry.compress_size, 1)
                if entry.file_size > 1024 * 1024 and ratio > _MAX_COMPRESSION_RATIO:
                    raise ValueError(f"3MF package part has an unsafe compression ratio: {entry.filename}")
                manifest.append(ThreeMFPackagePart(
                    entry.filename, entry.file_size, entry.compress_size,
                    entry.CRC, entry.compress_type,
                ))
            return tuple(manifest)
    except zipfile.BadZipFile:
        raise ValueError("Input is not a valid 3MF ZIP package.") from None


def _verify_written_package(data, expected_model_part, before_manifest):
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as archive:
            corrupt = archive.testzip()
            if corrupt is not None:
                raise ValueError(f"Repaired 3MF package failed CRC verification: {corrupt}")
            model_part = _find_model_part(archive)
            _validate_relationship_targets(archive)
            if model_part != expected_model_part:
                raise ValueError("Repaired 3MF package changed its model relationship target.")
            _validate_content_types(archive, model_part)
        after_manifest = _package_manifest(data)
    except zipfile.BadZipFile:
        raise ValueError("Repaired 3MF package is not a valid ZIP archive.") from None
    before_by_name = {item.name: item for item in before_manifest}
    after_by_name = {item.name: item for item in after_manifest}
    if before_by_name.keys() != after_by_name.keys():
        raise ValueError("Repaired 3MF package changed its package-part manifest.")
    for name, before_part in before_by_name.items():
        if name != expected_model_part:
            after_part = after_by_name[name]
            if (before_part.uncompressed_size, before_part.crc32, before_part.compression_method) != (
                after_part.uncompressed_size, after_part.crc32, after_part.compression_method
            ):
                raise ValueError(f"Repaired 3MF package unexpectedly changed part content: {name}")
    return after_manifest


def _triangle_area_mm(vertices, triangle, scale):
    points = [
        tuple(float(vertices[int(triangle.get(axis, ""))].get(coord, "")) * scale
              for coord in ("x", "y", "z"))
        for axis in ("v1", "v2", "v3")
    ]
    ab = tuple(points[1][i] - points[0][i] for i in range(3))
    ac = tuple(points[2][i] - points[0][i] for i in range(3))
    cross = (
        ab[1] * ac[2] - ab[2] * ac[1],
        ab[2] * ac[0] - ab[0] * ac[2],
        ab[0] * ac[1] - ab[1] * ac[0],
    )
    return 0.5 * math.sqrt(sum(value * value for value in cross))


def _duplicate_key(triangle):
    """Canonicalize a face while retaining material and extension semantics."""
    if len(triangle):
        return None
    try:
        vertices = [int(triangle.attrib[f"v{i}"]) for i in (1, 2, 3)]
    except (KeyError, ValueError):
        return None
    pid = triangle.get("pid")
    properties = []
    for corner, vertex in enumerate(vertices, 1):
        prop = triangle.get(f"p{corner}", "")
        properties.append((vertex, prop))
    extras = tuple(sorted((key, value) for key, value in triangle.attrib.items()
                          if key not in {"v1", "v2", "v3", "pid", "p1", "p2", "p3"}))
    return pid, tuple(sorted(properties)), extras


def _weld_core_vertices(vertices_node, triangles, scale, tolerance_mm):
    """Weld XYZ-only vertices; reject unknown per-vertex semantics rather than losing them."""
    if tolerance_mm <= 0:
        return 0
    vertex_nodes = vertices_node.findall(_tag("vertex"))
    if len(vertex_nodes) != len(vertices_node):
        raise ValueError("Vertex welding is unsafe when the vertex table contains extension children.")
    points = []
    for vertex in vertex_nodes:
        if set(vertex.attrib) != {"x", "y", "z"} or len(vertex):
            raise ValueError("Vertex welding supports only core XYZ vertices; extension properties are not remapped.")
        point = tuple(float(vertex.get(axis, "")) * scale for axis in ("x", "y", "z"))
        if not all(math.isfinite(value) for value in point):
            raise ValueError("Vertex coordinates exceed safe limits for welding.")
        points.append(point)
    buckets = {}
    kept_nodes = []
    kept_points = []
    remap = []
    tolerance_squared = tolerance_mm * tolerance_mm
    for point in points:
        try:
            cell = tuple(math.floor(value / tolerance_mm) for value in point)
        except (OverflowError, ValueError):
            raise ValueError("weld_tolerance_mm is too small for the model coordinate range.") from None
        match = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    for candidate in buckets.get((cell[0]+dx, cell[1]+dy, cell[2]+dz), ()):
                        distance_squared = sum((point[axis]-kept_points[candidate][axis])**2 for axis in range(3))
                        if distance_squared <= tolerance_squared:
                            match = candidate
                            break
                    if match is not None:
                        break
                if match is not None:
                    break
            if match is not None:
                break
        if match is None:
            match = len(kept_nodes)
            kept_nodes.append(vertex_nodes[len(remap)])
            kept_points.append(point)
            buckets.setdefault(cell, []).append(match)
        remap.append(match)
    welded_count = len(vertex_nodes) - len(kept_nodes)
    if not welded_count:
        return 0
    for triangle in triangles:
        for corner in (1, 2, 3):
            key = f"v{corner}"
            triangle.set(key, str(remap[int(triangle.get(key, ""))]))
    for child in list(vertices_node):
        vertices_node.remove(child)
    vertices_node.extend(kept_nodes)
    return welded_count


def _orient_triangles_preserving_properties(vertices, triangles):
    """Orient manifold face components consistently without losing corner properties."""
    edge_uses = {}
    faces = []
    for index, triangle in enumerate(triangles):
        if len(triangle) or any(
            key not in {"v1", "v2", "v3", "pid", "p1", "p2", "p3"}
            for key in triangle.attrib
        ):
            return 0, "orientation_skipped_extension_triangle"
        property_keys = {key for key in ("p1", "p2", "p3") if key in triangle.attrib}
        if property_keys and property_keys != {"p1", "p2", "p3"}:
            return 0, "orientation_skipped_incomplete_corner_properties"
        if ("pid" in triangle.attrib) != bool(property_keys):
            return 0, "orientation_skipped_incomplete_property_group"
        face = tuple(int(triangle.attrib[f"v{i}"]) for i in (1, 2, 3))
        faces.append(face)
        for a, b in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
            key = (min(a, b), max(a, b))
            edge_uses.setdefault(key, []).append((index, 1 if a < b else -1))
    if any(len(uses) > 2 for uses in edge_uses.values()):
        return 0, "orientation_skipped_non_manifold_edges"
    links = [[] for _ in faces]
    for uses in edge_uses.values():
        if len(uses) == 2:
            (left, left_direction), (right, right_direction) = uses
            must_flip = left_direction == right_direction
            links[left].append((right, must_flip))
            links[right].append((left, must_flip))
    flips = {}
    components = []
    for start in range(len(faces)):
        if start in flips:
            continue
        flips[start] = False
        component = []
        queue = [start]
        while queue:
            current = queue.pop()
            component.append(current)
            for neighbor, must_flip in links[current]:
                expected = flips[current] ^ must_flip
                if neighbor in flips:
                    if flips[neighbor] != expected:
                        return 0, "orientation_skipped_non_orientable_component"
                else:
                    flips[neighbor] = expected
                    queue.append(neighbor)
        components.append(component)
    for component in components:
        component_edges = {
            (min(a, b), max(a, b))
            for face_index in component
            for a, b in ((faces[face_index][0], faces[face_index][1]),
                         (faces[face_index][1], faces[face_index][2]),
                         (faces[face_index][2], faces[face_index][0]))
        }
        if component_edges and all(len(edge_uses[edge]) == 2 for edge in component_edges):
            signed_volume = 0.0
            for face_index in component:
                a, b, c = faces[face_index]
                if flips[face_index]:
                    b, c = c, b
                p, q, r = (vertices[item] for item in (a, b, c))
                signed_volume += (
                    p[0] * (q[1]*r[2]-q[2]*r[1])
                    + p[1] * (q[2]*r[0]-q[0]*r[2])
                    + p[2] * (q[0]*r[1]-q[1]*r[0])
                ) / 6.0
            if signed_volume < 0:
                for face_index in component:
                    flips[face_index] = not flips[face_index]
    flipped_count = 0
    for index, should_flip in flips.items():
        if not should_flip:
            continue
        triangle = triangles[index]
        # Reassign from the original indexed face to avoid depending on mutation order.
        triangle.set("v2", str(faces[index][2]))
        triangle.set("v3", str(faces[index][1]))
        if "p2" in triangle.attrib:
            old_p2, old_p3 = triangle.get("p2"), triangle.get("p3")
            triangle.set("p2", old_p3)
            triangle.set("p3", old_p2)
        flipped_count += 1
    return flipped_count, None


def _repair_model(root, scale, options):
    changes = []
    warnings = []
    resources = root.find(_tag("resources"))
    if resources is None:
        raise ValueError("3MF model must contain resources.")
    for obj in resources.findall(_tag("object")):
        mesh = obj.find(_tag("mesh"))
        if mesh is None:
            continue
        vertices_node = mesh.find(_tag("vertices"))
        triangles_node = mesh.find(_tag("triangles"))
        if vertices_node is None or triangles_node is None:
            raise ValueError(f"3MF mesh object {obj.get('id')} is incomplete.")
        vertices = vertices_node.findall(_tag("vertex"))
        triangles = triangles_node.findall(_tag("triangle"))
        object_id = obj.get("id", "")
        if options.include_object_ids is not None and object_id not in options.include_object_ids:
            continue
        if object_id in options.exclude_object_ids:
            continue
        welded_count = _weld_core_vertices(
            vertices_node, triangles, scale, options.weld_tolerance_mm
        )
        if welded_count:
            vertices = vertices_node.findall(_tag("vertex"))
        kept = []
        removed_triangles = []
        seen = {}
        degenerate_count = duplicate_count = 0
        for triangle in triangles:
            area = _triangle_area_mm(vertices, triangle, scale)
            try:
                indices = tuple(int(triangle.attrib[f"v{i}"]) for i in (1, 2, 3))
            except (KeyError, ValueError):
                raise ValueError(f"Invalid triangle indices in 3MF object {object_id}.") from None
            if any(index < 0 or index >= len(vertices) for index in indices):
                raise ValueError(f"Triangle index is outside the vertex list in 3MF object {object_id}.")
            has_extension_data = (len(triangle) > 0 or any(
                key not in {"v1", "v2", "v3", "pid", "p1", "p2", "p3"}
                for key in triangle.attrib
            ))
            is_degenerate = len(set(indices)) != 3 or area <= options.minimum_triangle_area_mm2
            if options.remove_degenerate_triangles and is_degenerate and not has_extension_data:
                degenerate_count += 1
                removed_triangles.append(triangle)
                continue
            if options.remove_degenerate_triangles and is_degenerate and has_extension_data:
                warnings.append(f"object:{object_id}:extension_triangle_not_modified")
            key = _duplicate_key(triangle)
            if options.remove_duplicate_triangles and key is not None and key in seen:
                duplicate_count += 1
                removed_triangles.append(triangle)
                continue
            if key is not None:
                seen[key] = True
            kept.append(triangle)
        if welded_count:
            changes.append(ThreeMFRepairChange(
                object_id, "weld_core_vertices", welded_count,
                "Merged XYZ-only vertices within the configured millimetre tolerance; unsupported vertex extensions are rejected.",
            ))
        flipped_count = 0
        if options.orient_triangle_winding:
            source_vertices = [
                tuple(float(vertex.get(axis, "")) for axis in ("x", "y", "z"))
                for vertex in vertices
            ]
            flipped_count, orientation_warning = _orient_triangles_preserving_properties(
                source_vertices, kept
            )
            if orientation_warning:
                warnings.append(f"object:{object_id}:{orientation_warning}")
            if flipped_count:
                changes.append(ThreeMFRepairChange(
                    object_id, "orient_triangle_winding", flipped_count,
                    "Corrected face winding across manifold components and oriented closed shells outward.",
                ))
        if degenerate_count:
            changes.append(ThreeMFRepairChange(
                object_id, "remove_degenerate_triangles", degenerate_count,
                "Removed zero-area or repeated-index triangles; vertex/property tables were not changed.",
            ))
        if duplicate_count:
            changes.append(ThreeMFRepairChange(
                object_id, "remove_duplicate_triangles", duplicate_count,
                "Removed exact duplicate faces with matching per-corner property assignments.",
            ))
        if removed_triangles:
            for triangle in removed_triangles:
                triangles_node.remove(triangle)
        if len(vertices) and not kept:
            warnings.append(f"object:{object_id}:mesh_has_no_triangles_after_repair")
    return tuple(changes), tuple(warnings)


def _structured_repair_warnings(warnings):
    details = []
    for message in warnings:
        parts = message.split(":", 2)
        if len(parts) == 3 and parts[0] == "object":
            object_id, code = parts[1], parts[2]
        else:
            object_id, code = None, parts[-1].strip().lower().replace(" ", "_")
        details.append(ThreeMFRepairWarning(code, object_id, message))
    return tuple(details)


def repair_3mf(data: bytes | bytearray | memoryview,
               options: ThreeMFRepairOptions | None = None
               ) -> tuple[bytes, ThreeMFRepairReport]:
    """Repair safe 3MF triangle defects and return a new package plus audit report.

    Per-vertex property tables, triangle property assignments, components,
    build items, transforms, metadata, and non-model package-part contents are retained.
    The source byte sequence is never modified.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("data must be bytes, bytearray, or memoryview.")
    source = bytes(data)
    if not source or len(source) > MAX_PACKAGE_BYTES:
        raise ValueError("3MF package is empty or exceeds the supported size limit.")
    opts = options or ThreeMFRepairOptions()
    if not isinstance(opts, ThreeMFRepairOptions):
        raise ValueError("options must be a ThreeMFRepairOptions instance.")
    manifest_before = _package_manifest(source)
    _reject_unsafe_model_declarations(source)
    before = analyze_3mf_geometry(source)
    try:
        with zipfile.ZipFile(BytesIO(source), "r") as archive:
            entries = archive.infolist()
            names = [entry.filename for entry in entries]
            if len(names) != len(set(names)):
                raise ValueError("3MF package contains duplicate part names.")
            model_part = _find_model_part(archive)
            _validate_content_types(archive, model_part)
            _validate_relationship_targets(archive)
            model_xml = _read_required_part(archive, model_part, max_bytes=MAX_MODEL_XML_BYTES)
            if b"<!DOCTYPE" in model_xml.upper() or b"<!ENTITY" in model_xml.upper():
                raise ValueError("DTD and entity declarations are not supported for safe 3MF repair.")
            root = ET.fromstring(model_xml)
            changes, repair_warnings = _repair_model(root, before.unit_to_mm, opts)
            ET.register_namespace("", CORE_NS)
            repaired_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
            output_stream = BytesIO()
            with zipfile.ZipFile(output_stream, "w") as output:
                output.comment = archive.comment
                for info in entries:
                    payload = repaired_xml if info.filename == model_part else archive.read(info)
                    output.writestr(info, payload)
            repaired = output_stream.getvalue()
    except zipfile.BadZipFile:
        raise ValueError("Input is not a valid 3MF ZIP package.") from None
    except (OSError, RuntimeError, NotImplementedError):
        raise ValueError("Unable to safely read every 3MF package part.") from None
    if len(repaired) > MAX_PACKAGE_BYTES:
        raise ValueError("Repaired 3MF package exceeds the supported size limit.")
    manifest_after = _verify_written_package(repaired, model_part, manifest_before)
    after = analyze_3mf_geometry(repaired)
    remaining = tuple(after.warnings)
    warnings = tuple(dict.fromkeys((*repair_warnings, *remaining)))
    report = ThreeMFRepairReport(
        before=before,
        after=after,
        changes=changes,
        package_manifest_before=manifest_before,
        package_manifest_after=manifest_after,
        source_sha256=sha256(source).hexdigest(),
        output_sha256=sha256(repaired).hexdigest(),
        changed=bool(changes),
        requires_manual_review=bool(warnings),
        warnings=warnings,
        warning_details=_structured_repair_warnings(warnings),
    )
    return repaired, report


def preview_3mf_repair(data: bytes | bytearray | memoryview,
                       options: ThreeMFRepairOptions | None = None
                       ) -> ThreeMFRepairReport:
    """Calculate proposed 3MF repair changes without returning or writing a package."""
    _, report = repair_3mf(data, options)
    return report


def build_3mf_qa_bundle(
    source: bytes | bytearray | memoryview,
    options: ThreeMFRepairOptions | None = None,
) -> bytes:
    """Create a reproducible ZIP bundle with original, repaired, report and hashes."""
    original = bytes(source)
    repaired, report = repair_3mf(original, options)
    report_json = json.dumps(asdict(report), sort_keys=True, indent=2).encode("utf-8")
    manifest_json = json.dumps({
        "before": [asdict(item) for item in report.package_manifest_before],
        "after": [asdict(item) for item in report.package_manifest_after],
    }, sort_keys=True, indent=2).encode("utf-8")
    checksums = (
        f"{sha256(original).hexdigest()}  original.3mf\n"
        f"{sha256(repaired).hexdigest()}  repaired.3mf\n"
        f"{sha256(report_json).hexdigest()}  repair-report.json\n"
        f"{sha256(manifest_json).hexdigest()}  package-manifest.json\n"
    ).encode("ascii")
    output = BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("original.3mf", original)
        archive.writestr("repaired.3mf", repaired)
        archive.writestr("repair-report.json", report_json)
        archive.writestr("package-manifest.json", manifest_json)
        archive.writestr("checksums.sha256", checksums)
    return output.getvalue()


def repair_3mf_file(source_path: str | Path, destination_path: str | Path,
                    options: ThreeMFRepairOptions | None = None
                    ) -> ThreeMFRepairReport:
    """Repair a 3MF file to a different path using an atomic destination replace."""
    source = Path(source_path)
    destination = Path(destination_path)
    try:
        if source.resolve() == destination.resolve():
            raise ValueError("Source and destination must be different files.")
        if source.stat().st_size > MAX_PACKAGE_BYTES:
            raise ValueError("3MF package exceeds the supported size limit.")
        original = source.read_bytes()
        repaired, report = repair_3mf(original, options)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb", prefix=f".{destination.name}.", suffix=".tmp",
                dir=destination.parent, delete=False,
            ) as temporary:
                temporary_name = temporary.name
                temporary.write(repaired)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary_name, destination)
        finally:
            if temporary_name and os.path.exists(temporary_name):
                os.unlink(temporary_name)
        return report
    except ValueError:
        raise
    except (OSError, TypeError):
        raise ValueError("Unable to repair the requested 3MF file.") from None
