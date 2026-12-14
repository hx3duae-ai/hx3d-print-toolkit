"""Advanced 3MF geometry, assembly transforms, and mesh-quality inspection.

The implementation covers core-spec mesh and component geometry. It does not
interpret extension-defined geometry, textures, slices, or manufacturing data.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from io import BytesIO
import math
import posixpath
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

from .threemf import (
    CORE_NS, MAX_MODEL_XML_BYTES, MAX_PACKAGE_BYTES, MAX_PACKAGE_ENTRIES,
    _find_model_part, _read_required_part, _tag, _validate_content_types,
)

_UNIT_TO_MM = {
    "micron": 0.001, "millimeter": 1.0, "centimeter": 10.0,
    "inch": 25.4, "foot": 304.8, "meter": 1000.0,
}
_IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True)
class ThreeMFObjectGeometry:
    object_id: str
    name: str | None
    vertex_count: int
    triangle_count: int
    used_vertex_count: int
    unused_vertex_count: int
    duplicate_vertex_count: int
    degenerate_triangle_count: int
    duplicate_face_count: int
    connected_triangle_components: int
    boundary_edge_count: int
    manifold_edge_count: int
    non_manifold_edge_count: int
    inconsistent_winding_edge_count: int
    surface_area_mm2: float
    signed_volume_mm3: float
    volume_mm3: float
    bounds_min_mm: tuple[float, float, float] | None
    bounds_max_mm: tuple[float, float, float] | None
    min_edge_mm: float | None
    max_edge_mm: float | None
    mean_edge_mm: float | None
    min_triangle_area_mm2: float | None
    max_triangle_area_mm2: float | None
    mean_triangle_area_mm2: float | None
    centroid_mm: tuple[float, float, float] | None
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class ThreeMFBuildInstance:
    build_index: int
    object_id: str
    component_depth: int
    bounds_min_mm: tuple[float, float, float] | None
    bounds_max_mm: tuple[float, float, float] | None
    surface_area_mm2: float
    signed_volume_mm3: float
    volume_mm3: float


@dataclass(frozen=True)
class ThreeMFGeometryReport:
    model_part_name: str
    unit: str
    unit_to_mm: float
    object_count: int
    mesh_object_count: int
    component_object_count: int
    build_item_count: int
    instance_count: int
    total_vertex_count: int
    total_triangle_count: int
    total_surface_area_mm2: float
    total_signed_volume_mm3: float
    total_volume_mm3: float
    bounds_min_mm: tuple[float, float, float] | None
    bounds_max_mm: tuple[float, float, float] | None
    dimensions_mm: tuple[float, float, float] | None
    object_reports: tuple[ThreeMFObjectGeometry, ...]
    build_instances: tuple[ThreeMFBuildInstance, ...]
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        def plain(value):
            if hasattr(value, "__dataclass_fields__"):
                return {key: plain(item) for key, item in value.__dict__.items()}
            if isinstance(value, tuple):
                return [plain(item) for item in value]
            return value
        return plain(self)


def _finite_number(raw: str, label: str) -> float:
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"3MF {label} must be a finite number.") from None
    if not math.isfinite(value):
        raise ValueError(f"3MF {label} must be a finite number.")
    return value


def _transform(raw: str | None) -> tuple[float, ...]:
    if raw is None or not raw.strip():
        return _IDENTITY
    values = raw.split()
    if len(values) != 12:
        raise ValueError("3MF transform must contain exactly 12 numbers.")
    result = tuple(_finite_number(item, "transform value") for item in values)
    return result


def _matrix(transform: tuple[float, ...], unit_scale: float = 1.0):
    a, b, c, d, e, f, g, h, i, j, k, l = transform
    return (
        (a, d, g, j * unit_scale),
        (b, e, h, k * unit_scale),
        (c, f, i, l * unit_scale),
        (0.0, 0.0, 0.0, 1.0),
    )


def _multiply(left, right):
    return tuple(tuple(sum(left[r][n] * right[n][c] for n in range(4)) for c in range(4)) for r in range(4))


def _apply(matrix, point, scale):
    x, y, z = point
    return (
        (matrix[0][0] * x + matrix[0][1] * y + matrix[0][2] * z + matrix[0][3]) * scale,
        (matrix[1][0] * x + matrix[1][1] * y + matrix[1][2] * z + matrix[1][3]) * scale,
        (matrix[2][0] * x + matrix[2][1] * y + matrix[2][2] * z + matrix[2][3]) * scale,
    )


def _bounds(points):
    if not points:
        return None, None
    return (
        tuple(min(p[axis] for p in points) for axis in range(3)),
        tuple(max(p[axis] for p in points) for axis in range(3)),
    )


def _triangle_area(a, b, c):
    ab = (b[0]-a[0], b[1]-a[1], b[2]-a[2])
    ac = (c[0]-a[0], c[1]-a[1], c[2]-a[2])
    cross = (
        ab[1]*ac[2]-ab[2]*ac[1],
        ab[2]*ac[0]-ab[0]*ac[2],
        ab[0]*ac[1]-ab[1]*ac[0],
    )
    return 0.5 * math.sqrt(sum(v*v for v in cross))


def _signed_tetra_volume(a, b, c):
    return (
        a[0] * (b[1]*c[2]-b[2]*c[1])
        + a[1] * (b[2]*c[0]-b[0]*c[2])
        + a[2] * (b[0]*c[1]-b[1]*c[0])
    ) / 6.0


def _object_geometry(obj, unit_scale):
    mesh = obj.find(_tag("mesh"))
    if mesh is None:
        return None
    vertices_node = mesh.find(_tag("vertices"))
    triangles_node = mesh.find(_tag("triangles"))
    if vertices_node is None or triangles_node is None:
        raise ValueError(f"3MF mesh object {obj.get('id')} is incomplete.")
    vertices = []
    for index, node in enumerate(vertices_node.findall(_tag("vertex"))):
        point = tuple(_finite_number(node.get(axis, ""), f"vertex {index} coordinate") for axis in ("x", "y", "z"))
        vertices.append(tuple(v * unit_scale for v in point))
    triangles = []
    for index, node in enumerate(triangles_node.findall(_tag("triangle"))):
        try:
            tri = tuple(int(node.attrib[key]) for key in ("v1", "v2", "v3"))
        except (KeyError, ValueError, OverflowError):
            raise ValueError(f"Invalid triangle indices in 3MF object {obj.get('id')}.") from None
        if any(v < 0 or v >= len(vertices) for v in tri):
            raise ValueError(f"Triangle index is outside the vertex list in 3MF object {obj.get('id')}.")
        triangles.append(tri)
    return vertices, triangles


def _mesh_report(object_id, name, vertices, triangles):
    warnings = []
    used = {v for tri in triangles for v in tri}
    duplicate_vertices = len(vertices) - len(set(vertices))
    edge_uses = defaultdict(list)
    areas, edge_lengths = [], []
    signed_volume = 0.0
    degenerate = 0
    duplicate_faces = len(triangles) - len({tuple(sorted(t)) for t in triangles})
    adjacency = [set() for _ in triangles]
    edge_to_triangles = defaultdict(list)
    for ti, tri in enumerate(triangles):
        a, b, c = (vertices[v] for v in tri)
        area = _triangle_area(a, b, c)
        areas.append(area)
        if area <= 1e-15 or len(set(tri)) < 3:
            degenerate += 1
        signed_volume += _signed_tetra_volume(a, b, c)
        for u, v in ((tri[0], tri[1]), (tri[1], tri[2]), (tri[2], tri[0])):
            length = math.dist(vertices[u], vertices[v])
            edge_lengths.append(length)
            key = (min(u, v), max(u, v))
            direction = 1 if u < v else -1
            edge_uses[key].append(direction)
            edge_to_triangles[key].append(ti)
    for attached in edge_to_triangles.values():
        for ti in attached:
            adjacency[ti].update(other for other in attached if other != ti)
    components = 0
    seen = set()
    for start in range(len(triangles)):
        if start in seen:
            continue
        components += 1
        queue = [start]
        seen.add(start)
        while queue:
            current = queue.pop()
            for neighbor in adjacency[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
    boundary = sum(1 for uses in edge_uses.values() if len(uses) == 1)
    nonmanifold = sum(1 for uses in edge_uses.values() if len(uses) > 2)
    inconsistent = sum(1 for uses in edge_uses.values() if len(uses) == 2 and uses[0] == uses[1])
    if degenerate:
        warnings.append("degenerate_triangles")
    if boundary:
        warnings.append("open_surface_boundary_edges")
    if nonmanifold:
        warnings.append("non_manifold_edges")
    if inconsistent:
        warnings.append("inconsistent_triangle_winding")
    if duplicate_vertices:
        warnings.append("duplicate_vertex_coordinates")
    if duplicate_faces:
        warnings.append("duplicate_faces")
    if len(used) < len(vertices):
        warnings.append("unused_vertices")
    if components > 1:
        warnings.append("disconnected_mesh_components")
    bounds_min, bounds_max = _bounds(vertices)
    volume = abs(signed_volume)
    centroid = None
    if vertices:
        centroid = tuple(sum(p[a] for p in vertices) / len(vertices) for a in range(3))
    return ThreeMFObjectGeometry(
        object_id=object_id, name=name, vertex_count=len(vertices),
        triangle_count=len(triangles), used_vertex_count=len(used),
        unused_vertex_count=len(vertices)-len(used), duplicate_vertex_count=duplicate_vertices,
        degenerate_triangle_count=degenerate, duplicate_face_count=duplicate_faces,
        connected_triangle_components=components, boundary_edge_count=boundary,
        manifold_edge_count=sum(1 for uses in edge_uses.values() if len(uses)==2 and len(uses)<=2),
        non_manifold_edge_count=nonmanifold,
        inconsistent_winding_edge_count=inconsistent,
        surface_area_mm2=sum(areas), signed_volume_mm3=signed_volume,
        volume_mm3=volume, bounds_min_mm=bounds_min, bounds_max_mm=bounds_max,
        min_edge_mm=min(edge_lengths) if edge_lengths else None,
        max_edge_mm=max(edge_lengths) if edge_lengths else None,
        mean_edge_mm=sum(edge_lengths)/len(edge_lengths) if edge_lengths else None,
        min_triangle_area_mm2=min(areas) if areas else None,
        max_triangle_area_mm2=max(areas) if areas else None,
        mean_triangle_area_mm2=sum(areas)/len(areas) if areas else None,
        centroid_mm=centroid, warnings=tuple(warnings),
    )


def _read_package(data: bytes):
    if len(data) > MAX_PACKAGE_BYTES:
        raise ValueError("3MF package is too large to inspect safely.")
    try:
        with zipfile.ZipFile(BytesIO(data), "r") as archive:
            entries = archive.infolist()
            if len(entries) > MAX_PACKAGE_ENTRIES:
                raise ValueError("3MF package contains too many entries.")
            names = [entry.filename for entry in entries]
            if len(set(names)) != len(names):
                raise ValueError("3MF package contains duplicate part names.")
            model_part = _find_model_part(archive)
            _validate_content_types(archive, model_part)
            model_xml = _read_required_part(archive, model_part, max_bytes=MAX_MODEL_XML_BYTES)
    except zipfile.BadZipFile:
        raise ValueError("Input is not a valid 3MF ZIP package.") from None
    try:
        root = ET.fromstring(model_xml)
    except ET.ParseError:
        raise ValueError("3MF model XML is invalid.") from None
    if root.tag != _tag("model"):
        raise ValueError("3MF model XML has an unexpected root element.")
    unit = root.get("unit", "millimeter")
    if unit not in _UNIT_TO_MM:
        raise ValueError(f"Unsupported 3MF model unit: {unit}")
    resources = root.find(_tag("resources"))
    build = root.find(_tag("build"))
    if resources is None or build is None:
        raise ValueError("3MF model must contain resources and build elements.")
    return model_part, unit, resources, build


def analyze_3mf_geometry(data: bytes | bytearray | memoryview) -> ThreeMFGeometryReport:
    """Analyze core 3MF mesh geometry, topology, units, and transformed build instances."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("data must be bytes, bytearray, or memoryview.")
    model_part, unit, resources, build = _read_package(bytes(data))
    scale = _UNIT_TO_MM[unit]
    objects = {}
    object_nodes = {}
    for obj in resources.findall(_tag("object")):
        oid = obj.get("id", "")
        if not oid or oid in objects:
            raise ValueError("3MF objects must have unique, non-empty IDs.")
        object_nodes[oid] = obj
        geometry = _object_geometry(obj, scale)
        if geometry is not None:
            objects[oid] = geometry
    reports = tuple(
        _mesh_report(oid, node.get("name"), *objects[oid])
        for oid, node in object_nodes.items() if oid in objects
    )
    all_points = []
    instances = []
    total_area = total_signed = total_volume = 0.0
    total_triangles = total_vertices = 0
    warnings = []
    for index, item in enumerate(build.findall(_tag("item"))):
        oid = item.get("objectid", "")
        if oid not in object_nodes:
            raise ValueError(f"3MF build item references unknown object ID: {oid}")
        root_matrix = _matrix(_transform(item.get("transform")), scale)
        instance_points = []
        instance_area = instance_signed = instance_volume = 0.0
        instance_triangles = 0
        deepest = 0
        active = set()

        def visit(current_id, parent_matrix, depth):
            nonlocal instance_area, instance_signed, instance_volume, instance_triangles, deepest
            if current_id in active:
                raise ValueError("3MF component graph contains a cycle.")
            node = object_nodes.get(current_id)
            if node is None:
                raise ValueError(f"3MF component references unknown object ID: {current_id}")
            active.add(current_id)
            deepest = max(deepest, depth)
            mesh_data = objects.get(current_id)
            if mesh_data is not None:
                verts, tris = mesh_data
                world = [_apply(parent_matrix, point, 1.0) for point in verts]
                instance_points.extend(world)
                mesh_signed_volume = 0.0
                for tri in tris:
                    a, b, c = (world[v] for v in tri)
                    instance_area += _triangle_area(a, b, c)
                    mesh_signed_volume += _signed_tetra_volume(a, b, c)
                instance_signed += mesh_signed_volume
                instance_volume += abs(mesh_signed_volume)
                instance_triangles += len(tris)
            components = node.find(_tag("components"))
            if components is not None:
                for component in components.findall(_tag("component")):
                    child_id = component.get("objectid", "")
                    if not child_id:
                        raise ValueError("3MF component has no object ID.")
                    child_matrix = _multiply(parent_matrix, _matrix(_transform(component.get("transform")), scale))
                    visit(child_id, child_matrix, depth + 1)
            active.remove(current_id)

        visit(oid, root_matrix, 0)
        lo, hi = _bounds(instance_points)
        volume = instance_volume
        instances.append(ThreeMFBuildInstance(
            build_index=index, object_id=oid, component_depth=deepest,
            bounds_min_mm=lo, bounds_max_mm=hi, surface_area_mm2=instance_area,
            signed_volume_mm3=instance_signed, volume_mm3=volume,
        ))
        all_points.extend(instance_points)
        total_area += instance_area
        total_signed += instance_signed
        total_volume += volume
        total_triangles += instance_triangles
        total_vertices += len(instance_points)
    lo, hi = _bounds(all_points)
    dimensions = tuple(hi[a]-lo[a] for a in range(3)) if lo and hi else None
    if not instances:
        warnings.append("no_build_items")
    for report in reports:
        warnings.extend(f"object:{report.object_id}:{warning}" for warning in report.warnings)
    numeric_values = [
        total_area, total_signed, total_volume,
        *(value for point in all_points for value in point),
    ]
    if any(not math.isfinite(value) for value in numeric_values):
        raise ValueError("Transformed 3MF geometry exceeds safe numeric limits.")
    if dimensions and any(not math.isfinite(v) for v in dimensions):
        raise ValueError("Transformed 3MF geometry exceeds safe numeric limits.")
    return ThreeMFGeometryReport(
        model_part_name=model_part, unit=unit, unit_to_mm=scale,
        object_count=len(object_nodes), mesh_object_count=len(objects),
        component_object_count=sum(1 for n in object_nodes.values() if n.find(_tag("components")) is not None),
        build_item_count=len(build.findall(_tag("item"))), instance_count=len(instances),
        total_vertex_count=total_vertices, total_triangle_count=total_triangles,
        total_surface_area_mm2=total_area, total_signed_volume_mm3=total_signed,
        total_volume_mm3=total_volume, bounds_min_mm=lo, bounds_max_mm=hi,
        dimensions_mm=dimensions, object_reports=reports,
        build_instances=tuple(instances), warnings=tuple(dict.fromkeys(warnings)),
    )


