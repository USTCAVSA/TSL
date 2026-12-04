"""Run the RQ1 experiment (levels L0, L1a, L1b, L2) for TSL*.

All layouts are small enough to run on a laptop.

Usage:
    python rq1/run_rq1.py                  # all levels
    python rq1/run_rq1.py L0 L1            # selected levels
    python rq1/run_rq1.py --slack 1
    python rq1/run_rq1.py --slacks 0,1     # several bounds in one run

L1 and L2 work on *bounded scenario sets*: all scenarios of every horizon up
to H states, where H is the shortest horizon of the layout plus --slack. This
avoids comparing sets taken at different shortest horizons.

Every solver call has a time limit. Anything that times out or hits the
scenario limit is reported as TIMEOUT / CAPPED, never as a pass. Results are
also written to rq1/results/rq1_results.json.
"""

import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import tslrun as T  # noqa: E402

EX = T.ROOT / "examples"
STAR = EX / "tslstar"

# ---------------------------------------------------------------------------
# layouts
# ---------------------------------------------------------------------------

L0_LAYOUTS = [f"ex{n}" for n in range(1, 7)]

# TSL* layout and the paper example it extends
L1_LAYOUTS = [("ex1x", "ex1"), ("ex2x", "ex2")]


def cfg(label, extra=(), expect=None, subset_of=None, unsat=False):
    """A configuration of a layout.

    extra      -- additional modules (traffic rules, goals)
    expect     -- event checks: {"all"|"some"|"none": [predicates]}
                  all:  every scenario contains an atom of the predicate
                  some: at least one scenario does
                  none: no scenario does
    subset_of  -- label of a configuration whose projected behaviours must
                  include those of this one (traffic rules only remove)
    unsat      -- the configuration is expected to have no scenario up to H
    """
    return dict(label=label, extra=list(extra), expect=expect or {},
                subset_of=subset_of, unsat=unsat)


G, R = T.GOALS, T.TR

L2_LAYOUTS = [
    # name, TSL scenario file, configurations
    ("ex7", STAR / "ex7" / "scenario.lp", [
        cfg("goal=conflict", [G["conflict"]], {"all": ["conflict"]}),
        cfg("goal=near_conflict", [G["near_conflict"]], {"all": ["near_conflict"]}),
        cfg("goal=safe", [G["safe"]], {"none": ["conflict"]}),
    ]),
    ("ex8", EX / "ex2" / "scenario.lp", [
        cfg("TR off", [], {"some": ["red_run"]}),
        cfg("TR3 on", [R["TR3"]], {"none": ["red_run"]}, subset_of="TR off"),
    ]),
    ("ex10", STAR / "ex10" / "scenario.lp", [
        cfg("TR off", [], {"some": ["red_run", "ped_red"]}),
        cfg("TR3+TR4 on", [R["TR3"], R["TR4"]],
            {"none": ["red_run", "ped_red"]}, subset_of="TR off"),
        cfg("TR3+TR4 on, goal=conflict", [R["TR3"], R["TR4"], G["conflict"]],
            {"all": ["conflict"], "none": ["red_run", "ped_red"]},
            subset_of="TR off"),
    ]),
    ("ex11", STAR / "ex11" / "scenario.lp", [
        cfg("TR off", [], {"all": ["jaywalk"]}),
        cfg("TR5 on", [R["TR5"]], unsat=True),
    ]),
]


def star_files(layout, scenario, extra=()):
    d = STAR / layout
    return [d / "map_star.lp", scenario, d / "ext.lp", T.RULES, *T.MODULES,
            T.SHOW, T.SHOW_STAR, *extra]


# ---------------------------------------------------------------------------
# reporting
# ---------------------------------------------------------------------------

rows, results = [], []
CURRENT_SLACK = [None]


def report(level, layout, check, outcome, detail=""):
    slack = CURRENT_SLACK[0]
    rows.append((level, layout, check, outcome, detail, slack))
    results.append(dict(level=level, layout=layout, check=check,
                        outcome=outcome, detail=detail, slack=slack))
    tag = "" if slack is None else f"s{slack} "
    print(f"  {tag}{level:4} {layout:6} {check:44} {outcome:8} {detail}", flush=True)


def bounded(level, layout, label, files, horizon, args):
    """All scenarios up to `horizon` states; reports the solve and returns
    the Result, or None if the call failed or timed out."""
    r = T.telingo(files, models=args.max_traces, horizon=horizon,
                  timeout=args.timeout)
    name = f"solve {label} (H={horizon})"
    if r.status == "TIMEOUT":
        report(level, layout, name, "TIMEOUT", f"> {args.timeout}s, skipped")
        return None
    if r.status != "SAT":
        report(level, layout, name, "FAIL", f"solver returned {r.status}")
        return None
    note = f"{len(r.traces)} scenarios, {r.seconds:.2f}s"
    if r.capped:
        note += f" (CAPPED at {args.max_traces} per horizon)"
    report(level, layout, name, "CAPPED" if r.capped else "ok", note)
    return r


