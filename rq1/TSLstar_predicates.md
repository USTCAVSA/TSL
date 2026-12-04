# TSL\* predicate specification

This document fixes the ASP vocabulary for TSL\* before any encoding is
written. It follows the formal definition (RQ1 section, version 2, with
decisions D1–D5) and the conventions of the existing TSL encoding
(`asp/rules.lp`).

## 0. Conventions

- Names are `snake_case`; type predicates start with `is_`, as in TSL.
- As in TSL, `on_lane(P,L)` places a **point** on a lane, and
  `successor(P1,P2,L)` orders points along lane `L` in the direction of travel.
- Each predicate belongs to exactly one place:

| Place | Written by | Contents |
|---|---|---|
| `map.lp` | map author or converter (RQ3) | static facts about the road network |
| `scenario.lp` (replaces `car.lp`) | scenario author | agents, initial scene, goals |
| `asp/rules.lp` | unchanged (C1) | TSL |
| `asp/tslstar/*.lp` | new modules | TSL\* rules |
| `asp/show.lp`, `asp/horizon.lp` | existing, extended | output and repeated-state pruning |

- **Static** predicates hold at every step (`#program always`). **Dynamic**
  predicates change between steps. **Derived** predicates are computed by the
  modules and are never written by hand.

## 1. Existing vocabulary (reused unchanged)

| Predicate | Meaning |
|---|---|
| `is_road(R)`, `is_lane(L)`, `has_lane(R,L)`, `left(L1,L2)` | roads and lanes |
| `is_cross(P)`, `is_fork(P)`, `is_overlap(P)`, `overlap(P1,P2)` | original point types |
| `on_lane(P,L)` / `on_lane(C,L)` | point on a lane / vehicle on a lane (dynamic for vehicles) |
| `successor(P1,P2,L)` | point order on a lane |
| `successor(A,B)` | lane–fork connections |
| `is_vehicle(C)` | vehicles |
| `lonr(C1,C2,D)`, `lonpr(C,P,D)`, `lonro(C1,C2,D)` | longitudinal relations, `D ∈ {ahead, cover, behind}` |
| `is_point(P)` | derived: all point types |

## 2. Map: new static facts

### 2.1 Sidewalks

| Predicate | Arguments | Meaning |
|---|---|---|
| `is_sidewalk(W)` | sidewalk | `W` is a sidewalk |
| `sidewalk_link(W1,W2)` | sidewalks | a pedestrian can walk directly between `W1` and `W2`; one direction suffices (symmetry is derived) |

### 2.2 Crossings (D1)

| Predicate | Arguments | Meaning |
|---|---|---|
| `is_crossing(K)` | crossing | `K` is a crossing |
| `marked(K)` / `unmarked(K)` | crossing | marked crosswalk, or unmarked crossing (jaywalking place); exactly one holds |
| `crossing_ends(K,W1,W2)` | crossing, sidewalks | `K` runs from `W1` (next to cell 1) to `W2` (next to the last cell); `W1 ≠ W2` |
| `cell(X,K,L,I)` | cell, crossing, lane, index | `X` is the `I`-th cell of `K` (`I = 1..m`, contiguous), lying over lane `L` |
| `xpoint(P,K,R)` | point, crossing, road | `P` is the crossing point of `K` on road `R` (D2: one per road crossed) |

For every `xpoint(P,K,R)`, the map also contains:
- `on_lane(P,L)` for **every** lane `L` of `R` that `K` crosses;
- `successor` facts inserting `P` into the point chain of each of those lanes (C3).

### 2.3 Signal controllers

| Predicate | Arguments | Meaning |
|---|---|---|
| `is_controller(J)` | controller | `J` is a signal controller |
| `is_stop(P)` | point | `P` is a stop point (stop line) |
| `stop_of(P,J)` | point, controller | stop point `P` is controlled by `J`; each stop point has exactly one controller |
| `ped_signal(K,J)` | crossing, controller | marked crossing `K` has a pedestrian signal controlled by `J` |
| `phase_of(J,Ph)` | controller, phase | `Ph` is a phase of `J` (phase names are local to `J`) |
| `next_phase(J,Ph1,Ph2)` | controller, phases | `Ph2` follows `Ph1`; each phase has exactly one successor (cyclic) |
| `vgo(J,Ph,P)` | controller, phase, stop point | in phase `Ph`, the vehicle signal at `P` shows go (absent: stop) |
| `pgo(J,Ph,K)` | controller, phase, crossing | in phase `Ph`, the pedestrian signal of `K` shows go (absent: stop) |

