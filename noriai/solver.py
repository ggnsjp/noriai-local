"""Solve 0-1 linear programs with HiGHS (default, open source) or Gurobi.

Every Noriai model (ride matching, pickup-point flow capture) is passed in the same form:

    min or max  c @ x
    subject to  A_eq @ x == b_eq,   A_le @ x <= b_le,   x binary

Choose the solver with the environment variable NORIAI_SOLVER=highs|gurobi or the
`solver` argument. Gurobi is optional: `uv sync --extra gurobi`.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp

SOLVERS = ("highs", "gurobi")


@dataclass
class Result:
    x: np.ndarray          # 0/1 solution
    objective: float
    optimal: bool
    status: str
    solver: str
    seconds: float


def default_solver() -> str:
    name = os.environ.get("NORIAI_SOLVER", "highs").lower()
    if name not in SOLVERS:
        raise ValueError(f"NORIAI_SOLVER must be one of {SOLVERS}, got {name!r}")
    return name


def solve_binary(c, A_eq=None, b_eq=None, A_le=None, b_le=None, maximize: bool = False,
                 time_limit: float = 30.0, solver: str | None = None) -> Result:
    c = np.asarray(c, dtype=float)
    n = len(c)
    A_eq = sp.csr_matrix((0, n)) if A_eq is None else sp.csr_matrix(A_eq)
    A_le = sp.csr_matrix((0, n)) if A_le is None else sp.csr_matrix(A_le)
    b_eq = np.zeros(0) if b_eq is None else np.asarray(b_eq, dtype=float)
    b_le = np.zeros(0) if b_le is None else np.asarray(b_le, dtype=float)
    name = solver or default_solver()
    t0 = time.perf_counter()
    if name == "highs":
        x, obj, optimal, status = _highs(c, A_eq, b_eq, A_le, b_le, maximize, time_limit)
    elif name == "gurobi":
        x, obj, optimal, status = _gurobi(c, A_eq, b_eq, A_le, b_le, maximize, time_limit)
    else:
        raise ValueError(f"unknown solver {name!r}")
    return Result(np.round(x).astype(int), obj, optimal, status, name, time.perf_counter() - t0)


def _highs(c, A_eq, b_eq, A_le, b_le, maximize, time_limit):
    import highspy

    n = len(c)
    A = sp.vstack([A_eq, A_le]).tocsc()
    lp = highspy.HighsLp()
    lp.num_col_, lp.num_row_ = n, A.shape[0]
    lp.col_cost_ = c
    lp.col_lower_, lp.col_upper_ = np.zeros(n), np.ones(n)
    lp.row_lower_ = np.concatenate([b_eq, np.full(len(b_le), -highspy.kHighsInf)])
    lp.row_upper_ = np.concatenate([b_eq, b_le])
    lp.a_matrix_.format_ = highspy.MatrixFormat.kColwise
    lp.a_matrix_.start_ = A.indptr
    lp.a_matrix_.index_ = A.indices
    lp.a_matrix_.value_ = A.data
    lp.integrality_ = [highspy.HighsVarType.kInteger] * n
    lp.sense_ = highspy.ObjSense.kMaximize if maximize else highspy.ObjSense.kMinimize
    h = highspy.Highs()
    h.setOptionValue("output_flag", False)
    h.setOptionValue("time_limit", float(time_limit))
    h.passModel(lp)
    h.run()
    status = h.getModelStatus()
    text = h.modelStatusToString(status)
    if status not in (highspy.HighsModelStatus.kOptimal, highspy.HighsModelStatus.kTimeLimit) \
            or h.getInfo().primal_solution_status == 0:
        raise RuntimeError(f"HiGHS found no solution: {text}")
    x = np.array(h.getSolution().col_value)
    return x, h.getInfo().objective_function_value, status == highspy.HighsModelStatus.kOptimal, text


def _gurobi(c, A_eq, b_eq, A_le, b_le, maximize, time_limit):
    try:
        import gurobipy as gp
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise RuntimeError("gurobipy is not installed: run `uv sync --extra gurobi`") from e
    with gp.Env(params={"OutputFlag": 0}) as env, gp.Model("noriai", env=env) as m:
        m.Params.TimeLimit = time_limit
        x = m.addMVar(len(c), vtype=gp.GRB.BINARY)
        m.setObjective(c @ x, gp.GRB.MAXIMIZE if maximize else gp.GRB.MINIMIZE)
        if A_eq.shape[0]:
            m.addConstr(A_eq @ x == b_eq)
        if A_le.shape[0]:
            m.addConstr(A_le @ x <= b_le)
        m.optimize()
        if m.SolCount == 0:
            raise RuntimeError(f"Gurobi found no solution (status {m.Status})")
        return x.X, m.ObjVal, m.Status == gp.GRB.OPTIMAL, f"status {m.Status}"
