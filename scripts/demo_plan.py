"""Solve the Thursday demo on the real Abira road network and draw the plan (JA + EN).

Prints the chat messages and the plan for first-come-first-served coordination and for the
optimized solution, in Japanese and English, then writes out/demo_plan.html (interactive,
bilingual tooltips) and out/demo_plan.png (static preview).
Run: uv run python scripts/demo_plan.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import contextily as cx
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pyproj

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from noriai.geo import OUT  # noqa: E402
from noriai.matching import first_come_first_served, solve  # noqa: E402
from noriai.scenario import hhmm, thursday_demo  # noqa: E402
from noriai.timeline import vehicle_colours  # noqa: E402
from noriai.viz import plan_map  # noqa: E402

GSI_PALE = "https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png"

TEXT = {
    "ja": {"summary": "車 {cars} 台 / 運転手の追加運転 {extra:.0f} 分 / バス {bus} 件 / 見送り {skip} 件",
           "depart": "{place}発", "arrive": "{place}着", "on": "{who}乗車", "off": "{who}降車",
           "bus": "バス", "skip": "見送り", "fcfs": "先着順で手配",
           "opt": "最適化（候補経路 {n} 本, {s:.2f} 秒）", "chat": "チャット"},
    "en": {"summary": "{cars} cars / {extra:.0f} extra driving minutes / {bus} by bus / {skip} unserved",
           "depart": "leave {place}", "arrive": "arrive {place}", "on": "{who} gets in",
           "off": "{who} gets out", "bus": "Bus", "skip": "Unserved",
           "fcfs": "First come, first served",
           "opt": "Optimized ({n} candidate routes, {s:.2f} s)", "chat": "Chat"},
}


def label(obj, lang: str) -> str:
    """Japanese or English display name of a place, request (rider) or driver."""
    if hasattr(obj, "name_en") and hasattr(obj, "kind"):
        return obj.name if lang == "ja" else obj.name_en
    if hasattr(obj, "rider"):
        return obj.rider if lang == "ja" else obj.rider_en
    return obj.name if lang == "ja" else obj.name_en


def describe(plan, w, title: str, lang: str) -> str:
    t = TEXT[lang]
    lines = [f"== {title}: " + t["summary"].format(cars=plan.cars, extra=plan.extra_minutes,
                                                   bus=len(plan.bus), skip=len(plan.unserved))]
    for route in plan.routes:
        k = route.driver
        parts = [f"{hhmm(route.times[0])} " + t["depart"].format(place=label(w.places[k.start], lang))]
        for (kind, r), time in zip(route.stops, route.times[1:-1]):
            place = label(w.places[r.pickup if kind == "pickup" else r.dropoff], lang)
            act = t["on" if kind == "pickup" else "off"].format(who=label(r, lang))
            parts.append(f"{hhmm(time)} {place} ({act})")
        parts.append(f"{hhmm(route.times[-1])} " + t["arrive"].format(place=label(w.places[k.end], lang)))
        lines.append(f"  {label(k, lang)}\n    " + "\n    -> ".join(parts))
    for r in plan.bus:
        note = r.bus_note if lang == "ja" else r.bus_note_en
        lines.append(f"  {t['bus']}: {label(r, lang)} -> {label(w.places[r.dropoff], lang)} ({note})")
    for r in plan.unserved:
        lines.append(f"  {t['skip']}: {label(r, lang)} -> {label(w.places[r.dropoff], lang)}")
    return "\n".join(lines)


def road_path(w, a: int, b: int) -> list[tuple[float, float]]:
    nodes = nx.shortest_path(w.G, w.places[a].node, w.places[b].node, weight="travel_time")
    return [(w.G.nodes[n]["y"], w.G.nodes[n]["x"]) for n in nodes]


def route_coords(w, route) -> list[tuple[float, float]]:
    locs = [route.driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in route.stops] \
        + [route.driver.end]
    coords = []
    for a, b in zip(locs, locs[1:]):
        coords += road_path(w, a, b)
    return coords


def draw(plan, w, requests, drivers) -> None:
    """Interactive map (same as the app) and a static PNG preview, coloured per vehicle."""
    colours = vehicle_colours(drivers)
    plan_map(w, requests, drivers, plan=plan, colours=colours).save(OUT / "demo_plan.html")
    to_m = pyproj.Transformer.from_crs(4326, 3857, always_xy=True)
    fig, ax = plt.subplots(figsize=(8, 10))
    w.town.to_crs(3857).boundary.plot(ax=ax, color="#222", linewidth=1.5)
    vehicle_of = {r.id: route.driver.id for route in plan.routes for r in route.requests}
    vehicle_of.update({r.id: "bus" for r in plan.bus})
    for route in plan.routes:
        coords = route_coords(w, route)
        xs, ys = to_m.transform([p[1] for p in coords], [p[0] for p in coords])
        ax.plot(xs, ys, color=colours[route.driver.id], linewidth=3, alpha=0.85,
                label=f"{route.driver.name_en.split(' (')[0]}: {', '.join(r.rider_en for r in route.requests)}")
    for r in requests:
        c = colours.get(vehicle_of.get(r.id), "#898781")
        for idx, marker in ((r.pickup, "o"), (r.dropoff, "D")):
            p = w.places[idx]
            x, y = to_m.transform(p.lon, p.lat)
            ax.scatter(x, y, s=60, color=c, marker=marker, edgecolor="#fcfcfb", linewidth=2, zorder=5)
            if marker == "D":
                ax.annotate(p.name_en, (x, y), xytext=(6, 6), textcoords="offset points", fontsize=8)
    ax.legend(loc="lower left", fontsize=8)
    cx.add_basemap(ax, crs=3857, source=GSI_PALE, zoom=12,
                   attribution="(c) OpenStreetMap contributors / GSI tiles")
    ax.set_axis_off()
    fig.savefig(OUT / "demo_plan.png", dpi=100, bbox_inches="tight")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    w, messages, requests, drivers = thursday_demo()
    T = w.matrix()
    if np.isinf(T).any():
        print("WARNING unreachable:", [w.places[i].name for i in range(len(T)) if np.isinf(T[i]).any()])
    greedy = first_come_first_served(requests, drivers, T)
    best = solve(requests, drivers, T)
    for lang in ("ja", "en"):
        t = TEXT[lang]
        print(f"\n##### {lang.upper()} #####\n{t['chat']}:")
        for who, who_en, text, text_en in messages:
            print(f"  {who if lang == 'ja' else who_en}: {text if lang == 'ja' else text_en}")
        print(describe(greedy, w, t["fcfs"], lang))
        print(describe(best, w, t["opt"].format(n=best.n_columns, s=best.seconds), lang))
    draw(best, w, requests, drivers)
    print("\n->", OUT / "demo_plan.html")


if __name__ == "__main__":
    main()
