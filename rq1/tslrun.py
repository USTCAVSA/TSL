"""Helpers for running TSL / TSL* with Telingo and checking traces (RQ1).

A *trace* is a tuple of states; a state is a frozenset of atom strings as
printed by Telingo, e.g. "lonpr(c1,x1,cover)".
"""

import os
import pathlib
import subprocess
import sys
import time
import uuid

import clingo

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASP = ROOT / "asp"
WORK = ROOT / "rq1" / ".work"

RULES = ASP / "rules.lp"
SHOW = ASP / "show.lp"
SHOW_STAR = ASP / "show_tslstar.lp"
MODULES = [ASP / "tslstar" / f for f in
           ("entities.lp", "pedestrians.lp", "signals.lp", "events.lp")]
TR = {name: ASP / "tslstar" / f"{name.lower()}.lp" for name in ("TR3", "TR4", "TR5")}
GOALS = {name: ASP / "goals" / f"{name}.lp" for name in ("conflict", "near_conflict", "safe")}
CHECK_COMMON = ASP / "check" / "common.lp"
CHECKER = ASP / "check" / "checker.lp"
FOLLOW = ASP / "check" / "follow.lp"

# vocabulary kept by the projection pi
ORIGINAL_PREDS = {"vehicle_on_lane", "lonr", "lonpr", "lonro"}

# map predicates that only exist in TSL*
NEW_MAP_PREDS = {
    "is_sidewalk", "sidewalk_link", "is_crossing", "marked", "unmarked",
    "crossing_ends", "cell", "xpoint", "is_controller", "is_stop", "stop_of",
    "ped_signal", "phase_of", "next_phase", "vgo", "pgo",
}


# --------------------------------------------------------------------------
# running Telingo
# --------------------------------------------------------------------------

class Result:
    def __init__(self, status, traces, seconds, capped=False):
        self.status = status        # "SAT", "UNSAT", "TIMEOUT" or "ERROR"
        self.traces = traces        # list of traces (final horizon only)
        self.seconds = seconds
        self.capped = capped        # True if the model limit was reached

    def __repr__(self):
        return f"Result({self.status}, {len(self.traces)} traces, {self.seconds:.2f}s)"


def telingo(files, models=0, imax=None, timeout=60, horizon=None):
    """Run Telingo on `files` and parse the printed models.

    By default Telingo stops at the shortest horizon with a model, and only
    the models of that horizon are returned. With `horizon=H`, Telingo is
    forced to solve every horizon up to H states (--imin=H --imax=H) and the
    models of all these horizons are returned.
    """
    cmd = [sys.executable, "-m", "telingo", str(models), *map(str, files)]
    if horizon is not None:
        cmd += [f"--imin={horizon}", f"--imax={horizon}"]
    elif imax is not None:
        cmd.append(f"--imax={imax}")
    start = time.time()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return Result("TIMEOUT", [], time.time() - start)
    seconds = time.time() - start

    blocks = []                 # models per horizon
    current, state = None, None
    status = "ERROR"
    for line in out.splitlines():
        if line.startswith("Solving..."):
            blocks.append([])
            current, state = None, None
        elif line.startswith("Answer:"):
            if not blocks:
                blocks.append([])
            current = []
            blocks[-1].append(current)
        elif line.startswith(" State "):
            state = set()
            current.append(state)
        elif line.startswith("  ") and state is not None:
            state.update(line.split())
        elif line.startswith("SATISFIABLE"):
            status = "SAT"
        elif line.startswith("UNSATISFIABLE"):
            status = "UNSAT"
    capped = models > 0 and any(len(b) >= models for b in blocks)
    if horizon is None:
        chosen = blocks[-1] if blocks else []
    else:
        chosen = [t for b in blocks for t in b]
        if chosen:
            status = "SAT"          # the last horizon may be UNSAT
    traces = [tuple(frozenset(s) for s in t) for t in chosen]
    return Result(status, traces, seconds, capped)


def shortest_horizon(files, imax, timeout=60):
    """Number of states of the shortest scenario, or None if there is none
    within `imax` steps (or the call timed out)."""
    r = telingo(files, models=1, imax=imax, timeout=timeout)
    if r.status != "SAT" or not r.traces:
        return None
    return len(r.traces[0])


# arities of the TSL* event predicates
EVENT_ARITY = {"conflict": 3, "near_conflict": 3, "red_run": 2,
               "ped_red": 2, "jaywalk": 2}


def event_query(files, predicate, want, horizon, timeout=60):
    """Exact check of an event over all scenarios up to `horizon` states.

    want="occurs": is there a scenario in which `predicate` holds at some
    step?  want="never": is there a scenario in which it never holds?
    Returns the solver status (SAT means such a scenario exists).
    """
    args = ",".join(f"X{i}" for i in range(EVENT_ARITY[predicate]))
    final = ":- not ev_hit." if want == "occurs" else ":- ev_hit."
    f = _tmp("event")
    f.write_text("#program always.\n"
                 f"ev_hit :- {predicate}({args}).\n"
                 "#program dynamic.\n"
                 "ev_hit :- 'ev_hit.\n"
                 "#program final.\n"
                 f"{final}\n")
    r = telingo([*files, f], models=1, imax=horizon, timeout=timeout)
    f.unlink()
    return r.status


