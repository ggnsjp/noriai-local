"""Daily ride matching: route enumeration + set partitioning (HiGHS by default).

Drivers
    Every driver has a start, an end, a departure window and a detour allowance
    (extra minutes over driving start -> end directly). A commuter gets a small
    allowance; a dedicated volunteer starts and ends at home with a large one.

Requests
    A request is one one-way trip: pickup place, drop-off place, a hard drop-off
    window, an optional hard pickup window (return trips, "not before 8"), a party
    size and a priority (medical trips matter more). A round trip is two requests.

Model
    1. For each driver, enumerate small groups of requests and every pickup/drop-off
       order. A fixed order is feasible iff its simple temporal network (difference
       constraints t_j - t_i <= c) has no negative cycle. Keep the cheapest order.
    2. Set partitioning: every request is served by exactly one chosen route, by the
       bus (only when the timetable says one fits) or not at all (penalty). Each
       driver drives at most one route.

Hard constraints (route is dropped if violated)
    travel times and stop order, seats, driver's departure/arrival times and detour
    allowance, drop-off window (never late for an appointment), pickup window,
    maximum ride time.
Soft constraints (cost of a route, see Policy)
    driver's extra driving; riders' extra minutes in the car; arriving earlier than
    needed beyond a free tolerance; waiting for a return pickup beyond a free
    tolerance. The bus burden and the unserved penalty are costs in the master problem.
    Because every soft cost lives in a column's cost c_p, any shape of penalty
    (tolerance bands, piecewise linear) keeps the master a pure set-partitioning problem.
"""
from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field

import numpy as np
import scipy.sparse as sp

from noriai.solver import solve_binary

INF = float("inf")
EPS = 1e-6               # tolerance for floating-point sums in the temporal network


@dataclass(frozen=True)
class Policy:
    """The town's policy knobs. All values are provisional until agreed with the town."""
    boarding_min: float = 2.0         # minutes to help someone in or out at a stop
    max_group: int = 3                # at most this many requests share one car trip
    max_ride_factor: float = 1.6      # HARD: time in the car <= factor * direct drive + slack
    max_ride_slack: float = 15.0
    ride_weight: float = 0.3          # SOFT: per minute in the car beyond the direct drive
    early_free: float = 20.0          # SOFT: arriving up to this many minutes early is free...
    early_weight: float = 0.1         # ...then this much per extra minute
    pickup_wait_free: float = 15.0    # SOFT: waiting this long for a return pickup is free...
    pickup_wait_weight: float = 0.2   # ...then this much per extra minute
    unserved_penalty: float = 1000.0  # times the request's priority


DEFAULT = Policy()
# Back-compatible names for the defaults.
BOARDING_MIN = DEFAULT.boarding_min
MAX_GROUP = DEFAULT.max_group
MAX_RIDE_FACTOR = DEFAULT.max_ride_factor
MAX_RIDE_SLACK = DEFAULT.max_ride_slack
UNSERVED_PENALTY = DEFAULT.unserved_penalty


@dataclass(frozen=True)
class Request:
    id: str
    rider: str
    pickup: int              # index into the travel-time matrix
    dropoff: int
    earliest: float          # HARD drop-off window, minutes after midnight
    latest: float
    party: int = 1
    bus_cost: float | None = None   # cost if a bus fits (minutes-equivalent), else None
    bus_note: str = ""
    rider_en: str = ""
    bus_note_en: str = ""
    pickup_earliest: float | None = None   # HARD pickup window (return trips)
    pickup_latest: float | None = None
    priority: float = 1.0                  # medical 1.0, errands lower
    penalize_early: bool = True            # outbound to an appointment: yes; going home: no
    appointment: float | None = None       # the time the rider mentioned; early-arrival cost only then
    bus_trip: object | None = None         # noriai.bus.BusTrip behind bus_cost, if any
    wheelchair: bool = False               # HARD: only a wheelchair-capable car
    kind: str = "outbound"                 # "outbound" or "return" (going home)
    after: str | None = None               # a trip home: id of the trip out it belongs to


@dataclass(frozen=True)
class Driver:
    id: str
    name: str
    start: int
    end: int
    depart_after: float
    arrive_by: float
    seats: int = 3
    detour: float = 20.0
    name_en: str = ""
    wheelchair_ok: bool = False
    person: str = ""                       # same person across shifts (colour, cancellation); default: id

    @property
    def who(self) -> str:
        return self.person or self.id


