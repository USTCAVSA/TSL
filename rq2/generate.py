"""Random TSL* extensions of the paper's layouts (RQ2).

An instance is a paper layout (map + scenario) plus a random extension:
  - crossings:   marked crosswalks across a whole road; one crossing point
                 per road, two new sidewalks per crossing;
  - pedestrians: each starts at one end of a random crossing and must reach
                 the other end;
  - signals:     a signalised junction puts a stop line on each incoming
                 lane of a junction point (intersection or fork) and adds a
                 controller whose phases give green to one incoming lane at
                 a time (plus an all-red phase if there is only one).

New points are inserted so that the vehicles' initial relations stay known:
  - on a road with vehicles at the start, at the head of each lane's point
    chain, provided every such vehicle is behind the current head (the new
    point's initial relation is then `behind`);
  - on an exit road (its only point is a fork it leaves), at the tail;
  - stop lines go to the head of their incoming lane, after the crossings
    have been placed, so the order is stop line, crosswalk, junction.

Usage (writes rq2/instances/...):
    python rq2/generate.py ex6 --crossings 2 --pedestrians 1 --signals 1 --seed 3
"""

import argparse
import pathlib
import random
import sys

import clingo

ROOT = pathlib.Path(__file__).resolve().parent.parent
EX = ROOT / "examples"
OUT = ROOT / "rq2" / "instances"

# layouts used in RQ2 (ex5 is excluded: its scenario pins the vehicles
# between the overlap points with constraints in `#program always`)
LAYOUTS = ["ex1", "ex2", "ex3", "ex4", "ex6"]


# --------------------------------------------------------------------------
# reading layouts
# --------------------------------------------------------------------------

def parse(atom):
    if "(" not in atom:
        return atom, []
    name, rest = atom.split("(", 1)
    return name, rest[:-1].split(",")


def facts(path, parts):
    ctl = clingo.Control(["--warn=none"])
    ctl.load(str(path))
    ctl.ground([(p, []) for p in parts])
    return [str(a.symbol) for a in ctl.symbolic_atoms if a.is_fact]


class Layout:
    def __init__(self, name):
        self.name = name
        self.map_path = EX / name / "map.lp"
        self.scenario_path = EX / name / "scenario.lp"
        self.map_facts = set(facts(self.map_path, ["base", "always"]))
        scen = facts(self.scenario_path, ["base", "always", "initial"])

        self.roads, self.lane_road, self.points = {}, {}, set()
        self.point_lanes, self.succ, self.lane_succ_fork = {}, {}, set()
        self.left = set()
        for f in self.map_facts:
            n, a = parse(f)
            if n == "has_lane":
                self.roads.setdefault(a[0], []).append(a[1])
                self.lane_road[a[1]] = a[0]
            elif n in ("is_cross", "is_fork", "is_overlap"):
                self.points.add(a[0])
            elif n == "successor" and len(a) == 3:
                self.succ.setdefault(a[2], {})[a[0]] = a[1]
            elif n == "successor" and len(a) == 2:
                self.lane_succ_fork.add((a[0], a[1]))   # (lane, fork) or (fork, lane)
            elif n == "left":
                self.left.add((a[0], a[1]))
        for f in self.map_facts:
            n, a = parse(f)
            if n == "on_lane" and a[0] in self.points:
                self.point_lanes.setdefault(a[1], set()).add(a[0])
        self.forks = {parse(f)[1][0] for f in self.map_facts if parse(f)[0] == "is_fork"}

        self.vehicles, self.vehicle_lanes, self.init_rel = set(), {}, {}
        for f in scen:
            n, a = parse(f)
            if n == "is_vehicle":
                self.vehicles.add(a[0])
        for f in scen:
            n, a = parse(f)
            if n == "on_lane" and a[0] in self.vehicles:
                self.vehicle_lanes.setdefault(a[0], set()).add(a[1])
            elif n == "lonpr":
                self.init_rel[(a[0], a[1])] = a[2]

    def chain(self, lane):
        """Original points of `lane` in travel order, or None if unknown."""
        pts = self.point_lanes.get(lane, set())
        if len(pts) <= 1:
            return list(pts)
        nxt = self.succ.get(lane, {})
        starts = [p for p in pts if p not in nxt.values()]
        if len(starts) != 1:
            return None
        order, p = [], starts[0]
        while p is not None and p not in order:
            order.append(p)
            p = nxt.get(p)
        return order if set(order) == pts else None

    def vehicles_on_road(self, road):
        return {c for c, ls in self.vehicle_lanes.items()
                if any(self.lane_road.get(l) == road for l in ls)}

    def ordered_lanes(self, road):
        """Lanes of `road` in crossing order. The order only affects which
        lane a pedestrian is over first, so a fixed sorted order suffices."""
        return sorted(self.roads[road])


