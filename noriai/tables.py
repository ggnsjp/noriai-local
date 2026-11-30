"""Plan tables for the coordinator, in Japanese or English (headers in both)."""
from __future__ import annotations

import pandas as pd

from noriai.bus import STOP_EN
from noriai.messages import _short
from noriai.scenario import hhmm

DASH = "—"


def _place(w, idx: int, lang: str) -> str:
    p = w.places[idx]
    return p.name if lang == "ja" else p.name_en


def _rider(r, lang: str) -> str:
    return r.rider if lang == "ja" else r.rider_en


def _driver(k, lang: str) -> str:
    return _short(k.name if lang == "ja" else k.name_en)


def rider_table(plan, w, requests, lang: str) -> pd.DataFrame:
    """One row per request, in message order. All cells are text so the table renders as is."""
    rows = {}
    for route in plan.routes:
        at = {(kind, r.id): t for (kind, r), t in zip(route.stops, route.times[1:-1])}
        for r in route.requests:
            pick, drop = at["pickup", r.id], at["dropoff", r.id]
            how = f"{_driver(route.driver, lang)}の車" if lang == "ja" else f"{_driver(route.driver, lang)}'s car"
            rows[r.id] = (how, hhmm(pick), hhmm(drop),
                          str(round(r.appointment - drop)) if r.appointment is not None else DASH,
                          str(round(drop - pick)))
    for r in plan.bus:
        t = r.bus_trip
        stop = t.board if lang == "ja" else STOP_EN[t.board]
        rows[r.id] = (f"循環バス{t.trip}便" if lang == "ja" else f"Circular bus no. {t.trip}",
                      f"{hhmm(t.board_time)}（{stop}）" if lang == "ja" else f"{hhmm(t.board_time)} ({stop})",
                      hhmm(t.arrive),
                      str(round(r.appointment - t.arrive)) if r.appointment is not None else DASH,
                      str(round(t.alight_time - t.board_time)))
    for r in plan.unserved:
        rows[r.id] = ("見送り（調整役に連絡）" if lang == "ja" else "No ride yet (coordinator told)",
                      DASH, DASH, DASH, DASH)
    data = []
    for r in requests:
        if r.id not in rows:
            continue
        how, pick, drop, early, in_car = rows[r.id]
        data.append({
            "利用者 / Rider": _rider(r, lang),
            "行き先 / To": _place(w, r.dropoff, lang),
            "手段 / How": how,
            "迎え / Pickup": pick,
            "到着 / Arrive": drop,
            "予約 / Appt.": hhmm(r.appointment) if r.appointment is not None else DASH,
            "予約の何分前 / Min. before appt.": early,
            "到着してよい時間帯 / Arrival window": f"{hhmm(r.earliest)}–{hhmm(r.latest)}",
            "乗車時間（分） / In car (min)": in_car,
        })
    return pd.DataFrame(data)


def driver_table(plan, w, lang: str) -> pd.DataFrame:
    """Every driver's itinerary, stop by stop."""
    data = []
    for route in plan.routes:
        k = route.driver
        name = _driver(k, lang)
        data.append({"運転手 / Driver": name, "時刻 / Time": hhmm(route.times[0]),
                     "場所 / Place": _place(w, k.start, lang), "内容 / What": "出発" if lang == "ja" else "Leave"})
        for (kind, r), t in zip(route.stops, route.times[1:-1]):
            idx = r.pickup if kind == "pickup" else r.dropoff
            if lang == "ja":
                what = f"{r.rider}を乗せる" if kind == "pickup" else f"{r.rider}を降ろす"
            else:
                what = f"Pick up {r.rider_en}" if kind == "pickup" else f"Drop off {r.rider_en}"
            data.append({"運転手 / Driver": name, "時刻 / Time": hhmm(t), "場所 / Place": _place(w, idx, lang),
                         "内容 / What": what})
        data.append({"運転手 / Driver": name, "時刻 / Time": hhmm(route.times[-1]),
                     "場所 / Place": _place(w, k.end, lang),
                     "内容 / What": (f"到着（追加の運転 {route.extra_minutes:.0f} 分）" if lang == "ja"
                                    else f"Arrive ({route.extra_minutes:.0f} extra driving min)")})
    return pd.DataFrame(data)


def to_csv(df: pd.DataFrame) -> bytes:
    """UTF-8 with BOM so Excel on Windows shows Japanese correctly."""
    return df.to_csv(index=False).encode("utf-8-sig")
