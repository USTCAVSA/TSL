"""RQ2: how does solving time grow in TSL*?

Part (i)  baseline: the paper's layouts ex1-ex6, TSL vs TSL* (TSL* modules
          loaded, no new facts).
Part (ii) sweeps: random TSL* extensions of ex1, ex2, ex3, ex4, ex6:
          crossings    k crossings                      (k = 0..kmax)
          pedestrians  2 crossings + k pedestrians      (k = 0..kmax)
          signals      k signalised junctions, TR3 on   (k = 0..#junctions, at most 3)
          combined     k crossings, k pedestrians, min(k, #junctions)
                       signalised junctions, TR3 on     (k = 0..3)

Two measurements per instance:
  first -- time to the first scenario (Telingo's default: shortest horizon),
           plus the horizon and the grounding size;
  enum  -- time to enumerate all scenarios of the shortest horizon (up to
           --cap), plus their number.
Times are clingo's own "Time" (excludes Python start-up); wall-clock time is
recorded too. Each measurement is repeated --reps times.

Results are appended row by row to rq2/results/rq2_results.csv, so an
interrupted run keeps what it has. Plots: python rq2/plot_rq2.py

Usage:
    python rq2/run_rq2.py                 # everything (about 30-60 min on a laptop)
    python rq2/run_rq2.py --quick         # 1 seed, 1 repetition, k <= 2 (a few minutes)
    python rq2/run_rq2.py --parts i       # baseline only
    python rq2/run_rq2.py --sweeps crossings,pedestrians --layouts ex2,ex6
"""

import argparse
import csv
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "rq1"))
import generate as G  # noqa: E402
import tslrun as T    # noqa: E402

RESULTS = T.ROOT / "rq2" / "results"
INSTANCES = T.ROOT / "rq2" / "instances"

FIELDS = ["part", "layout", "sweep", "k", "seed", "rep", "model", "metric",
          "status", "horizon", "models", "capped", "time", "cpu_time", "wall",
          "choices", "conflicts", "atoms", "rules",
          "crossings", "pedestrians", "signals"]

SWEEPS = {
    # name: k -> (crossings, pedestrians, signals), extra modules
    "crossings":   (lambda k, j: (k, 0, 0), []),
    "pedestrians": (lambda k, j: (2, k, 0), []),
    "signals":     (lambda k, j: (0, 0, k), [T.TR["TR3"]]),
    "combined":    (lambda k, j: (k, k, min(k, j)), [T.TR["TR3"]]),
}


# --------------------------------------------------------------------------
# running Telingo with statistics
# --------------------------------------------------------------------------

STAT = {
    "time": r"^Time\s*:\s*([\d.]+)s",
    "cpu_time": r"^CPU Time\s*:\s*([\d.]+)s",
    "choices": r"^Choices\s*:\s*(\d+)",
    "conflicts": r"^Conflicts\s*:\s*(\d+)",
    "atoms": r"^Atoms\s*:\s*(\d+)",
    "rules": r"^Rules\s*:\s*(\d+)",
}


def run(files, metric, args):
    """One Telingo call. metric 'first': first scenario, printed, to get the
    horizon. metric 'enum': all scenarios at the shortest horizon, quiet."""
    models = 1 if metric == "first" else args.cap
    cmd = [sys.executable, "-m", "telingo", str(models), *map(str, files),
           f"--imax={args.imax}", "--stats"]
    if metric == "enum":
        cmd.append("--quiet=2")
    start = time.time()
    try:
        out = subprocess.run(cmd, capture_output=True, text=True,
                             timeout=args.timeout).stdout
    except subprocess.TimeoutExpired:
        return dict(status="TIMEOUT", wall=round(time.time() - start, 3))
    row = dict(wall=round(time.time() - start, 3), status="ERROR")
    if re.search(r"^UNSATISFIABLE", out, re.M):
        row["status"] = "UNSAT"
    if re.search(r"^SATISFIABLE", out, re.M):
        row["status"] = "SAT"
    for key, pattern in STAT.items():
        m = re.search(pattern, out, re.M)
        row[key] = m.group(1) if m else ""
    m = re.search(r"^Models\s*:\s*(\d+)(\+?)", out, re.M)
    if m:
        row["models"] = m.group(1)
        row["capped"] = int(bool(m.group(2)))
    if metric == "first":
        # number of states of the (last printed) model = horizon
        blocks = out.split("Answer:")
        if len(blocks) > 1:
            row["horizon"] = blocks[-1].count(" State ")
    if not row.get("time"):
        row["time"] = row["wall"]
    return row


# --------------------------------------------------------------------------
# output
# --------------------------------------------------------------------------

class Writer:
    def __init__(self, path, append):
        path.parent.mkdir(parents=True, exist_ok=True)
        new = not (append and path.exists())
        self.f = open(path, "a" if not new else "w", newline="")
        self.w = csv.DictWriter(self.f, fieldnames=FIELDS, extrasaction="ignore")
        if new:
            self.w.writeheader()

    def row(self, **kw):
        self.w.writerow(kw)
        self.f.flush()


