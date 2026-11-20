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
        lines.append(f"| {name} | {n_points(r['explored']):,} | {r['seconds']:.1f} s | {r['cost']:.2f} min |")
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
                 f"route {r['cost']:.2f} min", fontsize=11, loc="left")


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
    rp.base_map(map_terrain or T, surrounds, ax=ax, title=title or f"Fastest route: {cost:.2f} min")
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


def risk_figure(T, start, goal, surrounds, out, map_terrain=None):
    """Left: fast, default and slow uphill runners.
    Right: fastest route vs the route with the lowest expected time once error
    risk near the control is added, with both routes' times shown both ways."""
    M = map_terrain or T

    def costs(error_grid=None, **pace):
        return build_move_costs(T.elevation, T.X, T.Y, f_vectorised=make_f(**pace), error_grid=error_grid)

    runners = [("Fast uphill", 6, "#e63946"), ("Slow uphill", 16, "#1d3557"), ("Default", 10.5, "#f4a261")]
    runner_routes = [(name, colour) + dijkstra_directional(start, goal, costs(steep_slope=k))
                     for name, k, colour in runners]

    plain_costs = costs()
    err = make_error_grid(T.X_rot, T.Y_rot, goal)
    risk_costs = costs(error_grid=err)
    plain, _ = dijkstra_directional(start, goal, plain_costs)
    careful, _ = dijkstra_directional(start, goal, risk_costs)

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.9), dpi=130)
    a, b = axes
    rp.base_map(M, surrounds, ax=a, title="Runner: fast, default and slow uphill")
    for name, colour, path, t in runner_routes:
        dashed = name == "Default"   # drawn on top, dashed, as it often overlaps the others
        rp.route(a, T, path, color=colour, lw=2.0 if dashed else 2.4, ls="--" if dashed else "-",
                 zorder=6 if dashed else 5, label=f"{name} ({t:.2f} min)")

    rp.base_map(M, surrounds, ax=b, title="Risk of a mistake near the control")
    ramp = np.ma.masked_less_equal(err, err.min() * 1.01)
    b.contourf(T.X_rot, T.Y_rot, ramp, levels=8, cmap="Oranges", alpha=0.35, zorder=2)
    for name, path, colour in (("Fastest route", plain, "#1d3557"),
                               ("Lowest expected time", careful, "#e76f51")):
        rp.route(b, T, path, color=colour, lw=2.4, zorder=5,
                 label=f"{name}: {path_cost(path, plain_costs):.2f} min if no mistakes, "
                       f"{path_cost(path, risk_costs):.2f} min expected")

    for ax in axes:
        rp.course(ax, T, start, goal)
        ax.legend(loc="lower left", fontsize=8.5, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.04)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)
