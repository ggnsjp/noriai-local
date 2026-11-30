"""Noriai demo: a group chat in Abira becomes shared rides on the real road network.

Run: uv run streamlit run streamlit_app.py
"""
from __future__ import annotations

import html
import importlib.util
from dataclasses import replace

import geopandas as gpd
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from noriai import bus as busmod
from noriai.explain import bus_breakdown, decision_values, route_breakdown
from noriai.geo import AREAS, WINTER_FACTOR, paths
from noriai.matching import DEFAULT, Policy, first_come_first_served, solve
from noriai.messages import _short, replies, summary
from noriai.scenario import hhmm, with_bus
from noriai.scenarios import DAY_EN, DAY_JA, SCENARIOS, TITLES, load
from noriai.tables import driver_table, rider_table, to_csv
from noriai.timeline import chart as timetable, time_domain, vehicle_colours
from noriai.viz import overview_map, plan_map

st.set_page_config(page_title="Noriai · 安平町 Abira", layout="wide", initial_sidebar_state="expanded")

CSS = """
<style>
.chat {background:#8cabd9; padding:12px 14px; border-radius:12px; height:600px; overflow-y:auto;}
.chat .title {color:#fff; font-weight:600; margin-bottom:6px;}
.msg {display:flex; margin:10px 0; align-items:flex-start;}
.avatar {width:36px; height:36px; border-radius:50%; background:#fff; color:#345; display:flex;
         align-items:center; justify-content:center; font-size:13px; margin-right:8px; flex-shrink:0;}
.who {font-size:11px; color:#f4f7ff; margin:0 0 2px 2px;}
.bubble {background:#fff; color:#111; border-radius:16px; padding:8px 12px; max-width:90%;
         line-height:1.45; font-size:15px;}
.sub {font-size:12.5px; color:#666; margin-top:3px;}
.parsed {font-size:11.5px; color:#e9f0ff; margin:3px 0 0 46px;}
.bot .avatar {background:#06c755; color:#fff; font-weight:700;}
.bot .bubble {background:#eafbea;}
</style>
"""


@st.cache_resource(show_spinner="安平町の道路網でシナリオを準備中 / Preparing the scenario on Abira's roads...")
def load_scenario(key: str):
    return load(key)


@st.cache_resource
def load_town(area: str):
    p = paths(area)
    town = gpd.read_file(p["boundary"])
    mesh = gpd.read_file(p["mesh"])
    pois = gpd.read_file(p["pois"])
    return town, mesh, pois[pois.within(town.geometry.iloc[0])]


def bubble(who: str, main: str, sub: str, initials: str, bot: bool = False, note: str = "") -> str:
    cls = "msg bot" if bot else "msg"
    parsed = f'<div class="parsed">{html.escape(note)}</div>' if note else ""
    return (f'<div class="{cls}"><div class="avatar">{html.escape(initials)}</div><div>'
            f'<div class="who">{html.escape(who)}</div>'
            f'<div class="bubble">{html.escape(main)}<div class="sub">{html.escape(sub)}</div></div>'
            f'</div></div>{parsed}')


ss = st.session_state
ss.setdefault("shown", 0)
ss.setdefault("planned", False)
ss.setdefault("scenario", "basic")

with st.sidebar:
    lang = st.radio("表示言語 / Language", ["日本語", "English"], horizontal=True)
    ja_first = lang == "日本語"
    solvers = ["highs"] + (["gurobi"] if importlib.util.find_spec("gurobipy") else [])
    solver = st.selectbox("ソルバー / Solver", solvers,
                          format_func=lambda s: {"highs": "HiGHS (open source)", "gurobi": "Gurobi"}[s])
    st.subheader("町の方針 / Town policy")
    max_early = st.slider("早着の上限：予約の何分前まで（ハード） / Earliest arrival before an appointment, "
                          "min (hard)", 20, 120, 60, 10)
    early_free = st.slider("早着を気にしない範囲（ソフト） / Early arrival that is fine, min (soft)", 0, 90,
                           int(DEFAULT.early_free), 5)
    bus_burden = st.slider("バスを使う負担（分換算） / Burden of taking the bus (min-equivalent)", 0, 60,
                           int(busmod.BUS_BASE), 5,
                           help="小さいほどバスを優先 / Lower = prefer the bus to spare volunteers")
    max_ride = st.slider("乗車時間の上限（直行の何倍） / Max ride time (x direct)", 1.2, 2.5,
                         DEFAULT.max_ride_factor, 0.1)
    policy = Policy(early_free=float(early_free), max_ride_factor=float(max_ride))
    st.caption("地図: 地理院タイル / © OpenStreetMap contributors. 人口: 2020年国勢調査 1kmメッシュ (e-Stat). "
               "バス: 安平町 公共交通マップ・総合時刻表（2026年4月版）. "
               "住民と運転手は架空の人物です / Residents and drivers are fictional.")