For every stop point, the map also contains `on_lane(P,L)` for each lane it
governs (all on one road) and `successor` facts placing it **before** the
crossing points it protects. If lanes of one road have different signals
(e.g. a left-turn arrow), each signal group gets its own stop point.

## 3. Derived static predicates (module `entities.lp`)

| Predicate | Definition |
|---|---|
| `is_xpoint(P)` | `P` occurs in some `xpoint(P,_,_)` |
| `is_point(P)` | additionally holds for `is_xpoint(P)` and `is_stop(P)`; this is how new points become ordinary TSL points (C3). It is the only new rule that derives an original predicate, and it has no instances when the map has no new points |
| `is_cell(X)` | `X` occurs in some `cell(X,_,_,_)` |
| `is_zone(Z)` | `is_sidewalk(Z)` or `is_cell(Z)` |
| `cell_lane(X,L)` | the lane under cell `X` |
| `cell_point(X,P)` | the crossing point of `X`: `cell(X,K,L,_)`, `xpoint(P,K,R)`, `has_lane(R,L)` |
| `last_cell(K,I)` | the highest index of a cell of `K` |
| `zone_adj(Z1,Z2)` | symmetric adjacency: linked sidewalks; consecutive cells of one crossing; `W1` and cell 1, and `W2` and the last cell, from `crossing_ends` |

## 4. Scenario: new facts

| Predicate | Program part | Meaning |
|---|---|---|
| `is_pedestrian(H)` | `always` | `H` is a pedestrian |
| `ped_at(H,Z)` | `initial` | initial zone of `H` (exactly one) |
| `phase(J,Ph)` | `initial` | initial phase of `J` (exactly one) |
| `lonpr(C,P,D)` | `initial` | as in TSL, but now **also required for crossing and stop points** on the vehicle's road; the TSL choice rule for `lonpr` is in `#program dynamic`, so step 0 must be given |
| goals | `final` | as in TSL, plus pedestrian goals such as "`h1` ends on `w2`" |

## 5. New dynamic predicates

| Predicate | Module | Rule |
|---|---|---|
| `ped_at(H,Z)` | `pedestrians.lp` | **PP1:** at every step after 0, each pedestrian is in exactly one zone, which is either its previous zone or adjacent to it (`zone_adj`). One zone change per step at most (D4). |
| `phase(J,Ph)` | `signals.lp` | **SP1:** at every step after 0, each controller is in exactly one phase, which is either its previous phase or the `next_phase` of it. |

Vehicles keep the TSL rule of at most one longitudinal change per step; this
now also counts changes relative to crossing and stop points (D4).

## 6. Derived dynamic predicates (module `events.lp`)

