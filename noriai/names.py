"""Japanese / English labels. Many Build Week participants do not read Japanese."""
from __future__ import annotations

import csv
from functools import cache

from noriai.geo import ROOT

PLACE_NAMES = ROOT / "data" / "curated" / "place_names_en.csv"
OVERRIDES = ROOT / "data" / "curated" / "place_overrides.csv"

KIND_LABELS = {  # kind -> (ja, en)
    "hospital": ("病院", "Hospital"),
    "clinic": ("診療所", "Clinic"),
    "pharmacy": ("薬局", "Pharmacy"),
    "supermarket": ("スーパー", "Supermarket"),
    "convenience": ("コンビニ", "Convenience store"),
    "townhall": ("役場", "Town office"),
    "community": ("集会所・コミセン", "Community hall"),
    "post": ("郵便局", "Post office"),
    "care": ("福祉施設", "Care facility"),
    "station": ("駅", "Station"),
    "bus_stop": ("バス停", "Bus stop"),
}


@cache
def _table() -> dict[str, str]:
    with open(PLACE_NAMES, encoding="utf-8") as f:
        return {row["name_ja"]: row["name_en"] for row in csv.DictReader(f)}


@cache
def _overrides() -> dict[str, tuple[str, str]]:
    with open(OVERRIDES, encoding="utf-8") as f:
        return {row["osm_name"]: (row["current_name"], row["current_kind"]) for row in csv.DictReader(f)}


def current(osm_name: str | None, kind: str | None = None) -> tuple[str | None, str | None]:
    """(name, kind) after replacing outdated OpenStreetMap names (see place_overrides.csv)."""
    if isinstance(osm_name, str) and osm_name in _overrides():
        return _overrides()[osm_name]
    return osm_name, kind


def en(name_ja: str | None) -> str:
    if not isinstance(name_ja, str) or not name_ja:
        return "(unnamed)"
    return _table().get(name_ja, name_ja)


def both(name_ja: str | None) -> str:
    e = en(name_ja)
    return name_ja if e == name_ja else f"{name_ja} / {e}"