L = "ja" if ja_first else "en"


def pick(ja: str, en: str) -> tuple[str, str]:
    return (ja, en) if ja_first else (en, ja)


st.title("Noriai · のりあい")
st.caption("バスが減った町の、グループチャットに住む相乗りエージェント。安平町の実際の道路で計画します。 / "
           "A ride-pool agent that lives in the group chat of a town the bus left, planning on Abira's real roads.")

# The scenario picker sits at the top of the page, where nobody can miss it.
key = st.selectbox("シナリオを選ぶ / Choose a scenario", list(SCENARIOS),
                   format_func=lambda k: TITLES[k][0 if ja_first else 1], key="scenario_select")
if key != ss.scenario:
    ss.scenario, ss.shown, ss.planned = key, 0, False
sc = load_scenario(ss.scenario)
w, messages, drivers, T = sc.world, sc.messages, sc.drivers, sc.T
day_ja, day_en = f"{DAY_JA[sc.weekday]}曜", DAY_EN[sc.weekday]

tab_demo, tab_town, tab_how = st.tabs(["デモ / Demo", "町の計画 / Town view", "仕組みと係数 / Model"])

with tab_demo:
    title = sc.title[0 if ja_first else 1]
    st.markdown(f"#### {title}")
    st.info(f"{pick(*sc.story)[0]}\n\n**{'見どころ' if ja_first else 'What to look for'}:** {pick(*sc.look_for)[0]}")
    chat_col, map_col = st.columns([5, 7], gap="medium")

    def next_message():
        ss.shown = min(ss.shown + 1, len(messages))
        ss.planned = False

    def show_all():
        ss.shown = len(messages)
        ss.planned = False

    def make_plan():
        ss.planned = ss.shown > 0

    def reset():
        ss.shown, ss.planned = 0, False

    cancel = False
    with map_col:
        if sc.cancellable:
            who = next(d for d in drivers if d.who == sc.cancellable)
            cancel = st.toggle(f"{_short(who.name)}が急に運転できなくなった / {_short(who.name_en)} can't drive today",
                               value=sc.cancel_default, key=f"cancel_{sc.key}")
    active = [d for d in drivers if not (cancel and d.who == sc.cancellable)]

    def with_policy(r):
        if r.appointment is not None and r.priority >= 1.0 and r.kind == "outbound":   # medical appointment
            r = replace(r, earliest=r.appointment - max_early)
        return r

    shown_requests = with_bus([with_policy(r) for r in sc.requests[:ss.shown]], w, weekday=sc.weekday,
                              base=float(bus_burden), early_free=float(early_free))
    best = greedy = None
    if ss.planned and shown_requests:
        best = solve(shown_requests, active, T, policy=policy, solver=solver)
        greedy = first_come_first_served(shown_requests, active, T, policy=policy)

    with chat_col:
        parts = [CSS, '<div class="chat"><div class="title">',
                 html.escape("安平 おでかけ相乗り / Abira ride-share group"), "</div>"]
        for (who, who_en, text, text_en), r in zip(messages[:ss.shown], shown_requests):
            if r.kind == "return":
                place = w.places[r.pickup]
                note = pick(f"Noriai 受付: {place.name}から帰り、{day_ja} {hhmm(r.pickup_earliest)}–"
                            f"{hhmm(r.pickup_latest)} に迎え",
                            f"Noriai read: home from {place.name_en}, {day_en[:3]}, pickup "
                            f"{hhmm(r.pickup_earliest)}–{hhmm(r.pickup_latest)}")[0]
            else:
                place = w.places[r.dropoff]
                extra = ("・2人" if r.party == 2 else "") + ("・車いす" if r.wheelchair else "")
                extra_en = (", 2 people" if r.party == 2 else "") + (", wheelchair" if r.wheelchair else "")
                note = pick(f"Noriai 受付: {place.name} {day_ja} {hhmm(r.earliest)}–{hhmm(r.latest)} 着{extra}",
                            f"Noriai read: {place.name_en}, {day_en[:3]}, arrive "
                            f"{hhmm(r.earliest)}–{hhmm(r.latest)}{extra_en}")[0]
            main, sub = pick(text, text_en)
            parts.append(bubble(pick(who, who_en)[0], main, sub, who[0], note=note))
        if best is not None:
            main, sub = pick(*summary(best, day_ja, day_en))
            parts.append(bubble("Noriai", main, sub, "N", bot=True))
            for ja, en in replies(best, w):
                main, sub = pick(ja, en)
                parts.append(bubble("Noriai", main, sub, "N", bot=True))
        parts.append("</div>")
        st.markdown("".join(parts), unsafe_allow_html=True)
        b1, b2, b3, b4 = st.columns(4)
        b1.button("次の発言 / Next", on_click=next_message, disabled=ss.shown >= len(messages),
                  width="stretch")
        b2.button("全部 / All", on_click=show_all, disabled=ss.shown >= len(messages), width="stretch")
        b3.button("計画する / Plan", on_click=make_plan, type="primary", disabled=ss.shown == 0,
                  width="stretch", key="plan")
        b4.button("最初から / Reset", on_click=reset, width="stretch")

    with map_col:
        if best is not None:
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("車 / Cars", best.cars, best.cars - greedy.cars, delta_color="inverse")
            m2.metric("追加運転 / Extra driving", f"{best.extra_minutes:.0f} 分 min",
                      f"{best.extra_minutes - greedy.extra_minutes:.0f}", delta_color="inverse")
            m3.metric("バス / Bus", len(best.bus), len(best.bus) - len(greedy.bus), delta_color="off")
            m4.metric("見送り / Unserved", len(best.unserved), len(best.unserved) - len(greedy.unserved),
                      delta_color="inverse")
            st.caption(f"差分は先着順の手配との比較 / Deltas vs first-come-first-served coordination "
                       f"(cars {greedy.cars}, {greedy.extra_minutes:.0f} min).  "
                       f"{best.solver}: {best.n_columns} candidate routes, {best.seconds:.2f} s")
        fmap = plan_map(w, shown_requests, active, plan=best, colours=vehicle_colours(drivers))
        components.html(fmap.get_root().render(), height=560)

    if best is not None:
        st.subheader("計画表 / Plan table")
        show_fcfs = st.toggle("先着順の手配と並べる / Compare with first-come-first-served", key="fcfs_table")
        plans = [("最適化 / Optimized", best)] + ([("先着順 / First come, first served", greedy)]
                                                if show_fcfs else [])
        domain = time_domain([p for _, p in plans])          # one time axis for every chart shown
        for label, plan in plans:
            if show_fcfs:
                st.markdown(f"**{label}**")
            st.altair_chart(timetable(plan, w, shown_requests, drivers, L, domain), width="stretch",
                            theme=None)
        st.caption("濃い：乗車中、薄い：運転中・徒歩・予約までの待ち、縦線：予約時刻。点にカーソルを当てると詳細。 / "
                   "Solid: in the car. Light: driving, walking, waiting for the appointment. Bar: appointment.")
        for col, (label, plan) in zip(st.columns(len(plans)), plans):
            with col:
                if show_fcfs:
                    st.markdown(f"**{label}**")
                riders = rider_table(plan, w, shown_requests, L)
                itinerary = driver_table(plan, w, L)
                by_rider, by_driver = st.tabs(["利用者ごと / By rider", "運転手ごと / By driver"])
                with by_rider:
                    st.dataframe(riders, hide_index=True, width="stretch")
                with by_driver:
                    st.dataframe(itinerary, hide_index=True, width="stretch")
                d1, d2 = st.columns(2)
                d1.download_button("利用者ごとをCSVで保存 / Riders CSV", to_csv(riders),
                                   f"noriai_riders_{plan.solver or 'fcfs'}.csv", "text/csv",
                                   key=f"dl_r_{label}", width="stretch")
                d2.download_button("運転手ごとをCSVで保存 / Drivers CSV", to_csv(itinerary),
                                   f"noriai_drivers_{plan.solver or 'fcfs'}.csv", "text/csv",
                                   key=f"dl_d_{label}", width="stretch")

        st.subheader("なぜこの計画？ / Why this plan")
        if st.toggle("点数の内訳と、各人の選択の重みを計算する / Show the cost breakdown and what each choice is worth",
                     key="explain"):
            rows = []
            for route in best.routes:
                bd = route_breakdown(route, policy)
                rows.append({"手段 / Option": _short(route.driver.name if ja_first else route.driver.name_en),
                             "乗る人 / Riders": "・".join(r.rider if ja_first else r.rider_en for r in route.requests),
                             "追加運転（分） / Extra driving (min)": round(bd["extra_driving"], 1),
                             "余分な乗車（分）×0.3 / Extra ride ×0.3": f"{bd['_ride_excess_min']:.1f} → {bd['ride_excess']:.1f}",
                             "早着の超過（分）×0.1 / Early beyond tolerance ×0.1": f"{bd['_early_over_min']:.0f} → {bd['early_over']:.1f}",
                             "帰りの待ちの超過（分）×0.2 / Waiting beyond tolerance ×0.2": f"{bd['_wait_over_min']:.0f} → {bd['pickup_wait_over']:.1f}",
                             "点数 / Points": round(bd["total"], 1)})
            for r in best.bus:
                bd = bus_breakdown(r, policy, float(bus_burden))
                t = r.bus_trip
                rows.append({"手段 / Option": (f"循環バス{t.trip}便" if ja_first else f"Bus no. {t.trip}"),
                             "乗る人 / Riders": r.rider if ja_first else r.rider_en,
                             "追加運転（分） / Extra driving (min)": 0.0,
                             "余分な乗車（分）×0.3 / Extra ride ×0.3": f"基本 base {bd['base']:.0f} + 徒歩 walk {bd['walking']:.1f} + 乗車 ride {bd['on_bus']:.1f}",
                             "早着の超過（分）×0.1 / Early beyond tolerance ×0.1": f"→ {bd['early_over']:.1f}",
                             "帰りの待ちの超過（分）×0.2 / Waiting beyond tolerance ×0.2": "—",
                             "点数 / Points": round(bd["total"], 1)})
            for r in best.unserved:
                rows.append({"手段 / Option": "見送り / Unserved", "乗る人 / Riders": r.rider if ja_first else r.rider_en,
                             "追加運転（分） / Extra driving (min)": 0.0, "余分な乗車（分）×0.3 / Extra ride ×0.3": "—",
                             "早着の超過（分）×0.1 / Early beyond tolerance ×0.1": "—",
                             "帰りの待ちの超過（分）×0.2 / Waiting beyond tolerance ×0.2": "—",
                             "点数 / Points": round(policy.unserved_penalty * r.priority, 1)})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption(f"合計（目的関数の値） / Total (objective value): {best.objective:.1f}。"
                       "点数が小さいほどよい計画 / lower is better.")
            values = decision_values(best, shown_requests, active, T, policy, solver)
            label = {r.id: (r.rider if ja_first else r.rider_en) for r in shown_requests}
            name_of = {d.id: _short(d.name if ja_first else d.name_en) for d in drivers}
            out = []
            for rid, (opt, delta) in values.items():
                chosen = {"bus": "循環バス / bus", "unserved": "見送り / unserved"}.get(opt, name_of.get(opt, opt))
                if opt == "unserved":
                    meaning = pick("乗せられる手段がない", "No way to take them")[0]
                elif delta >= 500:
                    meaning = pick("ほかに行ける手段がない（禁止すると見送りになる）",
                                   "No other way: forbidding it leaves someone unserved")[0]
                elif delta < 0.5:
                    meaning = pick("同じくらい良い代わりがある", "An equally good alternative exists")[0]
                else:
                    meaning = pick(f"次善の計画より {delta:.1f} 点よい", f"{delta:.1f} points better than the next best")[0]
                out.append({"人 / Who": label[rid], "選ばれた手段 / Chosen": chosen,
                            "禁止したときの悪化 / Cost if forbidden": round(delta, 1), "意味 / Meaning": meaning})
            st.dataframe(pd.DataFrame(out), hide_index=True, width="stretch")
            st.caption("各人について、選ばれた手段を禁止して解き直したときに全体の点数がどれだけ悪くなるか。 / "
                       "For each person: how much the whole plan's score worsens if their chosen option is forbidden.")

