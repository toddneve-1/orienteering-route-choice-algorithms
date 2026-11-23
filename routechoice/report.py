"""Figures for any terrain and leg: where each search looks, the route, and risk.

Used by the README figure scripts (figures/) and by explore.py.
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation, PillowWriter

from . import plotting as rp
from .costs import build_move_costs
from .pace import make_f
from .risk import make_error_grid
from .search import (astar_bidirectional, astar_directional, bidirectional_dijkstra,
                     dijkstra_directional, make_heuristic, path_cost)
from .terrain import closest

def mmss(minutes):
    """Minutes as m:ss, e.g. 7.98 -> '7:59'."""
    total = int(round(minutes * 60))
    return f"{total // 60}:{total % 60:02d}"


FORWARD = "#2a9d8f"   # searched from the start
BACKWARD = "#e9a23b"  # searched from the control
ROUTE = "#1d3557"
SEARCHES = ["Dijkstra", "A*", "Bi-directional", "Bi-directional A*"]


def map_half_width(T):
    """Largest square (magnetic north up) that fits inside the terrain, km from centre."""
    half = (T.X.max() - T.X.min()) / 2
    r = np.radians(T.rotation)
    return 0.98 * half / (abs(np.cos(r)) + abs(np.sin(r)))


def default_leg(T, surrounds):
    """Corner to corner across the map (south-west to north-east)."""
    d = 0.62 * surrounds
    return closest(-d, -d, T.X_rot, T.Y_rot), closest(d, d, T.X_rot, T.Y_rot)


def run_searches(T, start, goal, times, names=SEARCHES):
    h = make_heuristic(T.elevation, T.X, T.Y)
    runs = {
        "Dijkstra": lambda: dijkstra_directional(start, goal, times, explored=True),
        "A*": lambda: astar_directional(start, goal, times, h, explored=True),
        "Bi-directional": lambda: bidirectional_dijkstra(start, goal, times, explored=True),
        "Bi-directional A*": lambda: astar_bidirectional(start, goal, times, h, explored=True),
    }
    out = {}
    for name in names:
        t = time.time()
        path, cost, explored = runs[name]()
        out[name] = dict(path=path, cost=cost, explored=explored, seconds=time.time() - t)
    return out


def _dot_size(T, surrounds, axis_points=430):
    """Marker area so searched points just touch at any grid spacing."""
    across = 2 * surrounds * 1000 / T.cell_m
    return max(0.6, 1.2 * (axis_points / across) ** 2)


def n_points(explored):
    return len(explored) if isinstance(explored, list) else len(explored[0]) + len(explored[1])


def results_table(res):
    lines = ["| Search | Points searched | Time on this computer | Route |", "|---|---:|---:|---:|"]
    for name, r in res.items():
        lines.append(f"| {name} | {n_points(r['explored']):,} | {r['seconds']:.1f} s | {mmss(r['cost'])} |")
    return "\n".join(lines)


def _panel(ax, T, start, goal, name, r, surrounds, M=None):
    rp.base_map(M or T, surrounds, ax=ax)
    size = _dot_size(T, surrounds)
    if isinstance(r["explored"], list):
        rp.explored(ax, T, r["explored"], FORWARD, size=size)
    else:
        rp.explored(ax, T, r["explored"][0], FORWARD, size=size)
        rp.explored(ax, T, r["explored"][1], BACKWARD, size=size)
    rp.route(ax, T, r["path"], color=ROUTE, lw=2.2, zorder=5)
    rp.course(ax, T, start, goal)
    n = n_points(r["explored"])
    ax.set_title(f"{name}: {n:,} points searched ({100 * n / T.elevation.size:.0f}%)\n"
                 f"route {mmss(r['cost'])}", fontsize=11, loc="left")


def comparison_figure(T, start, goal, res, names, surrounds, out, map_terrain=None):
    """map_terrain: optional coarser terrain for drawing contours (same area as T)."""
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.9), dpi=130)
    for ax, name in zip(axes, names):
        _panel(ax, T, start, goal, name, res[name], surrounds, map_terrain)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.9, wspace=0.04)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


def route_figure(T, start, goal, path, cost, surrounds, out, title=None, map_terrain=None):
    fig, ax = plt.subplots(figsize=(8, 8.4), dpi=130)
    rp.base_map(map_terrain or T, surrounds, ax=ax, title=title or f"Fastest route: {mmss(cost)}")
    rp.route(ax, T, path, color=ROUTE, lw=2.4, zorder=5)
    rp.course(ax, T, start, goal)
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.95)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


def dijkstra_gif(T, start, goal, r, surrounds, out, frames=28, hold=10, map_terrain=None):
    order = r["explored"]
    fig, ax = plt.subplots(figsize=(6, 6.3), dpi=90)
    rp.base_map(map_terrain or T, surrounds, ax=ax)
    rp.course(ax, T, start, goal, markersize=20)
    title = ax.set_title("", fontsize=11, loc="left")
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.93)
    step = len(order) / frames
    drawn = [0]

    def update(i):
        k = min(len(order), int(round((i + 1) * step)))
        if k > drawn[0]:
            rp.explored(ax, T, order[drawn[0]:k], FORWARD, alpha=0.35,
                        size=_dot_size(T, surrounds, axis_points=390))
            drawn[0] = k
        title.set_text(f"Dijkstra: {k:,} points searched")
        if i == frames - 1:
            rp.route(ax, T, r["path"], color=ROUTE, lw=2.2, zorder=5)
            title.set_text(f"Dijkstra: {k:,} points searched, route found")
        return []

    anim = FuncAnimation(fig, update, frames=frames + hold, blit=False)
    anim.save(out, writer=PillowWriter(fps=6))
    plt.close(fig)
    print("wrote", out)


def risk_figure(T, start, goal, surrounds, out, map_terrain=None, pace_kw=None, error_kw=None):
    """Left: fast, default and slow uphill runners.
    Right: fastest route vs the route with the lowest expected time once error
    risk near the control is added, with both routes' times shown both ways."""
    M = map_terrain or T
    pace_kw = pace_kw or {}

    def costs(error_grid=None, **pace):
        return build_move_costs(T.elevation, T.X, T.Y, f_vectorised=make_f(**{**pace_kw, **pace}),
                                error_grid=error_grid)

    runners = [("Fast uphill", 6, "#e63946"), ("Slow uphill", 16, "#1d3557"), ("Default", 10.5, "#f4a261")]
    runner_routes = [(name, colour) + dijkstra_directional(start, goal, costs(steep_slope=k))
                     for name, k, colour in runners]

    plain_costs = costs()
    err = make_error_grid(T.X_rot, T.Y_rot, goal, **(error_kw or {}))
    risk_costs = costs(error_grid=err)
    plain, _ = dijkstra_directional(start, goal, plain_costs)
    careful, _ = dijkstra_directional(start, goal, risk_costs)

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.9), dpi=130)
    a, b = axes
    rp.base_map(M, surrounds, ax=a, title="Runner: fast, default and slow uphill")
    for name, colour, path, t in runner_routes:
        dashed = name == "Default"   # drawn on top, dashed, as it often overlaps the others
        rp.route(a, T, path, color=colour, lw=2.0 if dashed else 2.4, ls="--" if dashed else "-",
                 zorder=6 if dashed else 5, label=f"{name} ({mmss(t)})")

    rp.base_map(M, surrounds, ax=b, title="Approach risk: penalty for mistakes close to the control")
    ramp = np.ma.masked_less_equal(err, err.min() * 1.01)
    b.contourf(T.X_rot, T.Y_rot, ramp, levels=8, cmap="Oranges", alpha=0.35, zorder=2)
    _risk_pair(b, T, plain, careful, plain_costs, risk_costs, "approach risk")

    for ax in axes:
        rp.course(ax, T, start, goal)
        ax.legend(loc="lower left", fontsize=8.5, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.04)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


