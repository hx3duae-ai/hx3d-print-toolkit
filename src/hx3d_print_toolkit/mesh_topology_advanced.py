"""Advanced triangle-mesh topology diagnostics with a BVH broad phase."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


Point3 = tuple[float, float, float]
Face3 = tuple[int, int, int]
Box3 = tuple[Point3, Point3]


@dataclass(frozen=True)
class TriangleIntersectionReport:
    triangle_count: int
    candidate_pair_count: int
    intersection_pairs: tuple[tuple[int, int], ...]
    skipped_degenerate_triangles: tuple[int, ...]
    effective_tolerance: float


@dataclass(frozen=True)
class VertexLinkIssue:
    vertex_index: int
    kind: str
    incident_face_count: int
    link_component_count: int
    maximum_link_degree: int


@dataclass(frozen=True)
class VertexLinkReport:
    vertex_count: int
    bow_tie_vertices: tuple[int, ...]
    non_manifold_vertices: tuple[int, ...]
    issues: tuple[VertexLinkIssue, ...]


@dataclass
class _BVHNode:
    bounds: Box3
    left: "_BVHNode | None" = None
    right: "_BVHNode | None" = None
    triangle_indices: tuple[int, ...] = ()


def _vec_sub(a: Point3, b: Point3) -> Point3:
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def _cross(a: Point3, b: Point3) -> Point3:
    return (a[1]*b[2]-a[2]*b[1],
            a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])


def _dot(a: Point3, b: Point3) -> float:
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def _norm(a: Point3) -> float:
    return math.sqrt(_dot(a, a))


def _bounds(points: Sequence[Point3]) -> Box3:
    return (
        tuple(min(point[axis] for point in points) for axis in range(3)),
        tuple(max(point[axis] for point in points) for axis in range(3)),
    )


def _boxes_overlap(left: Box3, right: Box3, tolerance: float) -> bool:
    return all(
        left[1][axis] + tolerance >= right[0][axis]
        and right[1][axis] + tolerance >= left[0][axis]
        for axis in range(3)
    )


def _build_bvh(triangle_bounds: Sequence[Box3], indices: Sequence[int],
               leaf_size: int = 8) -> _BVHNode:
    all_points = [point for index in indices for point in triangle_bounds[index]]
    node_bounds = _bounds(all_points)
    if len(indices) <= leaf_size:
        return _BVHNode(node_bounds, triangle_indices=tuple(indices))
    centroids = {
        index: tuple((triangle_bounds[index][0][axis] + triangle_bounds[index][1][axis]) / 2
                     for axis in range(3))
        for index in indices
    }
    spreads = [
        max(centroids[index][axis] for index in indices)
        - min(centroids[index][axis] for index in indices)
        for axis in range(3)
    ]
    axis = max(range(3), key=lambda item: spreads[item])
    ordered = sorted(indices, key=lambda index: centroids[index][axis])
    middle = len(ordered) // 2
    return _BVHNode(
        node_bounds,
        left=_build_bvh(triangle_bounds, ordered[:middle], leaf_size),
        right=_build_bvh(triangle_bounds, ordered[middle:], leaf_size),
    )


def _query_bvh(node: _BVHNode | None, target: Box3, tolerance: float, found: list[int]) -> None:
    if node is None or not _boxes_overlap(node.bounds, target, tolerance):
        return
    if node.triangle_indices:
        found.extend(node.triangle_indices)
        return
    _query_bvh(node.left, target, tolerance, found)
    _query_bvh(node.right, target, tolerance, found)


def _triangle_is_degenerate(points: tuple[Point3, Point3, Point3], tolerance: float) -> bool:
    ab = _vec_sub(points[1], points[0])
    ac = _vec_sub(points[2], points[0])
    return _norm(_cross(ab, ac)) <= tolerance * tolerance


def _triangles_intersect(left: tuple[Point3, Point3, Point3],
                         right: tuple[Point3, Point3, Point3],
                         tolerance: float) -> bool:
    left_edges = (
        _vec_sub(left[1], left[0]), _vec_sub(left[2], left[1]),
        _vec_sub(left[0], left[2]),
    )
    right_edges = (
        _vec_sub(right[1], right[0]), _vec_sub(right[2], right[1]),
        _vec_sub(right[0], right[2]),
    )
    left_normal = _cross(left_edges[0], _vec_sub(left[2], left[0]))
    right_normal = _cross(right_edges[0], _vec_sub(right[2], right[0]))
    axes = [left_normal, right_normal]
    axes.extend(_cross(a, b) for a in left_edges for b in right_edges)
    left_normal_length = _norm(left_normal)
    right_normal_length = _norm(right_normal)
    normals_parallel = _norm(_cross(left_normal, right_normal)) <= (
        1e-9 * left_normal_length * right_normal_length
    )
    coplanar = normals_parallel and abs(
        _dot(left_normal, _vec_sub(right[0], left[0]))
    ) <= tolerance * left_normal_length
    if coplanar:
        axes.extend(_cross(left_normal, edge) for edge in left_edges)
        axes.extend(_cross(right_normal, edge) for edge in right_edges)
    for axis in axes:
        axis_length = _norm(axis)
        if axis_length <= 1e-30:
            continue
        left_projection = [_dot(point, axis) for point in left]
        right_projection = [_dot(point, axis) for point in right]
        margin = tolerance * axis_length
        if (max(left_projection) + margin < min(right_projection)
                or max(right_projection) + margin < min(left_projection)):
            return False
    return True


def find_self_intersections(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    *,
    tolerance: float | None = None,
    include_adjacent: bool = False,
) -> TriangleIntersectionReport:
    """Find intersecting non-adjacent triangle pairs using a BVH and SAT narrow phase.

    Contact counts as intersection. By default, pairs sharing any vertex index
    are excluded so ordinary manifold edge/vertex contacts are not reported.
    """
    if not isinstance(include_adjacent, bool):
        raise ValueError("include_adjacent must be boolean.")
    points: list[Point3] = []
    for point in vertices:
        if len(point) != 3:
            raise ValueError("Every vertex must have exactly three coordinates.")
        converted = tuple(float(value) for value in point)
        if not all(math.isfinite(value) for value in converted):
            raise ValueError("Vertex coordinates must be finite.")
        points.append(converted)
    faces: list[Face3] = []
    for face in triangles:
        if len(face) != 3 or any(isinstance(index, bool) or not isinstance(index, int) for index in face):
            raise ValueError("Every triangle must contain exactly three integer indices.")
        if any(index < 0 or index >= len(points) for index in face):
            raise ValueError("Triangle index is outside the vertex array.")
        faces.append((face[0], face[1], face[2]))
    if tolerance is None:
        if points:
            box = _bounds(points)
            diagonal = _norm(_vec_sub(box[1], box[0]))
        else:
            diagonal = 0.0
        effective_tolerance = max(diagonal * 1e-9, 1e-12)
    else:
        effective_tolerance = float(tolerance)
        if not math.isfinite(effective_tolerance) or effective_tolerance < 0:
            raise ValueError("tolerance must be finite and non-negative.")
    triangle_points = [tuple(points[index] for index in face) for face in faces]
    degenerate = tuple(
        index for index, face_points in enumerate(triangle_points)
        if _triangle_is_degenerate(face_points, effective_tolerance)
    )
    degenerate_set = set(degenerate)
    valid_indices = [index for index in range(len(faces)) if index not in degenerate_set]
    if not valid_indices:
        return TriangleIntersectionReport(len(faces), 0, (), degenerate, effective_tolerance)
    triangle_bounds = [_bounds(face_points) for face_points in triangle_points]
    bvh = _build_bvh(triangle_bounds, valid_indices)
    candidates = set()
    for index in valid_indices:
        found: list[int] = []
        _query_bvh(bvh, triangle_bounds[index], effective_tolerance, found)
        for other in found:
            if other <= index:
                continue
            if not _boxes_overlap(triangle_bounds[index], triangle_bounds[other], effective_tolerance):
                continue
            if not include_adjacent and set(faces[index]).intersection(faces[other]):
                continue
            candidates.add((index, other))
    intersections = tuple(
        pair for pair in sorted(candidates)
        if _triangles_intersect(
            triangle_points[pair[0]], triangle_points[pair[1]], effective_tolerance
        )
    )
    return TriangleIntersectionReport(
        len(faces), len(candidates), intersections, degenerate, effective_tolerance
    )


def analyze_vertex_links(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
) -> VertexLinkReport:
    """Detect disconnected or branching vertex links, including bow-tie vertices."""
    point_count = len(vertices)
    for point in vertices:
        if len(point) != 3 or not all(math.isfinite(float(value)) for value in point):
            raise ValueError("Vertices must contain three finite coordinates.")
    links: list[dict[int, set[int]]] = [dict() for _ in range(point_count)]
    incident_counts = [0] * point_count
    for face in triangles:
        if len(face) != 3 or any(isinstance(index, bool) or not isinstance(index, int) for index in face):
            raise ValueError("Every triangle must contain exactly three integer indices.")
        if len(set(face)) != 3 or any(index < 0 or index >= point_count for index in face):
            raise ValueError("Triangle indices must be distinct and inside the vertex array.")
        a, b, c = face
        for vertex, first, second in ((a, b, c), (b, c, a), (c, a, b)):
            incident_counts[vertex] += 1
            graph = links[vertex]
            graph.setdefault(first, set()).add(second)
            graph.setdefault(second, set()).add(first)
    bow_ties = []
    non_manifold = []
    issues = []
    for vertex_index, graph in enumerate(links):
        if not graph:
            continue
        remaining = set(graph)
        components = 0
        while remaining:
            components += 1
            stack = [remaining.pop()]
            while stack:
                current = stack.pop()
                for neighbor in graph[current]:
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        stack.append(neighbor)
        degrees = [len(neighbors) for neighbors in graph.values()]
        max_degree = max(degrees, default=0)
        boundary_degree_count = sum(degree == 1 for degree in degrees)
        is_bow_tie = components > 1
        is_non_manifold = (
            max_degree > 2
            or boundary_degree_count not in (0, 2)
            or any(degree == 0 for degree in degrees)
        )
        if is_bow_tie:
            bow_ties.append(vertex_index)
        if is_non_manifold or is_bow_tie:
            non_manifold.append(vertex_index)
            kind = "bow_tie" if is_bow_tie else "branching_link"
            issues.append(VertexLinkIssue(
                vertex_index, kind, incident_counts[vertex_index], components, max_degree
            ))
    return VertexLinkReport(point_count, tuple(bow_ties), tuple(non_manifold), tuple(issues))