def analyze_3mf_geometry_file(path: str | Path) -> ThreeMFGeometryReport:
    """Analyze a 3MF file from disk with the same package size limit as in-memory input."""
    try:
        file_path = Path(path)
        if file_path.stat().st_size > MAX_PACKAGE_BYTES:
            raise ValueError("3MF package is too large to inspect safely.")
        data = file_path.read_bytes()
    except ValueError:
        raise
    except (OSError, TypeError):
        raise ValueError("Unable to read the requested 3MF file.") from None
    return analyze_3mf_geometry(data)


@dataclass(frozen=True)
class ThreeMFBuildVolumeFit:
    fits: bool
    model_dimensions_mm: tuple[float, float, float] | None
    usable_bed_dimensions_mm: tuple[float, float, float]
    clearance_mm: tuple[float, float, float] | None
    oversize_axes: tuple[str, ...]
    safety_margin_mm: float


def check_3mf_build_volume(
    report: ThreeMFGeometryReport,
    bed_width_mm: float,
    bed_depth_mm: float,
    bed_height_mm: float,
    *,
    safety_margin_mm: float = 0.0,
) -> ThreeMFBuildVolumeFit:
    """Check axis-aligned bounds against a usable printer volume.

    This does not rotate, nest, or reorient the model to search for a better fit.
    """
    dimensions = (bed_width_mm, bed_depth_mm, bed_height_mm)
    labels = ("width", "depth", "height")
    values = []
    for label, value in zip(labels, dimensions):
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            raise ValueError(f"{label} must be a finite positive number.") from None
        if not math.isfinite(number) or number <= 0:
            raise ValueError(f"{label} must be a finite positive number.")
        values.append(number)
    try:
        margin = float(safety_margin_mm)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("safety_margin_mm must be finite and non-negative.") from None
    if not math.isfinite(margin) or margin < 0:
        raise ValueError("safety_margin_mm must be finite and non-negative.")
    usable = tuple(value - 2 * margin for value in values)
    if any(value <= 0 for value in usable):
        raise ValueError("Safety margin leaves no usable printer volume.")
    if report.dimensions_mm is None:
        return ThreeMFBuildVolumeFit(False, None, usable, None, labels, margin)
    clearance = tuple(usable[i] - report.dimensions_mm[i] for i in range(3))
    oversize = tuple(labels[i] for i, value in enumerate(clearance) if value < 0)
    return ThreeMFBuildVolumeFit(
        fits=not oversize,
        model_dimensions_mm=report.dimensions_mm,
        usable_bed_dimensions_mm=usable,
        clearance_mm=clearance,
        oversize_axes=oversize,
        safety_margin_mm=margin,
    )


