# RQ2: how does solving time grow in TSL\*?

Two parts:

1. **Baseline.** The paper's layouts ex1–ex6, solved with TSL and with TSL\*
   (TSL\* modules loaded, no new facts). The difference should be negligible.
2. **Random extensions.** The paper's layouts ex1, ex2, ex3, ex4 and ex6 are
   extended at random with crossings, pedestrians and signalised junctions,
   and solving time is measured as the number of added entities k grows.

## Setup

In the same environment as RQ1, plus the plotting libraries:
```
pip install telingo matplotlib numpy
```

## Running

```
python rq2/run_rq2.py --quick      # a few minutes: 1 instance per k, k <= 2, 1 repetition
python rq2/run_rq2.py              # full run: 3 instances per k, k <= 4, 3 repetitions
python rq2/plot_rq2.py             # figures and tables from rq2/results/rq2_results.csv
```

Other options: `--parts i` or `--parts ii`, `--sweeps crossings,signals`,
`--layouts ex2,ex6`, `--kmax 3`, `--seeds 5`, `--reps 5`, `--timeout 300`,
`--append` (add to an existing results file instead of overwriting it).
Results are written row by row, so an interrupted run keeps what it has.

The full run makes roughly 2 × (6 × 2 × 10 + 4 sweeps × 5 layouts × 13 instances × 3)
Telingo calls; most take well under a second. If the instances at some k all
time out, larger k for that layout and sweep are recorded as `SKIPPED`.

## Sweeps

| Sweep | Instance at level k | Traffic rules |
|---|---|---|
| `crossings` | k crossings | – |
| `pedestrians` | 2 crossings + k pedestrians | – |
| `signals` | k signalised junctions (at most the number available, at most 3) | TR3 |
| `combined` | k crossings, k pedestrians, min(k, junctions) signals; k ≤ 3 | TR3 |

ex1 has no junction, so it has no `signals` sweep. ex5 is not extended: its
scenario pins the vehicles between the overlap points with constraints.

## Instance generator

`rq2/generate.py` builds an instance from a layout and the counts, with a
seed. It can also be used on its own:
```
python rq2/generate.py ex6 --crossings 2 --pedestrians 1 --signals 1 --seed 3
```

Rules it follows, so that every instance is well-formed and the vehicles'
initial relations stay known:

- A crossing spans every lane of a road, with one crossing point per road.
  On a road where vehicles start, it goes before every existing point (the
  vehicles start behind it); on an exit road, after the fork it leaves.
- A signalised junction puts a stop line at the head of each incoming lane
  of an intersection or fork. Its controller gives green to one incoming
  lane per phase (with an extra all-red phase if there is only one lane).
  Stop lines are placed after crossings, so the order on a lane is stop
  line, crosswalk, junction.
- A pedestrian starts at one end of a random crossing and must reach the
  other end.

Removing the extension from a generated map gives back the original map
exactly (constraint C3 of RQ1); this was checked for all generated
instances.

## Measurements

Per instance and repetition, two Telingo calls:

| Metric | Call | Recorded |
|---|---|---|
| `first` | first scenario (shortest horizon) | time, horizon, atoms, rules, choices, conflicts |
| `enum` | all scenarios of the shortest horizon (up to `--cap`) | time, number of scenarios |

`time` is clingo's own total time, which excludes Python start-up; `wall`
is the wall-clock time of the call.

## Outputs of `plot_rq2.py` (in `rq2/figures/`)

| File | Content |
|---|---|
| `fig_rq2_baseline.pdf` | TSL vs TSL* per layout |
| `fig_rq2_first.pdf` | time to first scenario vs k, one panel per sweep (log scale) |
| `fig_rq2_enum.pdf` | time to enumerate vs k |
| `fig_rq2_models.pdf` | number of shortest scenarios vs k |
| `fig_rq2_per_model.pdf` | enumeration time per scenario vs k |
| `fig_rq2_horizon.pdf` | time to first scenario vs horizon |
| `rq2_baseline.tex`, `rq2_fits.tex` | table rows for the report |
| `rq2_summary.txt` | all numbers as text, including growth factors and successive ratios |

On a logarithmic time axis, exponential growth in k is a straight line and
polynomial growth a flattening curve. The summary reports, per sweep and
layout, the growth factor per added entity of an exponential fit, R² of the
exponential and of a power-law fit, and the successive ratios
t(k+1)/t(k), which stay constant under exponential growth and fall towards
1 under polynomial growth.