@dataclass(frozen=True)
class Route:
    driver: Driver
    requests: tuple[Request, ...]
    stops: tuple[tuple[str, Request], ...]   # ("pickup" | "dropoff", request), in order
    times: tuple[float, ...]                  # departure, every stop, arrival
    drive_minutes: float
    extra_minutes: float                      # driving beyond the driver's direct trip
    ride_excess: float                        # riders' minutes beyond their direct drives
    early_minutes: float                      # minutes riders arrive before they need to
    pickup_wait: float                        # minutes riders wait past their pickup window start
    cost: float


@dataclass
class Plan:
    routes: list[Route]
    bus: list[Request]
    unserved: list[Request]
    objective: float
    n_columns: int
    seconds: float
    solver: str = ""
    policy: Policy = field(default_factory=Policy)
    candidates: list = field(default_factory=list, repr=False)   # every enumerated route (for re-solves)

    @property
    def cars(self) -> int:
        return len(self.routes)

    @property
    def extra_minutes(self) -> float:
        return sum(r.extra_minutes for r in self.routes)


# ---------------------------------------------------------------- feasibility

def _floyd(d: list[list[float]]) -> bool:
    """All-pairs shortest paths in place; False if there is a negative cycle (beyond rounding)."""
    n = len(d)
    for k in range(n):
        dk = d[k]
        for i in range(n):
            dik = d[i][k]
            if dik == INF:
                continue
            di = d[i]
            for j in range(n):
                v = dik + dk[j]
                if v < di[j]:
                    di[j] = v
    return all(d[i][i] >= -EPS for i in range(n))


def schedule(driver: Driver, stops, T: np.ndarray, policy: Policy = DEFAULT) -> tuple[float, ...] | None:
    """Times (departure, each stop, arrival) for a fixed stop order, or None if a hard
    constraint cannot hold. Departure is as late as possible (no waiting at home); every
    later stop is then as early as possible."""
    locs = [driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in stops] + [driver.end]
    n = len(locs)
    Z = n                                    # reference node, time 0
    d = [[0.0 if i == j else INF for j in range(n + 1)] for i in range(n + 1)]

    def upper(i: int, j: int, c: float) -> None:   # t_j - t_i <= c
        if c < d[i][j]:
            d[i][j] = c

    for i in range(n - 1):
        dt = T[locs[i], locs[i + 1]] + (policy.boarding_min if i > 0 else 0.0)
        if dt == INF:
            return None
        upper(i + 1, i, -dt)                 # t_{i+1} >= t_i + dt
    upper(0, Z, -driver.depart_after)        # t_0 >= depart_after
    upper(Z, n - 1, driver.arrive_by)        # t_end <= arrive_by
    upper(0, n - 1, T[driver.start, driver.end] + driver.detour)
    picked = {}
    for idx, (kind, r) in enumerate(stops, start=1):
        if kind == "pickup":
            picked[r.id] = idx
            if r.pickup_earliest is not None:
                upper(idx, Z, -r.pickup_earliest)
            if r.pickup_latest is not None:
                upper(Z, idx, r.pickup_latest)
        else:
            upper(Z, idx, r.latest)
            upper(idx, Z, -r.earliest)
            upper(picked[r.id], idx, policy.max_ride_factor * T[r.pickup, r.dropoff] + policy.max_ride_slack)
    if not _floyd(d):
        return None
    latest_departure = d[Z][0]
    upper(0, Z, -latest_departure)           # pin the departure
    if not _floyd(d):
        return None
    return tuple(-d[i][Z] for i in range(n))


