"""Real-world geography for Noriai: study areas, road networks, travel times, census mesh.

Each area (Abira, Ishikari, Sapporo Shiroishi-ku) has its own folder under data/cache/<area>/
with the town boundary, the drivable road network (OpenStreetMap), facilities and the 2020 Census
1 km mesh population. scripts/fetch_data.py --area <area> builds it.
"""
from __future__ import annotations

from pathlib import Path

import networkx as nx
import numpy as np
import osmnx as ox
import scipy.sparse as sp
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import box

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "out"

# town: Nominatim query for the boundary. anchors: places outside the boundary the study area must
# reach (hospitals residents travel to). max_lat: clip a very long municipality to its populated part.
AREAS = {
    "abira": {"town": "安平町, 北海道, 日本", "label": ("安平町", "Abira"),
              "anchors": ["苫小牧駅, 北海道, 日本", "千歳駅, 北海道, 日本"]},
    "ishikari": {"town": "石狩市, 北海道, 日本", "label": ("石狩市", "Ishikari"),
                 "anchors": ["手稲駅, 北海道, 日本"], "max_lat": 43.30},
    "sapporo": {"town": "白石区, 札幌市, 北海道, 日本", "label": ("札幌市白石区", "Sapporo Shiroishi-ku"),
                "anchors": []},
}
DEFAULT_AREA = "abira"

# Snow slows everything down. Applied on top of free-flow travel times.
WINTER_FACTOR = 1.3


def paths(area: str = DEFAULT_AREA) -> dict[str, Path]:
    d = CACHE / area
    return {"dir": d, "graph": d / "study_drive.graphml", "boundary": d / "boundary.geojson",
            "area": d / "study_area.geojson", "pois": d / "pois.geojson", "mesh": d / "mesh_pop.geojson",
            "named": d / "named.geojson"}


# Back-compatible names: Abira.
GRAPH_PATH = paths()["graph"]
BOUNDARY_PATH = paths()["boundary"]
AREA_PATH = paths()["area"]
POI_PATH = paths()["pois"]
MESH_PATH = paths()["mesh"]


def mesh3_polygon(code: str):
    """Polygon (lon/lat, JGD2011 ~ WGS84) of a 3rd-level (1 km) standard grid square."""
    p, u = int(code[0:2]), int(code[2:4])
    q, v = int(code[4]), int(code[5])
    r, w = int(code[6]), int(code[7])
    south = p / 1.5 + q * 5 / 60 + r * 30 / 3600
    west = u + 100 + v * 7.5 / 60 + w * 45 / 3600
    return box(west, south, west + 45 / 3600, south + 30 / 3600)


_GRAPHS: dict[str, nx.MultiDiGraph] = {}


def load_graph(area: str = DEFAULT_AREA) -> nx.MultiDiGraph:
    """Drivable road network with free-flow `travel_time` (seconds) on every edge."""
    if area not in _GRAPHS:
        path = paths(area)["graph"]
        if not path.exists():
            raise FileNotFoundError(f"{path} missing: run scripts/fetch_data.py --area {area} first")
        _GRAPHS[area] = ox.load_graphml(path)
    return _GRAPHS[area]


def nearest_nodes(lons, lats, area: str = DEFAULT_AREA) -> list[int]:
    return [snap(x, y, area) for x, y in zip(lons, lats)]


_MAIN: dict[str, set] = {}
_TREE: dict[str, tuple] = {}


def main_component(area: str = DEFAULT_AREA) -> set:
    """Nodes of the largest strongly connected component: every pair reachable both ways.
    One-way stubs and parking aisles outside it would make places unreachable."""
    if area not in _MAIN:
        _MAIN[area] = max(nx.strongly_connected_components(load_graph(area)), key=len)
    return _MAIN[area]


def snap(lon: float, lat: float, area: str = DEFAULT_AREA) -> int:
    """Nearest road node inside the main component."""
    if area not in _TREE:
        from sklearn.neighbors import BallTree
        G = load_graph(area)
        ids = [n for n in G.nodes if n in main_component(area)]
        coords = np.radians([[G.nodes[n]["y"], G.nodes[n]["x"]] for n in ids])
        _TREE[area] = (BallTree(coords, metric="haversine"), ids)
    tree, ids = _TREE[area]
    _, idx = tree.query(np.radians([[lat, lon]]), k=1)
    return ids[int(idx[0][0])]


_CSR: dict[str, tuple[sp.csr_matrix, dict[int, int]]] = {}


def _csr(area: str):
    """Directed adjacency (seconds) of the road graph; parallel edges keep the fastest."""
    if area not in _CSR:
        G = load_graph(area)
        pos = {n: i for i, n in enumerate(G.nodes)}
        best: dict[tuple[int, int], float] = {}
        for u, v, d in G.edges(data=True):
            t = float(d.get("travel_time", 0.0))
            k = (pos[u], pos[v])
            if k not in best or t < best[k]:
                best[k] = t
        rows, cols = zip(*best.keys())
        M = sp.csr_matrix((np.fromiter(best.values(), float) + 1e-9, (rows, cols)), shape=(len(pos), len(pos)))
        _CSR[area] = (M, pos)
    return _CSR[area]


_LEN: dict[str, sp.csr_matrix] = {}


def road_distance_matrix(nodes: list[int], area: str = DEFAULT_AREA) -> np.ndarray:
    """Metres along roads between every pair of graph nodes (undirected: pipes follow streets)."""
    if area not in _LEN:
        G = load_graph(area)
        pos = _csr(area)[1]
        best: dict[tuple[int, int], float] = {}
        for u, v, d in G.edges(data=True):
            a, b = sorted((pos[u], pos[v]))
            length = float(d.get("length", 0.0))
            if (a, b) not in best or length < best[a, b]:
                best[a, b] = length
        rows, cols = zip(*best.keys())
        M = sp.csr_matrix((np.fromiter(best.values(), float) + 1e-6, (rows, cols)), shape=(len(pos), len(pos)))
        _LEN[area] = M
    pos = _csr(area)[1]
    idx = [pos[n] for n in nodes]
    return dijkstra(_LEN[area], directed=False, indices=idx)[:, idx]


def road_path(a: int, b: int, area: str = DEFAULT_AREA) -> list[tuple[float, float]]:
    """(lat, lon) points of the shortest road path between two graph nodes, by length."""
    G = load_graph(area)
    nodes = nx.shortest_path(G.to_undirected(as_view=True), a, b, weight="length")
    return [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in nodes]


def travel_time_matrix(nodes: list[int], winter: bool = True, area: str = DEFAULT_AREA) -> np.ndarray:
    """Minutes between every pair of graph nodes (directed, by car)."""
    M, pos = _csr(area)
    idx = [pos[n] for n in nodes]
    D = dijkstra(M, directed=True, indices=idx)          # seconds, one row per source
    factor = WINTER_FACTOR if winter else 1.0
    return D[:, idx] / 60.0 * factor