# --------------------------------------------------------------------------
# eligibility
# --------------------------------------------------------------------------

def crossing_sites(L):
    """Roads where a crossing can be placed, with 'head' or 'tail'."""
    sites = []
    for road, lanes in L.roads.items():
        chains = {l: L.chain(l) for l in lanes}
        if any(c is None for c in chains.values()):
            continue
        cars = L.vehicles_on_road(road)
        if cars:
            ok = all(L.init_rel.get((c, ch[0])) == "behind"
                     for c in cars for ch in chains.values() if ch)
            if ok:
                sites.append((road, "head"))
        elif all(len(ch) == 1 and ch[0] in L.forks and (ch[0], l) in L.lane_succ_fork
                 for l, ch in chains.items()):
            sites.append((road, "tail"))        # exit road
    return sorted(sites)


def junction_sites(L):
    """Junction points with their incoming lanes (stop line at the head)."""
    sites = {}
    for lane in L.lane_road:
        ch = L.chain(lane)
        if not ch:
            continue
        head = ch[0]
        incoming = (head in L.forks and (lane, head) in L.lane_succ_fork) or \
                   (head not in L.forks)
        if not incoming:
            continue
        cars = L.vehicles_on_road(L.lane_road[lane])
        if all(L.init_rel.get((c, head)) == "behind" for c in cars):
            sites.setdefault(head, []).append(lane)
    return sorted((j, sorted(ls)) for j, ls in sites.items())


# --------------------------------------------------------------------------
# generation
# --------------------------------------------------------------------------

