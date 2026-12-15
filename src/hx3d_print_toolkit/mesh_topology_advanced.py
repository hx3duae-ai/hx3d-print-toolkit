"""Advanced triangle-mesh topology diagnostics with a BVH broad phase."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable, Sequence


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
    progress_callback: Callable[[int, int], object] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> TriangleIntersectionReport:
    """Find intersecting non-adjacent triangle pairs using a BVH and SAT narrow phase.

    Contact counts as intersection. By default, pairs sharing any vertex index
    are excluded so ordinary manifold edge/vertex contacts are not reported.
    """
    if not isinstance(include_adjacent, bool):
        raise ValueError("include_adjacent must be boolean.")
    if progress_callback is not None and not callable(progress_callback):
        raise ValueError("progress_callback must be callable.")
    if cancel_check is not None and not callable(cancel_check):
        raise ValueError("cancel_check must be callable.")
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
    total = len(valid_indices)
    for completed, index in enumerate(valid_indices, 1):
        if cancel_check is not None and cancel_check():
            raise InterruptedError("Self-intersection analysis was cancelled.")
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
        if progress_callback is not None:
            if progress_callback(completed, total) is False:
                raise InterruptedError("Self-intersection analysis was cancelled by the progress callback.")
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


@dataclass(frozen=True)
class BoundaryGraphComponent:
    vertices: tuple[int, ...]
    edges: tuple[tuple[int, int], ...]
    is_closed_loop: bool
    branch_vertices: tuple[int, ...]


@dataclass(frozen=True)
class BoundaryLoopMetrics:
    vertex_indices: tuple[int, ...]
    perimeter: float
    projected_area: float
    normal: Point3
    maximum_planarity_deviation: float
    is_planar: bool


@dataclass(frozen=True)
class BoundaryTopologyReport:
    components: tuple[BoundaryGraphComponent, ...]
    loops: tuple[BoundaryLoopMetrics, ...]
    effective_tolerance: float


@dataclass(frozen=True)
class HoleFillReport:
    triangles: tuple[Face3, ...]
    projected_area: float
    maximum_planarity_deviation: float
    effective_tolerance: float


def _validate_topology_input(vertices, triangles):
    points = []
    for point in vertices:
        if len(point) != 3:
            raise ValueError("Every vertex must have exactly three coordinates.")
        converted = tuple(float(value) for value in point)
        if not all(math.isfinite(value) for value in converted):
            raise ValueError("Vertex coordinates must be finite.")
        points.append(converted)
    faces = []
    for face in triangles:
        if len(face) != 3 or any(isinstance(index, bool) or not isinstance(index, int) for index in face):
            raise ValueError("Every triangle must contain exactly three integer indices.")
        if len(set(face)) != 3 or any(index < 0 or index >= len(points) for index in face):
            raise ValueError("Triangle indices must be distinct and inside the vertex array.")
        faces.append((face[0], face[1], face[2]))
    return points, faces


def _boundary_components(faces):
    edge_uses = {}
    for face in faces:
        for first, second in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
            edge = (min(first, second), max(first, second))
            edge_uses[edge] = edge_uses.get(edge, 0) + 1
    boundary_edges = {edge for edge, count in edge_uses.items() if count == 1}
    adjacency = {}
    for first, second in boundary_edges:
        adjacency.setdefault(first, set()).add(second)
        adjacency.setdefault(second, set()).add(first)
    components = []
    remaining = set(adjacency)
    while remaining:
        start = min(remaining)
        stack = [start]
        component_vertices = set()
        while stack:
            current = stack.pop()
            if current in component_vertices:
                continue
            component_vertices.add(current)
            remaining.discard(current)
            stack.extend(adjacency[current] - component_vertices)
        edges = tuple(sorted(
            edge for edge in boundary_edges
            if edge[0] in component_vertices and edge[1] in component_vertices
        ))
        branches = tuple(sorted(vertex for vertex in component_vertices
                                if len(adjacency[vertex]) > 2))
        closed = bool(component_vertices) and all(
            len(adjacency[vertex]) == 2 for vertex in component_vertices
        )
        components.append(BoundaryGraphComponent(
            tuple(sorted(component_vertices)), edges, closed, branches
        ))
    return tuple(components), adjacency


def extract_boundary_graph(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
) -> tuple[BoundaryGraphComponent, ...]:
    """Return boundary graph components without forcing branched components into loops."""
    points, faces = _validate_topology_input(vertices, triangles)
    components, _ = _boundary_components(faces)
    return components


def _ordered_loop(component, adjacency):
    start = min(component.vertices)
    ordered = [start]
    previous = None
    current = start
    for _ in range(len(component.vertices) + 1):
        choices = sorted(neighbor for neighbor in adjacency[current] if neighbor != previous)
        if not choices:
            return ()
        following = choices[0]
        if following == start:
            return tuple(ordered) if len(ordered) == len(component.vertices) else ()
        if following in ordered:
            return ()
        ordered.append(following)
        previous, current = current, following
    return ()


def _loop_geometry(points, indices):
    selected = [points[index] for index in indices]
    nx = ny = nz = 0.0
    perimeter = 0.0
    for index, point in enumerate(selected):
        following = selected[(index + 1) % len(selected)]
        nx += (point[1] - following[1]) * (point[2] + following[2])
        ny += (point[2] - following[2]) * (point[0] + following[0])
        nz += (point[0] - following[0]) * (point[1] + following[1])
        perimeter += _norm(_vec_sub(following, point))
    normal_vector = (nx, ny, nz)
    normal_length = _norm(normal_vector)
    if normal_length <= 1e-30:
        return perimeter, 0.0, (0.0, 0.0, 0.0), math.inf
    normal = tuple(value / normal_length for value in normal_vector)
    centroid = tuple(sum(point[axis] for point in selected) / len(selected) for axis in range(3))
    deviation = max(abs(_dot(_vec_sub(point, centroid), normal)) for point in selected)
    return perimeter, normal_length / 2.0, normal, deviation


def analyze_boundary_loops(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    *,
    planarity_tolerance: float | None = None,
) -> BoundaryTopologyReport:
    """Measure closed boundary loops and separately retain branched boundary graphs."""
    points, faces = _validate_topology_input(vertices, triangles)
    components, adjacency = _boundary_components(faces)
    if planarity_tolerance is None:
        boundary_vertex_ids = {vertex for component in components for vertex in component.vertices}
        boundary_points = [points[index] for index in boundary_vertex_ids]
        diagonal = _norm(_vec_sub(_bounds(boundary_points)[1], _bounds(boundary_points)[0])) if boundary_points else 0.0
        tolerance = max(diagonal * 1e-6, 1e-12)
    else:
        tolerance = float(planarity_tolerance)
        if not math.isfinite(tolerance) or tolerance < 0:
            raise ValueError("planarity_tolerance must be finite and non-negative.")
    loops = []
    for component in components:
        if not component.is_closed_loop:
            continue
        ordered = _ordered_loop(component, adjacency)
        if not ordered:
            continue
        perimeter, area, normal, deviation = _loop_geometry(points, ordered)
        loops.append(BoundaryLoopMetrics(
            ordered, perimeter, area, normal, deviation, deviation <= tolerance
        ))
    return BoundaryTopologyReport(components, tuple(loops), tolerance)


def _cross2(a, b, c):
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _segments_intersect_2d(a, b, c, d, area_epsilon, length_epsilon):
    o1, o2 = _cross2(a, b, c), _cross2(a, b, d)
    o3, o4 = _cross2(c, d, a), _cross2(c, d, b)
    if ((o1 > area_epsilon and o2 < -area_epsilon) or (o1 < -area_epsilon and o2 > area_epsilon)) and (
        (o3 > area_epsilon and o4 < -area_epsilon) or (o3 < -area_epsilon and o4 > area_epsilon)
    ):
        return True
    def on_segment(first, second, point):
        return (
            min(first[0], second[0]) - length_epsilon <= point[0] <= max(first[0], second[0]) + length_epsilon
            and min(first[1], second[1]) - length_epsilon <= point[1] <= max(first[1], second[1]) + length_epsilon
        )
    return (
        (abs(o1) <= area_epsilon and on_segment(a, b, c))
        or (abs(o2) <= area_epsilon and on_segment(a, b, d))
        or (abs(o3) <= area_epsilon and on_segment(c, d, a))
        or (abs(o4) <= area_epsilon and on_segment(c, d, b))
    )


def _point_in_triangle_2d(point, a, b, c, orientation, epsilon):
    values = (
        _cross2(a, b, point) * orientation,
        _cross2(b, c, point) * orientation,
        _cross2(c, a, point) * orientation,
    )
    return all(value >= -epsilon for value in values)


def triangulate_planar_boundary_loop(
    vertices: Sequence[Sequence[float]],
    loop_indices: Sequence[int],
    *,
    planarity_tolerance: float | None = None,
) -> HoleFillReport:
    """Triangulate a simple planar boundary loop using deterministic ear clipping."""
    points = []
    for point in vertices:
        if len(point) != 3:
            raise ValueError("Every vertex must have exactly three coordinates.")
        converted = tuple(float(value) for value in point)
        if not all(math.isfinite(value) for value in converted):
            raise ValueError("Vertex coordinates must be finite.")
        points.append(converted)
    indices = tuple(loop_indices)
    if len(indices) < 3 or len(set(indices)) != len(indices):
        raise ValueError("A boundary loop requires at least three unique vertex indices.")
    if any(isinstance(index, bool) or not isinstance(index, int)
           or index < 0 or index >= len(points) for index in indices):
        raise ValueError("Boundary loop index is outside the vertex array.")
    loop_points = [points[index] for index in indices]
    diagonal = _norm(_vec_sub(_bounds(loop_points)[1], _bounds(loop_points)[0])) if loop_points else 0.0
    tolerance = max(diagonal * 1e-6, 1e-12) if planarity_tolerance is None else float(planarity_tolerance)
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("planarity_tolerance must be finite and non-negative.")
    perimeter, area3d, normal, deviation = _loop_geometry(points, indices)
    if not math.isfinite(deviation) or deviation > tolerance:
        raise ValueError("Boundary loop is degenerate or exceeds the planarity tolerance.")
    reference = (1.0, 0.0, 0.0) if abs(normal[0]) < 0.8 else (0.0, 1.0, 0.0)
    axis_u_raw = _cross(normal, reference)
    axis_u_length = _norm(axis_u_raw)
    axis_u = tuple(value / axis_u_length for value in axis_u_raw)
    axis_v = _cross(normal, axis_u)
    origin = points[indices[0]]
    projected = []
    for index in indices:
        relative = _vec_sub(points[index], origin)
        projected.append((_dot(relative, axis_u), _dot(relative, axis_v)))
    signed_area = sum(
        projected[index][0] * projected[(index+1) % len(indices)][1]
        - projected[(index+1) % len(indices)][0] * projected[index][1]
        for index in range(len(indices))
    ) / 2.0
    if abs(signed_area) <= tolerance * tolerance:
        raise ValueError("Boundary loop projected area is too small to triangulate.")
    orientation = 1.0 if signed_area > 0 else -1.0
    for first in range(len(projected)):
        first_next = (first + 1) % len(projected)
        for second in range(first + 1, len(projected)):
            second_next = (second + 1) % len(projected)
            if first == second or first_next == second or second_next == first:
                continue
            if _segments_intersect_2d(
                projected[first], projected[first_next],
                projected[second], projected[second_next], tolerance * tolerance, tolerance,
            ):
                raise ValueError("Boundary loop is self-intersecting.")
    remaining = list(range(len(indices)))
    output = []
    epsilon = tolerance * tolerance
    while len(remaining) > 3:
        ear_found = False
        for position, current in enumerate(remaining):
            previous = remaining[position - 1]
            following = remaining[(position + 1) % len(remaining)]
            a, b, c = projected[previous], projected[current], projected[following]
            if _cross2(a, b, c) * orientation <= epsilon:
                continue
            if any(
                _point_in_triangle_2d(projected[other], a, b, c, orientation, epsilon)
                for other in remaining if other not in (previous, current, following)
            ):
                continue
            output.append((indices[previous], indices[current], indices[following]))
            remaining.pop(position)
            ear_found = True
            break
        if not ear_found:
            raise ValueError("Boundary loop is self-intersecting or cannot be triangulated safely.")
    output.append(tuple(indices[item] for item in remaining))
    return HoleFillReport(tuple(output), abs(signed_area), deviation, tolerance)


@dataclass(frozen=True)
class ShellMetrics:
    component_index: int
    face_indices: tuple[int, ...]
    vertex_indices: tuple[int, ...]
    edge_count: int
    boundary_edge_count: int
    non_manifold_edge_count: int
    surface_area: float
    signed_volume: float
    is_closed: bool
    is_manifold: bool
    is_orientable: bool
    orientation: str
    euler_characteristic: int
    genus: int | None


@dataclass(frozen=True)
class ShellAnalysisReport:
    shells: tuple[ShellMetrics, ...]


@dataclass(frozen=True)
class DuplicateShellReport:
    duplicate_groups: tuple[tuple[int, ...], ...]
    effective_tolerance: float


@dataclass(frozen=True)
class NestedShellReport:
    nested_pairs: tuple[tuple[int, int], ...]
    uncertain_pairs: tuple[tuple[int, int], ...]
    tested_pair_count: int


def _face_components(faces):
    vertex_faces = {}
    for face_index, face in enumerate(faces):
        for vertex in face:
            vertex_faces.setdefault(vertex, set()).add(face_index)
    remaining = set(range(len(faces)))
    components = []
    while remaining:
        start = min(remaining)
        stack = [start]
        component = set()
        while stack:
            current = stack.pop()
            if current in component:
                continue
            component.add(current)
            remaining.discard(current)
            for vertex in faces[current]:
                stack.extend(vertex_faces[vertex] - component)
        components.append(tuple(sorted(component)))
    return tuple(components)


def analyze_shells(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
) -> ShellAnalysisReport:
    """Report per-shell topology, signed volume, orientation, and conditional genus."""
    points, faces = _validate_topology_input(vertices, triangles)
    shells = []
    for component_index, face_indices in enumerate(_face_components(faces)):
        edge_uses = {}
        vertex_set = set()
        area = 0.0
        volume = 0.0
        for face_index in face_indices:
            face = faces[face_index]
            vertex_set.update(face)
            a, b, c = (points[index] for index in face)
            ab, ac = _vec_sub(b, a), _vec_sub(c, a)
            area += _norm(_cross(ab, ac)) / 2.0
            volume += _dot(a, _cross(b, c)) / 6.0
            for first, second in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
                key = (min(first, second), max(first, second))
                direction = 1 if first < second else -1
                edge_uses.setdefault(key, []).append((face_index, direction))
        boundary_edges = sum(len(uses) == 1 for uses in edge_uses.values())
        non_manifold_edges = sum(len(uses) > 2 for uses in edge_uses.values())
        closed = bool(edge_uses) and all(len(uses) == 2 for uses in edge_uses.values())
        component_faces = [faces[index] for index in face_indices]
        vertex_report = analyze_vertex_links(points, component_faces)
        component_vertex_set = set(vertex_report.non_manifold_vertices)
        component_vertex_set.intersection_update(vertex_set)
        manifold = non_manifold_edges == 0 and not component_vertex_set
        links = {index: [] for index in face_indices}
        for uses in edge_uses.values():
            if len(uses) == 2:
                (left, left_direction), (right, right_direction) = uses
                must_flip = left_direction == right_direction
                links[left].append((right, must_flip))
                links[right].append((left, must_flip))
        assigned = {}
        orientable = True
        for start in face_indices:
            if start in assigned:
                continue
            assigned[start] = False
            stack = [start]
            while stack:
                current = stack.pop()
                for neighbor, must_flip in links[current]:
                    expected = assigned[current] ^ must_flip
                    if neighbor in assigned:
                        if assigned[neighbor] != expected:
                            orientable = False
                    else:
                        assigned[neighbor] = expected
                        stack.append(neighbor)
        euler = len(vertex_set) - len(edge_uses) + len(face_indices)
        genus = None
        if closed and manifold and orientable:
            numerator = 2 - euler
            if numerator >= 0 and numerator % 2 == 0:
                genus = numerator // 2
        volume_tolerance = max(area * 1e-12, 1e-18)
        orientation = (
            "outward" if volume > volume_tolerance
            else "inward" if volume < -volume_tolerance
            else "indeterminate"
        )
        shells.append(ShellMetrics(
            component_index, face_indices, tuple(sorted(vertex_set)),
            len(edge_uses), boundary_edges, non_manifold_edges, area, volume,
            closed, manifold, orientable, orientation, euler, genus,
        ))
    return ShellAnalysisReport(tuple(shells))


def find_duplicate_coincident_shells(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    *,
    tolerance: float | None = None,
) -> DuplicateShellReport:
    """Group disconnected shells with matching coordinate-based face signatures."""
    points, faces = _validate_topology_input(vertices, triangles)
    diagonal = _norm(_vec_sub(_bounds(points)[1], _bounds(points)[0])) if points else 0.0
    effective = max(diagonal * 1e-9, 1e-12) if tolerance is None else float(tolerance)
    if not math.isfinite(effective) or effective <= 0:
        raise ValueError("tolerance must be finite and positive.")
    signatures = {}
    for component_index, component in enumerate(_face_components(faces)):
        face_signatures = []
        for face_index in component:
            quantized = tuple(sorted(
                tuple(round(value / effective) for value in points[vertex])
                for vertex in faces[face_index]
            ))
            face_signatures.append(quantized)
        signature = tuple(sorted(face_signatures))
        signatures.setdefault(signature, []).append(component_index)
    groups = tuple(sorted(tuple(indices) for indices in signatures.values() if len(indices) > 1))
    return DuplicateShellReport(groups, effective)


def _point_on_triangle(point, triangle, tolerance):
    a, b, c = triangle
    ab, ac = _vec_sub(b, a), _vec_sub(c, a)
    normal = _cross(ab, ac)
    normal_length = _norm(normal)
    if normal_length <= 1e-30:
        return False
    distance = abs(_dot(_vec_sub(point, a), normal)) / normal_length
    if distance > tolerance:
        return False
    v0, v1, v2 = ab, ac, _vec_sub(point, a)
    d00, d01, d11 = _dot(v0, v0), _dot(v0, v1), _dot(v1, v1)
    d20, d21 = _dot(v2, v0), _dot(v2, v1)
    denominator = d00 * d11 - d01 * d01
    if abs(denominator) <= 1e-30:
        return False
    v = (d11 * d20 - d01 * d21) / denominator
    w = (d00 * d21 - d01 * d20) / denominator
    u = 1.0 - v - w
    return u >= -tolerance and v >= -tolerance and w >= -tolerance


def _point_inside_shell(point, face_indices, points, faces, tolerance):
    direction = (1.0, 0.3713906763541037, 0.529103)
    unique_hits = []
    for face_index in face_indices:
        triangle = tuple(points[index] for index in faces[face_index])
        if _point_on_triangle(point, triangle, tolerance):
            return None
        edge1 = _vec_sub(triangle[1], triangle[0])
        edge2 = _vec_sub(triangle[2], triangle[0])
        h = _cross(direction, edge2)
        determinant = _dot(edge1, h)
        if abs(determinant) <= 1e-15:
            continue
        inverse = 1.0 / determinant
        offset = _vec_sub(point, triangle[0])
        u = inverse * _dot(offset, h)
        if u < -tolerance or u > 1.0 + tolerance:
            continue
        q = _cross(offset, edge1)
        v = inverse * _dot(direction, q)
        if v < -tolerance or u + v > 1.0 + tolerance:
            continue
        distance = inverse * _dot(edge2, q)
        if distance > tolerance and not any(abs(distance - hit) <= tolerance for hit in unique_hits):
            unique_hits.append(distance)
    return len(unique_hits) % 2 == 1


def find_nested_shells(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    *,
    tolerance: float | None = None,
) -> NestedShellReport:
    """Detect containment between closed manifold shells using ray parity tests."""
    points, faces = _validate_topology_input(vertices, triangles)
    analysis = analyze_shells(points, faces)
    diagonal = _norm(_vec_sub(_bounds(points)[1], _bounds(points)[0])) if points else 0.0
    effective = max(diagonal * 1e-9, 1e-12) if tolerance is None else float(tolerance)
    if not math.isfinite(effective) or effective < 0:
        raise ValueError("tolerance must be finite and non-negative.")
    eligible = [shell for shell in analysis.shells if shell.is_closed and shell.is_manifold]
    nested = []
    uncertain = []
    tested = 0
    for left_index in range(len(eligible)):
        for right_index in range(left_index + 1, len(eligible)):
            left, right = eligible[left_index], eligible[right_index]
            tested += 1
            left_point = points[left.vertex_indices[0]]
            right_point = points[right.vertex_indices[0]]
            left_inside_right = _point_inside_shell(
                left_point, right.face_indices, points, faces, effective
            )
            right_inside_left = _point_inside_shell(
                right_point, left.face_indices, points, faces, effective
            )
            if left_inside_right is None or right_inside_left is None:
                uncertain.append((left.component_index, right.component_index))
            elif left_inside_right and not right_inside_left:
                nested.append((left.component_index, right.component_index))
            elif right_inside_left and not left_inside_right:
                nested.append((right.component_index, left.component_index))
            elif left_inside_right and right_inside_left:
                uncertain.append((left.component_index, right.component_index))
    return NestedShellReport(tuple(nested), tuple(uncertain), tested)


@dataclass(frozen=True)
class WallThicknessSample:
    face_index: int
    component_index: int
    thickness: float | None
    opposing_face_index: int | None


@dataclass(frozen=True)
class WallThicknessReport:
    samples: tuple[WallThicknessSample, ...]
    eligible_face_count: int
    hit_count: int
    coverage: float
    confidence: float
    minimum_thickness: float | None
    median_thickness: float | None
    maximum_thickness: float | None
    thin_face_indices: tuple[int, ...]
    skipped_components: tuple[int, ...]
    effective_tolerance: float


def _ray_triangle_distance(origin, direction, triangle, tolerance):
    edge1 = _vec_sub(triangle[1], triangle[0])
    edge2 = _vec_sub(triangle[2], triangle[0])
    h = _cross(direction, edge2)
    determinant = _dot(edge1, h)
    if abs(determinant) <= 1e-15:
        return None
    inverse = 1.0 / determinant
    offset = _vec_sub(origin, triangle[0])
    u = inverse * _dot(offset, h)
    if u < -tolerance or u > 1.0 + tolerance:
        return None
    q = _cross(offset, edge1)
    v = inverse * _dot(direction, q)
    if v < -tolerance or u + v > 1.0 + tolerance:
        return None
    distance = inverse * _dot(edge2, q)
    return distance if distance > tolerance else None


def estimate_wall_thickness_field(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    *,
    minimum_wall_thickness: float | None = None,
    tolerance: float | None = None,
    max_faces: int = 5000,
) -> WallThicknessReport:
    """Estimate face-centre wall thickness by inward ray casting on closed shells.

    Only closed, manifold, consistently wound components are sampled. Coverage
    is the fraction of eligible faces with a valid opposing-surface hit; it is
    a confidence proxy, not a statistical guarantee.
    """
    points, faces = _validate_topology_input(vertices, triangles)
    if isinstance(max_faces, bool) or not isinstance(max_faces, int) or max_faces < 1:
        raise ValueError("max_faces must be a positive integer.")
    diagonal = _norm(_vec_sub(_bounds(points)[1], _bounds(points)[0])) if points else 0.0
    effective = max(diagonal * 1e-9, 1e-12) if tolerance is None else float(tolerance)
    if not math.isfinite(effective) or effective < 0:
        raise ValueError("tolerance must be finite and non-negative.")
    threshold = None if minimum_wall_thickness is None else float(minimum_wall_thickness)
    if threshold is not None and (not math.isfinite(threshold) or threshold <= 0):
        raise ValueError("minimum_wall_thickness must be finite and positive.")
    shell_analysis = analyze_shells(points, faces)
    samples = []
    eligible_count = 0
    skipped = []
    for shell in shell_analysis.shells:
        if len(shell.face_indices) > max_faces:
            skipped.append(shell.component_index)
            continue
        if not shell.is_closed or not shell.is_manifold or not shell.is_orientable:
            skipped.append(shell.component_index)
            continue
        edge_directions = {}
        for face_index in shell.face_indices:
            face = faces[face_index]
            for first, second in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
                edge = (min(first, second), max(first, second))
                edge_directions.setdefault(edge, []).append(1 if first < second else -1)
        if any(len(directions) != 2 or directions[0] == directions[1]
               for directions in edge_directions.values()):
            skipped.append(shell.component_index)
            continue
        for face_index in shell.face_indices:
            face = faces[face_index]
            a, b, c = (points[index] for index in face)
            normal_raw = _cross(_vec_sub(b, a), _vec_sub(c, a))
            normal_length = _norm(normal_raw)
            if normal_length <= 1e-30:
                continue
            normal = tuple(value / normal_length for value in normal_raw)
            if shell.signed_volume < 0:
                normal = tuple(-value for value in normal)
            inward = tuple(-value for value in normal)
            origin = tuple((a[axis] + b[axis] + c[axis]) / 3.0
                           + inward[axis] * max(effective, diagonal * 1e-9, 1e-10)
                           for axis in range(3))
            eligible_count += 1
            adjacent_vertices = set(face)
            best_distance = None
            best_face = None
            for other_index in shell.face_indices:
                if other_index == face_index or adjacent_vertices.intersection(faces[other_index]):
                    continue
                other_triangle = tuple(points[index] for index in faces[other_index])
                distance = _ray_triangle_distance(origin, inward, other_triangle, effective)
                if distance is not None and (best_distance is None or distance < best_distance):
                    best_distance = distance
                    best_face = other_index
            samples.append(WallThicknessSample(
                face_index, shell.component_index, best_distance, best_face
            ))
    hits = [sample.thickness for sample in samples if sample.thickness is not None]
    ordered_hits = sorted(hits)
    median = None
    if ordered_hits:
        middle = len(ordered_hits) // 2
        median = (ordered_hits[middle] if len(ordered_hits) % 2
                  else (ordered_hits[middle-1] + ordered_hits[middle]) / 2.0)
    coverage = len(hits) / eligible_count if eligible_count else 0.0
    thin = tuple(sorted(
        sample.face_index for sample in samples
        if threshold is not None and sample.thickness is not None
        and sample.thickness < threshold
    ))
    return WallThicknessReport(
        tuple(samples), eligible_count, len(hits), coverage, coverage,
        min(hits) if hits else None, median, max(hits) if hits else None,
        thin, tuple(sorted(set(skipped))), effective,
    )


@dataclass(frozen=True)
class BoundaryBridgeReport:
    triangles: tuple[Face3, ...]
    second_loop_order: tuple[int, ...]
    maximum_bridge_distance: float
    normal_angle_degrees: float


def bridge_boundary_loops(
    vertices: Sequence[Sequence[float]],
    first_loop: Sequence[int],
    second_loop: Sequence[int],
    *,
    maximum_bridge_distance: float,
    maximum_normal_angle_degrees: float = 30.0,
) -> BoundaryBridgeReport:
    """Propose a triangle strip between equal-size loops under explicit limits."""
    points = []
    for point in vertices:
        if len(point) != 3:
            raise ValueError("Every vertex must have exactly three coordinates.")
        converted = tuple(float(value) for value in point)
        if not all(math.isfinite(value) for value in converted):
            raise ValueError("Vertex coordinates must be finite.")
        points.append(converted)
    left, right = tuple(first_loop), tuple(second_loop)
    if len(left) < 3 or len(left) != len(right):
        raise ValueError("Boundary loops must have the same number of at least three vertices.")
    if len(set(left)) != len(left) or len(set(right)) != len(right):
        raise ValueError("Boundary loops must not repeat vertex indices.")
    if set(left).intersection(right):
        raise ValueError("Boundary loops must not share vertex indices.")
    if any(isinstance(index, bool) or not isinstance(index, int)
           or index < 0 or index >= len(points) for index in left + right):
        raise ValueError("Boundary loop index is outside the vertex array.")
    max_distance = float(maximum_bridge_distance)
    max_angle = float(maximum_normal_angle_degrees)
    if not math.isfinite(max_distance) or max_distance <= 0:
        raise ValueError("maximum_bridge_distance must be finite and positive.")
    if not math.isfinite(max_angle) or not 0 <= max_angle <= 180:
        raise ValueError("maximum_normal_angle_degrees must be in [0, 180].")
    _, _, left_normal, left_deviation = _loop_geometry(points, left)
    _, _, right_normal, right_deviation = _loop_geometry(points, right)
    if not math.isfinite(left_deviation) or not math.isfinite(right_deviation):
        raise ValueError("Boundary loops must have non-degenerate area.")
    cosine = max(-1.0, min(1.0, _dot(left_normal, right_normal)))
    angle = math.degrees(math.acos(cosine))
    if angle > max_angle:
        raise ValueError("Boundary loop normal angle exceeds the configured limit.")
    best_order = None
    best_cost = math.inf
    best_maximum = math.inf
    count = len(left)
    for reverse in (False, True):
        for shift in range(count):
            order = tuple(
                right[(shift + (-index if reverse else index)) % count]
                for index in range(count)
            )
            distances = [
                _norm(_vec_sub(points[left[index]], points[order[index]]))
                for index in range(count)
            ]
            cost = sum(distance * distance for distance in distances)
            maximum = max(distances)
            if (cost, maximum, order) < (best_cost, best_maximum, best_order or ()):
                best_cost, best_maximum, best_order = cost, maximum, order
    if best_maximum > max_distance:
        raise ValueError("Boundary loops exceed the configured maximum bridge distance.")
    triangles = []
    for index in range(count):
        following = (index + 1) % count
        a, b = left[index], left[following]
        c, d = best_order[following], best_order[index]
        triangles.extend(((a, b, c), (a, c, d)))
    return BoundaryBridgeReport(tuple(triangles), best_order, best_maximum, angle)