def _orders(driver: Driver, group: tuple[Request, ...], T: np.ndarray, policy: Policy):
    """Stop orders with each pickup before its drop-off and the load within seats, pruned by an
    earliest-time pass: drive as early as possible, wait only for window openings. If even that
    misses a window, the driver's arrival or the detour allowance, no schedule of the order can
    work, so the prune never drops a feasible order. The exact check is schedule()."""
    budget = T[driver.start, driver.end] + driver.detour
    board = policy.boarding_min

    def rec(prefix, loc, t, drive, waiting, onboard, load):
        service = board if prefix else 0.0
        if not waiting and not onboard:
            if t + service + T[loc, driver.end] <= driver.arrive_by and \
                    drive + service + T[loc, driver.end] <= budget:
                yield tuple(prefix)
            return
        for r in waiting:
            if load + r.party > driver.seats:
                continue
            leg = service + T[loc, r.pickup]
            tt = max(t + leg, r.pickup_earliest if r.pickup_earliest is not None else -INF)
            if (r.pickup_latest is not None and tt > r.pickup_latest) or drive + leg + T[r.pickup, driver.end] > budget:
                continue
            yield from rec(prefix + [("pickup", r)], r.pickup, tt, drive + leg, waiting - {r}, onboard | {r},
                           load + r.party)
        for r in onboard:
            leg = service + T[loc, r.dropoff]
            tt = max(t + leg, r.earliest)
            if tt > r.latest or drive + leg + T[r.dropoff, driver.end] > budget:
                continue
            yield from rec(prefix + [("dropoff", r)], r.dropoff, tt, drive + leg, waiting, onboard - {r},
                           load - r.party)
    yield from rec([], driver.start, driver.depart_after, 0.0, frozenset(group), frozenset(), 0)


def _evaluate(driver: Driver, stops, T: np.ndarray, policy: Policy) -> Route | None:
    times = schedule(driver, stops, T, policy)
    if times is None:
        return None
    locs = [driver.start] + [r.pickup if k == "pickup" else r.dropoff for k, r in stops] + [driver.end]
    drive = sum(T[a, b] for a, b in zip(locs, locs[1:]))
    extra = drive - T[driver.start, driver.end]
    at = {(kind, r.id): times[idx] for idx, (kind, r) in enumerate(stops, start=1)}
    riders = {r for _, r in stops}
    excess = sum(at["dropoff", r.id] - at["pickup", r.id] - policy.boarding_min - T[r.pickup, r.dropoff]
                 for r in riders)
    timed = [r for r in riders if r.penalize_early and r.appointment is not None]
    early = sum(max(0.0, r.latest - at["dropoff", r.id]) for r in timed)
    early_cost = sum(max(0.0, r.latest - at["dropoff", r.id] - policy.early_free) for r in timed)
    wait = sum(max(0.0, at["pickup", r.id] - r.pickup_earliest) for r in riders
               if r.pickup_earliest is not None)
    wait_cost = sum(max(0.0, at["pickup", r.id] - r.pickup_earliest - policy.pickup_wait_free)
                    for r in riders if r.pickup_earliest is not None)
    cost = (extra + policy.ride_weight * excess + policy.early_weight * early_cost
            + policy.pickup_wait_weight * wait_cost)
    requests = tuple(sorted(riders, key=lambda r: r.id))
    return Route(driver, requests, tuple(stops), times, drive, extra, excess, early, wait, cost)


def best_route(driver: Driver, group: tuple[Request, ...], T: np.ndarray,
               policy: Policy = DEFAULT) -> Route | None:
    if any(r.wheelchair for r in group) and not driver.wheelchair_ok:
        return None
    best = None
    for stops in _orders(driver, group, T, policy):
        route = _evaluate(driver, stops, T, policy)
        if route is not None and (best is None or route.cost < best.cost):
            best = route
    return best


def enumerate_routes(requests: list[Request], drivers: list[Driver], T: np.ndarray,
                     policy: Policy = DEFAULT) -> list[Route]:
    """Cheapest feasible route for every (driver, group); a group grows only from feasible subgroups."""
    routes = []
    for k in drivers:
        feasible: dict[frozenset, Route] = {}
        for r in requests:
            route = best_route(k, (r,), T, policy)
            if route:
                feasible[frozenset([r.id])] = route
        singles = [r for r in requests if frozenset([r.id]) in feasible]
        for size in range(2, min(policy.max_group, k.seats) + 1):
            for group in itertools.combinations(singles, size):
                ids = [r.id for r in group]
                if sum(r.party for r in group) > k.seats:
                    continue
                if any(frozenset(sub) not in feasible for sub in itertools.combinations(ids, size - 1)):
                    continue
                route = best_route(k, group, T, policy)
                if route:
                    feasible[frozenset(ids)] = route
        routes.extend(feasible.values())
    return routes


# ---------------------------------------------------------------- optimization

