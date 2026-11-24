"""Figures: the best route depends on the runner (Golden Plains long leg).

  img/runner_routes.png  fast, default and slow uphill runners: routes and height profiles
  img/risk_runner.png    strong or novice navigator x fast or slow uphill runner

    python figures/runner.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _common import APPROACH, APPROACH_KW, FLOOR_SCALE, IMG, load_long_leg, rc
from routechoice import plotting as rp
from routechoice.report import _risk_costs, mmss
from routechoice.search import path_cost

SURROUNDS = 0.8
RUNNERS = [(6, "Fast uphill", "#e63946"), (10.5, "Default", "#555555"), (16, "Slow uphill", "#1d3557")]


def zoom(ax, T, s, g, pad=0.18):
    """Square view around the leg."""
    xs, ys = T.X_rot[s], T.Y_rot[s]
    xg, yg = T.X_rot[g], T.Y_rot[g]
    cx, cy = (xs + xg) / 2, (ys + yg) / 2
    h = max(abs(xs - xg), abs(ys - yg)) / 2 + pad
    cx = min(max(cx, -SURROUNDS + h), SURROUNDS - h)   # keep the view on the mapped area
    cy = min(max(cy, -SURROUNDS + h), SURROUNDS - h)
    ax.set_xlim(cx - h, cx + h); ax.set_ylim(cy - h, cy + h)


def profile(T, path):
    P = np.array(path)
    x, y = T.X_rot[P[:, 0], P[:, 1]], T.Y_rot[P[:, 0], P[:, 1]]
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))])
    z = T.elevation[P[:, 0], P[:, 1]]
    return d, z, float(np.clip(np.diff(z), 0, None).sum())


def runner_routes(T, M, s, g):
    costs, paths = {}, {}
    for st, name, col in RUNNERS:
        costs[st] = rc.build_move_costs(T.elevation, T.X, T.Y, f_vectorised=rc.make_f(steep_slope=st))
        paths[st], _ = rc.dijkstra_directional(s, g, costs[st])
    fig = plt.figure(figsize=(16, 7.6), dpi=110)
    ax = fig.add_axes([0.005, 0.01, 0.47, 0.93])
    rp.base_map(M, SURROUNDS, ax=ax, north=False, title="Fastest route for each runner")
    for st, name, col in RUNNERS:
        own = path_cost(paths[st], costs[st])
        rp.route(ax, T, paths[st], color=col, lw=2.8, zorder=6, label=f"{name}: {mmss(own)}")
    rp.course(ax, T, s, g)
    zoom(ax, T, s, g)
    ax.legend(loc="lower left", fontsize=10, framealpha=0.95)
    # height profiles
    axp = fig.add_axes([0.54, 0.47, 0.44, 0.45])
    for st, name, col in RUNNERS:
        d, z, climb = profile(T, paths[st])
        axp.plot(d * 1000, z, color=col, lw=2, label=f"{name}: {climb:.0f} m climb")
    axp.set_xlabel("Distance along the route (m)"); axp.set_ylabel("Height (m)")
    axp.grid(color="#e5e5e5", lw=0.6); axp.legend(fontsize=9)
    axp.set_title("Height along each route", loc="left", fontsize=11)
    # each runner on each route
    axt = fig.add_axes([0.62, 0.04, 0.36, 0.3]); axt.axis("off")
    cells = [[mmss(path_cost(paths[r], costs[st])) for r, *_ in RUNNERS] for st, *_ in RUNNERS]
    tab = axt.table(cellText=cells, rowLabels=[f"{n} runner" for _, n, _ in RUNNERS],
                    colLabels=[f"{n}'s route" for _, n, _ in RUNNERS], loc="center", cellLoc="center")
    tab.scale(1, 1.8); tab.set_fontsize(10)
    for i in range(3):
        tab[i + 1, i].set_facecolor("#fff2cc")
    axt.set_title("Time for each runner on each route (own route shaded)", loc="left", fontsize=11)
    fig.savefig(IMG / "runner_routes.png")
    plt.close(fig)
    print("wrote", IMG / "runner_routes.png")
    for st, name, _ in RUNNERS:
        print(f"  {name:12s}", [mmss(path_cost(paths[r], costs[st])) for r, *_ in RUNNERS],
              f"climb {profile(T, paths[st])[2]:.0f} m")


def risk_runner(T, M, s, g):
    navigators = [(0.3, "Strong navigator (skill 0.3)"), (2.0, "Novice navigator (skill 2)")]
    climbers = [(6, "fast uphill", "#e63946"), (16, "slow uphill", "#1d3557")]
    fig, axes = plt.subplots(2, 2, figsize=(13, 13.6), dpi=110)
    for row, (sk, nav) in zip(axes, navigators):
        for ax, (st, climb, col) in zip(row, climbers):
            err = dict(APPROACH, skill_parameter=APPROACH["skill_parameter"] * sk)
            c = _risk_costs(T, g, dict(steep_slope=st), err, 3.0 * sk, 10, APPROACH_KW, None)[1]
            p0, _ = rc.dijkstra_directional(s, g, c["risk-free"])
            p, _ = rc.dijkstra_directional(s, g, c["both risks"])
            f = path_cost(p, c["risk-free"])
            e = f + FLOOR_SCALE * (path_cost(p, c["both risks"]) - f)
            rp.base_map(M, SURROUNDS, ax=ax, north=False, title=f"{nav}, {climb}")
            rp.route(ax, T, p0, color="#999999", lw=2.0, zorder=5,
                     label=f"Fastest risk-free: {mmss(path_cost(p0, c['risk-free']))}")
            rp.route(ax, T, p, color=col, lw=2.8, zorder=6,
                     label=f"Best with risk: expected {mmss(e)} ({mmss(f)} risk-free, {profile(T, p)[2]:.0f} m climb)")
            rp.course(ax, T, s, g)
            zoom(ax, T, s, g)
            ax.legend(loc="lower left", fontsize=9, framealpha=0.95)
            print(f"  {nav}, {climb}: expected {mmss(e)}, risk-free {mmss(f)}")
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.96, wspace=0.03, hspace=0.08)
    fig.savefig(IMG / "risk_runner.png")
    plt.close(fig)
    print("wrote", IMG / "risk_runner.png")


def main():
    T, M, s, g = load_long_leg()
    runner_routes(T, M, s, g)
    risk_runner(T, M, s, g)


if __name__ == "__main__":
    main()
