"""Run the models once and write the results the project site reads (results/*.csv).

The site build (site/build.py) never runs the models: it only reads these committed files.
Re-run this after changing the model, then commit the CSVs.

    python results/export.py            # all results (several minutes)
    python results/export.py sprint     # only some: bush, sprint, network, runners, pace, skill
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "figures"))

import routechoice as rc  # noqa: E402
from routechoice.report import n_points, run_searches  # noqa: E402
from routechoice.search import path_cost  # noqa: E402
from routechoice.sprint import Sprint  # noqa: E402

OUT = ROOT / "results"


def write(name, header, rows):
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([round(v, 4) if isinstance(v, float) else v for v in r])
    print("wrote", OUT / f"{name}.csv", f"({len(rows)} rows)")


def bush():
    """Section 4-7: four searches on the 1.4 km Golden Plains leg."""
    from _common import setup
    T, start, goal = setup()
    times = rc.build_move_costs(T.elevation, T.X, T.Y)
    res = run_searches(T, start, goal, times)
    n0 = n_points(res["Dijkstra"]["explored"])
    rows = [("Bush leg (1.4 km, Golden Plains)", name, n_points(r["explored"]), "points",
             n_points(r["explored"]) / n0, r["cost"] * 60) for name, r in res.items()]
    return rows


def sprint_searches():
    """Sprint leg 8 to 9: searched area on the map only, and allowed off the map (1 m points,
    16 directions), plus area searched over time."""
    from sprint_branching import areas, padded
    sp0 = Sprint(cell=1.0, reach=2)
    best0, dS0, _, sets0 = areas(sp0, sp0.node("8"), sp0.node("9"))
    sp, p, s, g = padded(500)
    best, dS, _, sets = areas(sp, s, g)
    rows = []
    for case, st, b in (("Sprint leg, map only", sets0, best0), ("Sprint leg, allowed off the map", sets, best)):
        n0 = int(np.logical_or.reduce(st["Dijkstra"]).sum())
        for name, masks in st.items():
            n = int(np.logical_or.reduce(masks).sum())
            rows.append((case, name, n, "m2", n / n0, float(b)))
    open_m2 = float((~sp0.blocked).sum())
    t = np.arange(0, int(best) + 1)
    over_time = [(int(x), float((dS0 <= x).sum()), float((dS <= x).sum())) for x in t]
    return rows, over_time, best, open_m2


def sprint_routes():
    """The eight drawn routes, and every sensible route up to 3:00 through the network of branches."""
    from sprint import ROUTES
    from sprint_branching import all_combinations, network, network_search
    sp = Sprint()
    named = []
    for name, via, _ in ROUTES:
        nodes, secs = sp.route("8", "9", via=via)
        named.append((name, float(secs[-1]), sp.length_m(nodes)))
    N, edges = network(sp)
    combos = all_combinations(edges)
    seen = {}
    for both in (False, True):
        s_, _ = network_search(N, edges, both)
        seen["Bi-directional" if both else "Dijkstra"] = (len(s_[0] | s_[1]), len(s_[0]), len(s_[1]))
    ways_in = len({u for u, v, *_ in edges if v == 1})
    net = dict(junctions=len(N) - 2, splits=len({e[0] for e in edges if sum(f[0] == e[0] for f in edges) > 1}),
               segments=len(edges), routes=len(combos), ways_in=ways_in,
               dijkstra_segments=seen["Dijkstra"][0], bi_segments=seen["Bi-directional"][0])
    return named, [float(t) for t, _ in combos], net


def runners():
    """Each runner's fastest route on the long leg, and each runner's time on each route."""
    from _common import load_long_leg
    from runner import RUNNERS, profile
    T, M, s, g = load_long_leg()
    costs, paths = {}, {}
    for st, name, _ in RUNNERS:
        costs[name] = rc.build_move_costs(T.elevation, T.X, T.Y, f_vectorised=rc.make_f(steep_slope=st))
        paths[name], _ = rc.dijkstra_directional(s, g, costs[name])
    rows = []
    for _, runner, _ in RUNNERS:
        for _, route, _ in RUNNERS:
            rows.append((runner, route, path_cost(paths[route], costs[runner]) * 60, profile(T, paths[route])[2]))
    return rows


def pace():
    g = np.round(np.arange(-0.5, 0.5001, 0.01), 2)
    from runner import RUNNERS
    return [(float(x) * 100, name, float(rc.P_0 * rc.make_f(steep_slope=st)(np.array([x]))[0]))
            for st, name, _ in RUNNERS for x in g]


def skill():
    """Expected time by navigation skill (both risks): the best route with risk, and the fastest risk-free route."""
    from _common import FLOOR_SCALE, load_long_leg
    from risk import costs_at
    T, M, s, g = load_long_leg()
    rows = []
    for sk in (0.3, 0.5, 1.0, 1.5, 2.0):
        c = costs_at(T, g, sk)
        p0, _ = rc.dijkstra_directional(s, g, c["risk-free"])
        p, _ = rc.dijkstra_directional(s, g, c["both risks"])
        free, risk = path_cost(p, c["risk-free"]), path_cost(p, c["both risks"])
        floor = risk - free                                     # the best route carries the least risk
        exp_best = free + FLOOR_SCALE * floor
        free0, risk0 = path_cost(p0, c["risk-free"]), path_cost(p0, c["both risks"])
        exp_fast = free0 + FLOOR_SCALE * floor + (risk0 - free0 - floor)
        rows.append((sk, "Best route with risk", exp_best * 60, free * 60))
        rows.append((sk, "Fastest risk-free route", exp_fast * 60, free0 * 60))
        print(f"  skill {sk}: best {exp_best:.2f} ({free:.2f}), fastest {exp_fast:.2f}")
    return rows


def main(parts):
    OUT.mkdir(exist_ok=True)
    head = {}
    if "bush" in parts or "sprint" in parts:
        rows = []
        if "bush" in parts:
            rows += bush()
        if "sprint" in parts:
            srows, over_time, best, open_m2 = sprint_searches()
            rows += srows
            write("sprint_area_over_time", ["seconds", "map_only_m2", "off_map_m2"], over_time)
            head.update(sprint_fastest_1m_s=best, sprint_open_m2=open_m2)
        if "bush" in parts and "sprint" in parts:
            write("search_comparison", ["case", "search", "searched", "unit", "share_of_dijkstra", "route_s"], rows)
    if "network" in parts:
        named, times, net = sprint_routes()
        write("sprint_named_routes", ["route", "seconds", "length_m"], named)
        write("sprint_network_routes", ["seconds"], [(t,) for t in times])
        write("sprint_network", list(net), [tuple(net.values())])
    if "runners" in parts:
        write("runner_routes", ["runner", "route_of", "seconds", "route_climb_m"], runners())
    if "pace" in parts:
        write("pace_curve", ["gradient_pct", "runner", "pace_min_per_km"], pace())
    if "skill" in parts:
        write("risk_skill", ["skill", "route", "expected_s", "risk_free_s"], skill())
    if head:
        write("sprint_meta", list(head), [tuple(head.values())])


if __name__ == "__main__":
    main(set(sys.argv[1:]) or {"bush", "sprint", "network", "runners", "pace", "skill"})