class Instance:
    def __init__(self, layout):
        self.L = layout
        # lanes with a known point order; others keep their original facts
        self.chains = {l: list(c) for l in layout.lane_road
                       if (c := layout.chain(l)) is not None}
        self.new_facts, self.init, self.final = [], [], []
        self.always = []
        self.n_cross = self.n_peds = self.n_signals = 0
        self.crossings = []          # (crossing, w_start, w_end)

    def _insert(self, lane, point, where):
        if where == "head":
            self.chains[lane].insert(0, point)
        else:
            self.chains[lane].append(point)

    def add_crossing(self, road, where):
        i = self.n_cross = self.n_cross + 1
        k, w1, w2, p = f"k{i}", f"wa{i}", f"wb{i}", f"pk{i}"
        self.new_facts += [f"is_sidewalk({w1})", f"is_sidewalk({w2})",
                           f"is_crossing({k})", f"marked({k})",
                           f"crossing_ends({k},{w1},{w2})", f"xpoint({p},{k},{road})"]
        for idx, lane in enumerate(self.L.ordered_lanes(road), start=1):
            self.new_facts += [f"cell(y{i}_{idx},{k},{lane},{idx})", f"on_lane({p},{lane})"]
            self._insert(lane, p, where)
        for c in self.L.vehicles_on_road(road):
            self.init.append(f"lonpr({c},{p},behind)")
        self.crossings.append((k, w1, w2))

    def add_signal(self, junction, lanes, rng):
        j = self.n_signals = self.n_signals + 1
        ctrl = f"j{j}"
        self.new_facts.append(f"is_controller({ctrl})")
        stops = []
        for idx, lane in enumerate(lanes, start=1):
            s = f"s{j}_{idx}"
            stops.append(s)
            self.new_facts += [f"is_stop({s})", f"stop_of({s},{ctrl})", f"on_lane({s},{lane})"]
            self._insert(lane, s, "head")
            for c in self.L.vehicles_on_road(self.L.lane_road[lane]):
                self.init.append(f"lonpr({c},{s},behind)")
        phases = [f"ph{j}_{i}" for i in range(max(2, len(stops)))]
        for i, ph in enumerate(phases):
            self.new_facts += [f"phase_of({ctrl},{ph})",
                               f"next_phase({ctrl},{ph},{phases[(i + 1) % len(phases)]})"]
            if i < len(stops):
                self.new_facts.append(f"vgo({ctrl},{ph},{stops[i]})")
        self.init.append(f"phase({ctrl},{rng.choice(phases)})")

    def add_pedestrian(self, rng):
        h = f"h{self.n_peds + 1}"
        self.n_peds += 1
        k, w1, w2 = rng.choice(self.crossings)
        start, goal = (w1, w2) if rng.random() < 0.5 else (w2, w1)
        self.always.append(f"is_pedestrian({h})")
        self.init.append(f"ped_at({h},{start})")
        self.final.append(f":- not ped_at({h},{goal}).")

    # ---- output ---------------------------------------------------------
    def map_text(self):
        keep = [f for f in sorted(self.L.map_facts)
                if not (parse(f)[0] == "successor" and len(parse(f)[1]) == 3
                        and parse(f)[1][2] in self.chains)]
        succ = [f"successor({a},{b},{lane})"
                for lane, ch in sorted(self.chains.items())
                for a, b in zip(ch, ch[1:])]
        lines = ["% generated by rq2/generate.py", "#program always."]
        lines += [f"{f}." for f in keep + succ + self.new_facts]
        return "\n".join(lines) + "\n"

    def ext_text(self):
        lines = ["% generated by rq2/generate.py", "#program always."]
        lines += [f"{f}." for f in self.always]
        lines += ["#program initial."] + [f"{f}." for f in self.init]
        lines += ["#program final."] + self.final
        return "\n".join(lines) + "\n"


def generate(layout_name, crossings=0, pedestrians=0, signals=0, seed=0):
    """Build an instance; returns (Instance, achieved counts) or raises
    ValueError if the layout cannot host the requested extension."""
    rng = random.Random(f"{layout_name}-{crossings}-{pedestrians}-{signals}-{seed}")
    L = Layout(layout_name)
    inst = Instance(L)
    sites = crossing_sites(L)
    if crossings and not sites:
        raise ValueError(f"{layout_name}: no road can host a crossing")
    for _ in range(crossings):
        inst.add_crossing(*rng.choice(sites))
    if pedestrians and not inst.crossings:
        raise ValueError("pedestrians need at least one crossing")
    jsites = junction_sites(L)
    if signals > len(jsites):
        raise ValueError(f"{layout_name}: only {len(jsites)} signalisable junctions")
    for junction, lanes in rng.sample(jsites, signals):
        inst.add_signal(junction, lanes, rng)
    for _ in range(pedestrians):
        inst.add_pedestrian(rng)
    return inst


def write(inst, directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "map.lp").write_text(inst.map_text())
    (directory / "ext.lp").write_text(inst.ext_text())
    return directory / "map.lp", directory / "ext.lp"


def capacity(layout_name):
    L = Layout(layout_name)
    return dict(crossing_sites=len(crossing_sites(L)),
                junctions=len(junction_sites(L)))


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("layout", choices=LAYOUTS)
    p.add_argument("--crossings", type=int, default=0)
    p.add_argument("--pedestrians", type=int, default=0)
    p.add_argument("--signals", type=int, default=0)
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    try:
        inst = generate(a.layout, a.crossings, a.pedestrians, a.signals, a.seed)
    except ValueError as e:
        sys.exit(str(e))
    d = OUT / a.layout / f"c{a.crossings}_p{a.pedestrians}_s{a.signals}_seed{a.seed}"
    m, e = write(inst, d)
    print(f"wrote {m.relative_to(ROOT)} and {e.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
