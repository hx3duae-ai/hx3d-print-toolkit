"""Conservative, dependency-free triangle-mesh repair and printability helpers.

Repairs are opt-in, operate on an in-memory copy, and never overwrite an input
file. The module intentionally avoids guessing at topology when a repair would
change the intended shape.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
from dataclasses import dataclass
import math
from pathlib import Path
import struct
from typing import Iterable

Vector = tuple[float, float, float]
Face = tuple[int, int, int]


def _vsub(a: Vector, b: Vector) -> Vector:
    return (a[0]-b[0], a[1]-b[1], a[2]-b[2])


def _dot(a: Vector, b: Vector) -> float:
    return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]


def _cross(a: Vector, b: Vector) -> Vector:
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def _length(a: Vector) -> float:
    return math.sqrt(_dot(a, a))


def _normal(a: Vector, b: Vector, c: Vector) -> Vector:
    n = _cross(_vsub(b, a), _vsub(c, a))
    size = _length(n)
    return (0.0, 0.0, 0.0) if size == 0 else (n[0]/size, n[1]/size, n[2]/size)


def _area(a: Vector, b: Vector, c: Vector) -> float:
    return 0.5 * _length(_cross(_vsub(b, a), _vsub(c, a)))


def _volume(vertices: list[Vector], faces: list[Face]) -> float:
    return math.fsum(_dot(vertices[a], _cross(vertices[b], vertices[c])) / 6.0 for a,b,c in faces)


@dataclass(frozen=True)
class TriangleMesh:
    vertices: tuple[Vector, ...]
    faces: tuple[Face, ...]

    def __post_init__(self) -> None:
        for p in self.vertices:
            if len(p) != 3 or not all(math.isfinite(float(v)) for v in p):
                raise ValueError("Mesh vertices must contain three finite coordinates.")
        for face in self.faces:
            if len(face) != 3 or any(type(i) is not int or i < 0 or i >= len(self.vertices) for i in face):
                raise ValueError("Mesh face contains an invalid vertex index.")

    @property
    def bounds(self) -> tuple[Vector, Vector] | None:
        if not self.vertices:
            return None
        return (tuple(min(p[a] for p in self.vertices) for a in range(3)),
                tuple(max(p[a] for p in self.vertices) for a in range(3)))  # type: ignore[return-value]

    @property
    def dimensions(self) -> Vector:
        bounds = self.bounds
        if bounds is None:
            return (0.0, 0.0, 0.0)
        return tuple(bounds[1][a]-bounds[0][a] for a in range(3))  # type: ignore[return-value]


@dataclass(frozen=True)
class MeshAnalysis:
    vertex_count: int
    face_count: int
    surface_area: float
    signed_volume: float
    volume: float
    bounds: tuple[Vector, Vector] | None
    boundary_edges: int
    non_manifold_edges: int
    duplicate_faces: int
    degenerate_faces: int
    connected_components: int
    unused_vertices: int
    inconsistent_winding_edges: int
    minimum_edge_length: float | None
    maximum_edge_length: float | None
    mean_edge_length: float | None
    minimum_face_area: float | None
    maximum_face_area: float | None
    mean_face_area: float | None
    euler_characteristic: int
    watertight: bool
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class RepairOptions:
    weld_tolerance: float = 1e-6
    remove_degenerate: bool = True
    remove_duplicate_faces: bool = True
    remove_unused_vertices: bool = True
    orient_faces: bool = True
    fill_triangular_holes: bool = False
    max_hole_perimeter: float = 2.0

    def __post_init__(self) -> None:
        for name in ("weld_tolerance", "max_hole_perimeter"):
            value = getattr(self, name)
            if not math.isfinite(value) or value < 0:
                raise ValueError(f"{name} must be finite and non-negative.")


@dataclass(frozen=True)
class RepairChange:
    code: str
    count: int
    detail: str


@dataclass(frozen=True)
class MeshRepairReport:
    mesh: TriangleMesh
    changes: tuple[RepairChange, ...]
    before: MeshAnalysis
    after: MeshAnalysis
    changed: bool
    requires_manual_review: bool
    warnings: tuple[str, ...]


def analyze_mesh(mesh: TriangleMesh) -> MeshAnalysis:
    edge_uses: dict[tuple[int,int], list[tuple[int,int,int]]] = defaultdict(list)
    areas: list[float] = []
    edge_lengths: list[float] = []
    degenerate = 0
    used = {v for f in mesh.faces for v in f}
    canonical = [tuple(sorted(f)) for f in mesh.faces]
    duplicate = len(canonical)-len(set(canonical))
    adjacency = [set() for _ in mesh.faces]
    for fi, (a,b,c) in enumerate(mesh.faces):
        p,q,r = mesh.vertices[a],mesh.vertices[b],mesh.vertices[c]
        face_area = _area(p,q,r)
        areas.append(face_area)
        if face_area <= 1e-15 or len({a,b,c}) < 3:
            degenerate += 1
        for u,v in ((a,b),(b,c),(c,a)):
            edge_lengths.append(_length(_vsub(mesh.vertices[u],mesh.vertices[v])))
            edge_uses[(min(u,v),max(u,v))].append((fi,u,v))
    boundary = nonmanifold = inconsistent = 0
    for uses in edge_uses.values():
        if len(uses) == 1:
            boundary += 1
        elif len(uses) > 2:
            nonmanifold += 1
        elif uses[0][1:] == uses[1][1:]:
            inconsistent += 1
        for item in uses:
            adjacency[item[0]].update(x[0] for x in uses if x[0] != item[0])
    seen: set[int] = set()
    components = 0
    for start in range(len(mesh.faces)):
        if start in seen:
            continue
        components += 1
        queue = [start]
        seen.add(start)
        while queue:
            current = queue.pop()
            for other in adjacency[current]:
                if other not in seen:
                    seen.add(other)
                    queue.append(other)
    euler = len(used)-len(edge_uses)+len(mesh.faces)
    warnings = []
    if boundary: warnings.append("open_boundaries")
    if nonmanifold: warnings.append("non_manifold_edges")
    if inconsistent: warnings.append("inconsistent_winding")
    if degenerate: warnings.append("degenerate_faces")
    if duplicate: warnings.append("duplicate_faces")
    if components > 1: warnings.append("disconnected_components")
    if len(used) != len(mesh.vertices): warnings.append("unused_vertices")
    signed = _volume(list(mesh.vertices), list(mesh.faces))
    return MeshAnalysis(
        len(mesh.vertices), len(mesh.faces), math.fsum(areas), signed, abs(signed),
        mesh.bounds, boundary, nonmanifold, duplicate, degenerate, components,
        len(mesh.vertices)-len(used), inconsistent,
        min(edge_lengths) if edge_lengths else None,
        max(edge_lengths) if edge_lengths else None,
        math.fsum(edge_lengths)/len(edge_lengths) if edge_lengths else None,
        min(areas) if areas else None, max(areas) if areas else None,
        math.fsum(areas)/len(areas) if areas else None, euler,
        bool(mesh.faces) and boundary == 0 and nonmanifold == 0 and degenerate == 0,
        tuple(warnings),
    )


def _weld(mesh: TriangleMesh, tolerance: float) -> tuple[list[Vector], list[Face], int]:
    if tolerance == 0:
        return list(mesh.vertices), list(mesh.faces), 0
    buckets: dict[tuple[int,int,int], list[int]] = defaultdict(list)
    vertices: list[Vector] = []
    remap: list[int] = []
    tol2 = tolerance*tolerance
    for point in mesh.vertices:
        cell = tuple(math.floor(v/tolerance) for v in point)
        match = None
        for dx in (-1,0,1):
            for dy in (-1,0,1):
                for dz in (-1,0,1):
                    for candidate in buckets.get((cell[0]+dx,cell[1]+dy,cell[2]+dz), ()):
                        if _dot(_vsub(point, vertices[candidate]), _vsub(point, vertices[candidate])) <= tol2:
                            match = candidate
                            break
                    if match is not None: break
                if match is not None: break
            if match is not None: break
        if match is None:
            match = len(vertices)
            vertices.append(point)
            buckets[cell].append(match)
        remap.append(match)
    return vertices, [tuple(remap[i] for i in f) for f in mesh.faces], len(mesh.vertices)-len(vertices)  # type: ignore[list-item]


def _orient_faces(vertices: list[Vector], faces: list[Face]) -> tuple[list[Face], int, bool]:
    edge_map: dict[tuple[int,int], list[tuple[int,int]]] = defaultdict(list)
    for fi, face in enumerate(faces):
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            edge_map[(min(u,v),max(u,v))].append((fi, 1 if u < v else -1))
    links: list[list[tuple[int,bool]]] = [[] for _ in faces]
    unsafe = False
    for uses in edge_map.values():
        if len(uses) > 2:
            unsafe = True
        elif len(uses) == 2:
            (a,da),(b,db) = uses
            links[a].append((b, da == db))
            links[b].append((a, da == db))
    flips: dict[int,bool] = {}
    for start in range(len(faces)):
        if start in flips: continue
        flips[start] = False
        queue = [start]
        while queue:
            current = queue.pop()
            for other, must_differ in links[current]:
                expected = flips[current] ^ must_differ
                if other in flips:
                    if flips[other] != expected: unsafe = True
                else:
                    flips[other] = expected
                    queue.append(other)
    result = [((f[0],f[2],f[1]) if flips.get(i,False) else f) for i,f in enumerate(faces)]
    flipped_count=sum(flips.values())
    # Infer outward orientation independently for each closed manifold shell.
    if not unsafe:
        seen_components=set()
        for start in range(len(result)):
            if start in seen_components:
                continue
            component=[]; queue=[start]; seen_components.add(start)
            while queue:
                current=queue.pop(); component.append(current)
                for other,_ in links[current]:
                    if other not in seen_components:
                        seen_components.add(other); queue.append(other)
            closed=all(
                len(edge_map[(min(u,v),max(u,v))])==2
                for fi in component
                for u,v in ((result[fi][0],result[fi][1]),
                            (result[fi][1],result[fi][2]),
                            (result[fi][2],result[fi][0]))
            )
            if closed and _volume(vertices,[result[i] for i in component])<0:
                for i in component:
                    face=result[i]; result[i]=(face[0],face[2],face[1])
                flipped_count+=len(component)
    return result, flipped_count, unsafe


def _fill_safe_triangular_holes(vertices: list[Vector], faces: list[Face], max_perimeter: float) -> tuple[list[Face], int]:
    edge_uses: dict[tuple[int,int], list[tuple[int,int,int]]] = defaultdict(list)
    for fi, face in enumerate(faces):
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            edge_uses[(min(u,v),max(u,v))].append((fi,u,v))
    boundary=[use for uses in edge_uses.values() if len(uses)==1 for use in uses]
    outgoing: dict[int,list[tuple[int,int]]] = defaultdict(list)
    incoming: dict[int,int] = defaultdict(int)
    for fi,u,v in boundary:
        outgoing[u].append((v,fi))
        incoming[v]+=1
    if any(len(items)!=1 for items in outgoing.values()) or any(incoming[v]!=1 for v in outgoing):
        return faces,0
    remaining={(u,v,fi) for fi,u,v in boundary}
    additions=[]
    while remaining:
        start, _, _ = next(iter(remaining))
        cycle=[start]
        used=[]
        attached=set()
        current=start
        valid=True
        for _ in range(3):
            choices=outgoing.get(current,())
            if len(choices)!=1:
                valid=False; break
            nxt, face_id=choices[0]
            edge=(current,nxt,face_id)
            if edge not in remaining:
                valid=False; break
            used.append(edge)
            attached.add(face_id)
            cycle.append(nxt)
            current=nxt
        if valid and current==start and len(attached)>=3:
            a,b,d=cycle[:3]
            perimeter=(_length(_vsub(vertices[a],vertices[b]))+
                       _length(_vsub(vertices[b],vertices[d]))+
                       _length(_vsub(vertices[d],vertices[a])))
            if perimeter<=max_perimeter:
                additions.append((a,d,b))
                remaining.difference_update(used)
                continue
        remaining.discard(next(iter(remaining)))
    return faces+additions,len(additions)


def repair_mesh(mesh: TriangleMesh, options: RepairOptions | None = None) -> MeshRepairReport:
    """Repair a copy of a triangle mesh; the input object is never mutated."""
    if not isinstance(mesh, TriangleMesh):
        raise ValueError("mesh must be a TriangleMesh.")
    opts = options or RepairOptions()
    before = analyze_mesh(mesh)
    vertices, faces, welded = _weld(mesh, opts.weld_tolerance)
    changes: list[RepairChange] = []
    if welded: changes.append(RepairChange("weld_vertices", welded, "Merged vertices within the configured tolerance."))
    if opts.remove_degenerate:
        kept = [f for f in faces if len(set(f)) == 3 and _area(*(vertices[i] for i in f)) > 1e-15]
        removed = len(faces)-len(kept)
        faces = kept
        if removed: changes.append(RepairChange("remove_degenerate_faces", removed, "Removed zero-area or collapsed triangles."))
    if opts.remove_duplicate_faces:
        unique = []
        seen = set()
        for f in faces:
            key = tuple(sorted(f))
            if key not in seen:
                seen.add(key); unique.append(f)
        removed = len(faces)-len(unique)
        faces = unique
        if removed: changes.append(RepairChange("remove_duplicate_faces", removed, "Kept the first face for each unordered triangle."))
    unsafe_orientation = False
    if opts.orient_faces:
        faces, flipped, unsafe_orientation = _orient_faces(vertices, faces)
        if flipped: changes.append(RepairChange("orient_faces", flipped, "Propagated consistent winding across manifold adjacency."))
    if opts.fill_triangular_holes:
        faces, filled = _fill_safe_triangular_holes(vertices, faces, opts.max_hole_perimeter)
        if filled: changes.append(RepairChange("fill_triangular_holes", filled, "Closed small three-edge boundary loops supported by at least three neighboring faces."))
    if opts.remove_unused_vertices:
        used = sorted({i for f in faces for i in f})
        remap = {old:new for new,old in enumerate(used)}
        removed = len(vertices)-len(used)
        vertices = [vertices[i] for i in used]
        faces = [tuple(remap[i] for i in f) for f in faces]  # type: ignore[list-item]
        if removed: changes.append(RepairChange("remove_unused_vertices", removed, "Removed vertices not referenced by any face."))
    repaired = TriangleMesh(tuple(vertices), tuple(faces))
    after = analyze_mesh(repaired)
    warnings = []
    if unsafe_orientation: warnings.append("Orientation conflicts or non-manifold edges prevented a complete winding repair.")
    if after.boundary_edges: warnings.append("Open boundaries remain; automatic hole filling is deliberately not inferred.")
    if after.non_manifold_edges: warnings.append("Non-manifold topology remains and requires manual review.")
    if after.connected_components > 1: warnings.append("Multiple connected components remain; no component was discarded.")
    return MeshRepairReport(repaired, tuple(changes), before, after, repaired != mesh,
                            bool(warnings), tuple(warnings))


MAX_STL_TRIANGLES = 500_000
MAX_WALL_THICKNESS_FACES = 50_000
MAX_WALL_THICKNESS_SAMPLES = 200


def load_binary_stl(data: bytes | bytearray | memoryview) -> TriangleMesh:
    raw = bytes(data)
    if len(raw) < 84:
        raise ValueError("Input is not a complete binary STL.")
    count = struct.unpack_from("<I", raw, 80)[0]
    if count == 0 or count > MAX_STL_TRIANGLES:
        raise ValueError("Binary STL triangle count is empty or exceeds the safe inspection limit.")
    if 84 + count*50 != len(raw):
        raise ValueError("Binary STL size does not match its triangle count.")
    vertices: list[Vector] = []
    faces: list[Face] = []
    offset = 84
    for _ in range(count):
        rec = struct.unpack_from("<12fH", raw, offset)
        base = len(vertices)
        vertices.extend(((rec[3],rec[4],rec[5]),(rec[6],rec[7],rec[8]),(rec[9],rec[10],rec[11])))
        faces.append((base,base+1,base+2))
        offset += 50
    return TriangleMesh(tuple(vertices),tuple(faces))


def load_ascii_stl(data: bytes | bytearray | memoryview) -> TriangleMesh:
    try:
        lines = bytes(data).decode("ascii").splitlines()
    except UnicodeDecodeError:
        raise ValueError("ASCII STL must contain ASCII text.") from None
    vertices: list[Vector] = []
    faces: list[Face] = []
    pending: list[Vector] = []
    for line_no,line in enumerate(lines,1):
        parts=line.strip().split()
        if not parts or parts[0].lower() != "vertex": continue
        if len(parts) != 4:
            raise ValueError(f"Invalid vertex record on line {line_no}.")
        try: point=tuple(float(x) for x in parts[1:])
        except ValueError: raise ValueError(f"Invalid vertex record on line {line_no}.") from None
        if not all(math.isfinite(x) for x in point):
            raise ValueError("STL coordinates must be finite.")
        pending.append(point)  # type: ignore[arg-type]
        if len(vertices)//3 >= MAX_STL_TRIANGLES:
            raise ValueError("ASCII STL exceeds the safe triangle inspection limit.")
        if len(pending)==3:
            base=len(vertices); vertices.extend(pending); faces.append((base,base+1,base+2)); pending=[]
    if pending or not faces:
        raise ValueError("ASCII STL must contain complete triangle facets.")
    return TriangleMesh(tuple(vertices),tuple(faces))


def load_stl(data: bytes | bytearray | memoryview) -> TriangleMesh:
    raw=bytes(data)
    if len(raw)>256*1024*1024:
        raise ValueError("STL input exceeds the safe package-size limit.")
    if len(raw)>=84:
        count=struct.unpack_from("<I",raw,80)[0]
        if 84+count*50==len(raw):
            return load_binary_stl(raw)
    return load_ascii_stl(raw)


def encode_binary_stl(mesh: TriangleMesh, header: str = "HX3D repaired mesh") -> bytes:
    if len(mesh.faces) > 0xFFFFFFFF:
        raise ValueError("Mesh contains too many triangles for binary STL.")
    label=header.encode("ascii","replace")[:80].ljust(80,b" ")
    out=bytearray(label+struct.pack("<I",len(mesh.faces)))
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        n=_normal(a,b,c)
        values=(*n,*a,*b,*c)
        if not all(math.isfinite(v) and abs(v)<=3.4028234e38 for v in values):
            raise ValueError("Mesh coordinates exceed binary STL numeric limits.")
        out.extend(struct.pack("<12fH",*values,0))
    return bytes(out)


def repair_stl(data: bytes | bytearray | memoryview, options: RepairOptions | None = None) -> tuple[bytes, MeshRepairReport]:
    """Return a repaired binary STL and its report; never writes over the source."""
    mesh=load_stl(data)
    report=repair_mesh(mesh,options)
    return encode_binary_stl(report.mesh),report


def repair_stl_file(source: str | Path, destination: str | Path, options: RepairOptions | None = None) -> MeshRepairReport:
    """Write a separate repaired STL file, refusing to overwrite the source."""
    src=Path(source)
    dst=Path(destination)
    try:
        if src.resolve()==dst.resolve():
            raise ValueError("Source and destination must be different files.")
        if src.stat().st_size>256*1024*1024:
            raise ValueError("STL input exceeds the safe package-size limit.")
        raw=src.read_bytes()
        encoded,report=repair_stl(raw,options)
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(encoded)
    except ValueError:
        raise
    except OSError:
        raise ValueError("Unable to read source or write repaired STL destination.") from None
    return report


@dataclass(frozen=True)
class BuildOrientation:
    rotation_degrees: tuple[int,int,int]
    oriented_dimensions_mm: Vector
    fits: bool
    clearance_mm: Vector


def find_axis_aligned_build_orientation(dimensions_mm: Vector, bed_mm: Vector, *, margin_mm: float=0.0) -> tuple[BuildOrientation,...]:
    """Evaluate the six unique axis-aligned dimension permutations without altering mesh geometry."""
    if len(dimensions_mm)!=3 or len(bed_mm)!=3 or not all(math.isfinite(v) and v>0 for v in (*dimensions_mm,*bed_mm)):
        raise ValueError("Model and bed dimensions must be finite positive triples.")
    if not math.isfinite(margin_mm) or margin_mm<0:
        raise ValueError("margin_mm must be finite and non-negative.")
    usable=tuple(v-2*margin_mm for v in bed_mm)
    if any(v<=0 for v in usable): raise ValueError("Margin leaves no usable build volume.")
    rotations={
        (0,1,2):(0,0,0), (0,2,1):(90,0,0), (1,0,2):(0,0,90),
        (1,2,0):(0,270,270), (2,0,1):(90,0,90), (2,1,0):(0,90,0),
    }
    candidates=[]
    for perm, rotation in rotations.items():
        dims=tuple(dimensions_mm[i] for i in perm)
        clearance=tuple(usable[i]-dims[i] for i in range(3))
        candidates.append(BuildOrientation(rotation,dims,all(v>=0 for v in clearance),clearance))
    return tuple(sorted(candidates,key=lambda x:(not x.fits,-min(x.clearance_mm),sum(max(0,-v) for v in x.clearance_mm))))


@dataclass(frozen=True)
class WallThicknessEstimate:
    minimum_mm: float | None
    mean_mm: float | None
    maximum_mm: float | None
    sample_count: int
    method: str
    warnings: tuple[str,...]


def estimate_wall_thickness(mesh: TriangleMesh, *, sample_limit: int=500, max_distance_mm: float=20.0) -> WallThicknessEstimate:
    """Estimate local thickness by bidirectional ray tests from face centroids.

    This is a sampled heuristic, not a certified wall-thickness measurement.
    """
    if sample_limit<1 or not math.isfinite(max_distance_mm) or max_distance_mm<=0:
        raise ValueError("sample_limit and max_distance_mm must be positive.")
    if len(mesh.faces)>MAX_WALL_THICKNESS_FACES:
        return WallThicknessEstimate(None,None,None,0,"sampled_ray_cast",
                                     ("mesh_exceeds_wall_thickness_face_limit",))
    sample_limit=min(sample_limit,MAX_WALL_THICKNESS_SAMPLES)
    if not mesh.faces: return WallThicknessEstimate(None,None,None,0,"sampled_ray_cast",("empty_mesh",))
    stride=max(1,math.ceil(len(mesh.faces)/sample_limit))
    samples=[]
    for fi in range(0,len(mesh.faces),stride):
        face=mesh.faces[fi]
        a,b,c=(mesh.vertices[i] for i in face)
        n=_normal(a,b,c)
        if n==(0.0,0.0,0.0): continue
        origin=tuple((a[i]+b[i]+c[i])/3 for i in range(3))
        hits=[]
        for sign in (-1.0, 1.0):
            direction=(n[0]*sign,n[1]*sign,n[2]*sign)
            nearest=None
            for fj,(u,v,w) in enumerate(mesh.faces):
                if fj==fi: continue
                p,q,r=(mesh.vertices[i] for i in (u,v,w))
                e1=_vsub(q,p); e2=_vsub(r,p)
                h=_cross(direction,e2); det=_dot(e1,h)
                if abs(det)<1e-12: continue
                inv=1.0/det; s=_vsub(origin,p); uu=inv*_dot(s,h)
                if uu<0 or uu>1: continue
                qv=_cross(s,e1); vv=inv*_dot(direction,qv)
                if vv<0 or uu+vv>1: continue
                distance=inv*_dot(e2,qv)
                if 1e-6<distance<=max_distance_mm and (nearest is None or distance<nearest): nearest=distance
            if nearest is not None: hits.append(nearest)
        if hits: samples.append(min(hits))
    if not samples:
        return WallThicknessEstimate(None,None,None,0,"sampled_ray_cast",("no_opposing_surface_hits",))
    return WallThicknessEstimate(min(samples),math.fsum(samples)/len(samples),max(samples),len(samples),
                                 "sampled_ray_cast",("Approximate sampled result; curved, concave, open, or thin features may be missed.",))


@dataclass(frozen=True)
class PrintRiskFinding:
    code: str
    severity: str
    affected_face_indices: tuple[int,...]
    message: str


def detect_print_risks(mesh: TriangleMesh, *, minimum_wall_mm: float=0.8, max_overhang_degrees: float=45.0,
                       minimum_feature_area_mm2: float=0.05) -> tuple[PrintRiskFinding,...]:
    """Flag geometric warning signals; it does not simulate a slicer."""
    if not math.isfinite(minimum_wall_mm) or minimum_wall_mm<=0:
        raise ValueError("minimum_wall_mm must be positive.")
    if not 0<=max_overhang_degrees<90 or not math.isfinite(max_overhang_degrees):
        raise ValueError("max_overhang_degrees must be between 0 and 90.")
    if not math.isfinite(minimum_feature_area_mm2) or minimum_feature_area_mm2<0:
        raise ValueError("minimum_feature_area_mm2 must be non-negative.")
    overhang=[]; small=[]
    threshold=math.cos(math.radians(90-max_overhang_degrees))
    for i,face in enumerate(mesh.faces):
        a,b,c=(mesh.vertices[j] for j in face)
        n=_normal(a,b,c)
        if n[2] < -threshold: overhang.append(i)
        if _area(a,b,c)<minimum_feature_area_mm2: small.append(i)
    findings=[]
    if overhang: findings.append(PrintRiskFinding("steep_downward_faces","warning",tuple(overhang),"Faces may require support depending on material, cooling, and slicer settings."))
    if small: findings.append(PrintRiskFinding("small_surface_features","warning",tuple(small),"Very small triangles may represent fragile or difficult-to-print details."))
    if not analyze_mesh(mesh).watertight:
        findings.append(PrintRiskFinding("mesh_not_watertight","error",(),"Mesh is not closed manifold; slicing may be unreliable."))
    thickness=estimate_wall_thickness(mesh,sample_limit=min(250,len(mesh.faces)))
    if thickness.minimum_mm is not None and thickness.minimum_mm<minimum_wall_mm:
        findings.append(PrintRiskFinding("thin_wall_estimate","warning",(),f"Sampled wall thickness {thickness.minimum_mm:.4g} mm is below the configured threshold."))
    return tuple(findings)


def export_glb(mesh: TriangleMesh) -> bytes:
    """Create a minimal glTF 2.0 binary (GLB) preview of a triangle mesh."""
    import json
    if not mesh.vertices or not mesh.faces:
        raise ValueError("A preview requires at least one vertex and one face.")
    positions=[component for p in mesh.vertices for component in p]
    if any(abs(value)>3.4028234e38 for value in positions):
        raise ValueError("Mesh coordinates exceed glTF float32 limits.")
    indices=[i for f in mesh.faces for i in f]
    if max(indices)>65535:
        index_format="<I"; component_type=5125
    else:
        index_format="<H"; component_type=5123
    position_bytes=struct.pack("<"+"f"*len(positions),*positions)
    index_bytes=struct.pack("<"+("I" if component_type==5125 else "H")*len(indices),*indices)
    while len(position_bytes)%4: position_bytes+=b"\\0"
    index_offset=len(position_bytes)
    while len(index_bytes)%4: index_bytes+=b"\\0"
    binary=position_bytes+index_bytes
    bounds=mesh.bounds
    doc={"asset":{"version":"2.0","generator":"HX3D Print Toolkit"},
         "buffers":[{"byteLength":len(binary)}],
         "bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":len(position_bytes),"target":34962},
                        {"buffer":0,"byteOffset":index_offset,"byteLength":len(index_bytes),"target":34963}],
         "accessors":[{"bufferView":0,"componentType":5126,"count":len(mesh.vertices),"type":"VEC3",
                       "min":list(bounds[0]),"max":list(bounds[1])},
                      {"bufferView":1,"componentType":component_type,"count":len(indices),"type":"SCALAR"}],
         "meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],
         "nodes":[{"mesh":0}],"scenes":[{"nodes":[0]}],"scene":0}
    encoded=json.dumps(doc,separators=(",",":"),allow_nan=False).encode("utf-8")
    while len(encoded)%4: encoded+=b" "
    total=12+8+len(encoded)+8+len(binary)
    return struct.pack("<4sII",b"glTF",2,total)+struct.pack("<I4s",len(encoded),b"JSON")+encoded+struct.pack("<I4s",len(binary),b"BIN\\0")+binary


@dataclass(frozen=True)
class TriangleQualityReport:
    face_count: int
    minimum_aspect_ratio: float | None
    mean_aspect_ratio: float | None
    maximum_aspect_ratio: float | None
    minimum_angle_degrees: float | None
    mean_minimum_angle_degrees: float | None
    maximum_angle_degrees: float | None
    skinny_face_count: int
    degenerate_face_count: int
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class MeshComponentReport:
    face_indices: tuple[int, ...]
    vertex_count: int
    face_count: int
    surface_area: float
    signed_volume: float
    bounds: tuple[Vector, Vector] | None
    boundary_edge_count: int
    non_manifold_edge_count: int
    watertight: bool


def face_normals(mesh: TriangleMesh) -> tuple[Vector, ...]:
    """Return one unit normal per face; degenerate faces receive a zero vector."""
    return tuple(_normal(*(mesh.vertices[i] for i in face)) for face in mesh.faces)


def vertex_normals(mesh: TriangleMesh) -> tuple[Vector, ...]:
    """Return area-weighted averaged vertex normals."""
    accum=[[0.0,0.0,0.0] for _ in mesh.vertices]
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        raw=_cross(_vsub(b,a),_vsub(c,a))
        for index in face:
            for axis in range(3):
                accum[index][axis]+=raw[axis]
    result=[]
    for value in accum:
        size=math.sqrt(sum(v*v for v in value))
        result.append((0.0,0.0,0.0) if size==0 else tuple(v/size for v in value))
    return tuple(result)  # type: ignore[return-value]


def analyze_triangle_quality(mesh: TriangleMesh, *, skinny_aspect_ratio: float=10.0) -> TriangleQualityReport:
    """Measure triangle edge-ratio and smallest-angle quality indicators."""
    if not math.isfinite(skinny_aspect_ratio) or skinny_aspect_ratio<=1:
        raise ValueError("skinny_aspect_ratio must be finite and greater than one.")
    ratios=[]; minima=[]; degenerate=0
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        lengths=(_length(_vsub(a,b)),_length(_vsub(b,c)),_length(_vsub(c,a)))
        area=_area(a,b,c)
        if area<=1e-15 or min(lengths)<=0:
            degenerate+=1
            continue
        ratios.append(max(lengths)/min(lengths))
        angles=[]
        for opposite,side1,side2 in ((lengths[1],lengths[0],lengths[2]),
                                     (lengths[2],lengths[0],lengths[1]),
                                     (lengths[0],lengths[1],lengths[2])):
            cosine=(side1*side1+side2*side2-opposite*opposite)/(2*side1*side2)
            angles.append(math.degrees(math.acos(max(-1.0,min(1.0,cosine)))))
        minima.append(min(angles))
    skinny=sum(value>skinny_aspect_ratio for value in ratios)
    warnings=[]
    if degenerate: warnings.append("degenerate_faces")
    if skinny: warnings.append("high_edge_ratio_faces")
    if minima and min(minima)<10: warnings.append("very_small_triangle_angles")
    return TriangleQualityReport(
        len(mesh.faces),min(ratios) if ratios else None,
        math.fsum(ratios)/len(ratios) if ratios else None,
        max(ratios) if ratios else None,min(minima) if minima else None,
        math.fsum(minima)/len(minima) if minima else None,
        max(minima) if minima else None,skinny,degenerate,tuple(warnings))


def connected_face_components(mesh: TriangleMesh) -> tuple[tuple[int, ...], ...]:
    """Return face-index components connected through shared indexed edges."""
    edge_faces: dict[tuple[int,int],list[int]]=defaultdict(list)
    for fi,face in enumerate(mesh.faces):
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            edge_faces[(min(u,v),max(u,v))].append(fi)
    adjacency=[set() for _ in mesh.faces]
    for attached in edge_faces.values():
        for fi in attached:
            adjacency[fi].update(other for other in attached if other!=fi)
    seen=set(); result=[]
    for start in range(len(mesh.faces)):
        if start in seen: continue
        seen.add(start); queue=[start]; component=[]
        while queue:
            current=queue.pop(); component.append(current)
            for other in adjacency[current]:
                if other not in seen:
                    seen.add(other); queue.append(other)
        result.append(tuple(sorted(component)))
    return tuple(result)


def analyze_mesh_components(mesh: TriangleMesh) -> tuple[MeshComponentReport, ...]:
    """Analyze each edge-connected shell independently without deleting any shell."""
    reports=[]
    for component in connected_face_components(mesh):
        faces=[mesh.faces[i] for i in component]
        used=sorted({v for face in faces for v in face})
        remap={old:new for new,old in enumerate(used)}
        submesh=TriangleMesh(tuple(mesh.vertices[i] for i in used),
                             tuple(tuple(remap[i] for i in face) for face in faces))  # type: ignore[arg-type]
        edges=defaultdict(int)
        for face in submesh.faces:
            for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
                edges[(min(u,v),max(u,v))]+=1
        boundary=sum(count==1 for count in edges.values())
        nonmanifold=sum(count>2 for count in edges.values())
        reports.append(MeshComponentReport(
            component,len(used),len(faces),
            math.fsum(_area(*(submesh.vertices[i] for i in face)) for face in submesh.faces),
            _volume(list(submesh.vertices),list(submesh.faces)),submesh.bounds,
            boundary,nonmanifold,bool(faces) and boundary==0 and nonmanifold==0))
    return tuple(reports)


def extract_boundary_loops(mesh: TriangleMesh) -> tuple[tuple[int, ...], ...]:
    """Extract unbranched closed boundary loops; branched/open chains are omitted."""
    uses=defaultdict(list)
    for face in mesh.faces:
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            uses[(min(u,v),max(u,v))].append((u,v))
    boundary=[items[0] for items in uses.values() if len(items)==1]
    outgoing=defaultdict(list); incoming=defaultdict(int)
    for u,v in boundary:
        outgoing[u].append(v); incoming[v]+=1
    if any(len(v)!=1 for v in outgoing.values()) or any(incoming[v]!=1 for v in outgoing):
        return ()
    remaining=set(boundary); loops=[]
    while remaining:
        start=next(iter(remaining))[0]; current=start; loop=[start]; used=[]; valid=True
        for _ in range(len(boundary)+1):
            options=outgoing.get(current,())
            if len(options)!=1: valid=False; break
            nxt=options[0]; edge=(current,nxt)
            if edge not in remaining: 
                if nxt==start: break
                valid=False; break
            used.append(edge); current=nxt
            if current==start: break
            loop.append(current)
        if valid and current==start and len(loop)>=3:
            loops.append(tuple(loop)); remaining.difference_update(used)
        else:
            remaining.discard(next(iter(remaining)))
    return tuple(loops)


def surface_area_centroid(mesh: TriangleMesh) -> Vector | None:
    """Return the area-weighted centroid of all non-degenerate triangles."""
    total=0.0; weighted=[0.0,0.0,0.0]
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        area=_area(a,b,c)
        if area==0: continue
        center=((a[0]+b[0]+c[0])/3,(a[1]+b[1]+c[1])/3,(a[2]+b[2]+c[2])/3)
        total+=area
        for axis in range(3): weighted[axis]+=center[axis]*area
    if total==0: return None
    return tuple(value/total for value in weighted)  # type: ignore[return-value]


@dataclass(frozen=True)
class MeshComparison:
    reference_vertex_count: int
    candidate_vertex_count: int
    reference_face_count: int
    candidate_face_count: int
    dimension_delta: Vector | None
    surface_area_delta: float
    signed_volume_delta: float
    volume_delta: float
    bounds_match: bool | None
    topology_warning_delta: tuple[str, ...]


@dataclass(frozen=True)
class MeshEdgeSummary:
    unique_edge_count: int
    boundary_edge_count: int
    manifold_edge_count: int
    non_manifold_edge_count: int
    minimum_length: float | None
    maximum_length: float | None
    mean_length: float | None


def compare_meshes(reference: TriangleMesh, candidate: TriangleMesh) -> MeshComparison:
    """Compare aggregate geometry and topology warnings without assuming vertex correspondence."""
    left=analyze_mesh(reference); right=analyze_mesh(candidate)
    delta=None
    if reference.bounds is not None and candidate.bounds is not None:
        delta=tuple(candidate.dimensions[i]-reference.dimensions[i] for i in range(3))
    return MeshComparison(
        left.vertex_count,right.vertex_count,left.face_count,right.face_count,delta,
        right.surface_area-left.surface_area,right.signed_volume-left.signed_volume,
        right.volume-left.volume,
        None if left.bounds is None or right.bounds is None else left.bounds==right.bounds,
        tuple(sorted(set(right.warnings)-set(left.warnings))))


def mesh_edge_summary(mesh: TriangleMesh) -> MeshEdgeSummary:
    """Summarize unique indexed edges and their lengths/incidence."""
    uses=defaultdict(int); lengths={}
    for face in mesh.faces:
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            key=(min(u,v),max(u,v)); uses[key]+=1
            if key not in lengths:
                lengths[key]=_length(_vsub(mesh.vertices[u],mesh.vertices[v]))
    values=list(lengths.values())
    return MeshEdgeSummary(
        len(values),sum(count==1 for count in uses.values()),
        sum(count==2 for count in uses.values()),sum(count>2 for count in uses.values()),
        min(values) if values else None,max(values) if values else None,
        math.fsum(values)/len(values) if values else None)


def vertex_valences(mesh: TriangleMesh) -> tuple[int, ...]:
    """Return unique neighboring-vertex counts for every vertex."""
    neighbors=[set() for _ in mesh.vertices]
    for a,b,c in mesh.faces:
        neighbors[a].update((b,c)); neighbors[b].update((a,c)); neighbors[c].update((a,b))
    return tuple(len(items) for items in neighbors)


def translate_mesh(mesh: TriangleMesh, offset: Vector) -> TriangleMesh:
    if len(offset)!=3 or not all(math.isfinite(v) for v in offset):
        raise ValueError("offset must contain three finite values.")
    return TriangleMesh(tuple(tuple(p[i]+offset[i] for i in range(3)) for p in mesh.vertices),mesh.faces)  # type: ignore[arg-type]


def scale_mesh(mesh: TriangleMesh, factors: Vector) -> TriangleMesh:
    if len(factors)!=3 or not all(math.isfinite(v) and v>0 for v in factors):
        raise ValueError("scale factors must be three finite positive values.")
    return TriangleMesh(tuple(tuple(p[i]*factors[i] for i in range(3)) for p in mesh.vertices),mesh.faces)  # type: ignore[arg-type]


def rotate_mesh(mesh: TriangleMesh, angles_degrees: Vector) -> TriangleMesh:
    """Rotate around the origin using X, then Y, then Z Euler rotations."""
    if len(angles_degrees)!=3 or not all(math.isfinite(v) for v in angles_degrees):
        raise ValueError("rotation angles must be three finite values.")
    ax,ay,az=(math.radians(v) for v in angles_degrees)
    cx,sx=math.cos(ax),math.sin(ax); cy,sy=math.cos(ay),math.sin(ay); cz,sz=math.cos(az),math.sin(az)
    result=[]
    for x,y,z in mesh.vertices:
        y,z= y*cx-z*sx, y*sx+z*cx
        x,z= x*cy+z*sy, -x*sy+z*cy
        x,y= x*cz-y*sz, x*sz+y*cz
        result.append((x,y,z))
    return TriangleMesh(tuple(result),mesh.faces)


def center_mesh_at_origin(mesh: TriangleMesh) -> TriangleMesh:
    """Translate the bounding-box center to the origin."""
    bounds=mesh.bounds
    if bounds is None: return mesh
    center=tuple((bounds[0][i]+bounds[1][i])/2 for i in range(3))
    return translate_mesh(mesh,tuple(-v for v in center))  # type: ignore[arg-type]


def place_mesh_on_build_plate(mesh: TriangleMesh, *, plate_z: float=0.0) -> TriangleMesh:
    """Translate the mesh so its lowest Z bound rests on the requested plate plane."""
    if not math.isfinite(plate_z): raise ValueError("plate_z must be finite.")
    bounds=mesh.bounds
    if bounds is None: return mesh
    return translate_mesh(mesh,(0.0,0.0,plate_z-bounds[0][2]))


def flip_mesh_normals(mesh: TriangleMesh) -> TriangleMesh:
    """Reverse every triangle winding while preserving all vertex coordinates."""
    return TriangleMesh(mesh.vertices,tuple((a,c,b) for a,b,c in mesh.faces))


def mesh_volume_centroid(mesh: TriangleMesh) -> Vector | None:
    """Calculate the signed tetrahedral volume centroid for a closed oriented mesh."""
    analysis=analyze_mesh(mesh)
    if (not analysis.watertight or analysis.inconsistent_winding_edges
            or abs(analysis.signed_volume)<=1e-15):
        return None
    shell_signs={1 if item.signed_volume>0 else -1
                 for item in analyze_mesh_components(mesh)
                 if abs(item.signed_volume)>1e-15}
    if len(shell_signs)>1:
        return None
    weighted=[0.0,0.0,0.0]
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        tetra=_dot(a,_cross(b,c))/6.0
        center=tuple((a[i]+b[i]+c[i])/4.0 for i in range(3))
        for axis in range(3): weighted[axis]+=center[axis]*tetra
    return tuple(value/analysis.signed_volume for value in weighted)  # type: ignore[return-value]


@dataclass(frozen=True)
class MeshGeometryMetrics:
    dimensions: Vector
    bounds_center: Vector | None
    bounding_box_diagonal: float
    dimension_ratios: Vector | None
    surface_area: float
    signed_volume: float
    volume: float
    surface_area_centroid: Vector | None


@dataclass(frozen=True)
class FaceOrientationReport:
    upward_face_count: int
    downward_face_count: int
    vertical_face_count: int
    overhang_face_count: int
    upward_area: float
    downward_area: float
    vertical_area: float
    overhang_area: float
    total_area: float
    overhang_area_fraction: float | None


@dataclass(frozen=True)
class VertexTopologyReport:
    isolated_vertex_count: int
    boundary_vertex_count: int
    non_manifold_vertex_count: int
    valence_histogram: tuple[tuple[int,int], ...]


def mesh_geometry_metrics(mesh: TriangleMesh) -> MeshGeometryMetrics:
    analysis=analyze_mesh(mesh); bounds=analysis.bounds
    center=None
    if bounds is not None:
        center=tuple((bounds[0][i]+bounds[1][i])/2 for i in range(3))
    dims=mesh.dimensions
    ratios=None
    if min(dims)>0:
        ratios=tuple(max(dims)/value for value in dims)
    return MeshGeometryMetrics(
        dims,center,math.sqrt(sum(v*v for v in dims)),ratios,
        analysis.surface_area,analysis.signed_volume,analysis.volume,
        surface_area_centroid(mesh))


def analyze_face_orientations(mesh: TriangleMesh, *, overhang_degrees: float=45.0,
                              vertical_tolerance_degrees: float=5.0) -> FaceOrientationReport:
    if not math.isfinite(overhang_degrees) or not 0<=overhang_degrees<90:
        raise ValueError("overhang_degrees must be between 0 and 90.")
    if not math.isfinite(vertical_tolerance_degrees) or not 0<=vertical_tolerance_degrees<45:
        raise ValueError("vertical_tolerance_degrees must be between 0 and 45.")
    up=down=vertical=overhang=0
    up_area=down_area=vertical_area=overhang_area=total=0.0
    overhang_limit=-math.cos(math.radians(90-overhang_degrees))
    vertical_limit=math.sin(math.radians(vertical_tolerance_degrees))
    for face in mesh.faces:
        a,b,c=(mesh.vertices[i] for i in face)
        area=_area(a,b,c); nz=_normal(a,b,c)[2]; total+=area
        if abs(nz)<=vertical_limit:
            vertical+=1; vertical_area+=area
        elif nz>0:
            up+=1; up_area+=area
        else:
            down+=1; down_area+=area
        if nz<overhang_limit:
            overhang+=1; overhang_area+=area
    return FaceOrientationReport(
        up,down,vertical,overhang,up_area,down_area,vertical_area,
        overhang_area,total,None if total==0 else overhang_area/total)


def analyze_vertex_topology(mesh: TriangleMesh) -> VertexTopologyReport:
    neighbors=[set() for _ in mesh.vertices]
    incident=[0 for _ in mesh.vertices]
    boundary_vertices=set(); nonmanifold_vertices=set()
    edge_uses=defaultdict(int)
    for face in mesh.faces:
        a,b,c=face
        for i in face: incident[i]+=1
        for u,v in ((a,b),(b,c),(c,a)):
            neighbors[u].add(v); neighbors[v].add(u)
            edge_uses[(min(u,v),max(u,v))]+=1
    for (u,v),count in edge_uses.items():
        if count==1: boundary_vertices.update((u,v))
        if count>2: nonmanifold_vertices.update((u,v))
    valences=Counter(len(items) for items in neighbors)
    return VertexTopologyReport(
        sum(count==0 for count in incident),len(boundary_vertices),
        len(nonmanifold_vertices),tuple(sorted(valences.items())))


def find_degenerate_faces(mesh: TriangleMesh, *, area_epsilon: float=1e-15) -> tuple[int,...]:
    if not math.isfinite(area_epsilon) or area_epsilon<0:
        raise ValueError("area_epsilon must be finite and non-negative.")
    return tuple(i for i,face in enumerate(mesh.faces)
                 if len(set(face))<3 or _area(*(mesh.vertices[v] for v in face))<=area_epsilon)


def find_duplicate_face_groups(mesh: TriangleMesh) -> tuple[tuple[int,...],...]:
    groups=defaultdict(list)
    for index,face in enumerate(mesh.faces):
        groups[tuple(sorted(face))].append(index)
    return tuple(tuple(indices) for indices in groups.values() if len(indices)>1)


def find_unused_vertices(mesh: TriangleMesh) -> tuple[int,...]:
    used={v for face in mesh.faces for v in face}
    return tuple(i for i in range(len(mesh.vertices)) if i not in used)


def find_boundary_edges(mesh: TriangleMesh) -> tuple[tuple[int,int],...]:
    uses=defaultdict(int)
    for face in mesh.faces:
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            uses[(min(u,v),max(u,v))]+=1
    return tuple(sorted(edge for edge,count in uses.items() if count==1))


def find_non_manifold_edges(mesh: TriangleMesh) -> tuple[tuple[int,int],...]:
    uses=defaultdict(int)
    for face in mesh.faces:
        for u,v in ((face[0],face[1]),(face[1],face[2]),(face[2],face[0])):
            uses[(min(u,v),max(u,v))]+=1
    return tuple(sorted(edge for edge,count in uses.items() if count>2))
