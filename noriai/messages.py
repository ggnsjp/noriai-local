"""What Noriai writes back into the group chat, in Japanese and English."""
from __future__ import annotations

from noriai.scenario import hhmm


def _short(name: str) -> str:
    """'渡辺さん（役場へ通勤）' -> '渡辺さん'; 'Watanabe-san (commutes ...)' -> 'Watanabe-san'."""
    return name.split("（")[0].split(" (")[0]


def summary(plan, day_ja: str = "木曜", day_en: str = "Thursday") -> tuple[str, str]:
    rides, bus, skip = len(plan.routes), len(plan.bus), len(plan.unserved)
    ja = f"{day_ja}の計画ができました。相乗り {rides} 便、バス {bus} 件" + (f"、調整中 {skip} 件" if skip else "") + "です。"
    en = f"{day_en}'s plan is ready: {rides} shared rides, {bus} by bus" + \
        (f", {skip} still open" if skip else "") + "."
    return ja, en


def replies(plan, w) -> list[tuple[str, str]]:
    """One message per rider and per driver, as (ja, en)."""
    out = []
    for route in plan.routes:
        k = route.driver
        at = {(kind, r.id): t for (kind, r), t in zip(route.stops, route.times[1:-1])}
        for r in route.requests:
            dest = w.places[r.dropoff]
            pick, drop = hhmm(at["pickup", r.id]), hhmm(at["dropoff", r.id])
            out.append((f"{r.rider}：{pick} に{_short(k.name)}がお迎えに行きます。{dest.name}には {drop} に着きます。",
                        f"{r.rider_en}: {_short(k.name_en)} will pick you up at {pick}. "
                        f"You arrive at {dest.name_en} at {drop}."))
        stops_ja = "、".join(f"{r.rider}（{hhmm(at['pickup', r.id])}）" for _, r in route.stops
                            if _ == "pickup")
        stops_en = ", ".join(f"{r.rider_en} ({hhmm(at['pickup', r.id])})" for _, r in route.stops
                             if _ == "pickup")
        out.append((f"{_short(k.name)}：{hhmm(route.times[0])} に出発して、{stops_ja}を乗せてください。"
                    f"{w.places[k.end].name}には {hhmm(route.times[-1])} に着きます。",
                    f"{_short(k.name_en)}: please leave at {hhmm(route.times[0])} and pick up {stops_en}. "
                    f"You reach {w.places[k.end].name_en} at {hhmm(route.times[-1])}."))
    for r in plan.bus:
        out.append((f"{r.rider}：{w.places[r.dropoff].name}へは{r.bus_note}が使えます。",
                    f"{r.rider_en}: you can take the bus to {w.places[r.dropoff].name_en}: {r.bus_note_en}."))
    for r in plan.unserved:
        out.append((f"{r.rider}：今回は乗せられる車が見つかりませんでした。コーディネーターに知らせました。",
                    f"{r.rider_en}: no car is free for this trip yet. The coordinator has been told."))
    return out