def solve(requests: list[Request], drivers: list[Driver], T: np.ndarray, policy: Policy | None = None,
          time_limit: float = 10.0, solver: str | None = None,
          forbid: set[tuple[str, str]] | None = None, routes: list[Route] | None = None) -> Plan:
    """Set partitioning over the enumerated routes (HiGHS by default, see noriai.solver).

    Columns: one per candidate route, one per bus option, one "unserved" per request.
    Rows: each request covered exactly once; each driver drives at most one route.
    forbid: {(request id, driver id or "bus")} options removed (for "what if" explanations).
    routes: reuse an earlier enumeration (same requests, drivers and policy).
    """
    policy = policy or DEFAULT
    forbid = forbid or set()
    t0 = time.perf_counter()
    if routes is None:
        routes = enumerate_routes(requests, drivers, T, policy)
    candidates = routes
    routes = [p for p in routes if not any((r.id, p.driver.id) in forbid for r in p.requests)]
    bus_reqs = [r for r in requests if r.bus_cost is not None and (r.id, "bus") not in forbid]
    row = {r.id: i for i, r in enumerate(requests)}
    n_route, n_bus = len(routes), len(bus_reqs)
    n = n_route + n_bus + len(requests)
    cost = np.concatenate([[route.cost for route in routes], [r.bus_cost for r in bus_reqs],
                           [policy.unserved_penalty * r.priority for r in requests]])
    eq = sp.lil_matrix((len(requests), n))
    le = sp.lil_matrix((len(drivers), n))
    driver_row = {k.id: i for i, k in enumerate(drivers)}
    for p, route in enumerate(routes):
        for r in route.requests:
            eq[row[r.id], p] = 1
        le[driver_row[route.driver.id], p] = 1
    for b, r in enumerate(bus_reqs):
        eq[row[r.id], n_route + b] = 1
    for r in requests:
        eq[row[r.id], n_route + n_bus + row[r.id]] = 1
    # Trip home only with the trip out: u_out - u_home <= 0.
    pairs = [(r.after, r.id) for r in requests if r.after is not None and r.after in row]
    link = sp.lil_matrix((len(pairs), n))
    for i, (out_id, home_id) in enumerate(pairs):
        link[i, n_route + n_bus + row[out_id]] = 1
        link[i, n_route + n_bus + row[home_id]] = -1
    result = solve_binary(cost, eq, np.ones(len(requests)), sp.vstack([le, link]),
                          np.concatenate([np.ones(len(drivers)), np.zeros(len(pairs))]),
                          time_limit=time_limit, solver=solver)
    x = result.x
    chosen = [route for p, route in enumerate(routes) if x[p]]
    on_bus = [r for b, r in enumerate(bus_reqs) if x[n_route + b]]
    unserved = [r for r in requests if x[n_route + n_bus + row[r.id]]]
    return Plan(chosen, on_bus, unserved, result.objective, len(routes),
                time.perf_counter() - t0, result.solver, policy, candidates)


def first_come_first_served(requests: list[Request], drivers: list[Driver], T: np.ndarray,
                            policy: Policy | None = None) -> Plan:
    """What a careful human coordinator does: take messages in order, add each to the
    cheapest car that can still fit it (keeping earlier riders' plans feasible), open a
    new car if none can, then fall back to the bus."""
    policy = policy or DEFAULT
    t0 = time.perf_counter()
    current: dict[str, Route] = {}
    on_bus, unserved = [], []
    for r in requests:
        if r.after is not None and any(u.id == r.after for u in unserved):
            unserved.append(r)                        # no trip out, so no trip home
            continue
        best = None
        for k in drivers:
            group = (current[k.id].requests if k.id in current else ()) + (r,)
            if len(group) > policy.max_group:
                continue
            route = best_route(k, group, T, policy)
            if route is None:
                continue
            delta = route.cost - (current[k.id].cost if k.id in current else 0.0)
            if best is None or delta < best[0]:
                best = (delta, k, route)
        if best:
            current[best[1].id] = best[2]
        elif r.bus_cost is not None:
            on_bus.append(r)
        else:
            unserved.append(r)
    routes = list(current.values())
    objective = (sum(x.cost for x in routes) + sum(r.bus_cost for r in on_bus)
                 + sum(policy.unserved_penalty * r.priority for r in unserved))
    return Plan(routes, on_bus, unserved, objective, 0, time.perf_counter() - t0, "", policy)
