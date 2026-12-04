"""Figures and growth fits for RQ2.

Usage:
    python rq2/plot_rq2.py [rq2/results/rq2_results.csv] [--out rq2/figures]

Writes to --out:
  fig_rq2_baseline.pdf    TSL vs TSL* on the paper's layouts (part i)
  fig_rq2_first.pdf       time to the first scenario vs k, one panel per sweep
  fig_rq2_enum.pdf        time to enumerate all shortest scenarios vs k
  fig_rq2_models.pdf      number of shortest scenarios vs k
  fig_rq2_per_model.pdf   enumeration time per scenario vs k
  fig_rq2_horizon.pdf     time to the first scenario vs horizon
  rq2_baseline.tex        tabular: median times and overhead (part i)
  rq2_fits.tex            tabular: growth fits per sweep and layout
  rq2_summary.txt         the same numbers as plain text

Times are medians over repetitions; in part (ii) the plotted value is the
median over random instances, with the band showing the interquartile
range. All time axes are logarithmic: exponential growth in k appears as a
straight line, polynomial growth as a flattening curve.
"""

import argparse
import collections
import csv
import math
import pathlib
import statistics as st

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np               # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent

# categorical palette (validated: CVD and normal-vision separation pass;
# contrast below 3:1 for four hues, hence distinct markers, a legend and
# the tables written next to the figures)
LAYOUT_STYLE = {
    "ex1": ("#257de0", "o"), "ex2": ("#f47230", "s"), "ex3": ("#00b894", "^"),
    "ex4": ("#f2a600", "D"), "ex6": ("#ee7fac", "v"),
}
MODEL_COLOR = {"TSL": "#257de0", "TSL*": "#f47230"}
SWEEP_TITLE = {
    "crossings": "Crossings: k crossings",
    "pedestrians": "Pedestrians: 2 crossings + k pedestrians",
    "signals": "Signals: k signalised junctions",
    "combined": "Combined: k of each",
}
TEXT = "#333333"
GRID = "#e6e6e6"
FLOOR = 1e-3          # clingo reports 0.000s for trivial runs


def style():
    plt.rcParams.update({
        "font.size": 9, "axes.edgecolor": "#999999", "axes.labelcolor": TEXT,
        "xtick.color": TEXT, "ytick.color": TEXT, "axes.titlesize": 9,
        "axes.titleweight": "bold", "axes.spines.top": False,
        "axes.spines.right": False, "legend.frameon": False,
        "lines.linewidth": 1.5, "lines.markersize": 5,
    })


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


# --------------------------------------------------------------------------
# aggregation
# --------------------------------------------------------------------------

def per_instance(rows, metric, value="time"):
    """median over repetitions -> {(sweep, layout, k, seed): value}"""
    acc = collections.defaultdict(list)
    status = collections.defaultdict(set)
    for r in rows:
        if r["part"] != "ii" or r["metric"] != metric:
            continue
        key = (r["sweep"], r["layout"], int(r["k"]), int(r["seed"]))
        status[key].add(r["status"])
        v = fnum(r.get(value))
        if r["status"] == "SAT" and v is not None:
            acc[key].append(v)
    out = {k: st.median(v) for k, v in acc.items() if v}
    timeouts = {k for k, s in status.items() if "TIMEOUT" in s and k not in out}
    return out, timeouts


def per_k(inst):
    """{(sweep, layout): {k: (median, q1, q3, n)}} over instances"""
    groups = collections.defaultdict(lambda: collections.defaultdict(list))
    for (sweep, lay, k, _seed), v in inst.items():
        groups[(sweep, lay)][k].append(v)
    out = {}
    for key, ks in groups.items():
        out[key] = {}
        for k, vs in sorted(ks.items()):
            q1, q3 = (np.percentile(vs, 25), np.percentile(vs, 75)) if len(vs) > 1 else (vs[0], vs[0])
            out[key][k] = (st.median(vs), q1, q3, len(vs))
    return out


def fit(points):
    """points: [(k, value)]. Returns growth factor per added entity of the
    exponential model log v = a + b k, its R^2, the exponent c of the power
    model log v = a + c log(k+1) and its R^2; None if too few points."""
    pts = [(k, max(v, FLOOR)) for k, v in points if v is not None]
    if len({k for k, _ in pts}) < 3:
        return None
    x = np.array([k for k, _ in pts], float)
    y = np.log(np.array([v for _, v in pts]))

    def r2(xx):
        A = np.vstack([np.ones_like(xx), xx]).T
        coef, *_ = np.linalg.lstsq(A, y, rcond=None)
        res = y - A @ coef
        tot = ((y - y.mean()) ** 2).sum()
        return coef, (1 - (res ** 2).sum() / tot) if tot > 0 else 1.0

    (a, b), r2_exp = r2(x)
    (_, c), r2_pow = r2(np.log(x + 1))
    return dict(growth=math.exp(b), r2_exp=r2_exp, power=c, r2_pow=r2_pow, n=len(pts))


# --------------------------------------------------------------------------
# figures
# --------------------------------------------------------------------------

