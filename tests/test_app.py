"""Drive the Streamlit demo headlessly: show the messages, plan, cancel a driver."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(not (ROOT / "data/cache/abira/study_drive.graphml").exists(),
                                reason="run scripts/fetch_data.py first")


def html_of(at) -> str:
    return "".join(m.value for m in at.markdown)


def test_demo_flow():
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=300).run()
    assert not at.exception
    at.button[1].click().run()                   # "All"
    assert "渡邉医院" in html_of(at)
    at.button(key="plan").click().run()
    assert not at.exception
    text = html_of(at)
    assert "相乗り 2 便、バス 1 件" in text
    cars = next(m for m in at.metric if m.label.startswith("車"))
    assert cars.value == "2"
    riders = at.dataframe[0].value                  # plan table, by rider
    assert len(riders) == 5
    assert set(riders["手段 / How"]) == {"渡辺さんの車", "中村さんの車", "循環バス12便"}
    assert (riders["予約の何分前 / Min. before appt."] != "—").sum() == 4   # the town office has no time
    at.toggle(key="fcfs_table").set_value(True).run()
    assert not at.exception and len(at.dataframe) == 5   # 2 plans x 2 tables + the coefficient table
    at.toggle(key="cancel_basic").set_value(True).run()   # Nakamura-san cancels -> re-plan
    assert not at.exception
    assert "中村さん" not in "".join(m.value for m in at.markdown if "Noriai" in m.value and "出発" in m.value)


def test_timetable_and_colours_follow_the_vehicle():
    from noriai.matching import solve
    from noriai.scenario import thursday_demo
    from noriai.timeline import frames, vehicle_colours
    w, _, requests, drivers = thursday_demo()
    T = w.matrix()
    colours = vehicle_colours(drivers)                      # always built from the full driver list
    plan = solve(requests, [d for d in drivers if d.id != "d2"], T)   # Nakamura-san cancels
    segs, _, _ = frames(plan, w, requests, drivers, "ja")
    assert set(segs.loc[segs["vehicle"] == "山本さん", "colour"]) == {colours["d3"]}   # Yamamoto keeps his colour
    plan = solve(requests, drivers, T)
    segs, pts, rows = frames(plan, w, requests, drivers, "ja")
    assert rows[0].startswith("渡辺さん（")
    waits = segs[segs["state"] == "予約までの待ち"]
    assert len(waits) == 4 and waits["minutes"].max() <= 60  # nobody waits more than an hour
    assert (pts["kind"] == "appt").sum() == 4



def test_every_scenario_plans_without_errors():
    from noriai.scenarios import SCENARIOS
    at = AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=600).run()
    for key in SCENARIOS:
        at.selectbox(key="scenario_select").set_value(key).run()
        at.button[1].click().run()                    # all messages
        at.button(key="plan").click().run()
        assert not at.exception, key
        at.toggle(key="explain").set_value(True).run()
        assert not at.exception, key
        assert len(at.dataframe) >= 3, key           # rider table, driver table, breakdown, values
