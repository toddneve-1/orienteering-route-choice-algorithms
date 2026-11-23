"""Figures for section 8: risk and navigation skill (Golden Plains long leg).

  img/risk_types.png  approach risk, terrain risk and both, at skill 1
  img/risk_skill.png  the same leg at skill 0.3, 1 and 2, and all overlaid
  img/risk_gully.png  three starts at increasing distance from a gully's line

    python figures/risk.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from _common import APPROACH, APPROACH_KW, FLOOR_SCALE, IMG, load_long_leg, rc
from routechoice import plotting as rp
from routechoice import report
from routechoice.report import _risk_costs, mmss
from routechoice.search import path_cost

SURROUNDS = 0.8


def costs_at(T, goal, skill):
    err = dict(APPROACH, skill_parameter=APPROACH["skill_parameter"] * skill)
    return _risk_costs(T, goal, None, err, 3.0 * skill, 10, APPROACH_KW, None)[1]


def expected(path, free, risk):
    """risk-free time + k * risk on the path (this path is the best one for its skill)."""
    f = path_cost(path, free)
    return f, f + FLOOR_SCALE * (path_cost(path, risk) - f)


def main():
    T, M, s, g = load_long_leg()

    report.risk_routes_figure(T, s, g, SURROUNDS, IMG / "risk_types.png", map_terrain=M,
                              error_kw=APPROACH, approach_kw=APPROACH_KW, floor_scale=FLOOR_SCALE)

    skills = [(0.3, "#2a9d8f"), (1.0, "#f4a261"), (2.0, "#9b2226")]
    fig, axes = plt.subplots(2, 2, figsize=(13, 13.6), dpi=110)
    routes = {}
    for ax, (sk, col) in zip(axes.ravel(), skills):
        c = costs_at(T, g, sk)
        p0, _ = rc.dijkstra_directional(s, g, c["risk-free"])
        p, _ = rc.dijkstra_directional(s, g, c["both risks"])
        routes[sk] = p
        f0 = path_cost(p0, c["risk-free"]); fa, ea = expected(p, c["risk-free"], c["both risks"])
        e0 = f0 + FLOOR_SCALE * (path_cost(p, c["both risks"]) - fa) + (path_cost(p0, c["both risks"]) - f0) \
            - (path_cost(p, c["both risks"]) - fa)
        rp.base_map(M, SURROUNDS, ax=ax, north=False, title=f"Skill {sk:g}")
        rp.route(ax, T, p0, color="#1d3557", lw=2.2, zorder=5, label=f"Fastest risk-free: {mmss(f0)} (expected {mmss(e0)})")
        rp.route(ax, T, p, color=col, lw=2.6, ls="--", zorder=6, label=f"Best with risk: expected {mmss(ea)} ({mmss(fa)} risk-free)")
        rp.course(ax, T, s, g)
        ax.legend(loc="lower left", fontsize=9, framealpha=0.95)
    ax = axes[1, 1]
    rp.base_map(M, SURROUNDS, ax=ax, north=False, title="All three overlaid")
    for sk, col in skills:
        rp.route(ax, T, routes[sk], color=col, lw=2.6, zorder=6, label=f"Skill {sk:g}")
    rp.course(ax, T, s, g)
    ax.legend(loc="lower left", fontsize=9, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.96, wspace=0.03, hspace=0.08)
    fig.savefig(IMG / "risk_skill.png")
    plt.close(fig)
    print("wrote", IMG / "risk_skill.png")

    # three starts below a gully, increasingly far from its line, to one point up the gully
    goal = rc.closest(0.367, 0.322, T.X_rot, T.Y_rot)
    starts = {"A (on the gully line)": (0.320, 0.132), "B": (0.286, 0.115), "C (furthest)": (0.255, 0.098)}
    levels = [(0.1, "#2a9d8f", "-", 3.0), (0.3, "#e9c46a", "-", 2.6), (1.0, "#e76f51", "--", 2.4), (2.0, "#9b2226", ":", 2.6)]
    C = {sk: costs_at(T, goal, sk) for sk, *_ in levels}
    fig, axes = plt.subplots(1, 3, figsize=(19, 7.3), dpi=110)
    for ax, (name, (x, y)) in zip(axes, starts.items()):
        st = rc.closest(x, y, T.X_rot, T.Y_rot)
        rp.base_map(M, SURROUNDS, ax=ax, north=False, title=f"Start {name}")
        p0, t0 = rc.dijkstra_directional(st, goal, C[1.0]["risk-free"])
        rp.route(ax, T, p0, color="#1d3557", lw=2.0, zorder=5, label=f"Fastest risk-free: {mmss(t0)}")
        for sk, col, ls, lw in levels:
            p, _ = rc.dijkstra_directional(st, goal, C[sk]["both risks"])
            fa, ea = expected(p, C[sk]["risk-free"], C[sk]["both risks"])
            rp.route(ax, T, p, color=col, lw=lw, ls=ls, zorder=6, label=f"Skill {sk:g}: expected {mmss(ea)} ({mmss(fa)} risk-free)")
        for i, colr in ((st, "red"), (goal, "#7b2cbf")):
            ax.plot(T.X_rot[i], T.Y_rot[i], "o", ms=9, color=colr, zorder=8)
        ax.plot([T.X_rot[st], T.X_rot[goal]], [T.Y_rot[st], T.Y_rot[goal]], color="#a626a4", lw=1, zorder=4)
        ax.set_xlim(0.16, 0.50); ax.set_ylim(0.05, 0.39)
        ax.legend(loc="lower left", fontsize=8.5, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.03)
    fig.savefig(IMG / "risk_gully.png")
    plt.close(fig)
    print("wrote", IMG / "risk_gully.png")


if __name__ == "__main__":
    main()
