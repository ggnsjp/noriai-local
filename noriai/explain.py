"""Why this plan: cost breakdowns and what each decision is worth.

- route_breakdown / bus_breakdown: every term of a column's cost c_p (or g_r), with its coefficient.
- decision_values: for every request, how much worse the best plan gets if its chosen option is
  forbidden (solve again without it). A large value means the choice matters a lot; zero means an
  equally good alternative exists.
"""
from __future__ import annotations

from noriai.bus import BUS_BASE, RIDE_WEIGHT as BUS_RIDE_WEIGHT, WALK_WEIGHT
from noriai.matching import DEFAULT, Policy, solve


def route_breakdown(route, policy: Policy = DEFAULT) -> dict[str, float]:
    at = {(kind, r.id): t for (kind, r), t in zip(route.stops, route.times[1:-1])}
    early_over = sum(max(0.0, r.latest - at["dropoff", r.id] - policy.early_free)
                     for r in route.requests if r.penalize_early and r.appointment is not None)
    wait_over = sum(max(0.0, at["pickup", r.id] - r.pickup_earliest - policy.pickup_wait_free)
                    for r in route.requests if r.pickup_earliest is not None)
    terms = {
        "extra_driving": route.extra_minutes,
        "ride_excess": policy.ride_weight * route.ride_excess,
        "early_over": policy.early_weight * early_over,
        "pickup_wait_over": policy.pickup_wait_weight * wait_over,
    }
    terms["total"] = sum(terms.values())
    terms["_ride_excess_min"] = route.ride_excess
    terms["_early_over_min"] = early_over
    terms["_wait_over_min"] = wait_over
    return terms


def bus_breakdown(r, policy: Policy = DEFAULT, base: float = BUS_BASE) -> dict[str, float]:
    t = r.bus_trip
    early_over = max(0.0, r.latest - t.arrive - policy.early_free) if r.appointment is not None else 0.0
    terms = {
        "base": base,
        "walking": WALK_WEIGHT * (t.walk_to + t.walk_from),
        "on_bus": BUS_RIDE_WEIGHT * (t.alight_time - t.board_time),
        "early_over": policy.early_weight * early_over,
    }
    terms["total"] = sum(terms.values())
    return terms


def decision_values(plan, requests, drivers, T, policy: Policy | None = None,
                    solver: str | None = None) -> dict[str, tuple[str, float]]:
    """request id -> (chosen option, objective increase if that option is forbidden)."""
    policy = policy or plan.policy
    chosen = {}
    for route in plan.routes:
        for r in route.requests:
            chosen[r.id] = route.driver.id
    for r in plan.bus:
        chosen[r.id] = "bus"
    for r in plan.unserved:
        chosen[r.id] = "unserved"
    out = {}
    for r in requests:
        option = chosen[r.id]
        if option == "unserved":
            out[r.id] = (option, 0.0)
            continue
        alt = solve(requests, drivers, T, policy=policy, solver=solver, forbid={(r.id, option)},
                    routes=plan.candidates or None)
        out[r.id] = (option, alt.objective - plan.objective)
    return out
