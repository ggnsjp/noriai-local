import importlib.util

import numpy as np
import pytest

from noriai.matching import (BOARDING_MIN, MAX_RIDE_FACTOR, MAX_RIDE_SLACK, Driver, Policy, Request,
                             best_route, first_come_first_served, schedule, solve)

# Places on a line (minutes): 0 hamlet A, 1 hamlet B, 2 clinic in town, 3 town hall, 4 driver home.
POS = np.array([0.0, 5.0, 30.0, 33.0, 1.0])
T = np.abs(POS[:, None] - POS[None, :])

R1 = Request("r1", "A-san", 0, 2, earliest=540, latest=570)
R2 = Request("r2", "B-san", 1, 2, earliest=540, latest=570)
R3 = Request("r3", "C-san", 0, 3, earliest=540, latest=600, bus_cost=20.0)
SOLVERS = ["highs"] + (["gurobi"] if importlib.util.find_spec("gurobipy") else [])

COMMUTER = Driver("k1", "commuter", start=4, end=2, depart_after=480, arrive_by=570, seats=2, detour=15)


def check_route(route):
    times = route.times
    locs = [route.driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in route.stops] \
        + [route.driver.end]
    for i in range(len(locs) - 1):
        need = T[locs[i], locs[i + 1]] + (BOARDING_MIN if i > 0 else 0)
        assert times[i + 1] >= times[i] + need - 1e-9
    assert times[0] >= route.driver.depart_after - 1e-9
    assert times[-1] <= route.driver.arrive_by + 1e-9
    at = {(k, r.id): times[i] for i, (k, r) in enumerate(route.stops, start=1)}
    for r in route.requests:
        assert r.earliest - 1e-9 <= at["dropoff", r.id] <= r.latest + 1e-9
        ride = at["dropoff", r.id] - at["pickup", r.id]
        assert ride <= MAX_RIDE_FACTOR * T[r.pickup, r.dropoff] + MAX_RIDE_SLACK + 1e-9


@pytest.mark.parametrize("solver", SOLVERS)
def test_pools_two_riders_and_sends_third_to_bus(solver):
    plan = solve([R1, R2, R3], [COMMUTER], T, solver=solver)
    assert plan.solver == solver
    assert plan.cars == 1
    assert {r.id for r in plan.routes[0].requests} == {"r1", "r2"}
    assert [r.id for r in plan.bus] == ["r3"]
    assert plan.unserved == []
    check_route(plan.routes[0])


def test_time_window_makes_order_infeasible():
    late = Request("late", "D-san", 0, 2, earliest=400, latest=410)   # before the driver may leave
    assert schedule(COMMUTER, (("pickup", late), ("dropoff", late)), T) is None


@pytest.mark.parametrize("solver", SOLVERS)
def test_unserved_when_nobody_can_go(solver):
    plan = solve([R1, R2], [], T, solver=solver)
    assert {r.id for r in plan.unserved} == {"r1", "r2"}


@pytest.mark.parametrize("solver", SOLVERS)
def test_optimum_never_worse_than_first_come_first_served(solver):
    rng = np.random.default_rng(0)
    pos = rng.uniform(0, 40, size=12)
    TT = np.abs(pos[:, None] - pos[None, :])
    reqs = [Request(f"r{i}", f"p{i}", i, 10 + i % 2, earliest=540, latest=600,
                    bus_cost=25.0 if i % 3 == 0 else None) for i in range(8)]
    drivers = [Driver(f"k{j}", f"d{j}", start=8 + j % 2, end=10, depart_after=470, arrive_by=620,
                      seats=3, detour=40) for j in range(3)]
    best = solve(reqs, drivers, TT, solver=solver)
    greedy = first_come_first_served(reqs, drivers, TT)
    assert best.objective <= greedy.objective + 1e-6
    for route in best.routes:
        locs = [route.driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in route.stops]
        assert len(locs) == 1 + 2 * len(route.requests)


def test_highs_and_gurobi_agree():
    if "gurobi" not in SOLVERS:
        pytest.skip("gurobipy not installed")
    rng = np.random.default_rng(1)
    pos = rng.uniform(0, 40, size=14)
    TT = np.abs(pos[:, None] - pos[None, :])
    reqs = [Request(f"r{i}", f"p{i}", i, 11 + i % 3, earliest=540, latest=610,
                    bus_cost=30.0 if i % 4 == 0 else None) for i in range(10)]
    drivers = [Driver(f"k{j}", f"d{j}", start=10, end=11 + j % 3, depart_after=470, arrive_by=630,
                      seats=3, detour=35) for j in range(4)]
    a = solve(reqs, drivers, TT, solver="highs")
    b = solve(reqs, drivers, TT, solver="gurobi")
    assert abs(a.objective - b.objective) < 1e-6


def test_early_arrival_within_tolerance_is_free():
    from noriai.matching import Policy, best_route
    # Commuter must be at the clinic (place 2) by 9:30; rider needs to arrive by 10:00.
    k = Driver("k", "c", start=4, end=2, depart_after=480, arrive_by=570, seats=2, detour=15)
    r = Request("e", "E-san", 0, 2, earliest=540, latest=600, appointment=610)
    strict = best_route(k, (r,), T, Policy(early_free=0, early_weight=1.0))
    tolerant = best_route(k, (r,), T, Policy(early_free=60, early_weight=1.0))
    assert strict.early_minutes == tolerant.early_minutes > 0
    assert tolerant.cost < strict.cost


