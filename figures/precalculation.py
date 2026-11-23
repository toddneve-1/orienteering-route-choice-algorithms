"""Figure for section 9: pre-calculation, over a wider area (Wombat's Wallow,
Vicmap 10 m DEM, downloaded automatically).

  img/precalculation.png  left: time to the control from everywhere, worked out once,
                          with routes from several starts read straight off it;
                          right: what A* searches with a straight-line estimate vs
                          with the pre-calculated times

    python figures/precalculation.py
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _common import IMG, rc
from routechoice import plotting as rp
from routechoice import report
from routechoice.report import mmss

CENTRE = (-37.48707787692366, 144.41753182407626)    # Wombat's Wallow, from contoursv3.py
SURROUNDS = 1.6
GOAL_XY = (1.3, 0.0)                                  # control (km on the map)
STARTS = [(-1.4, 1.4), (-1.0, -0.9), (-0.6, 0.6), (0.0, 0.0), (-1.3, -1.3), (0.2, 1.4)]


def main():
    T = rc.terrain_at(*CENTRE, size_km=3.9, cell_m=10)
    times = rc.build_move_costs(T.elevation, T.X, T.Y)
    goal = rc.closest(*GOAL_XY, T.X_rot, T.Y_rot)

    t = time.time()
    to_goal = rc.precompute_cost_to_goal(goal, times)
    t_pre = time.time() - t
    perfect = lambda a, b: to_goal[a]

    fig, (a, b) = plt.subplots(1, 2, figsize=(15, 7.7), dpi=110)
    rp.base_map(T, SURROUNDS, ax=a, north=False, title="Time to the control from everywhere (worked out once)")
    levels = np.arange(0, np.nanmax(to_goal[np.isfinite(to_goal)]) + 2, 2)
    cf = a.contourf(T.X_rot, T.Y_rot, np.where(np.isfinite(to_goal), to_goal, np.nan), levels=levels,
                    cmap="YlGnBu_r", alpha=0.45, zorder=0)
    fig.colorbar(cf, ax=a, shrink=0.7, pad=0.01, label="minutes to the control (2 min bands)")
    lines = []
    for x, y in STARTS:
        s = rc.closest(x, y, T.X_rot, T.Y_rot)
        tq = time.time(); p, c = rc.astar_directional(s, goal, times, perfect); lines.append(time.time() - tq)
        rp.route(a, T, p, color="#1d3557", lw=2, zorder=5)
        a.plot(T.X_rot[s], T.Y_rot[s], "^", ms=12, mfc="none", mec="#a626a4", mew=2, zorder=6)
        a.annotate(mmss(c), (T.X_rot[s], T.Y_rot[s]), xytext=(8, 6), textcoords="offset points", fontsize=9,
                   color="#1d3557", weight="bold", zorder=7)
    a.plot(T.X_rot[goal], T.Y_rot[goal], "o", ms=16, mfc="none", mec="#a626a4", mew=2.5, zorder=6)

    s = rc.closest(*STARTS[0], T.X_rot, T.Y_rot)
    h = rc.make_heuristic(T.elevation, T.X, T.Y)
    runs = {}
    for name, fn in (("Dijkstra", lambda: rc.dijkstra_directional(s, goal, times, explored=True)),
                     ("A*, straight-line estimate", lambda: rc.astar_directional(s, goal, times, h, explored=True)),
                     ("A*, pre-calculated times", lambda: rc.astar_directional(s, goal, times, perfect, explored=True))):
        tq = time.time(); p, c, ex = fn(); runs[name] = (p, c, ex, time.time() - tq)
    rp.base_map(T, SURROUNDS, ax=b, north=False, title="One leg: points searched")
    size = report._dot_size(T, SURROUNDS)
    for (name, (p, c, ex, dt)), col in zip(list(runs.items())[1:], ("#e9a23b", "#2a9d8f")):
        rp.explored(b, T, ex, col, alpha=0.5, size=size)
        b.scatter([], [], color=col, s=30, label=f"{name}: {len(ex):,} points, {dt * 1000:.0f} ms")
    rp.route(b, T, runs["Dijkstra"][0], color="#1d3557", lw=2.2, zorder=5)
    rp.course(b, T, s, goal, markersize=20, radius=0.09)
    b.legend(loc="lower left", fontsize=9, framealpha=0.95,
             title=f"Dijkstra: {len(runs['Dijkstra'][2]):,} points, {runs['Dijkstra'][3] * 1000:.0f} ms", title_fontsize=9)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.95, wspace=0.05)
    fig.savefig(IMG / "precalculation.png")
    print("wrote", IMG / "precalculation.png")

    print(f"\npre-calculation (once): {t_pre:.2f} s for {np.isfinite(to_goal).sum():,} points")
    print(f"route from each start using it: {np.mean(lines) * 1000:.0f} ms on average")
    for name, (p, c, ex, dt) in runs.items():
        print(f"{name}: {len(ex):,} points, {dt:.2f} s, route {mmss(c)}")


if __name__ == "__main__":
    main()