def sweep_figure(data, timeouts, sweeps, ylabel, path, timeout_line=None):
    sweeps = [s for s in sweeps if any(k[0] == s for k in data)]
    if not sweeps:
        return
    ncols = 2 if len(sweeps) > 1 else 1
    nrows = math.ceil(len(sweeps) / ncols)
    fig, axes = plt.subplots(nrows, ncols, figsize=(3.5 * ncols, 2.6 * nrows),
                             sharey=True, squeeze=False)
    flat = axes.flatten()
    for ax in flat[len(sweeps):]:
        ax.set_visible(False)
    for ax, sweep in zip(flat, sweeps):
        for lay, (color, marker) in LAYOUT_STYLE.items():
            series = data.get((sweep, lay))
            if not series:
                continue
            ks = sorted(series)
            med = [max(series[k][0], FLOOR) for k in ks]
            q1 = [max(series[k][1], FLOOR) for k in ks]
            q3 = [max(series[k][2], FLOOR) for k in ks]
            ax.fill_between(ks, q1, q3, color=color, alpha=0.15, linewidth=0)
            ax.plot(ks, med, color=color, marker=marker, label=lay,
                    markeredgecolor="white", markeredgewidth=0.8)
            tk = sorted({k for (s, l, k, _seed) in timeouts if s == sweep and l == lay})
            if tk and timeout_line:
                ax.scatter(tk, [timeout_line] * len(tk), marker="x", color=color, zorder=3)
        if timeout_line:
            ax.axhline(timeout_line, color="#999999", linewidth=0.8, linestyle="--")
        ax.set_yscale("log")
        ax.set_title(SWEEP_TITLE.get(sweep, sweep), loc="left")
        ax.set_xlabel("k (entities added)")
        ax.grid(True, which="major", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(integer=True))
    for row in axes:
        row[0].set_ylabel(ylabel)
    handles, labels = flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=len(labels),
               bbox_to_anchor=(0.5, 1.03))
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def baseline_figure(rows, path):
    acc = collections.defaultdict(list)
    for r in rows:
        if r["part"] == "i" and r["status"] == "SAT" and fnum(r["time"]) is not None:
            acc[(r["metric"], r["layout"], r["model"])].append(float(r["time"]))
    layouts = sorted({k[1] for k in acc})
    if not layouts:
        return {}
    med = {k: st.median(v) for k, v in acc.items()}
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6), squeeze=False)
    width = 0.38
    for ax, metric, title in zip(axes[0], ("first", "enum"),
                                 ("Time to first scenario", "Time to enumerate all shortest scenarios")):
        x = np.arange(len(layouts))
        for i, model in enumerate(("TSL", "TSL*")):
            vals = [med.get((metric, lay, model), 0) for lay in layouts]
            ax.bar(x + (i - 0.5) * width, vals, width * 0.92, color=MODEL_COLOR[model],
                   label=model, edgecolor="white", linewidth=0.8)
        ax.set_xticks(x, layouts)
        ax.set_title(title, loc="left")
        ax.set_ylabel("median time [s]")
        ax.grid(True, axis="y", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
    axes[0][0].legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return acc


def horizon_figure(rows, path):
    acc = collections.defaultdict(list)
    hor = {}
    for r in rows:
        if r["part"] == "ii" and r["metric"] == "first" and r["status"] == "SAT":
            key = (r["layout"], r["sweep"], r["k"], r["seed"])
            if fnum(r["time"]) is not None and fnum(r["horizon"]) is not None:
                acc[key].append(float(r["time"]))
                hor[key] = int(float(r["horizon"]))
    if not acc:
        return
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    for lay, (color, marker) in LAYOUT_STYLE.items():
        pts = [(hor[k], max(st.median(v), FLOOR)) for k, v in acc.items() if k[0] == lay]
        if pts:
            xs, ys = zip(*pts)
            ax.scatter(xs, ys, color=color, marker=marker, s=22, label=lay,
                       edgecolors="white", linewidths=0.6)
    ax.set_yscale("log")
    ax.set_xlabel("horizon of the shortest scenario (states)")
    ax.set_ylabel("time to first scenario [s]")
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", ncol=2)
    fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv", nargs="?", default=str(ROOT / "rq2" / "results" / "rq2_results.csv"))
    p.add_argument("--out", default=str(ROOT / "rq2" / "figures"))
    p.add_argument("--timeout", type=float, default=120,
                   help="timeout used in the run, drawn as a dashed line")
    a = p.parse_args()
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rows = load(a.csv)
    style()
    sweeps = [s for s in SWEEP_TITLE if any(r["sweep"] == s for r in rows)]
    lines = []

    # ---- part (i)
    acc = baseline_figure(rows, out / "fig_rq2_baseline.pdf")
    tex = []
    if acc:
        lines.append("Part (i): median time [s], TSL vs TSL* (overhead)")
        for lay in sorted({k[1] for k in acc}):
            cells = []
            for metric in ("first", "enum"):
                t = st.median(acc.get((metric, lay, "TSL"), [float("nan")]))
                s = st.median(acc.get((metric, lay, "TSL*"), [float("nan")]))
                ov = (s - t) / t * 100 if t else float("nan")
                cells.append((t, s, ov))
                lines.append(f"  {lay} {metric:5}: TSL {t:.3f}  TSL* {s:.3f}  ({ov:+.1f}%)")
            tex.append(f"{lay} & " + " & ".join(f"{t:.3f} & {s:.3f} & {ov:+.0f}\\%"
                                               for t, s, ov in cells) + r" \\")
        header = (r"\begin{tabular}{@{}l rrr rrr@{}}" "\n" r"\toprule" "\n"
                  r" & \multicolumn{3}{c}{first scenario [s]} & "
                  r"\multicolumn{3}{c}{all shortest scenarios [s]}\\" "\n"
                  r"\cmidrule(lr){2-4}\cmidrule(l){5-7}" "\n"
                  r"Layout & TSL & TSL$^{\ast}$ & overhead & TSL & TSL$^{\ast}$ & overhead\\"
                  "\n" r"\midrule")
        footer = r"\bottomrule" "\n" r"\end{tabular}"
        (out / "rq2_baseline.tex").write_text("\n".join([header, *tex, footer]) + "\n")

    # ---- part (ii)
    first, first_to = per_instance(rows, "first")
    enum, enum_to = per_instance(rows, "enum")
    nmod, _ = per_instance(rows, "enum", value="models")
    per_model = {k: enum[k] / nmod[k] for k in enum if nmod.get(k)}
    sweep_figure(per_k(first), first_to, sweeps, "time to first scenario [s]",
                 out / "fig_rq2_first.pdf", a.timeout)
    sweep_figure(per_k(enum), enum_to, sweeps, "time to enumerate [s]",
                 out / "fig_rq2_enum.pdf", a.timeout)
    sweep_figure(per_k(nmod), set(), sweeps, "number of shortest scenarios",
                 out / "fig_rq2_models.pdf")
    sweep_figure(per_k(per_model), set(), sweeps, "time per scenario [s]",
                 out / "fig_rq2_per_model.pdf")
    horizon_figure(rows, out / "fig_rq2_horizon.pdf")

    # ---- growth fits
    tex = []
    lines.append("\nPart (ii): growth fits over k (factor per added entity; R^2 exp vs power)")
    for sweep in sweeps:
        for lay in LAYOUT_STYLE:
            cells, txt = [], []
            for name, data in (("first", first), ("enum", enum), ("models", nmod)):
                pts = [(k, v) for (s, l, k, _seed), v in data.items() if s == sweep and l == lay]
                f = fit(pts)
                if f is None:
                    cells.append("-- & --")
                    continue
                better = "exp" if f["r2_exp"] > f["r2_pow"] else "pow"
                cells.append(f"{f['growth']:.2f} & {f['r2_exp']:.2f}/{f['r2_pow']:.2f}")
                txt.append(f"{name}: x{f['growth']:.2f} per entity, "
                           f"R2 exp {f['r2_exp']:.2f} / pow {f['r2_pow']:.2f} ({better}), n={f['n']}")
            # successive ratios of the median over instances: under
            # exponential growth they stay roughly constant (> 1); under
            # polynomial growth they fall towards 1 as k grows
            meds = per_k({kk: v for kk, v in first.items() if kk[0] == sweep and kk[1] == lay})
            series = meds.get((sweep, lay), {})
            ks = sorted(series)
            ratios = [max(series[b][0], FLOOR) / max(series[a][0], FLOOR)
                      for a, b in zip(ks, ks[1:])]
            if ratios:
                txt.append("first ratios t(k+1)/t(k): " + ", ".join(f"{r:.2f}" for r in ratios))
            if txt:
                tex.append(f"{sweep} & {lay} & " + " & ".join(cells) + r" \\")
                lines.append(f"  {sweep:11} {lay}: " + "; ".join(txt))
    header = (r"\begin{tabular}{@{}l l rr rr rr@{}}" "\n" r"\toprule" "\n"
              r" & & \multicolumn{2}{c}{first scenario} & \multicolumn{2}{c}{enumeration} & "
              r"\multicolumn{2}{c}{number of scenarios}\\" "\n"
              r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(l){7-8}" "\n"
              r"Sweep & Layout & $e^{b}$ & $R^2$ exp/pow & $e^{b}$ & $R^2$ exp/pow & "
              r"$e^{b}$ & $R^2$ exp/pow\\" "\n" r"\midrule")
    footer = r"\bottomrule" "\n" r"\end{tabular}"
    (out / "rq2_fits.tex").write_text("\n".join([header, *tex, footer]) + "\n")

    to = sorted({(s, l, k) for (s, l, k, _seed) in first_to | enum_to})
    if to:
        lines.append("\nTimeouts (sweep, layout, k): " + ", ".join(f"{s}/{l}/k={k}" for s, l, k in to))
    (out / "rq2_summary.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nFigures and tables written to {out}")


if __name__ == "__main__":
    main()