def _risk_pair(ax, T, plain, adjusted, plain_costs, risk_costs, risk_name, floor_scale=None):
    """Original (risk-free) route and the fastest risk-adjusted route.

    floor_scale (k): the risk every route on the leg pays at least (the floor, taken
    as the risk on the fastest risk-adjusted route) is scaled by k; the extra risk of
    any other route on top of the floor is kept as is. Subtracting the same amount from
    every route leaves the route choice unchanged, so this only rescales the times:
    expected = risk-free + k * floor + (route risk - floor)."""
    free_p, free_a = path_cost(plain, plain_costs), path_cost(adjusted, plain_costs)
    risk_p = path_cost(plain, risk_costs) - free_p
    risk_a = path_cost(adjusted, risk_costs) - free_a
    floor = risk_a
    k = 1.0 if floor_scale is None else floor_scale
    exp_p = free_p + k * floor + (risk_p - floor)
    exp_a = free_a + k * floor
    rp.route(ax, T, plain, color="#1d3557", lw=2.4, zorder=5,
             label=f"Fastest risk-free: {mmss(free_p)} (expected {mmss(exp_p)} with {risk_name})")
    rp.route(ax, T, adjusted, color="#e76f51", lw=2.4, ls="--", zorder=6,
             label=f"Fastest with {risk_name}: expected {mmss(exp_a)} ({mmss(free_a)} risk-free)")
    return dict(free_plain=free_p, free_adj=free_a, exp_plain=exp_p, exp_adj=exp_a, floor=floor)


