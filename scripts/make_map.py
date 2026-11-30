"""Draw the real Abira study area: elderly population, facilities and bus stops.

Writes out/abira_map.html (interactive, folium) and out/abira_map.png (static preview).
Run after scripts/fetch_data.py:  uv run python scripts/make_map.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import contextily as cx
import folium
import geopandas as gpd
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from noriai.geo import BOUNDARY_PATH, MESH_PATH, OUT, POI_PATH  # noqa: E402
from noriai.names import KIND_LABELS, both  # noqa: E402

GSI_PALE = "https://cyberjapandata.gsi.go.jp/xyz/pale/{z}/{x}/{y}.png"
GSI_STD = "https://cyberjapandata.gsi.go.jp/xyz/std/{z}/{x}/{y}.png"
GSI_ATTR = '<a href="https://maps.gsi.go.jp/development/ichiran.html">地理院タイル</a>'
SOURCES = ("© OpenStreetMap contributors (ODbL) / e-Stat 2020年国勢調査 1kmメッシュ / 地理院タイル")

# kind -> (label, colour, show outside Abira?)
KINDS = {
    "hospital": ("病院", "#c0392b", True),
    "clinic": ("診療所", "#e67e22", False),
    "pharmacy": ("薬局", "#d4a017", False),
    "supermarket": ("スーパー", "#27ae60", False),
    "convenience": ("コンビニ", "#7dcea0", False),
    "townhall": ("役場・支所", "#2c3e50", False),
    "community": ("集会所・コミセン", "#8e44ad", False),
    "post": ("郵便局", "#e74c3c", False),
    "care": ("福祉施設", "#5dade2", False),
    "station": ("駅", "#000000", False),
    "bus_stop": ("バス停", "#7f8c8d", False),
}


def load():
    town = gpd.read_file(BOUNDARY_PATH)
    mesh = gpd.read_file(MESH_PATH)
    pois = gpd.read_file(POI_PATH)
    pois["in_abira"] = pois.within(town.geometry.iloc[0])
    return town, mesh, pois[pois["in_abira"]].copy()


def interactive(town, mesh, pois) -> Path:
    centre = town.to_crs(6680).geometry.centroid.to_crs(4326).iloc[0]
    m = folium.Map(location=[centre.y, centre.x], zoom_start=11, tiles=None)
    folium.TileLayer(GSI_PALE, attr=GSI_ATTR, name="地理院 淡色地図").add_to(m)
    folium.TileLayer(GSI_STD, attr=GSI_ATTR, name="地理院 標準地図", show=False).add_to(m)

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
    folium.GeoJson(town, name="安平町 / Abira Town",
                   style_function=lambda f: {"color": "#222", "weight": 3, "fillOpacity": 0}).add_to(m)

    for kind, (label, colour, _) in KINDS.items():
        subset = pois[pois["kind"] == kind]
        if subset.empty:
            continue
        ja, en = KIND_LABELS[kind]
        layer = folium.FeatureGroup(name=f"{ja} / {en}（{len(subset)}）")
        radius = 3 if kind == "bus_stop" else 6
        for _, row in subset.iterrows():
            folium.CircleMarker([row.geometry.y, row.geometry.x], radius=radius, color=colour,
                                fill=True, fill_opacity=0.9, weight=1,
                                tooltip=f"{ja} / {en}: {both(row.get('name'))}").add_to(layer)
        layer.add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    path = OUT / "abira_map.html"
    m.save(path)
    return path


def static(town, mesh, pois) -> Path:
    crs = 3857
    town_m, pois_m = town.to_crs(crs), pois.to_crs(crs)
    abira = mesh[mesh["in_abira"]].to_crs(crs)
    fig, ax = plt.subplots(figsize=(10, 10))
    abira.plot(ax=ax, column="pop65", cmap="YlOrRd", alpha=0.55, edgecolor="white", linewidth=0.3,
               legend=True, legend_kwds={"label": "65+ population per 1 km mesh", "shrink": 0.5},
               missing_kwds={"color": "#dddddd", "alpha": 0.3})
    town_m.boundary.plot(ax=ax, color="#222", linewidth=2)
    for kind, (_, colour, _) in KINDS.items():
        subset = pois_m[pois_m["kind"] == kind]
        if not subset.empty:
            subset.plot(ax=ax, color=colour, markersize=6 if kind == "bus_stop" else 30,
                        edgecolor="white", linewidth=0.5, label=kind, zorder=5)
    ax.legend(loc="lower left", fontsize=8, markerscale=1.2)
    cx.add_basemap(ax, crs=crs, source=GSI_PALE, zoom=11,
                   attribution="(c) OpenStreetMap contributors / e-Stat 2020 Census 1km mesh / GSI tiles")
    ax.set_axis_off()
    path = OUT / "abira_map.png"
    fig.savefig(path, dpi=110, bbox_inches="tight")
    return path


def main() -> None:
    OUT.mkdir(exist_ok=True)
    town, mesh, pois = load()
    print(interactive(town, mesh, pois))
    print(static(town, mesh, pois))
    inside = pois[pois["in_abira"]]
    print("Abira facilities:", inside["kind"].value_counts().to_dict())


if __name__ == "__main__":
    main()