@dataclass(frozen=True)
class ThreeMFGeometryComparison:
    reference_dimensions_mm: tuple[float, float, float] | None
    candidate_dimensions_mm: tuple[float, float, float] | None
    dimension_delta_mm: tuple[float, float, float] | None
    reference_volume_mm3: float
    candidate_volume_mm3: float
    volume_delta_mm3: float
    volume_change_percent: float | None
    reference_surface_area_mm2: float
    candidate_surface_area_mm2: float
    surface_area_delta_mm2: float
    triangle_count_delta: int


def compare_3mf_geometry(
    reference: ThreeMFGeometryReport,
    candidate: ThreeMFGeometryReport,
) -> ThreeMFGeometryComparison:
    """Compare two already-analyzed 3MF reports in normalized millimetres."""
    if reference.dimensions_mm is None or candidate.dimensions_mm is None:
        dimension_delta = None
    else:
        dimension_delta = tuple(
            candidate.dimensions_mm[i] - reference.dimensions_mm[i]
            for i in range(3)
        )
    volume_delta = candidate.total_volume_mm3 - reference.total_volume_mm3
    volume_percent = (
        None if reference.total_volume_mm3 == 0
        else volume_delta / reference.total_volume_mm3 * 100.0
    )
    return ThreeMFGeometryComparison(
        reference_dimensions_mm=reference.dimensions_mm,
        candidate_dimensions_mm=candidate.dimensions_mm,
        dimension_delta_mm=dimension_delta,
        reference_volume_mm3=reference.total_volume_mm3,
        candidate_volume_mm3=candidate.total_volume_mm3,
        volume_delta_mm3=volume_delta,
        volume_change_percent=volume_percent,
        reference_surface_area_mm2=reference.total_surface_area_mm2,
        candidate_surface_area_mm2=candidate.total_surface_area_mm2,
        surface_area_delta_mm2=(
            candidate.total_surface_area_mm2 - reference.total_surface_area_mm2
        ),
        triangle_count_delta=candidate.total_triangle_count - reference.total_triangle_count,
    )