def _risk_costs(T, goal, pace_kw, error_kw, terrain_weight, feature_scale_m, approach_kw=None, terrain_kw=None):
    pace = make_f(**(pace_kw or {}))
    err = make_error_grid(T.X_rot, T.Y_rot, goal, **(error_kw or {}))
    appr = dict(error_grid=err, **(approach_kw or {}))
    terr = {**dict(nav_error_flag=True, terrain_weight=terrain_weight, feature_scale_m=feature_scale_m),
            **(terrain_kw or {})}   # terrain_kw (e.g. terrain_rates()) overrides the defaults
    return err, {
        "risk-free": build_move_costs(T.elevation, T.X, T.Y, f_vectorised=pace),
        "approach risk": build_move_costs(T.elevation, T.X, T.Y, f_vectorised=pace, **appr),
        "terrain risk": build_move_costs(T.elevation, T.X, T.Y, f_vectorised=pace, **terr),
        "both risks": build_move_costs(T.elevation, T.X, T.Y, f_vectorised=pace, **appr, **terr),
    }


def risk_routes_figure(T, start, goal, surrounds, out, map_terrain=None, pace_kw=None, error_kw=None,
                       feature_scale_m=10, terrain_weight=3.0, approach_kw=None, terrain_kw=None,
                       floor_scale=None, skill=1.0):
    """Three panels: approach risk, terrain risk, both. Each shows the fastest
    risk-free route and the fastest route once that risk is added.

    skill multiplies all risk (lower = more skilled navigator): approach and terrain
    weights are scaled by it, so expected time = risk-free + skill * (k * floor + extra)."""
    M = map_terrain or T
    if skill != 1.0:
        error_kw = dict(error_kw or {})
        error_kw["skill_parameter"] = error_kw.get("skill_parameter", 5) * skill
        terrain_weight = terrain_weight * skill
        terrain_kw = dict(terrain_kw or {})
        for key in ("terrain_weight", "terrain_base"):
            if key in terrain_kw:
                terrain_kw[key] = terrain_kw[key] * skill
    err, costs = _risk_costs(T, goal, pace_kw, error_kw, terrain_weight, feature_scale_m,
                             approach_kw, terrain_kw)
    plain, _ = dijkstra_directional(start, goal, costs["risk-free"])
    titles = {"approach risk": "Approach risk: mistakes close to the control",
              "terrain risk": "Terrain risk: away from clear spurs, gullies, contours"
              if (terrain_kw or {}).get("contour_max", 0.4) > 0 else
              "Terrain risk: away from clear spurs and gullies",
              "both risks": "Both risks combined"}
    fig, axes = plt.subplots(1, 3, figsize=(19, 7.0), dpi=110)
    for ax, key in zip(axes, titles):
        rp.base_map(M, surrounds, ax=ax, north=False, title=titles[key])
        if key != "terrain risk":
            ramp = np.ma.masked_less_equal(err, err.min() * 1.01)
            ax.contourf(T.X_rot, T.Y_rot, ramp, levels=8, cmap="Oranges", alpha=0.35, zorder=2)
        adjusted, _ = dijkstra_directional(start, goal, costs[key])
        _risk_pair(ax, T, plain, adjusted, costs["risk-free"], costs[key], key, floor_scale)
        rp.course(ax, T, start, goal)
        ax.legend(loc="lower left", fontsize=8.5, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.03)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


def navigation_figure(T, start, goal, surrounds, out, map_terrain=None, feature_scale_m=10, **_):
    """Where terrain risk is lower: following spurs and gullies (moving straight
    up or down where the slope curves), and following contours."""
    from scipy.ndimage import gaussian_filter

    from .risk import contour_strength, spur_gully_strength, zevenbergen_thorne
    M = map_terrain or T
    smooth = gaussian_filter(T.elevation, feature_scale_m / T.cell_m)
    _, _, slope, curv = zevenbergen_thorne(smooth, T.X, T.Y)
    spur = spur_gully_strength(curv, slope)
    contour = contour_strength(slope)

    fig, axes = plt.subplots(1, 2, figsize=(13, 7.0), dpi=120)
    step = max(1, int(round(4 / T.cell_m)))   # draw the shading on a ~4 m grid
    sl = (slice(None, None, step), slice(None, None, step))
    for ax, field, title in ((axes[0], spur, "Terrain risk: lower where following spurs and gullies"),
                             (axes[1], contour, "Terrain risk: lower where following contours")):
        rp.base_map(M, surrounds, ax=ax, north=False, title=title)
        m = ax.pcolormesh(T.X_rot[sl], T.Y_rot[sl], field[sl], cmap="Greens", vmin=0, vmax=1,
                          alpha=0.55, shading="auto", zorder=0, rasterized=True)
        rp.course(ax, T, start, goal)
    cax = axes[1].inset_axes([0.55, 0.05, 0.4, 0.035])
    fig.colorbar(m, cax=cax, orientation="horizontal")
    cax.set_title("confidence (1 = no terrain penalty)", fontsize=8)
    cax.tick_params(labelsize=7)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.03)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)
