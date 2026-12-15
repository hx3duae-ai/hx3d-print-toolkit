"""Reproducible, dependency-free benchmark for advanced mesh topology APIs.

Run after installing the package:
    python benchmarks/mesh_topology_benchmark.py --size 30
"""
import argparse
import json
from time import perf_counter

from hx3d_print_toolkit import analyze_vertex_links, find_self_intersections


def make_grid(size):
    vertices = [(float(x), float(y), 0.0) for y in range(size + 1) for x in range(size + 1)]
    triangles = []
    stride = size + 1
    for y in range(size):
        for x in range(size):
            a = y * stride + x
            b, c, d = a + 1, a + stride, a + stride + 1
            triangles.extend(((a, b, d), (a, d, c)))
    return vertices, triangles


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--size", type=int, default=20)
    args = parser.parse_args()
    if not 2 <= args.size <= 100:
        parser.error("--size must be between 2 and 100")
    vertices, triangles = make_grid(args.size)
    started = perf_counter()
    intersections = find_self_intersections(vertices, triangles)
    intersection_seconds = perf_counter() - started
    started = perf_counter()
    links = analyze_vertex_links(vertices, triangles)
    vertex_link_seconds = perf_counter() - started
    print(json.dumps({
        "grid_size": args.size,
        "vertices": len(vertices),
        "triangles": len(triangles),
        "intersection_candidate_pairs": intersections.candidate_pair_count,
        "self_intersections": len(intersections.intersection_pairs),
        "bow_tie_vertices": len(links.bow_tie_vertices),
        "non_manifold_vertices": len(links.non_manifold_vertices),
        "intersection_seconds": intersection_seconds,
        "vertex_link_seconds": vertex_link_seconds,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
