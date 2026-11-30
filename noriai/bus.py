"""Abira town circular bus (循環バス): the official timetable and a trip search.

Timetable: 安平町「安平町の公共交通マップ・総合時刻表・乗り方ガイド（2026年4月版）」
https://www.town.abira.lg.jp/webopen/parts/988/busmap.pdf — weekdays only, adult fare 200 yen,
5 trips each way (道の駅前 <-> 早来源武). Transcribed in data/curated/abira_circular_bus_2026-04.csv.
Stop positions: data/curated/abira_bus_stops.csv (OSM landmarks; a few interpolated, see `source`).
"""
from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from functools import cache

from noriai.geo import ROOT

TIMETABLE = ROOT / "data" / "curated" / "abira_circular_bus_2026-04.csv"
STOPS = ROOT / "data" / "curated" / "abira_bus_stops.csv"

FARE_YEN = 200
WALK_M_PER_MIN = 50.0   # older people walking on snow
WALK_DETOUR = 1.3       # straight line -> walking distance
WALK_MAX_M = 500.0      # HARD: no longer walk to or from a stop in winter
BUS_BASE = 10.0         # SOFT: a bus is less convenient than a door-to-door car (minutes-equivalent)
WALK_WEIGHT = 1.0       # SOFT: per walking minute
RIDE_WEIGHT = 0.3       # SOFT: per minute on the bus

STOP_EN = {
    "道の駅前": "Michi-no-Eki (D51 Station)", "いぶき前": "Ibuki", "追分駅前": "Oiwake Sta.",
    "追分クリニック前": "Oiwake Clinic", "青葉入口": "Aoba entrance", "鹿公園ドッグラン前": "Deer Park dog run",
    "花若入口": "Hanawaka entrance", "安平駅前": "Abira Sta.", "あびら交流センター前": "Abira Exchange Center",
    "あかね公園前": "Akane Park", "北進会館前": "Hokushin Hall", "はやきた子ども園前": "Hayakita Kodomo-en",
    "せいこドーム前": "Seiko Dome", "早来雪だるま郵便局前": "Yukidaruma Post Office", "大町": "Omachi",
    "役場総合庁舎前": "Town Office", "早来駅前": "Hayakita Sta.", "ラピア前": "Rapia",
    "北町公営住宅Ａ棟前": "Kitamachi Housing A", "ケアハウスサックル前": "Care House Sakkuru",
    "さつき会館前": "Satsuki Hall", "遠浅駅前": "Toasa Sta.", "遠浅コミュニティセンター前": "Toasa Community Center",
    "早来源武": "Hayakita Genbu",
}


def _minutes(hhmm: str) -> float:
    h, m = hhmm.split(":")
    return 60.0 * int(h) + int(m)


def _hhmm(t: float) -> str:
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


@cache
def stops() -> dict[str, tuple[float, float]]:
    with open(STOPS, encoding="utf-8") as f:
        return {r["stop_name"]: (float(r["lon"]), float(r["lat"])) for r in csv.DictReader(f)}


@cache
def trips() -> dict[str, list[tuple[str, float]]]:
    """trip number -> [(stop, minutes after midnight)] in running order; skipped stops left out."""
    out: dict[str, list[tuple[int, str, float]]] = {}
    with open(TIMETABLE, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["time"]:
                out.setdefault(r["trip_no"], []).append((int(r["stop_seq"]), r["stop_name"], _minutes(r["time"])))
    return {k: [(s, t) for _, s, t in sorted(v)] for k, v in out.items()}


def walk(lon1: float, lat1: float, lon2: float, lat2: float) -> tuple[float, float]:
    """(metres, minutes) of walking between two points."""
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    y = math.radians(lat2 - lat1)
    metres = 6_371_000 * math.hypot(x, y) * WALK_DETOUR
    return metres, metres / WALK_M_PER_MIN


@dataclass(frozen=True)
class BusTrip:
    trip: str
    board: str
    board_time: float
    alight: str
    alight_time: float
    walk_to: float      # minutes, home -> stop
    walk_from: float    # minutes, stop -> destination

    @property
    def arrive(self) -> float:
        return self.alight_time + self.walk_from

    def cost(self, latest: float, base: float = BUS_BASE, early_free: float = 20.0,
             early_weight: float = 0.1) -> float:
        early = max(0.0, latest - self.arrive - early_free)
        return (base + WALK_WEIGHT * (self.walk_to + self.walk_from)
                + RIDE_WEIGHT * (self.alight_time - self.board_time) + early_weight * early)

    def note(self) -> tuple[str, str]:
        walk_total = round(self.walk_to + self.walk_from)
        ja = (f"循環バス{self.trip}便：{self.board} {_hhmm(self.board_time)}発 → {self.alight} "
              f"{_hhmm(self.alight_time)}着（徒歩 計{walk_total}分、{FARE_YEN}円）")
        en = (f"circular bus no. {self.trip}: {STOP_EN[self.board]} {_hhmm(self.board_time)} -> "
              f"{STOP_EN[self.alight]} {_hhmm(self.alight_time)} ({walk_total} min walk in total, ¥{FARE_YEN})")
        return ja, en


def best_trip(origin: tuple[float, float], dest: tuple[float, float], earliest: float, latest: float,
              weekday: int = 3, base: float = BUS_BASE, early_free: float = 20.0,
              early_weight: float = 0.1, leave: tuple[float, float] | None = None) -> BusTrip | None:
    """Cheapest bus trip that arrives within [earliest, latest] with short walks; None if none.
    origin/dest are (lon, lat); `leave` bounds when the rider sets off (trips home).
    Weekdays only (national holidays are not checked yet)."""
    if weekday not in range(5):
        return None
    near_o = {s: walk(*origin, *xy) for s, xy in stops().items()}
    near_o = {s: m for s, (d, m) in near_o.items() if d <= WALK_MAX_M}
    near_d = {s: walk(*xy, *dest) for s, xy in stops().items()}
    near_d = {s: m for s, (d, m) in near_d.items() if d <= WALK_MAX_M}
    best, best_cost = None, math.inf
    for trip_no, seq in trips().items():
        for i, (s1, t1) in enumerate(seq):
            if s1 not in near_o:
                continue
            for s2, t2 in seq[i + 1:]:
                if s2 not in near_d:
                    continue
                trip = BusTrip(trip_no, s1, t1, s2, t2, near_o[s1], near_d[s2])
                if not earliest <= trip.arrive <= latest:
                    continue
                if leave is not None and not leave[0] <= t1 - trip.walk_to <= leave[1]:
                    continue
                c = trip.cost(latest, base, early_free, early_weight)
                if c < best_cost:
                    best, best_cost = trip, c
    return best