def check_all(level, layout, label, traces, fn):
    """Apply `fn` (returning a solver status) to each trace; SAT = pass."""
    counts = {"SAT": 0, "UNSAT": 0, "TIMEOUT": 0, "ERROR": 0}
    failing = None
    for t in traces:
        s = fn(t)
        counts[s] = counts.get(s, 0) + 1
        if s != "SAT" and failing is None:
            failing = t
    n = len(traces)
    if counts["SAT"] == n:
        outcome = "PASS"
    elif counts["UNSAT"] or counts["ERROR"]:
        outcome = "FAIL"
    else:
        outcome = "TIMEOUT"
    detail = f"{counts['SAT']}/{n} pass"
    for key in ("UNSAT", "TIMEOUT", "ERROR"):
        if counts[key]:
            detail += f", {counts[key]} {'fail' if key == 'UNSAT' else key}"
    report(level, layout, label, outcome, detail)
    if failing is not None and outcome == "FAIL":
        dump = T.WORK / f"failing_{level}_{layout}_s{CURRENT_SLACK[0]}.txt"
        dump.parent.mkdir(parents=True, exist_ok=True)
        dump.write_text("\n".join(f"state {k}: " + " ".join(sorted(s))
                                  for k, s in enumerate(failing)))
        print(f"       first failing trace written to {dump}")


def check_events(layout, label, files, horizon, traces, capped, expect, args):
    """Event checks as exact solver queries over all scenarios up to
    `horizon` (independent of --max-traces):
      some: p -- a scenario in which p occurs exists        (SAT)
      none: p -- no scenario in which p occurs exists       (UNSAT)
      all:  p -- no scenario in which p never occurs exists (UNSAT)
    The share of enumerated scenarios containing p is reported for
    information."""
    query = {"some": ("occurs", "SAT"), "none": ("occurs", "UNSAT"),
             "all": ("never", "UNSAT")}
    for kind, preds in expect.items():
        for p in preds:
            want, passing = query[kind]
            status = T.event_query(files, p, want, horizon, args.timeout)
            if status == "TIMEOUT":
                outcome = "TIMEOUT"
            else:
                outcome = "PASS" if status == passing else "FAIL"
            hits = sum(T.occurs(t, p) for t in traces)
            sample = f"{hits}/{len(traces)} enumerated scenarios contain {p}"
            if capped:
                sample += " (sample, CAPPED)"
            report("L2", layout, f"[{label}] {kind}: {p}", outcome,
                   f"query '{want}' -> {status}; {sample}")


# ---------------------------------------------------------------------------
# levels
# ---------------------------------------------------------------------------

def level_l0(args):
    print("L0: paper examples, TSL* modules loaded, no new facts")
    for ex in L0_LAYOUTS:
        base = [EX / ex / "map.lp", EX / ex / "scenario.lp", T.RULES, T.SHOW]
        a = T.telingo(base, imax=args.imax, timeout=args.timeout)
        b = T.telingo(base + T.MODULES + [T.SHOW_STAR], imax=args.imax,
                      timeout=args.timeout)
        if "TIMEOUT" in (a.status, b.status):
            report("L0", ex, "TSL vs TSL* scenario sets", "TIMEOUT", "skipped")
            continue
        same = a.status == b.status and set(a.traces) == set(b.traces)
        report("L0", ex, "TSL vs TSL* scenario sets", "PASS" if same else "FAIL",
               f"{len(set(a.traces))} vs {len(set(b.traces))} scenarios")


def _vehicles(traces):
    return len({T.parse_atom(a)[1][0] for t in traces for s in t for a in s
                if T.parse_atom(a)[0] == "vehicle_on_lane"})


def level_l1(args):
    print(f"L1: crossings and always-green stop lines, no pedestrians "
          f"(bounded sets, slack {args.slack})")
    for layout, base in L1_LAYOUTS:
        map_star = STAR / layout / "map_star.lp"
        tsl_map = T.write_facts(T.project_map(map_star), T.WORK / f"{layout}_tsl_map.lp")
        same_map = T.map_facts(tsl_map) == T.map_facts(EX / base / "map.lp")
        report("L1", layout, f"projected map == {base} map",
               "PASS" if same_map else "FAIL")

        scenario = EX / base / "scenario.lp"
        sfiles = star_files(layout, scenario)
        tfiles = [tsl_map, scenario, T.RULES, T.SHOW]
        pts = T.new_points(map_star)

        h_star = T.shortest_horizon(sfiles, args.imax, args.timeout)
        h_tsl = T.shortest_horizon(tfiles, args.imax, args.timeout)
        if h_star is None or h_tsl is None:
            report("L1", layout, "shortest horizons", "TIMEOUT",
                   f"TSL*={h_star}, TSL={h_tsl}; skipped")
            continue
        report("L1", layout, "shortest horizons", "info",
               f"TSL* {h_star} states, TSL {h_tsl} states")

        star = bounded("L1", layout, "TSL*", sfiles, h_star + args.slack, args)
        tsl = bounded("L1", layout, "TSL", tfiles, h_tsl + args.slack, args)

        if star is not None:
            projected = sorted(set(T.project(t, pts) for t in star.traces), key=len)
            check_all("L1a", layout, f"TSL* -> TSL ({len(projected)} distinct)",
                      projected, lambda t: T.check_in_tsl(t, tsl_map, args.timeout))
        else:
            report("L1a", layout, "TSL* -> TSL", "SKIPPED", "TSL* not solved")
        if tsl is not None:
            targets = sorted(set(T.destutter(t) for t in tsl.traces), key=len)
            extra = 2 * len(pts) * max(1, _vehicles(tsl.traces)) + 2
            check_all("L1b", layout, f"TSL -> TSL* ({len(targets)} distinct)",
                      targets, lambda t: T.follow_in_tslstar(
                          t, sfiles, extra, args.timeout))
        else:
            report("L1b", layout, "TSL -> TSL*", "SKIPPED", "TSL not solved")