def show(kw):
    r = kw
    print(f"  {r['part']:3} {r['layout']:4} {str(r['sweep']):12} k={str(r['k']):>2} "
          f"seed={str(r['seed']):>2} {r['model']:5} {r['metric']:5} {r['status']:7} "
          f"t={r.get('time', '')}s h={r.get('horizon', '')} models={r.get('models', '')}"
          f"{' (capped)' if str(r.get('capped')) == '1' else ''}", flush=True)


# --------------------------------------------------------------------------
# parts
# --------------------------------------------------------------------------

def part_i(args, out):
    print("Part (i): TSL vs TSL* on the paper's layouts")
    for lay in [f"ex{n}" for n in range(1, 7)]:
        if args.layouts and lay not in args.layouts:
            continue
        base = [T.ROOT / "examples" / lay / "map.lp",
                T.ROOT / "examples" / lay / "scenario.lp", T.RULES, T.SHOW]
        models = {"TSL": base, "TSL*": base + T.MODULES + [T.SHOW_STAR]}
        for rep in range(args.reps_baseline):
            for name, files in models.items():
                for metric in ("first", "enum"):
                    kw = dict(part="i", layout=lay, sweep="baseline", k=0, seed=0,
                              rep=rep, model=name, metric=metric,
                              crossings=0, pedestrians=0, signals=0)
                    kw.update(run(files, metric, args))
                    out.row(**kw)
                    if rep == 0:
                        show(kw)


def part_ii(args, out):
    print("Part (ii): random TSL* extensions")
    for sweep in args.sweeps:
        counts, extra = SWEEPS[sweep]
        for lay in G.LAYOUTS:
            if args.layouts and lay not in args.layouts:
                continue
            cap = G.capacity(lay)
            kmax = args.kmax if sweep != "combined" else min(args.kmax, 3)
            if sweep == "signals":
                kmax = min(cap["junctions"], 3)
                if kmax == 0:
                    print(f"  {lay}: no junction to signalise, signals sweep skipped")
                    continue
            stopped = False
            for k in range(0, kmax + 1):
                c, p, s = counts(k, cap["junctions"])
                seeds = [0] if (c, p, s) == (0, 0, 0) else range(args.seeds)
                any_finished = False
                for seed in seeds:
                    base = dict(part="ii", layout=lay, sweep=sweep, k=k, seed=seed,
                                model="TSL*", crossings=c, pedestrians=p, signals=s)
                    if stopped:
                        for metric in ("first", "enum"):
                            out.row(**base, rep=0, metric=metric, status="SKIPPED")
                        continue
                    try:
                        inst = G.generate(lay, c, p, s, seed)
                    except ValueError as e:
                        print(f"  {lay} {sweep} k={k}: {e}")
                        continue
                    d = INSTANCES / lay / f"{sweep}_k{k}_seed{seed}"
                    m, e = G.write(inst, d)
                    files = [m, T.ROOT / "examples" / lay / "scenario.lp", e,
                             T.RULES, *T.MODULES, T.SHOW, T.SHOW_STAR, *extra]
                    for rep in range(args.reps):
                        for metric in ("first", "enum"):
                            kw = dict(base, rep=rep, metric=metric)
                            kw.update(run(files, metric, args))
                            out.row(**kw)
                            if rep == 0:
                                show(kw)
                            if metric == "first" and kw["status"] != "TIMEOUT":
                                any_finished = True
                if not stopped and not any_finished and not (c, p, s) == (0, 0, 0):
                    print(f"  {lay} {sweep}: every instance at k={k} timed out; "
                          f"larger k recorded as SKIPPED")
                    stopped = True


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--parts", default="i,ii")
    p.add_argument("--sweeps", default=",".join(SWEEPS))
    p.add_argument("--layouts", default=None, help="e.g. ex2,ex6")
    p.add_argument("--kmax", type=int, default=4, help="largest k (default 4)")
    p.add_argument("--seeds", type=int, default=3, help="random instances per k (default 3)")
    p.add_argument("--reps", type=int, default=3, help="repetitions per instance (default 3)")
    p.add_argument("--reps-baseline", type=int, default=10,
                   help="repetitions in part (i) (default 10)")
    p.add_argument("--timeout", type=int, default=120, help="seconds per Telingo call")
    p.add_argument("--imax", type=int, default=40, help="maximum horizon (default 40)")
    p.add_argument("--cap", type=int, default=100000,
                   help="maximum scenarios enumerated (default 100000)")
    p.add_argument("--quick", action="store_true",
                   help="1 seed, 1 repetition, k <= 2, 3 baseline repetitions")
    p.add_argument("--append", action="store_true",
                   help="append to an existing results file")
    p.add_argument("--out", default=str(RESULTS / "rq2_results.csv"))
    args = p.parse_args()
    if args.quick:
        args.seeds, args.reps, args.kmax, args.reps_baseline = 1, 1, 2, 3
    args.sweeps = args.sweeps.split(",")
    args.layouts = set(args.layouts.split(",")) if args.layouts else None

    out = Writer(pathlib.Path(args.out), args.append)
    parts = args.parts.split(",")
    if "i" in parts:
        part_i(args, out)
    if "ii" in parts:
        part_ii(args, out)
    print(f"\nResults: {args.out}\nPlots:   python rq2/plot_rq2.py {args.out}")


if __name__ == "__main__":
    main()
