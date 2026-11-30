"""Thursday-morning demo on the real Abira map (all places inside Abira).

Destinations and workplaces are real facilities in Abira taken from OpenStreetMap: Watanabe
Clinic (Hayakita), Abira Oiwake Clinic, Abira Town Office and Oiwake Yokoen nursing
home. The residents and drivers are synthetic: each home is a random point on a local road
inside a census mesh drawn with probability proportional to the number of elderly one-person
households living there. Names are common surnames, not real individuals.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import osmnx as ox

from noriai import bus
from noriai.geo import DEFAULT_AREA, load_graph, main_component, paths, snap, travel_time_matrix
from noriai.matching import Driver, Request
from noriai.names import current, en
from noriai.parse import parse

LOCAL_ROADS = {"residential", "unclassified", "tertiary", "living_street", "service"}


def at(h: int, m: int = 0) -> float:
    return 60.0 * h + m


def hhmm(t: float) -> str:
    t = int(round(t))
    return f"{t // 60:d}:{t % 60:02d}"


@dataclass(frozen=True)
class Place:
    key: str
    name: str
    name_en: str
    kind: str
    lon: float
    lat: float
    node: int


class World:
    def __init__(self, seed: int = 7, area: str = DEFAULT_AREA):
        self.area = area
        p = paths(area)
        self.G = load_graph(area)
        self.town = gpd.read_file(p["boundary"])
        self.mesh = gpd.read_file(p["mesh"])
        pois = gpd.read_file(p["pois"])
        self.all_pois = pois
        self.pois = pois[pois.within(self.town.geometry.iloc[0])]
        self.named = gpd.read_file(p["named"]) if p["named"].exists() else self.all_pois.iloc[0:0]
        self.rng = np.random.default_rng(seed)
        nodes = ox.graph_to_gdfs(self.G, edges=False)
        local = set()
        for u, v, data in self.G.edges(data=True):
            hwy = data.get("highway")
            hwy = hwy if isinstance(hwy, list) else [hwy]
            if any(h in LOCAL_ROADS for h in hwy):
                local.update((u, v))
        main = main_component(area)
        self.nodes = nodes.loc[nodes.index.isin(local) & nodes.index.isin(main), ["geometry"]]
        self.places: list[Place] = []
        self.index: dict[str, int] = {}

    def _add(self, key: str, name: str, name_en: str, kind: str, lon: float, lat: float) -> int:
        node = snap(lon, lat, self.area)
        self.index[key] = len(self.places)
        self.places.append(Place(key, name, name_en, kind, lon, lat, node))
        return self.index[key]

    def poi(self, key: str, kind: str, name: str) -> int:
        """A real facility in Abira: the OSM feature of `kind` whose name contains `name`."""
        cand = self.pois[(self.pois["kind"] == kind)
                         & self.pois["name"].fillna("").str.contains(name, regex=False)]
        if cand.empty:
            have = self.pois.loc[self.pois["kind"] == kind, "name"].dropna().tolist()
            raise LookupError(f"no {kind} named {name} in Abira (have: {have})")
        row = cand.iloc[0]
        name, kind = current(row["name"], kind)
        return self._add(key, name, en(name), kind, row.geometry.x, row.geometry.y)

    def find(self, key: str, name: str, kind: str | None = None) -> int:
        """Any OSM feature by exact name (inside or outside Abira); kind filters facility type."""
        if key in self.index:
            return self.index[key]
        hit = self.all_pois[self.all_pois["name"] == name]
        if kind is not None:
            hit = hit[hit["kind"] == kind]
        if hit.empty:
            hit = self.named[self.named["name"] == name]
        if hit.empty:
            raise LookupError(f"no OSM feature named {name!r}")
        row = hit.iloc[0]
        cur, kind2 = current(row["name"], kind or "place")
        return self._add(key, cur, en(cur), kind2, row.geometry.x, row.geometry.y)

    def home(self, key: str, who: str, who_en: str, near: int | None, radius_km: float = 2.5,
             close_to: tuple[float, float] | None = None, within_m: float = 350) -> int:
        """A synthetic home near a district centre, weighted by elderly one-person households.
        With close_to=(lon, lat), the home is a local-road point within `within_m` of it."""
        if close_to is not None:
            pt = gpd.GeoSeries(gpd.points_from_xy([close_to[0]], [close_to[1]]), crs=4326).to_crs(6680).iloc[0]
            cand = self.nodes[self.nodes.to_crs(6680).distance(pt) <= within_m]
            point = cand.geometry.iloc[self.rng.integers(len(cand))]
            return self._add(key, f"{who}宅", f"{who_en}'s home", "home", point.x, point.y)
        mesh = self.mesh[self.mesh["in_abira"]].to_crs(6680)
        if near is None:                       # anywhere in the town
            local = mesh
        else:
            p = self.places[near]
            centre = gpd.GeoSeries(gpd.points_from_xy([p.lon], [p.lat]), crs=4326).to_crs(6680).iloc[0]
            local = mesh[mesh.distance(centre) <= radius_km * 1000]
        weight = local["elderly_single_hh"].fillna(local["pop65"] / 4).fillna(0).clip(lower=0) + 0.01
        cell = local.iloc[self.rng.choice(len(local), p=(weight / weight.sum()).to_numpy())]
        inside = self.nodes[self.nodes.to_crs(6680).within(cell.geometry)]
        if inside.empty:
            point = gpd.GeoSeries([cell.geometry.centroid], crs=6680).to_crs(4326).iloc[0]
        else:
            point = inside.geometry.iloc[self.rng.integers(len(inside))]
        return self._add(key, f"{who}宅", f"{who_en}'s home", "home", point.x, point.y)

    def matrix(self) -> np.ndarray:
        return travel_time_matrix([p.node for p in self.places], winter=True, area=self.area)


def thursday_demo(seed: int = 7):
    """Five chat messages and three drivers on a winter Thursday morning in Abira."""
    w = World(seed)
    oiwake = w.poi("st_oiwake", "station", "追分")
    abira = w.poi("st_abira", "station", "安平")
    hayakita = w.poi("st_hayakita", "station", "早来")
    toasa = w.poi("st_toasa", "station", "遠浅")

    clinic = w.poi("clinic", "clinic", "渡邉医院")                  # Hayakita
    oiwake_clinic = w.poi("oiwake_clinic", "hospital", "追分菊池病院")  # Oiwake; shown as あびら追分クリニック
    townhall = w.poi("townhall", "townhall", "安平町役場")           # Hayakita
    care_home = w.poi("care_home", "care", "特別養護老人ホーム 追分陽光苑")  # Oiwake
    w.poi("super", "supermarket", "フーズショップ")                   # Hayakita, for typed requests

    sato = w.home("h_sato", "佐藤さん", "Sato-san", toasa)
    ito = w.home("h_ito", "伊藤さん", "Ito-san", toasa)
    suzuki = w.home("h_suzuki", "鈴木さん", "Suzuki-san", abira)
    tanaka = w.home("h_tanaka", "田中さん", "Tanaka-san", hayakita)
    # Takahashi-san lives near Oiwake station, a few minutes' walk from the bus stop.
    takahashi = w.home("h_takahashi", "高橋さん", "Takahashi-san", oiwake, close_to=bus.stops()["追分駅前"])
    watanabe = w.home("h_watanabe", "渡辺さん", "Watanabe-san", toasa)
    nakamura = w.home("h_nakamura", "中村さん", "Nakamura-san", hayakita)
    yamamoto = w.home("h_yamamoto", "山本さん", "Yamamoto-san", abira)

    examples = json.loads((Path(__file__).resolve().parents[1] / "public/examples.json").read_text())
    messages = [(c["message"][0], c["message"][1], c["text"], c["message"][2])
                for c in examples if "message" in c]
    # Requests come from reading the messages (the same reader the chat uses), so what the
    # demo shows as "Noriai read: ..." is exactly what the optimizer receives.
    homes = {"佐藤さん": sato, "鈴木さん": suzuki, "高橋さん": takahashi, "田中さん": tanaka, "伊藤さん": ito}
    requests = []
    for n, (who, who_en, text, _) in enumerate(messages, start=1):
        p = parse(text)
        requests.append(Request(f"r{n}", who, homes[who], w.index[p.destination], p.earliest, p.latest,
                                p.party, rider_en=who_en, priority=p.priority, appointment=p.appointment))
    requests = with_bus(requests, w)
    drivers = [
        Driver("d1", "渡辺さん（役場へ通勤）", watanabe, townhall, depart_after=at(7, 45),
               arrive_by=at(8, 45), seats=3, detour=20,
               name_en="Watanabe-san (commutes to the town office)"),
        Driver("d2", "中村さん（追分陽光苑へ通勤）", nakamura, care_home, depart_after=at(8, 45),
               arrive_by=at(10, 30), seats=3, detour=25,
               name_en="Nakamura-san (commutes to Oiwake Yokoen nursing home)"),
        Driver("d3", "山本さん（ボランティア）", yamamoto, yamamoto, depart_after=at(8, 30),
               arrive_by=at(12, 0), seats=3, detour=150, name_en="Yamamoto-san (volunteer driver)"),
    ]
    return w, messages, requests, drivers


def with_bus(requests, w, weekday: int = 3, base: float = bus.BUS_BASE, early_free: float = 20.0,
             early_weight: float = 0.1):
    """Attach the best circular-bus trip (official timetable) to every request it can serve.
    Only Abira's circular bus is loaded so far; other areas get no bus options."""
    if w.area != "abira":
        return [replace(r, bus_cost=None, bus_note="", bus_note_en="", bus_trip=None) for r in requests]
    out = []
    for r in requests:
        o, d = w.places[r.pickup], w.places[r.dropoff]
        ew = early_weight if r.appointment is not None else 0.0
        leave = (r.pickup_earliest, r.pickup_latest) if r.pickup_earliest is not None else None
        trip = None if r.wheelchair else bus.best_trip((o.lon, o.lat), (d.lon, d.lat), r.earliest, r.latest,
                                                       weekday, base, early_free, ew, leave)
        if trip is None:
            out.append(replace(r, bus_cost=None, bus_note="", bus_note_en="", bus_trip=None))
        else:
            ja, en_ = trip.note()
            out.append(replace(r, bus_cost=trip.cost(r.latest, base, early_free, ew),
                               bus_note=ja, bus_note_en=en_, bus_trip=trip))
    return out
