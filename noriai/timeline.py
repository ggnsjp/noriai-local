"""Timetable (Gantt) view of a plan: who is in which car or bus when, and how long they wait.

Rows are grouped by vehicle: the driver (or the bus trip) first, then the people it carries in
pickup order. Colour follows the vehicle (fixed palette order, never re-ranked); opacity carries
the state (driving, in the car, walking, waiting before the appointment). The plan tables are the
text twin of this chart.
"""
from __future__ import annotations

import datetime as dt

import altair as alt
import pandas as pd

from noriai.bus import STOP_EN
from noriai.messages import _short
from noriai.scenario import hhmm

# Reference categorical palette (light), fixed order. Validated with the dataviz validator for the
# four slots in use (2026-11-23): all checks pass; aqua and yellow sit below 3:1 contrast, so rows
# carry names and the plan table is the text twin. Slot 4 is reserved for the town bus.
SLOTS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
BUS_SLOT = 3
SURFACE, INK, INK2, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
FONT = 'system-ui, -apple-system, "Segoe UI", "Hiragino Sans", "Noto Sans CJK JP", sans-serif'
DAY = dt.date(2026, 11, 26)          # a Thursday; only the clock time is shown

TEXT = {
    "ja": {"driver": "{name}（運転）", "bus": "循環バス{trip}便", "drive": "運転中", "in_car": "乗車中",
           "walk": "徒歩", "wait": "予約までの待ち", "appt": "予約 {t}", "vehicle": "車・バス", "state": "状態",
           "pickup": "{who}を乗せる", "dropoff": "{who}を降ろす", "board": "{stop}で乗る", "alight": "{stop}で降りる",
           "unserved": "見送り（調整役に連絡）", "who": "人", "what": "内容", "from": "から", "to": "まで",
           "where": "場所", "min": "分"},
    "en": {"driver": "{name} (driver)", "bus": "Circular bus no. {trip}", "drive": "Driving", "in_car": "In the car",
           "walk": "Walking", "wait": "Waiting for the appointment", "appt": "Appt. {t}", "vehicle": "Vehicle",
           "state": "State", "pickup": "Pick up {who}", "dropoff": "Drop off {who}", "board": "Board at {stop}",
           "alight": "Get off at {stop}", "unserved": "No ride yet (coordinator told)", "who": "Who",
           "what": "What", "from": "From", "to": "To", "where": "Where", "min": "Min"},
}
STATE_OPACITY = {"drive": 0.35, "in_car": 1.0, "walk": 0.45, "wait": 0.2}
INDENT = "　"                     # ideographic space: kept by SVG text, unlike ASCII spaces


ROLE_LABELS = {"commuter": ("通勤の車", "Commuters"), "volunteer": ("ボランティア", "Volunteers"),
               "other": ("その他の車", "Other cars")}


def role(k) -> str:
    return "commuter" if "通勤" in k.name else "volunteer" if "ボランティア" in k.name else "other"


def folded(drivers) -> bool:
    """More people than colour slots: colour by role instead (never cycle hues)."""
    return len({k.who for k in drivers}) > len(SLOTS) - 1


def vehicle_colours(drivers) -> dict[str, str]:
    """Colour per vehicle id. Drivers take the slots in their fixed order (skipping the bus slot),
    so cancelling one driver never repaints the others. With more than 7 people, colour by role."""
    slots = [c for i, c in enumerate(SLOTS) if i != BUS_SLOT]
    if folded(drivers):
        by_role = {"commuter": slots[0], "volunteer": slots[1], "other": slots[2]}
        out = {k.id: by_role[role(k)] for k in drivers}
    else:
        people = list(dict.fromkeys(k.who for k in drivers))
        colour_of = {p: slots[i] for i, p in enumerate(people)}
        out = {k.id: colour_of[k.who] for k in drivers}
    out["bus"] = SLOTS[BUS_SLOT]
    return out


def vehicle_label(k, drivers, lang: str) -> str:
    if folded(drivers):
        return ROLE_LABELS[role(k)][0 if lang == "ja" else 1]
    return _short(k.name if lang == "ja" else k.name_en)


def _t(minutes: float) -> dt.datetime:
    return dt.datetime.combine(DAY, dt.time()) + dt.timedelta(minutes=float(minutes))