def level_l2(args):
    print(f"L2: pedestrians and signals (bounded sets, slack {args.slack})")
    for layout, scenario, configs in L2_LAYOUTS:
        map_star = STAR / layout / "map_star.lp"
        tsl_map = T.write_facts(T.project_map(map_star), T.WORK / f"{layout}_tsl_map.lp")
        pts = T.new_points(map_star)

        # one common bound H for all configurations of the layout
        shortest = []
        for c in configs:
            if c["unsat"]:
                continue
            h = T.shortest_horizon(star_files(layout, scenario, c["extra"]),
                                   args.imax, args.timeout)
            if h is None:
                report("L2", layout, f"shortest horizon [{c['label']}]",
                       "FAIL", f"no scenario within {args.imax} steps or timeout")
            else:
                shortest.append(h)
        if not shortest:
            report("L2", layout, "all configurations", "SKIPPED", "no horizon found")
            continue
        H = max(shortest) + args.slack
        report("L2", layout, "common bound", "info",
               f"H = {H} states (shortest {max(shortest)} + slack {args.slack})")

        behaviours = {}
        for c in configs:
            label, files = c["label"], star_files(layout, scenario, c["extra"])
            if c["unsat"]:
                r = T.telingo(files, models=1, imax=H, timeout=args.timeout)
                outcome = {"UNSAT": "PASS", "SAT": "FAIL"}.get(r.status, r.status)
                report("L2", layout, f"[{label}] no scenario up to H", outcome,
                       f"solver returned {r.status}")
                continue
            r = bounded("L2", layout, f"TSL* [{label}]", files, H, args)
            if r is None:
                continue
            check_events(layout, label, files, H, r.traces, r.capped,
                         c["expect"], args)
            projected = sorted(set(T.project(t, pts) for t in r.traces), key=len)
            behaviours[label] = set(projected)
            check_all("L2", layout, f"[{label}] -> TSL ({len(projected)} distinct)",
                      projected, lambda t: T.check_in_tsl(t, tsl_map, args.timeout))

        for c in configs:
            ref = c["subset_of"]
            if ref is None or c["label"] not in behaviours or ref not in behaviours:
                continue
            mine, theirs = behaviours[c["label"]], behaviours[ref]
            extra = len(mine - theirs)
            report("L2", layout, f"[{c['label']}] subset of [{ref}]",
                   "PASS" if extra == 0 else "FAIL",
                   f"{len(theirs - mine)} of {len(theirs)} behaviours removed"
                   + (f", {extra} added" if extra else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("levels", nargs="*", default=["L0", "L1", "L2"])
    p.add_argument("--timeout", type=int, default=120,
                   help="time limit per solver call in seconds (default 120)")
    p.add_argument("--imax", type=int, default=20,
                   help="maximum horizon when searching the shortest scenario (default 20)")
    p.add_argument("--slack", type=int, default=1,
                   help="states added to the shortest horizon for bounded sets (default 1)")
    p.add_argument("--slacks", type=str, default=None,
                   help="comma-separated slack values, e.g. 0,1; runs L1/L2 once per value")
    p.add_argument("--max-traces", type=int, default=100000,
                   help="maximum scenarios per horizon (default 100000)")
    args = p.parse_args()
    slacks = [int(x) for x in args.slacks.split(",")] if args.slacks else [args.slack]

    levels = [lv.upper() for lv in args.levels]
    if "L0" in levels:
        level_l0(args)
    for sl in slacks:
        args.slack = sl
        CURRENT_SLACK[0] = sl
        if "L1" in levels:
            level_l1(args)
        if "L2" in levels:
            level_l2(args)

    out = T.ROOT / "rq1" / "results" / "rq1_results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2))

    bad = [r for r in rows if r[3] == "FAIL"]
    flagged = [r for r in rows if r[3] in ("SKIPPED", "TIMEOUT", "CAPPED")]
    print(f"\nSummary: {len(bad)} FAIL, {len(flagged)} flagged "
          f"(SKIPPED/TIMEOUT/CAPPED), {len(rows)} rows. Results: {out}")
    for r in bad:
        print(f"  FAIL:    slack {r[5]} {r[0]} {r[1]} {r[2]}: {r[4]}")
    for r in flagged:
        print(f"  FLAGGED: slack {r[5]} {r[0]} {r[1]} {r[2]}: {r[3]} {r[4]}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