with tab_town:
    area_ja, area_en = AREAS[sc.world.area]["label"]
    st.markdown(f"#### {area_ja if ja_first else area_en}")
    town, mesh, pois = load_town(sc.world.area)
    abira = mesh[mesh["in_abira"]]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("人口 / Population (2020)", f"{abira['pop'].sum():,.0f}")
    c2.metric("65歳以上 / Aged 65+", f"{abira['pop65'].sum():,.0f}",
              f"{abira['pop65'].sum() / abira['pop'].sum():.0%}", delta_color="off")
    c3.metric("75歳以上 / Aged 75+", f"{abira['pop75'].sum():,.0f}")
    c4.metric("高齢単身世帯 / Elderly living alone", f"{abira['elderly_single_hh'].sum():,.0f}")
    st.caption("1kmメッシュの合計。秘匿処理されたメッシュは含まない / Sum over 1 km meshes; "
               "suppressed small meshes are not included.")
    components.html(overview_map(town, mesh, pois).get_root().render(), height=600)
    st.info("次に追加: 乗合いポイントの配置（迂回ありフロー捕捉）と 2035・2045年の将来推計人口 / "
            "Coming next: pickup-point placement (flow capture with detours) and 2035/2045 projections.")

with tab_how:
    st.markdown(
        "**1. 読み取る / Read.** 住民の書き込みを、行き先・到着（または迎え）の時間帯・人数・車いすの有無に変換します。  \n"
        "Messages become requests: destination, arrival (or pickup) window, party size, wheelchair.\n\n"
        "**2. 列挙する / Enumerate.** 運転手の運転枠ごとに、"
        f"最大 {DEFAULT.max_group} 件までの依頼の組と乗降順を試し、時間枠・乗車時間・迂回の上限を満たす経路だけ残します。"
        "順序を固定した時刻の実行可能性は差分制約の負閉路判定で確かめます。  \n"
        "For every driver shift, try each group of requests and every pickup/drop-off order; keep the "
        "feasible ones (time windows, ride time, detour limit).\n\n"
        "**3. 選ぶ / Choose.** 集合分割問題を解きます。 / Solve a set-partitioning problem:")
    st.latex(r"\min \sum_{k}\sum_{p \in P_k} c_p x_p + \sum_{r \in B} g_r y_r + \sum_{r} M q_r u_r")
    st.latex(r"\text{s.t.}\ \sum_{p \ni r} x_p + y_r + u_r = 1 \ \ \forall r, \quad "
             r"\sum_{p \in P_k} x_p \le 1 \ \ \forall k, \quad u_{\text{out}(r)} \le u_r \ \ \forall r \text{ home}, "
             r"\quad x, y, u \in \{0, 1\}")
    st.latex(r"c_p = \Delta^{\text{drive}}_p + 0.3\, E^{\text{ride}}_p + 0.1 \sum_{r \in p} (\text{early}_r - 20)^+ "
             r"+ 0.2 \sum_{r \in p} (\text{wait}_r - 15)^+")
    st.latex(r"g_r = 10 + 1.0\,(\text{walk to} + \text{walk from}) + 0.3\,(\text{minutes on the bus}) "
             r"+ 0.1\,(\text{early}_r - 20)^+")
    st.markdown("**係数の一覧 / Every coefficient**")
    st.dataframe(pd.DataFrame([
        ["移動の所要時間 / Travel time", "OSMの道路速度 × 1.3（冬）", f"× {WINTER_FACTOR}", "ハード / Hard",
         "雪道は乾いた路面より遅い。大雪シナリオは1.5 / Snow roads are slower; 1.5 in the heavy-snow scenario"],
        ["乗り降りの介助 / Help getting in or out", "各乗降に加算", f"{DEFAULT.boarding_min:.0f} 分 min", "ハード / Hard",
         "高齢者の乗降に必要な時間 / Time older riders need"],
        ["相乗りの最大件数 / Max requests per car", "1台・1運転枠", f"{DEFAULT.max_group}", "ハード / Hard",
         "座席と、候補の数を抑えるため / Seats, and keeps enumeration small"],
        ["乗車時間の上限 / Max time in the car", "直行 × 1.6 + 15分", f"{DEFAULT.max_ride_factor} / {DEFAULT.max_ride_slack:.0f}", "ハード / Hard",
         "寄り道のしすぎを防ぐ / No long detours for riders"],
        ["到着の時間帯（通院） / Arrival window (clinic)", "予約の60分前〜10分前", "60 / 10 分 min", "ハード / Hard",
         "遅刻しない、早すぎない（つまみで変更可） / Never late, not too early (slider)"],
        ["到着の時間帯（用事） / Arrival window (errand)", "時刻の30分前〜5分前、時刻なしは9:00〜11:30", "30 / 5 分 min", "ハード / Hard",
         "役場などの用事 / Town office and errands"],
        ["帰りの迎えの時間帯 / Pickup window home", "終わる時刻から60分以内", "60 分 min", "ハード / Hard",
         "診察後に長く待たせない / No long wait after the clinic"],
        ["運転手の迂回上限 / Driver's detour allowance", "通勤者20〜25分、ボランティアは枠の長さ", "20–25 分 min", "ハード / Hard",
         "通勤者の負担を小さく / Commuters only add a little"],
        ["バス停までの徒歩上限 / Max walk to a stop", "家・行き先から停留所まで", f"{busmod.WALK_MAX_M:.0f} m", "ハード / Hard",
         f"冬の高齢者、毎分{busmod.WALK_M_PER_MIN:.0f}m・道なり×{busmod.WALK_DETOUR} / Older people on snow"],
        ["追加運転の重み / Weight of extra driving", "1分 = 1点", "1.0", "ソフト / Soft",
         "点数の基準（ボランティアの負担） / The unit: volunteers' time"],
        ["余分な乗車の重み / Weight of extra ride time", "直行より長く乗った1分", f"{DEFAULT.ride_weight}", "ソフト / Soft",
         "乗客の負担は運転手の負担より軽く見る / Riders' extra minutes weigh less than drivers'"],
        ["早着の許容と重み / Early arrival", "許容20分、超えた1分", f"{DEFAULT.early_free:.0f} 分 / {DEFAULT.early_weight}", "ソフト / Soft",
         "予約があるときだけ（つまみで変更可） / Only with an appointment (slider)"],
        ["帰りの待ちの許容と重み / Waiting for the ride home", "許容15分、超えた1分", f"{DEFAULT.pickup_wait_free:.0f} 分 / {DEFAULT.pickup_wait_weight}", "ソフト / Soft",
         "診察後の待ちは早着より重く / Waiting after the clinic weighs more"],
        ["バスの負担 / Bus burden", "基本 + 徒歩1分1点 + 乗車1分0.3点", f"{busmod.BUS_BASE:.0f} + 1.0 + {busmod.RIDE_WEIGHT}", "ソフト / Soft",
         "ドアツードアでない不便さ（つまみで変更可） / Not door to door (slider)"],
        ["見送りの罰則 / Leaving someone out", "1000 × 優先度（通院1.0、用事0.6）", f"{DEFAULT.unserved_penalty:.0f}", "ソフト / Soft",
         "他に手がないときだけ選ばれる大きさ / Large enough to be a last resort"],
    ], columns=["項目 / Item", "式・単位 / Rule", "値 / Value", "種類 / Type", "意味・根拠 / Why"]),
        hide_index=True, width="stretch")
    st.caption("値はすべて仮の値で、町と話して決める前提です。ソフト制約の罰則は経路の費用 c_p に入るので、"
               "許容幅つきの区分線形でも主問題は集合分割のまま。 / All values are provisional until agreed with the "
               "town. Soft penalties live in each column's cost, so the master stays a set-partitioning problem.")
    st.markdown("ソルバーは HiGHS（オープンソース）。`NORIAI_SOLVER=gurobi` で Gurobi に切り替え。詳しくは `docs/model.md`。 / "
                "HiGHS by default; Gurobi with `NORIAI_SOLVER=gurobi`. Details in `docs/model.md`.")