def test_return_trip_respects_pickup_window():
    # Home from the clinic after the appointment: pick up between 10:30 and 11:30.
    back = Request("b", "A-san", 2, 0, earliest=0, latest=24 * 60, pickup_earliest=630,
                   pickup_latest=690, penalize_early=False)
    volunteer = Driver("v", "vol", start=4, end=4, depart_after=540, arrive_by=780, seats=3, detour=200)
    route = best_route(volunteer, (back,), T)
    pick_time = route.times[1]
    assert 630 - 1e-9 <= pick_time <= 690 + 1e-9
    too_early = Driver("w", "early", start=4, end=4, depart_after=480, arrive_by=600, seats=3, detour=200)
    assert best_route(too_early, (back,), T) is None


def test_priority_decides_who_is_left_out():
    # One seat, two requests: the medical one (priority 1) is served, the errand (0.6) is not.
    medical = Request("m", "M-san", 0, 2, earliest=540, latest=570, priority=1.0)
    errand = Request("x", "X-san", 1, 2, earliest=540, latest=570, priority=0.6)
    one_seat = Driver("k", "c", start=4, end=2, depart_after=480, arrive_by=570, seats=1, detour=15)
    plan = solve([errand, medical], [one_seat], T)
    assert [r.id for r in plan.unserved] == ["x"]


def test_no_early_cost_without_an_appointment():
    k = Driver("k", "c", start=4, end=2, depart_after=480, arrive_by=570, seats=2, detour=15)
    r = Request("m", "M-san", 0, 2, earliest=540, latest=690)        # "in the morning"
    route = best_route(k, (r,), T, Policy(early_free=0, early_weight=1.0))
    assert route.early_minutes == 0


def test_wheelchair_needs_a_capable_car():
    r = Request("w", "W-san", 0, 2, earliest=540, latest=570, wheelchair=True)
    plain = Driver("k", "c", start=4, end=2, depart_after=480, arrive_by=570, seats=2, detour=15)
    capable = Driver("v", "van", start=4, end=2, depart_after=480, arrive_by=570, seats=2, detour=15,
                     wheelchair_ok=True)
    assert best_route(plain, (r,), T) is None and best_route(capable, (r,), T) is not None


def test_pruned_orders_match_brute_force():
    import itertools
    from noriai.matching import _orders, schedule
    rng = np.random.default_rng(3)
    pos = rng.uniform(0, 30, size=10)
    TT = np.abs(pos[:, None] - pos[None, :])
    reqs = [Request(f"r{i}", f"p{i}", i, 7 + i % 3, earliest=520 + 5 * i, latest=600 + 3 * i) for i in range(5)]
    k = Driver("k", "d", start=9, end=8, depart_after=480, arrive_by=660, seats=3, detour=40)
    pol = Policy()
    for group in itertools.combinations(reqs, 3):
        pruned = {o for o in _orders(k, group, TT, pol) if schedule(k, o, TT, pol)}
        def every(prefix, waiting, onboard):
            if not waiting and not onboard:
                yield tuple(prefix)
            for r in waiting:
                yield from every(prefix + [("pickup", r)], waiting - {r}, onboard | {r})
            for r in onboard:
                yield from every(prefix + [("dropoff", r)], waiting, onboard - {r})
        brute = {o for o in every([], frozenset(group), frozenset()) if schedule(k, o, TT, pol)}
        assert pruned == brute


def test_waiting_for_the_window_then_rushing_to_work_is_feasible():
    # Regression: pinning the departure at its latest value must not trip on rounding.
    # Commuter leaves after 7:45 and must be at work by 8:45; the rider may arrive from 8:30.
    TT = np.array([[0.0, 1.69, 11.42, 9.54], [1.69, 0.0, 9.73, 10.7], [11.42, 9.73, 0.0, 0.96],
                   [9.54, 10.7, 0.96, 0.0]])
    k = Driver("c1", "commuter", start=0, end=3, depart_after=465, arrive_by=525, seats=3, detour=20)
    r = Request("r", "Kato-san", 1, 2, earliest=510, latest=560, appointment=570)
    times = schedule(k, (("pickup", r), ("dropoff", r)), TT)
    assert times is not None and 510 - 1e-6 <= times[2] <= 525


@pytest.mark.parametrize("solver", SOLVERS)
def test_trip_home_only_with_the_trip_out(solver):
    out = Request("o", "A-san", 0, 2, earliest=400, latest=410)          # impossible: before anyone drives
    home = Request("h", "A-san (home)", 2, 0, earliest=600, latest=800, pickup_earliest=600, pickup_latest=660,
                   penalize_early=False, kind="return", after="o")
    volunteer = Driver("v", "vol", start=4, end=4, depart_after=540, arrive_by=780, seats=3, detour=240)
    plan = solve([out, home], [volunteer], T, solver=solver)
    assert {r.id for r in plan.unserved} == {"o", "h"}