def _vl(minutes: float) -> alt.DateTime:
    """The same instant as _t(), in the form Vega-Lite reads as local time (domains, tick values)."""
    m = int(round(minutes))
    return alt.DateTime(year=DAY.year, month=DAY.month, date=DAY.day, hours=m // 60, minutes=m % 60)


def frames(plan, w, requests, drivers, lang: str):
    """(segments, points) as DataFrames for the chart."""
    tx = TEXT[lang]
    colours = vehicle_colours(drivers)
    order = {k.id: i for i, k in enumerate(drivers)}
    name = (lambda o: o.rider) if lang == "ja" else (lambda o: o.rider_en)
    place = (lambda i: w.places[i].name) if lang == "ja" else (lambda i: w.places[i].name_en)
    segs, pts, rows = [], [], []

    def seg(row, vehicle, colour, state, a, b, what, where):
        segs.append({"row": row, "vehicle": vehicle, "colour": colour, "state": tx[state], "start": _t(a),
                     "end": _t(b), "from": hhmm(a), "to": hhmm(b), "what": what, "where": where,
                     "minutes": round(b - a)})

    def appointment(row, r, arrive):
        if r.appointment is None:
            return
        if r.appointment > arrive:
            seg(row, vehicle, colour, "wait", arrive, r.appointment, tx["wait"], place(r.dropoff))
        pts.append({"row": row, "time": _t(r.appointment), "kind": "appt", "label": tx["appt"].format(
            t=hhmm(r.appointment)), "colour": INK, "what": tx["appt"].format(t=hhmm(r.appointment)),
            "where": place(r.dropoff), "at": hhmm(r.appointment)})

    for route in sorted(plan.routes, key=lambda x: order[x.driver.id]):
        k = route.driver
        vehicle = vehicle_label(k, drivers, lang)
        colour = colours[k.id]
        head = k.name if lang == "ja" else k.name_en
        rows.append(head)
        seg(head, vehicle, colour, "drive", route.times[0], route.times[-1], tx["drive"],
            f"{place(k.start)} → {place(k.end)}")
        at = {}
        for (kind, r), t in zip(route.stops, route.times[1:-1]):
            at[kind, r.id] = t
            idx = r.pickup if kind == "pickup" else r.dropoff
            what = tx[kind].format(who=name(r))
            pts.append({"row": head, "time": _t(t), "kind": "stop", "label": "", "colour": colour,
                        "what": what, "where": place(idx), "at": hhmm(t)})
        for kind, r in route.stops:
            if kind != "pickup":
                continue
            row = INDENT + name(r)
            rows.append(row)
            seg(row, vehicle, colour, "in_car", at["pickup", r.id], at["dropoff", r.id],
                tx["in_car"], f"{place(r.pickup)} → {place(r.dropoff)}")
            appointment(row, r, at["dropoff", r.id])

    for r in plan.bus:
        t = r.bus_trip
        vehicle = tx["bus"].format(trip=t.trip)
        colour = colours["bus"]
        stop = (lambda s: s) if lang == "ja" else (lambda s: STOP_EN[s])
        rows.append(vehicle)
        seg(vehicle, vehicle, colour, "drive", t.board_time, t.alight_time, tx["drive"],
            f"{stop(t.board)} → {stop(t.alight)}")
        for when, what in ((t.board_time, tx["board"].format(stop=stop(t.board))),
                           (t.alight_time, tx["alight"].format(stop=stop(t.alight)))):
            pts.append({"row": vehicle, "time": _t(when), "kind": "stop", "label": "", "colour": colour,
                        "what": what, "where": stop(t.board if when == t.board_time else t.alight),
                        "at": hhmm(when)})
        row = INDENT + name(r)
        rows.append(row)
        seg(row, vehicle, colour, "walk", t.board_time - t.walk_to, t.board_time, tx["walk"],
            f"{place(r.pickup)} → {stop(t.board)}")
        seg(row, vehicle, colour, "in_car", t.board_time, t.alight_time, tx["in_car"],
            f"{stop(t.board)} → {stop(t.alight)}")
        seg(row, vehicle, colour, "walk", t.alight_time, t.arrive, tx["walk"],
            f"{stop(t.alight)} → {place(r.dropoff)}")
        appointment(row, r, t.arrive)

    for r in plan.unserved:
        row = INDENT + name(r)
        rows.append(row)
        pts.append({"row": row, "time": _t(r.earliest), "kind": "note", "label": tx["unserved"], "colour": MUTED,
                    "what": tx["unserved"], "where": place(r.dropoff), "at": hhmm(r.earliest)})
    return pd.DataFrame(segs), pd.DataFrame(pts), rows


def chart(plan, w, requests, drivers, lang: str, domain: tuple[float, float] | None = None) -> alt.LayerChart:
    tx = TEXT[lang]
    segs, pts, rows = frames(plan, w, requests, drivers, lang)
    if domain is None:
        domain = time_domain([plan])
    x_scale = alt.Scale(domain=[_vl(domain[0]), _vl(domain[1])])
    ticks = [_vl(m) for m in range(int(domain[0]), int(domain[1]) + 1, 30)]
    y = alt.Y("row:N", sort=rows, title=None,
              axis=alt.Axis(labelColor=INK, labelFontSize=13, labelLimit=380, domain=False, ticks=False,
                            labelPadding=8,
                            labelFontWeight=alt.ExprRef(f"slice(datum.label, 0, 1) == '{INDENT}' ? 'normal' : 'bold'")))
    x = alt.X("start:T", scale=x_scale, title=None,
              axis=alt.Axis(format="%H:%M", values=ticks, grid=True,
                            gridColor=GRID, gridWidth=1, domainColor=AXIS, tickColor=AXIS, labelColor=INK2,
                            labelFontSize=12))
    vehicles = list(dict.fromkeys(segs["vehicle"]))
    colour_of = dict(zip(segs["vehicle"], segs["colour"]))
    colour = alt.Color("vehicle:N", title=tx["vehicle"],
                       scale=alt.Scale(domain=vehicles, range=[colour_of[v] for v in vehicles]),
                       legend=alt.Legend(orient="top", labelColor=INK2, titleColor=INK2, symbolType="square"))
    states = [tx[s] for s in STATE_OPACITY]
    opacity = alt.Opacity("state:N", title=tx["state"],
                          scale=alt.Scale(type="ordinal", domain=states, range=list(STATE_OPACITY.values())),
                          legend=alt.Legend(orient="top", labelColor=INK2, titleColor=INK2, symbolType="square"))
    tip = [alt.Tooltip("row:N", title=tx["who"]), alt.Tooltip("what:N", title=tx["what"]),
           alt.Tooltip("from:N", title=tx["from"]), alt.Tooltip("to:N", title=tx["to"]),
           alt.Tooltip("minutes:Q", title=tx["min"]), alt.Tooltip("where:N", title=tx["where"])]
    bars = alt.Chart(segs).mark_bar(cornerRadius=4, height=16, stroke=SURFACE, strokeWidth=2).encode(
        x=x, x2="end:T", y=y, color=colour, opacity=opacity, tooltip=tip)
    layers = [bars]
    if not pts.empty:
        ptip = [alt.Tooltip("row:N", title=tx["who"]), alt.Tooltip("what:N", title=tx["what"]),
                alt.Tooltip("at:N", title=tx["from"]), alt.Tooltip("where:N", title=tx["where"])]
        stops = pts[pts["kind"] == "stop"]
        if not stops.empty:
            layers.append(alt.Chart(stops).mark_point(filled=True, size=110, stroke=SURFACE, strokeWidth=2,
                                                      opacity=1).encode(
                x=alt.X("time:T", scale=x_scale), y=alt.Y("row:N", sort=rows),
                color=alt.Color("colour:N", scale=None), tooltip=ptip))
        appts = pts[pts["kind"] == "appt"]
        if not appts.empty:
            layers.append(alt.Chart(appts).mark_tick(thickness=2, size=24, color=INK).encode(
                x=alt.X("time:T", scale=x_scale), y=alt.Y("row:N", sort=rows), tooltip=ptip))
            layers.append(alt.Chart(appts).mark_text(align="left", dx=6, fontSize=12, color=INK2).encode(
                x=alt.X("time:T", scale=x_scale), y=alt.Y("row:N", sort=rows), text="label:N"))
        notes = pts[pts["kind"] == "note"]
        if not notes.empty:
            layers.append(alt.Chart(notes).mark_text(align="left", fontSize=12, color=MUTED).encode(
                x=alt.X("time:T", scale=x_scale), y=alt.Y("row:N", sort=rows), text="label:N"))
    return (alt.layer(*layers).properties(height=34 * len(rows) + 20, width="container")
            .configure(background=SURFACE, font=FONT)
            .configure_view(stroke=None)
            .configure_legend(labelFont=FONT, titleFont=FONT, labelFontSize=12, titleFontSize=12))


def time_domain(plans, pad: float = 10) -> tuple[float, float]:
    """Shared x range (minutes), padded and snapped to half hours, so plans compare on one axis."""
    lo, hi = [], []
    for plan in plans:
        for route in plan.routes:
            lo.append(route.times[0])
            hi.append(route.times[-1])
            hi += [r.appointment for r in route.requests if r.appointment is not None]
        for r in plan.bus:
            lo.append(r.bus_trip.board_time - r.bus_trip.walk_to)
            hi.append(max(r.bus_trip.arrive, r.appointment or 0))
        for r in plan.unserved:
            lo.append(r.earliest)
            hi.append(r.latest)
    a, b = min(lo) - pad, max(hi) + pad
    return 30 * (a // 30), 30 * -(-b // 30)