def occurs(trace, predicate):
    """True if some state of `trace` contains an atom of `predicate`."""
    return any(parse_atom(a)[0] == predicate for s in trace for a in s)


# --------------------------------------------------------------------------
# atoms, projection, repeated states
# --------------------------------------------------------------------------

def parse_atom(atom):
    """'lonpr(c1,x1,cover)' -> ('lonpr', ['c1', 'x1', 'cover'])"""
    if "(" not in atom:
        return atom, []
    name, rest = atom.split("(", 1)
    return name, rest[:-1].split(",")


def project_state(state, new_points):
    keep = set()
    for atom in state:
        name, args = parse_atom(atom)
        if name not in ORIGINAL_PREDS:
            continue
        if name == "lonpr" and args[1] in new_points:
            continue
        keep.add(atom)
    return frozenset(keep)


def destutter(trace):
    out = []
    for state in trace:
        if not out or out[-1] != state:
            out.append(state)
    return tuple(out)


def project(trace, new_points):
    return destutter(tuple(project_state(s, new_points) for s in trace))


# --------------------------------------------------------------------------
# maps
# --------------------------------------------------------------------------

def map_facts(path):
    """All facts of a map file (its `#program always.` part)."""
    ctl = clingo.Control(["--warn=none"])
    ctl.load(str(path))
    ctl.ground([("base", []), ("always", [])])
    return {str(a.symbol) for a in ctl.symbolic_atoms if a.is_fact}


def new_points(map_path):
    points = set()
    for fact in map_facts(map_path):
        name, args = parse_atom(fact)
        if name == "xpoint" or name == "is_stop":
            points.add(args[0])
    return points


def project_map(map_path):
    """Return the facts of the TSL map obtained from a TSL* map: drop all
    TSL* facts and the new points, and reconnect the successor chain of
    each lane around the removed points."""
    facts = map_facts(map_path)
    drop = new_points(map_path)
    kept, succ = set(), {}
    for fact in facts:
        name, args = parse_atom(fact)
        if name in NEW_MAP_PREDS:
            continue
        if name == "on_lane" and args[0] in drop:
            continue
        if name == "successor" and len(args) == 3:
            succ.setdefault(args[2], {}).setdefault(args[0], set()).add(args[1])
            continue
        kept.add(fact)
    for lane, edges in succ.items():
        for start in edges:
            if start in drop:
                continue
            stack, seen = list(edges[start]), set()
            while stack:
                p = stack.pop()
                if p in seen:
                    continue
                seen.add(p)
                if p in drop:
                    stack.extend(edges.get(p, ()))
                else:
                    kept.add(f"successor({start},{p},{lane})")
    return kept


def write_facts(facts, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#program always.\n" + "".join(f"{f}.\n" for f in sorted(facts)))
    return path


# --------------------------------------------------------------------------
# checker mode and trace-following mode
# --------------------------------------------------------------------------

def trace_facts(trace, with_initial):
    lines = ["#program always."]
    for k, state in enumerate(trace):
        lines += [f"exp({k},{a})." for a in sorted(state)]
    lines.append(f"last({len(trace) - 1}).")
    if with_initial:
        vehicles = {parse_atom(a)[1][0] for s in trace for a in s
                    if parse_atom(a)[0] == "vehicle_on_lane"}
        lines += [f"is_vehicle({c})." for c in sorted(vehicles)]
        lines.append("#program initial.")
        for atom in sorted(trace[0]):
            name, args = parse_atom(atom)
            if name == "vehicle_on_lane":
                lines.append(f"on_lane({args[0]},{args[1]}).")
            else:
                lines.append(f"{atom}.")
    return "\n".join(lines) + "\n"


def _tmp(prefix):
    """A unique temporary file name (safe with parallel checks)."""
    WORK.mkdir(parents=True, exist_ok=True)
    return WORK / f"{prefix}_{os.getpid()}_{uuid.uuid4().hex}.lp"


def check_in_tsl(trace, tsl_map, timeout=60):
    """Checker mode: is `trace` a valid TSL scenario on `tsl_map`?"""
    f = _tmp("check")
    f.write_text(trace_facts(trace, with_initial=True))
    r = telingo([tsl_map, RULES, SHOW, CHECK_COMMON, CHECKER, f],
                models=1, imax=len(trace), timeout=timeout)
    f.unlink()
    return r.status


def follow_in_tslstar(trace, star_files, extra_steps, timeout=60):
    """Trace-following mode: can TSL* reproduce `trace`, inserting at most
    `extra_steps` steps in which only TSL* atoms change?"""
    f = _tmp("follow")
    f.write_text(trace_facts(trace, with_initial=False))
    r = telingo([*star_files, CHECK_COMMON, FOLLOW, f],
                models=1, imax=len(trace) + extra_steps, timeout=timeout)
    f.unlink()
    return r.status