"Previous" means the previous step (Telingo's `'` operator); these atoms are
only defined at steps after 0, except `conflict`, which is defined at every
step.

| Predicate | Holds at step *t* iff |
|---|---|
| `conflict(C,H,X)` | at *t*: `ped_at(H,X)`, `cell_lane(X,L)`, `on_lane(C,L)`, `cell_point(X,P)`, `lonpr(C,P,cover)` |
| `near_conflict(C,H,X)` | no `conflict(C,H,X)` at *t* or *t*−1, and either (vehicle part of the conflict at *t*−1 and `ped_at(H,X)` at *t*) or (`ped_at(H,X)` at *t*−1 and vehicle part at *t*). "Vehicle part" means `on_lane(C,L)` and `lonpr(C,P,cover)` for the lane and point of `X` |
| `red_run(C,P)` | `stop_of(P,J)`; previous: `lonpr(C,P,behind)`, `on_lane(C,L)` with `on_lane(P,L)`, and `phase(J,Ph)` without `vgo(J,Ph,P)`; now: `lonpr(C,P,cover)` (D3) |
| `ped_red(H,K)` | `ped_signal(K,J)`; previous: `ped_at(H,W)` with `is_sidewalk(W)`, and `phase(J,Ph)` without `pgo(J,Ph,K)`; now: `ped_at(H,X)` for an end cell `X` of `K` (D3) |
| `jaywalk(H,K)` | now: `ped_at(H,X)` with `cell(X,K,_,_)` and `unmarked(K)` |
| `had_conflict`, `had_near_conflict` | the corresponding event occurred at this step or any earlier step (carried forward) |

The lane condition in `red_run` matters: a vehicle is related to every point
on its road, so without it, a car going straight past a left-turn stop line
on red would count as running the light.

## 7. Rule modules

| Module | Contents | Formal counterpart |
|---|---|---|
| `tslstar/entities.lp` | section 3 | Def. "Extended Road Network" |
| `tslstar/pedestrians.lp` | PP1, uniqueness of `ped_at` | PP1 |
| `tslstar/signals.lp` | SP1, uniqueness of `phase` | SP1 |
| `tslstar/events.lp` | section 6 | Def. "Conflict and Near Conflict", violations |
| `tslstar/tr3.lp` | constraint: no `red_run` | TR3 |
| `tslstar/tr4.lp` | constraint: no `ped_red` | TR4 |
| `tslstar/tr5.lp` | constraint: no `jaywalk` | TR5 |
| `goals/conflict.lp` | final: `had_conflict` required | conflict search |
| `goals/near_conflict.lp` | final: `had_near_conflict` required | near-conflict search |
| `goals/safe.lp` | no `conflict` at any step | conflict-free scenarios (D5) |

The traffic rules are each one constraint over a violation atom, so they can
be switched on or off by including the file or not. With all of them
included, the violation atoms simply never hold.

Typical run (command line):
`telingo 0 map.lp scenario.lp rules.lp tslstar/entities.lp tslstar/pedestrians.lp tslstar/signals.lp tslstar/events.lp [tslstar/tr3.lp …] [goals/conflict.lp] show.lp`

## 8. Changes to existing auxiliary files

| File | Change | Why |
|---|---|---|
| `horizon.lp` | add `ped_at` and `phase` to `seen/2` | otherwise steps where only a pedestrian moves or a light changes count as repeated states and are pruned |
| `show_tslstar.lp` (new file; `show.lp` unchanged) | show `ped_at/2`, `phase/2`, `conflict/3`, `near_conflict/3`, `red_run/2`, `ped_red/2`, `jaywalk/2` | output |
| `main.py` | `solve()` takes a list of extra modules and an option to print models (**not needed**; RQ1 uses `rq1/tslrun.py`) | batch experiments (RQ2) |

`rules.lp` is not changed (C1). Changes to `horizon.lp` have no effect when
there are no pedestrians or controllers, which L0 confirms.

## 9. Well-formedness checks (for a map/scenario checker)

Map:
1. Each crossing is either marked or unmarked, has `crossing_ends` with two
   different sidewalks, and has cells numbered `1..m` without gaps.
2. Each cell's lane belongs to a road that has an `xpoint` of that crossing,
   and each `xpoint` is `on_lane` for exactly the lanes of its road crossed
   by the crossing.
3. Every crossing point and stop point appears in the `successor` chain of
   each lane it is on.
4. Every stop point has one controller, lies on lanes of one road, and comes
   before the crossing points it protects.
5. `ped_signal` only refers to marked crossings; `vgo` and `pgo` only refer
   to the controller's own stop points and crossings.
6. Each phase has exactly one `next_phase`.

Scenario:
7. Each pedestrian has exactly one initial zone; each controller has exactly
   one initial phase.
8. Each vehicle has an initial `lonpr` for every point on its road, including
   crossing and stop points.

## 10. Formal definition ↔ predicates

| Formal | ASP |
|---|---|
| sidewalks $\mathbb{W}$, sidewalk connections | `is_sidewalk`, `sidewalk_link` |
| crossings $\mathbb{K}^{\mathsf{M}}\uplus\mathbb{K}^{\mathsf{U}}$ | `is_crossing`, `marked`, `unmarked`, `crossing_ends` |
| cells $x^k_i$, lane under a cell | `cell(X,K,L,I)`, `cell_lane` |
| crossing points $p^k_{\mathcal{R}}$, $p(x)$ | `xpoint(P,K,R)`, `cell_point(X,P)` |
| controllers, stop points, pedestrian signals | `is_controller`, `is_stop`, `stop_of`, `ped_signal` |
| phases and their order | `phase_of`, `next_phase`, `vgo`, `pgo` |
| $\mathbb{P}^{\ast}$ | `is_point` (extended) |
| pedestrians $\mathbb{H}$ | `is_pedestrian` |
| zones $\mathbb{V}$, adjacency | `is_zone`, `zone_adj` |
| $\mathscr{Z}$ | `ped_at(H,Z)` |
| $\mathscr{G}$ | `phase(J,Ph)` |
| PP1, SP1 | `pedestrians.lp`, `signals.lp` |
| TR3, TR4, TR5 | `red_run` + `tr3.lp`, `ped_red` + `tr4.lp`, `jaywalk` + `tr5.lp` |
| conflict, near conflict | `conflict/3`, `near_conflict/3` |
| projection $\pi$ | drop all predicates from sections 2–6 and `lonpr` atoms for new points |

## 11. Checker mode and trace-following mode (RQ1)

Both modes compare a solver run with a given **trace**: a sequence of
projected states (vehicle lanes, `lonr`, `lonro`, and `lonpr` for original
points), with consecutive repeated states removed. A trace is passed as
generated facts:

| Predicate | Meaning |
|---|---|
| `exp(K,A)` | atom `A` holds in state `K` of the trace |
| `last(N)` | `N` is the index of the last state |

`check/common.lp` defines `holds(A)` for every atom of the projected
vocabulary that holds at the current step, restricted to points for which
`tracked(P)` holds.

**Checker mode** (`check/checker.lp`): is a trace a valid TSL scenario?
- Input: the TSL map, `rules.lp`, the trace, and the trace's first state as
  initial facts (`on_lane`, `lonr`, `lonpr`, `lonro`, `is_vehicle`).
- A step counter `at(T)` numbers the steps; at every step, `holds` must equal
  the expected state `exp(T,·)` exactly; the last step must be `N`.
- `tracked(P)` holds for every TSL point.
- Run with `--imax = N+1`. Satisfiable iff the trace is valid.

**Trace-following mode** (`check/follow.lp`): can TSL\* reproduce a TSL
trace?
- Input: the TSL\* map and scenario files, `rules.lp`, the TSL\* modules, and
  the trace.
- A position `pos(K)` in the trace starts at 0; at each step a choice
  `advance` decides whether it moves to `K+1`. At every step, `holds` must
  equal `exp(K,·)` for the current position, so a step that does not advance
  may only change TSL\* atoms (pedestrians, phases, relations to new
  points). At the last step, the position must be `N`.
- `tracked(P)` holds for TSL points other than crossing and stop points.
- Run with `--imax = N + 1 + extra`, where `extra` bounds the inserted steps
  (2 per vehicle per new point, plus 2). Satisfiable iff the trace can be
  reproduced within that bound.

**Projection of maps.** The TSL map for a TSL\* map is obtained by dropping
all facts of section 2, the `on_lane` facts of new points, and the
`successor` facts involving new points, and reconnecting each lane's
successor chain around the removed points.

## 12. Example layouts

All layouts run on a laptop.

| Layout | Description | Tests |
|---|---|---|
| ex1x, ex2x | paper examples 1 and 2 with crossings and always-green stop lines | inserting new points (C3), L1 |
| ex7 | two-lane road, marked crosswalk, one car, one pedestrian | conflicts, near conflicts, safe scenarios |
| ex8 | paper example 2 with a four-phase controller | SP1, TR3 |
| ex10 | one-lane road, signalised crosswalk | TR3, TR4, conflicts despite compliance |
| ex11 | one-lane road, unmarked crossing | TR5 |
