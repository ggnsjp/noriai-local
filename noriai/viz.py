"""Folium maps for Noriai, with Japanese / English tooltips."""
from __future__ import annotations

import folium
import networkx as nx
import osmnx as ox

from noriai import bus
from noriai.geo import snap

from noriai.names import KIND_LABELS, both, current

GSI_PALE = "https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png"
GSI_STD = "https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png"
GSI_ATTR = ('<a href="https://maps.gsi.go.jp/development/ichiran.html">地理院タイル GSI tiles</a>'
            ' / © OpenStreetMap contributors')
KIND_COLOURS = {
    "hospital": "#c0392b", "clinic": "#e67e22", "pharmacy": "#d4a017", "supermarket": "#27ae60",
    "convenience": "#7dcea0", "townhall": "#2c3e50", "community": "#8e44ad", "post": "#e74c3c",
    "care": "#5dade2", "station": "#000000", "bus_stop": "#7f8c8d",
}
STATUS = {  # status -> (ja, en, marker colour)
    "pending": ("受付済み", "received", "gray"),
    "ride": ("相乗り", "shared ride", "blue"),
    "bus": ("バス", "bus", "orange"),
    "unserved": ("見送り", "no ride found", "red"),
}


def _base(town, zoom: int) -> folium.Map:
    centre = town.to_crs(6680).geometry.centroid.to_crs(4326).iloc[0]
    m = folium.Map(location=[centre.y, centre.x], zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer(GSI_PALE, attr=GSI_ATTR, name="地理院 淡色 / GSI pale").add_to(m)
    folium.TileLayer(GSI_STD, attr=GSI_ATTR, name="地理院 標準 / GSI standard", show=False).add_to(m)
    folium.GeoJson(town, name="安平町 / Abira Town",
                   style_function=lambda f: {"color": "#222", "weight": 2.5, "fillOpacity": 0}).add_to(m)
    return m


def overview_map(town, mesh, pois) -> folium.Map:
    """Abira's people aged 65+ (2020 Census 1 km mesh) and its facilities."""
    m = _base(town, zoom=11)
    abira = mesh[mesh["in_abira"]].copy()
    abira["pop65"] = abira["pop65"].fillna(0)
    folium.Choropleth(
        geo_data=abira, data=abira, columns=["mesh", "pop65"], key_on="feature.properties.mesh",
        fill_color="YlOrRd", fill_opacity=0.55, line_opacity=0.15, nan_fill_opacity=0.1,
        legend_name="65歳以上人口 / Population 65+ (2020 Census, 1 km mesh)",
        name="65歳以上人口 / Population 65+",
    ).add_to(m)
    folium.GeoJson(
        abira, name="メッシュの値 / Mesh values", style_function=lambda f: {"fillOpacity": 0, "weight": 0},
        tooltip=folium.GeoJsonTooltip(
            fields=["mesh", "pop", "pop65", "pop75", "elderly_single_hh"],
            aliases=["メッシュ Mesh", "人口 Population", "65歳以上 65+", "75歳以上 75+",
                     "高齢単身世帯 Elderly living alone (households)"]),
    ).add_to(m)
    for kind, colour in KIND_COLOURS.items():
        subset = pois[pois["kind"] == kind]
        if subset.empty:
            continue
        ja, en = KIND_LABELS[kind]
        layer = folium.FeatureGroup(name=f"{ja} / {en}（{len(subset)}）")
        for _, row in subset.iterrows():
            folium.CircleMarker([row.geometry.y, row.geometry.x], radius=3 if kind == "bus_stop" else 6,
                                color=colour, fill=True, fill_opacity=0.9, weight=1,
                                tooltip=f"{ja} / {en}: {both(current(row.get('name'))[0])}").add_to(layer)
        layer.add_to(m)
    folium.LayerControl(collapsed=True).add_to(m)
    return m


def road_path(w, a: int, b: int) -> list[tuple[float, float]]:
    nodes = nx.shortest_path(w.G, w.places[a].node, w.places[b].node, weight="travel_time")
    return [(w.G.nodes[n]["y"], w.G.nodes[n]["x"]) for n in nodes]


def route_coords(w, route) -> list[tuple[float, float]]:
    locs = [route.driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in route.stops] \
        + [route.driver.end]
    coords: list[tuple[float, float]] = []
    for a, b in zip(locs, locs[1:]):
        coords += road_path(w, a, b)
    return coords


def status_of(r, plan) -> str:
    if plan is None:
        return "pending"
    if r in plan.bus:
        return "bus"
    if r in plan.unserved:
        return "unserved"
    return "ride"


def plan_map(w, requests, drivers, plan=None, shown: int | None = None,
             colours: dict[str, str] | None = None) -> folium.Map:
    """Requests received so far, available drivers and, once planned, every car's road route.
    `colours` maps vehicle ids (driver ids and "bus") to the timetable's colours."""
    from noriai.timeline import MUTED, SURFACE, vehicle_colours
    colours = colours or vehicle_colours(drivers)
    m = _base(w.town, zoom=12)
    vehicle_of = {}
    if plan is not None:
        for route in plan.routes:
            for r in route.requests:
                vehicle_of[r.id] = route.driver.id
        for r in plan.bus:
            vehicle_of[r.id] = "bus"
        for route in plan.routes:
            colour = colours[route.driver.id]
            ja = "・".join(r.rider for r in route.requests)
            en = ", ".join(r.rider_en for r in route.requests)
            folium.PolyLine(route_coords(w, route), color=colour, weight=6, opacity=0.8,
                            tooltip=f"{route.driver.name}: {ja}<br>{route.driver.name_en}: {en}").add_to(m)
    if plan is not None:
        for r in plan.bus:
            t = r.bus_trip
            (bx, by), (ax, ay) = bus.stops()[t.board], bus.stops()[t.alight]
            nb, na = snap(bx, by, w.area), snap(ax, ay, w.area)
            path = nx.shortest_path(w.G, nb, na, weight="travel_time")
            ja, en_ = t.note()
            folium.PolyLine([(w.G.nodes[n]["y"], w.G.nodes[n]["x"]) for n in path], color=colours["bus"], weight=5,
                            opacity=0.9, dash_array="8 6", tooltip=f"{r.rider}: {ja}<br>{r.rider_en}: {en_}").add_to(m)
            for name, (x, y) in ((t.board, (bx, by)), (t.alight, (ax, ay))):
                folium.CircleMarker([y, x], radius=7, color=SURFACE, weight=2, fill=True,
                                    fill_color=colours["bus"], fill_opacity=1,
                                    tooltip=f"バス停 {name} / Bus stop {bus.STOP_EN[name]}").add_to(m)
    for r in requests[:shown] if shown is not None else requests:
        ja, en, _ = STATUS[status_of(r, plan)]
        colour = colours.get(vehicle_of.get(r.id), MUTED)
        home, dest = w.places[r.pickup], w.places[r.dropoff]
        tip = f"{r.rider} / {r.rider_en}: {ja} / {en}"
        folium.CircleMarker([home.lat, home.lon], radius=8, color=SURFACE, weight=2, fill=True,
                            fill_color=colour, fill_opacity=1,
                            tooltip=f"{home.name} / {home.name_en}<br>{tip}").add_to(m)
        folium.RegularPolygonMarker([dest.lat, dest.lon], number_of_sides=4, rotation=45, radius=10,
                                    color=SURFACE, weight=2, fill=True, fill_color=colour, fill_opacity=1,
                                    tooltip=f"{dest.name} / {dest.name_en}<br>{tip}").add_to(m)
    for k in drivers:
        p = w.places[k.start]
        folium.RegularPolygonMarker([p.lat, p.lon], number_of_sides=3, radius=10, color=SURFACE, weight=2,
                                    fill=True, fill_color=colours[k.id], fill_opacity=1,
                                    tooltip=f"{k.name}<br>{k.name_en}").add_to(m)
    return m
