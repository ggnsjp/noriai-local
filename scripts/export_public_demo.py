"""Export the Abira Thursday plans, maps and timetable used by Pages and the README."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties
from matplotlib import patheffects
import numpy as np
import vl_convert as vlc
from noriai.matching import first_come_first_served, solve
from noriai.scenario import thursday_demo
from noriai.tables import rider_table
from noriai.timeline import chart, time_domain, vehicle_colours
from noriai.viz import plan_map, route_coords


def route_figure(world, requests, plan, colours, output):
    """Map on the left; the corresponding vehicles and passengers on the right."""
    plt.rcParams["font.family"] = ["Noto Sans CJK JP", "DejaVu Sans"]
    fig = plt.figure(figsize=(11.4, 6.4), facecolor="#f9fbfa")
    grid = fig.add_gridspec(1, 2, width_ratios=[1.05, 1], left=.03, right=.98, top=.96, bottom=.08)
    ax = fig.add_subplot(grid[0])
    panel = fig.add_subplot(grid[1])
    panel.set_axis_off()
    ax.set_axis_off()
    places = [world.places[i] for r in requests for i in (r.pickup, r.dropoff)]
    west, east = min(p.lon for p in places)-.035, max(p.lon for p in places)+.04
    south, north = min(p.lat for p in places)-.020, max(p.lat for p in places)+.027
    segments = []
    for start, end, edge in world.G.edges(data=True):
        first, last = world.G.nodes[start], world.G.nodes[end]
        if not west <= first["x"] <= east or not south <= first["y"] <= north:
            continue
        line = edge.get("geometry")
        segments.append(list(line.coords) if line is not None else [(first["x"], first["y"]), (last["x"], last["y"])])
    world.town.to_crs(4326).plot(ax=ax, facecolor="#eaf1eb", edgecolor="#adc4b6", linewidth=1.1)
    ax.add_collection(LineCollection(segments, colors="#becdc8", linewidths=.55))
    for route in plan.routes:
        lat, lon = zip(*route_coords(world, route))
        ax.plot(lon, lat, color=colours[route.driver.id], lw=3)
    offsets = {"渡邉医院": (-7, 9), "安平町役場": (7, -14), "あびら追分クリニック": (-7, 12)}
    for r in requests:
        p, dest = world.places[r.pickup], world.places[r.dropoff]
        ax.scatter(p.lon, p.lat, s=36, color="#274654", edgecolor="white", zorder=5)
        ax.scatter(dest.lon, dest.lat, s=53, color="#274654", marker="D", edgecolor="white", zorder=5)
    for idx in sorted({r.dropoff for r in requests}):
        p = world.places[idx]
        dx, dy = offsets[p.name]
        label = ax.annotate(p.name, (p.lon,p.lat), xytext=(dx,dy), textcoords="offset points",
                            ha="right" if dx < 0 else "left", fontsize=9, color="#172e39", zorder=6)
        label.set_path_effects([patheffects.withStroke(linewidth=3,foreground="#f9fbfa")])
    ax.set(xlim=(west,east), ylim=(south,north), aspect=1/np.cos(np.radians((north+south)/2)))
    def line(y, text, size, colour="#173741", bold=False):
        panel.text(0,y,text,fontsize=size,va="top",color=colour,transform=panel.transAxes,
                   fontproperties=FontProperties(family="Noto Sans CJK JP",size=size,weight="bold" if bold else "normal"))
    line(.97,"北海道 安平町",14)
    line(.89,"木曜の朝の乗り合い",25,bold=True)
    line(.72,f"{len(requests)}人の依頼",18,bold=True)
    y=.60
    for route in plan.routes:
        names = "・".join(r.rider for r in route.requests)
        line(y, route.driver.name.split("（")[0]+"の車",15,colours[route.driver.id],True)
        line(y-.075,names,13)
        y-=.18
    for r in plan.bus:
        line(y,f"循環バス{r.bus_trip.trip}便",15,"#815500",True)
        line(y-.075,r.rider+" → "+world.places[r.dropoff].name,13)
    fig.text(.03,.026,"● 乗車地   ◆ 目的地   ／   道路・施設 © OpenStreetMap contributors（ODbL）   ／   住民・運転手は架空",fontsize=9,color="#485e64")
    fig.savefig(output,dpi=140)
    plt.close(fig)


def main():
    world, _, requests, drivers = thursday_demo()
    matrix = world.matrix()
    colours = vehicle_colours(drivers)
    public = ROOT / "public"
    (public / "maps").mkdir(parents=True, exist_ok=True)
    plans = {}
    for key, candidates, solver in [
        ("optimized", drivers, solve),
        ("first-come", drivers, first_come_first_served),
        ("cancelled", [d for d in drivers if d.id != "d2"], solve),
        ("sato", drivers, solve),
    ]:
        group = requests[:1] if key == "sato" else requests
        plan = solver(group, candidates, matrix)
        rows = rider_table(plan, world, group, "ja")
        rows.columns = [label.split(" / ")[0] for label in rows.columns]
        plans[key] = {"cars": plan.cars, "extraMinutes": round(plan.extra_minutes),
                      "bus": len(plan.bus), "unserved": len(plan.unserved),
                      "riders": rows.to_dict(orient="records")}
        map_html = plan_map(world, group, candidates, plan=plan, colours=colours).get_root().render()
        (public / "maps" / f"{key}.html").write_text("\n".join(line.rstrip() for line in map_html.splitlines()).strip() + "\n")
        if key == "optimized":
            figure = chart(plan, world, group, drivers, "ja", time_domain([plan]))
            images = ROOT / "docs/img"
            images.mkdir(parents=True, exist_ok=True)
            route_figure(world, group, plan, colours, images / "abira-route.png")
            (images / "abira-timetable.png").write_bytes(vlc.vegalite_to_png(figure.properties(width=820).to_dict(), scale=1.5))
    (public / "plans.json").write_text(json.dumps(plans, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
