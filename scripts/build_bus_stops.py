"""Locate the stops of the Abira circular bus and write data/curated/abira_bus_stops.csv.

Stop names and order come from the town's official timetable (data/curated/
abira_circular_bus_2026-04.csv, transcribed from 安平町「公共交通マップ・総合時刻表・乗り方ガイド
（2026年4月版）」). A stop is placed at the OpenStreetMap feature it is named after when one exists
(source "osm"); otherwise it is placed on the road between the neighbouring located stops, at the
fraction of the scheduled travel time (source "interpolated", approximate).

Run after scripts/fetch_data.py: uv run python scripts/build_bus_stops.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import geopandas as gpd
import networkx as nx
import numpy as np
import osmnx as ox
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from noriai.geo import POI_PATH, ROOT, load_graph, paths  # noqa: E402

TIMETABLE = ROOT / "data" / "curated" / "abira_circular_bus_2026-04.csv"
OUT = ROOT / "data" / "curated" / "abira_bus_stops.csv"
NAMED = paths("abira")["named"]

# stop -> OSM name it is next to (exact match in POIs or named features)
LANDMARKS = {
    "道の駅前": "道の駅 あびら D51ステーション",
    "いぶき前": "追分ふれあいセンター い・ぶ・き",
    "追分駅前": "追分",                       # station
    "追分クリニック前": "追分菊池病院",        # OSM's old name of あびら追分クリニック
    "青葉入口": "青葉会館",
    "鹿公園ドッグラン前": "安平町鹿公園",
    "安平駅前": "安平",                       # station
    "あびら交流センター前": "安平町あびら交流センター",
    "北進会館前": "北進会館公園",
    "はやきた子ども園前": "はやきた子ども園",
    "早来雪だるま郵便局前": "早来雪だるま郵便局",
    "大町": "ふじい薬局 早来大町店",
    "役場総合庁舎前": "安平町役場",
    "早来駅前": "早来",                       # station
    "ラピア前": "安平町まち・あいステーション ラピア",
    "遠浅駅前": "遠浅",                       # station
    "遠浅コミュニティセンター前": "遠浅公民館 遠浅コミュニティセンター",
    "早来源武": "早来源武",
}
STATIONS = {"追分", "安平", "早来", "遠浅"}
DISTRICT = {  # as boxed on the town's 2026 map
    **dict.fromkeys(["道の駅前", "いぶき前", "追分駅前", "追分クリニック前", "青葉入口", "鹿公園ドッグラン前",
                     "花若入口"], "追分"),
    **dict.fromkeys(["安平駅前", "あびら交流センター前"], "安平"),
    **dict.fromkeys(["あかね公園前", "北進会館前", "はやきた子ども園前", "せいこドーム前", "早来雪だるま郵便局前",
                     "大町", "役場総合庁舎前", "早来駅前", "ラピア前", "北町公営住宅Ａ棟前", "ケアハウスサックル前",
                     "さつき会館前"], "早来"),
    **dict.fromkeys(["遠浅駅前", "遠浅コミュニティセンター前", "早来源武"], "遠浅"),
}


def minutes(hhmm: str) -> float:
    h, m = hhmm.split(":")
    return 60.0 * int(h) + int(m)


def main() -> None:
    tt = pd.read_csv(TIMETABLE, dtype=str)
    ref = tt[(tt["direction"] == "outbound") & (tt["trip_no"] == "12")].sort_values(
        "stop_seq", key=lambda s: s.astype(int))
    order = ref["stop_name"].tolist()
    t = dict(zip(ref["stop_name"], ref["time"].map(minutes)))

    pois = gpd.read_file(POI_PATH)
    named = gpd.read_file(NAMED)
    loc: dict[str, tuple[float, float, str]] = {}
    for stop, name in LANDMARKS.items():
        if name in STATIONS:
            hit = pois[(pois["kind"] == "station") & (pois["name"] == name)]
        else:
            hit = pd.concat([pois[pois["name"] == name], named[named["name"] == name]])
        if hit.empty:
            raise LookupError(f"{stop}: OSM feature {name!r} not found")
        g = hit.geometry.iloc[0]
        loc[stop] = (g.x, g.y, f"osm:{name}")

    G = load_graph()
    for i, stop in enumerate(order):
        if stop in loc:
            continue
        a = next(order[j] for j in range(i - 1, -1, -1) if order[j] in loc)
        b = next(order[j] for j in range(i + 1, len(order)) if order[j] in loc)
        frac = (t[stop] - t[a]) / (t[b] - t[a])
        na = ox.distance.nearest_nodes(G, X=loc[a][0], Y=loc[a][1])
        nb = ox.distance.nearest_nodes(G, X=loc[b][0], Y=loc[b][1])
        path = nx.shortest_path(G, na, nb, weight="travel_time")
        xy = np.array([(G.nodes[n]["x"], G.nodes[n]["y"]) for n in path])
        seg = np.hypot(*(np.diff(xy, axis=0) * [np.cos(np.radians(xy[:, 1].mean())), 1]).T)
        cum = np.concatenate([[0], np.cumsum(seg)])
        target = frac * cum[-1]
        k = min(np.searchsorted(cum, target), len(xy) - 1)
        loc[stop] = (float(xy[k, 0]), float(xy[k, 1]), f"interpolated:{a}->{b}")

    rows = [{"stop_name": s, "district": DISTRICT[s], "lon": round(loc[s][0], 6), "lat": round(loc[s][1], 6),
             "source": loc[s][2]} for s in order]
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(pd.DataFrame(rows).to_string(index=False))
    print("->", OUT)


if __name__ == "__main__":
    main()