@dataclass(frozen=True)
class ThreeMFMeshQualitySummary:
    mesh_object_count: int
    total_vertices: int
    total_triangles: int
    total_degenerate_triangles: int
    total_duplicate_vertices: int
    total_duplicate_faces: int
    total_unused_vertices: int
    total_boundary_edges: int
    total_non_manifold_edges: int
    total_inconsistent_winding_edges: int
    objects_with_disconnected_components: int
    objects_with_warnings: int
    closed_manifold_object_count: int
    warning_counts: tuple[tuple[str, int], ...]


def summarize_3mf_mesh_quality(
    report: ThreeMFGeometryReport,
) -> ThreeMFMeshQualitySummary:
    """Aggregate topology and mesh-integrity findings without inventing a quality score."""
    counts = Counter(
        warning
        for item in report.object_reports
        for warning in item.warnings
    )
    return ThreeMFMeshQualitySummary(
        mesh_object_count=len(report.object_reports),
        total_vertices=sum(item.vertex_count for item in report.object_reports),
        total_triangles=sum(item.triangle_count for item in report.object_reports),
        total_degenerate_triangles=sum(item.degenerate_triangle_count for item in report.object_reports),
        total_duplicate_vertices=sum(item.duplicate_vertex_count for item in report.object_reports),
        total_duplicate_faces=sum(item.duplicate_face_count for item in report.object_reports),
        total_unused_vertices=sum(item.unused_vertex_count for item in report.object_reports),
        total_boundary_edges=sum(item.boundary_edge_count for item in report.object_reports),
        total_non_manifold_edges=sum(item.non_manifold_edge_count for item in report.object_reports),
        total_inconsistent_winding_edges=sum(item.inconsistent_winding_edge_count for item in report.object_reports),
        objects_with_disconnected_components=sum(item.connected_triangle_components > 1 for item in report.object_reports),
        objects_with_warnings=sum(bool(item.warnings) for item in report.object_reports),
        closed_manifold_object_count=sum(
            item.boundary_edge_count == 0
            and item.non_manifold_edge_count == 0
            and item.degenerate_triangle_count == 0
            for item in report.object_reports
        ),
        warning_counts=tuple(sorted(counts.items())),
    )
