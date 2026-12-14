"""Dependency-free STL mesh inspection for 3D printing workflows."""

from dataclasses import dataclass
import math
from pathlib import Path
import struct


Vector3 = tuple[float, float, float]


@dataclass(frozen=True)
class STLAnalysis:
    format: str
    triangle_count: int
    degenerate_triangle_count: int
    surface_area: float
    volume: float
    bounding_box_min: Vector3
    bounding_box_max: Vector3
    bounding_box_size: Vector3

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-friendly geometry report."""
        return {
            "format": self.format,
            "triangle_count": self.triangle_count,
            "degenerate_triangle_count": self.degenerate_triangle_count,
            "surface_area": self.surface_area,
            "volume": self.volume,
            "bounding_box_min": list(self.bounding_box_min),
            "bounding_box_max": list(self.bounding_box_max),
            "bounding_box_size": list(self.bounding_box_size),
        }


def _finite_vector(values: tuple[float, float, float]) -> Vector3:
    if not all(math.isfinite(value) for value in values):
        raise ValueError("STL vertices must contain only finite coordinates.")
    return values


def _cross(left: Vector3, right: Vector3) -> Vector3:
    result = (
        left[1] * right[2] - left[2] * right[1],
        left[2] * right[0] - left[0] * right[2],
        left[0] * right[1] - left[1] * right[0],
    )
    if not all(math.isfinite(value) for value in result):
        raise ValueError("STL geometry is too large to analyze safely.")
    return result


def _dot(left: Vector3, right: Vector3) -> float:
    try:
        result = math.fsum(
            (left[0] * right[0], left[1] * right[1], left[2] * right[2])
        )
    except (OverflowError, ValueError):
        raise ValueError("STL geometry is too large to analyze safely.") from None
    if not math.isfinite(result):
        raise ValueError("STL geometry is too large to analyze safely.")
    return result


def _analyze_vertices(vertices: list[Vector3], file_format: str) -> STLAnalysis:
    if not vertices or len(vertices) % 3:
        raise ValueError("STL data must contain complete triangles.")

    minimum = [
        min(vertex[axis] for vertex in vertices)
        for axis in range(3)
    ]
    maximum = [
        max(vertex[axis] for vertex in vertices)
        for axis in range(3)
    ]
    size = tuple(maximum[axis] - minimum[axis] for axis in range(3))

    areas: list[float] = []
    signed_volumes: list[float] = []
    degenerate_count = 0

    for index in range(0, len(vertices), 3):
        a, b, c = vertices[index:index + 3]
        ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        if not all(math.isfinite(value) for value in (*ab, *ac)):
            raise ValueError("STL geometry is too large to analyze safely.")
        cross = _cross(ab, ac)
        cross_length_squared = _dot(cross, cross)

        if not math.isfinite(cross_length_squared):
            raise ValueError("STL geometry is too large to analyze safely.")

        area = 0.5 * math.sqrt(cross_length_squared)
        if not math.isfinite(area):
            raise ValueError("STL surface area is too large to analyze safely.")
        areas.append(area)
        if area == 0:
            degenerate_count += 1

        volume = _dot(a, _cross(b, c)) / 6
        if not math.isfinite(volume):
            raise ValueError("STL volume is too large to analyze safely.")
        signed_volumes.append(volume)

    try:
        surface_area = math.fsum(areas)
        signed_volume = math.fsum(signed_volumes)
    except OverflowError:
        raise ValueError("STL geometry is too large to analyze safely.") from None

    if not math.isfinite(surface_area) or not math.isfinite(signed_volume):
        raise ValueError("STL geometry is too large to analyze safely.")

    if not all(math.isfinite(value) for value in (*minimum, *maximum, *size)):
        raise ValueError("STL bounding box is too large to analyze safely.")

    return STLAnalysis(
        format=file_format,
        triangle_count=len(vertices) // 3,
        degenerate_triangle_count=degenerate_count,
        surface_area=surface_area,
        volume=abs(signed_volume),
        bounding_box_min=tuple(minimum),
        bounding_box_max=tuple(maximum),
        bounding_box_size=size,
    )


def _parse_binary_stl(data: bytes) -> STLAnalysis | None:
    if len(data) < 84:
        return None

    triangle_count = struct.unpack_from("<I", data, 80)[0]
    expected_size = 84 + triangle_count * 50
    if expected_size != len(data):
        return None

    vertices: list[Vector3] = []
    offset = 84
    for _ in range(triangle_count):
        record = struct.unpack_from("<12fH", data, offset)
        vertices.extend((
            (record[3], record[4], record[5]),
            (record[6], record[7], record[8]),
            (record[9], record[10], record[11]),
        ))
        offset += 50

    return _analyze_vertices(vertices, "binary")


def _parse_ascii_stl(data: bytes) -> STLAnalysis:
    try:
        text = data.decode("ascii")
    except UnicodeDecodeError:
        raise ValueError("STL file is neither valid binary nor ASCII STL.") from None

    vertices: list[Vector3] = []
    for line_number, line in enumerate(text.splitlines(), start=1):
        parts = line.strip().split()
        if not parts or parts[0].lower() != "vertex":
            continue
        if len(parts) != 4:
            raise ValueError(f"Invalid vertex record on line {line_number}.")
        try:
            vertex = tuple(float(value) for value in parts[1:])
        except ValueError:
            raise ValueError(
                f"Invalid vertex coordinates on line {line_number}."
            ) from None
        vertices.append(_finite_vector(vertex))

    return _analyze_vertices(vertices, "ascii")


def analyze_stl(data: bytes | bytearray | memoryview) -> STLAnalysis:
    """Analyze binary or ASCII STL data held in memory.

    Geometry values use the units present in the STL file. STL itself does not
    declare a measurement unit; many 3D printing workflows use millimeters.
    Volume is geometrically meaningful for closed meshes with consistently
    oriented faces. This function does not repair meshes or validate topology.
    """
    if not isinstance(data, (bytes, bytearray, memoryview)):
        raise ValueError("data must be bytes, bytearray, or memoryview.")

    raw_data = bytes(data)
    binary_result = _parse_binary_stl(raw_data)
    if binary_result is not None:
        return binary_result
    return _parse_ascii_stl(raw_data)


def analyze_stl_file(path: str | Path) -> STLAnalysis:
    """Read and analyze an STL file from disk."""
    try:
        data = Path(path).read_bytes()
    except (OSError, TypeError, ValueError):
        raise ValueError("Unable to read the requested STL file.") from None
    return analyze_stl(data)
