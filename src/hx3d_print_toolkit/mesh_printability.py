"""Deterministic build orientation search and conservative mesh-instance packing."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence


Point3 = tuple[float, float, float]


@dataclass(frozen=True)
class BuildOrientationCandidate:
    roll_degrees: int
    pitch_degrees: int
    yaw_degrees: int
    dimensions: Point3
    fits_build_volume: bool
    support_area_estimate: float
    footprint_area: float


@dataclass(frozen=True)
class BuildOrientationSearchReport:
    build_volume: Point3
    angular_step_degrees: int
    candidates: tuple[BuildOrientationCandidate, ...]

    @property
    def best_candidate(self) -> BuildOrientationCandidate | None:
        return self.candidates[0] if self.candidates else None


@dataclass(frozen=True)
class MeshInstancePlacement:
    instance_index: int
    position: tuple[float, float, float]
    footprint: tuple[float, float]
    height: float
    rotated_90_degrees: bool


@dataclass(frozen=True)
class MeshInstancePackingReport:
    build_volume: Point3
    spacing: float
    placements: tuple[MeshInstancePlacement, ...]
    unplaced_indices: tuple[int, ...]
    used_footprint_area: float
    footprint_utilization: float


def _validated_points(vertices: Sequence[Sequence[float]]) -> list[Point3]:
    points = []
    for vertex in vertices:
        if len(vertex) != 3:
            raise ValueError("Every vertex must have three coordinates.")
        point = tuple(float(value) for value in vertex)
        if not all(math.isfinite(value) for value in point):
            raise ValueError("Vertex coordinates must be finite.")
        points.append(point)
    return points


def _validated_volume(build_volume: Sequence[float]) -> Point3:
    if len(build_volume) != 3:
        raise ValueError("build_volume must contain X, Y, and Z dimensions.")
    volume = tuple(float(value) for value in build_volume)
    if not all(math.isfinite(value) and value > 0 for value in volume):
        raise ValueError("build_volume dimensions must be finite and positive.")
    return volume


def _rotate_euler(point: Point3, roll: float, pitch: float, yaw: float) -> Point3:
    rx, ry, rz = (math.radians(value) for value in (roll, pitch, yaw))
    x, y, z = point
    y, z = y * math.cos(rx) - z * math.sin(rx), y * math.sin(rx) + z * math.cos(rx)
    x, z = x * math.cos(ry) + z * math.sin(ry), -x * math.sin(ry) + z * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return x, y, z


def search_build_orientations(
    vertices: Sequence[Sequence[float]],
    triangles: Sequence[Sequence[int]],
    build_volume: Sequence[float],
    *,
    angular_step_degrees: int = 30,
    overhang_angle_degrees: float = 45.0,
    top_n: int = 20,
) -> BuildOrientationSearchReport:
    """Sample deterministic Euler orientations and rank by fit, support, height, footprint."""
    points = _validated_points(vertices)
    volume = _validated_volume(build_volume)
    if isinstance(angular_step_degrees, bool) or not isinstance(angular_step_degrees, int) or not 1 <= angular_step_degrees <= 90:
        raise ValueError("angular_step_degrees must be an integer from 1 to 90.")
    if isinstance(top_n, bool) or not isinstance(top_n, int) or not 1 <= top_n <= 1000:
        raise ValueError("top_n must be an integer from 1 to 1000.")
    sample_count = (
        len(range(0, 360, angular_step_degrees))
        * len(range(0, 181, angular_step_degrees))
        * len(range(0, 360, angular_step_degrees))
    )
    if sample_count > 25000:
        raise ValueError("angular_step_degrees produces too many samples; use a coarser step.")
    overhang = float(overhang_angle_degrees)
    if not math.isfinite(overhang) or not 0 <= overhang < 90:
        raise ValueError("overhang_angle_degrees must be finite and in [0, 90).")
    faces = []
    for face in triangles:
        if len(face) != 3 or any(isinstance(index, bool) or not isinstance(index, int)
                                 or index < 0 or index >= len(points) for index in face):
            raise ValueError("Triangle indices must be three valid vertex indices.")
        faces.append(tuple(face))
    candidates = []
    threshold = -math.cos(math.radians(overhang))
    for roll in range(0, 360, angular_step_degrees):
        for pitch in range(0, 181, angular_step_degrees):
            for yaw in range(0, 360, angular_step_degrees):
                rotated = [_rotate_euler(point, roll, pitch, yaw) for point in points]
                if not rotated:
                    dimensions = (0.0, 0.0, 0.0)
                    support_area = 0.0
                else:
                    minima = tuple(min(point[axis] for point in rotated) for axis in range(3))
                    maxima = tuple(max(point[axis] for point in rotated) for axis in range(3))
                    dimensions = tuple(maxima[axis] - minima[axis] for axis in range(3))
                    support_area = 0.0
                    for face in faces:
                        a, b, c = (rotated[index] for index in face)
                        ab = (b[0]-a[0], b[1]-a[1], b[2]-a[2])
                        ac = (c[0]-a[0], c[1]-a[1], c[2]-a[2])
                        normal = (
                            ab[1]*ac[2]-ab[2]*ac[1],
                            ab[2]*ac[0]-ab[0]*ac[2],
                            ab[0]*ac[1]-ab[1]*ac[0],
                        )
                        length = math.sqrt(sum(value*value for value in normal))
                        if length > 1e-30 and normal[2] / length < threshold:
                            support_area += length / 2.0
                fits = all(dimensions[axis] <= volume[axis] + 1e-9 for axis in range(3))
                candidates.append(BuildOrientationCandidate(
                    roll, pitch, yaw, dimensions, fits, support_area,
                    dimensions[0] * dimensions[1],
                ))
    candidates.sort(key=lambda item: (
        not item.fits_build_volume, item.support_area_estimate,
        item.dimensions[2], item.footprint_area,
        item.roll_degrees, item.pitch_degrees, item.yaw_degrees,
    ))
    return BuildOrientationSearchReport(volume, angular_step_degrees, tuple(candidates[:top_n]))


def pack_mesh_instances_on_build_plate(
    footprints: Sequence[Sequence[float]],
    build_volume: Sequence[float],
    *,
    spacing: float = 0.0,
) -> MeshInstancePackingReport:
    """Place axis-aligned mesh footprints with a deterministic shelf packer.

    Each input is (width, depth, height). A 90-degree footprint rotation is
    considered. Placements use non-overlapping bounding rectangles plus spacing.
    """
    volume = _validated_volume(build_volume)
    gap = float(spacing)
    if not math.isfinite(gap) or gap < 0:
        raise ValueError("spacing must be finite and non-negative.")
    items = []
    for index, footprint in enumerate(footprints):
        if len(footprint) != 3:
            raise ValueError("Each mesh footprint must contain width, depth, and height.")
        dimensions = tuple(float(value) for value in footprint)
        if not all(math.isfinite(value) and value > 0 for value in dimensions):
            raise ValueError("Mesh footprint dimensions must be finite and positive.")
        items.append((index, dimensions))
    items.sort(key=lambda item: (-max(item[1][0], item[1][1]), -min(item[1][0], item[1][1]), item[0]))
    placements = []
    unplaced = []
    x_cursor = y_cursor = row_depth = 0.0
    for index, (width, depth, height) in items:
        if height > volume[2]:
            unplaced.append(index)
            continue
        options = []
        for rotated, w, d in ((False, width, depth), (True, depth, width)):
            x, y, row = x_cursor, y_cursor, row_depth
            if x + w > volume[0] + 1e-9:
                x, y, row = 0.0, y_cursor + row_depth + gap, 0.0
            if y + d <= volume[1] + 1e-9 and x + w <= volume[0] + 1e-9:
                options.append((y, x, w, d, row, rotated))
        if not options:
            unplaced.append(index)
            continue
        y, x, w, d, row, rotated = min(options)
        placements.append(MeshInstancePlacement(index, (x, y, 0.0), (w, d), height, rotated))
        x_cursor = x + w + gap
        y_cursor = y
        row_depth = max(row, d)
    used = sum(item.footprint[0] * item.footprint[1] for item in placements)
    utilization = used / (volume[0] * volume[1])
    return MeshInstancePackingReport(
        volume, gap, tuple(sorted(placements, key=lambda item: item.instance_index)),
        tuple(sorted(unplaced)), used, utilization,
    )
