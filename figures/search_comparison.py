"""Figures for sections 4-7: where each search looks.

Writes:
  img/dijkstra.gif       Dijkstra expanding out from the start
  img/astar.png          area searched: Dijkstra vs A*
  img/bidirectional.png  area searched: Dijkstra vs bi-directional
  img/astar_bidirectional.png  area searched: A* vs bi-directional A*
and prints a table of points searched and run time for all four searches.

    python figures/search_comparison.py
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

from _common import BACKWARD, FORWARD, IMG, ROUTE, SURROUNDS, rc, setup
from routechoice import plotting as rp


def run_all(T, start, goal, times):
    h = rc.make_heuristic(T.elevation, T.X, T.Y)
    runs = {
        "Dijkstra": lambda: rc.dijkstra_directional(start, goal, times, explored=True),
        "A*": lambda: rc.astar_directional(start, goal, times, h, explored=True),
        "Bi-directional": lambda: rc.bidirectional_dijkstra(start, goal, times, explored=True),
        "Bi-directional A*": lambda: rc.astar_bidirectional(start, goal, times, h, explored=True),
    }
    out = {}
    for name, fn in runs.items():
        t = time.time()
        path, cost, explored = fn()
        out[name] = dict(path=path, cost=cost, explored=explored, seconds=time.time() - t)
    return out


def n_points(explored):
    return len(explored) if isinstance(explored, list) else len(explored[0]) + len(explored[1])


def panel(ax, T, start, goal, name, r, total):
    rp.base_map(T, SURROUNDS, ax=ax)
    if isinstance(r["explored"], list):
        rp.explored(ax, T, r["explored"], FORWARD)
    else:
        rp.explored(ax, T, r["explored"][0], FORWARD)
        rp.explored(ax, T, r["explored"][1], BACKWARD)
    rp.route(ax, T, r["path"], color=ROUTE, lw=2.2, zorder=5)
    rp.course(ax, T, start, goal)
    n = n_points(r["explored"])
    ax.set_title(f"{name}: {n:,} points searched ({100 * n / total:.0f}%)\n"
                 f"route {r['cost']:.2f} min", fontsize=11, loc="left")


def comparison(T, start, goal, res, names, out):
    total = T.elevation.size
    fig, axes = plt.subplots(1, 2, figsize=(13, 6.9), dpi=130)
    for ax, name in zip(axes, names):
        panel(ax, T, start, goal, name, res[name], total)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.9, wspace=0.04)
    fig.savefig(out)
    plt.close(fig)
    print("wrote", out)


def dijkstra_gif(T, start, goal, r, out, frames=28, hold=10):
    order = r["explored"]
    fig, ax = plt.subplots(figsize=(6, 6.3), dpi=90)
    rp.base_map(T, SURROUNDS, ax=ax)
    rp.course(ax, T, start, goal, markersize=20)
    title = ax.set_title("", fontsize=11, loc="left")
    fig.subplots_adjust(left=0.02, right=0.98, bottom=0.02, top=0.93)
    step = len(order) / frames
    drawn = [0]

    def update(i):
        k = min(len(order), int(round((i + 1) * step)))
        if k > drawn[0]:
            rp.explored(ax, T, order[drawn[0]:k], FORWARD, alpha=0.35, size=1.2)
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


def main():
    T, start, goal = setup()
    times = rc.build_move_costs(T.elevation, T.X, T.Y)
    res = run_all(T, start, goal, times)

    print("\n| Search | Points searched | Time on this computer | Route |")
    print("|---|---:|---:|---:|")
    for name, r in res.items():
        print(f"| {name} | {n_points(r['explored']):,} | {r['seconds']:.1f} s | {r['cost']:.2f} min |")
    print()

    comparison(T, start, goal, res, ["Dijkstra", "A*"], IMG / "astar.png")
    comparison(T, start, goal, res, ["Dijkstra", "Bi-directional"], IMG / "bidirectional.png")
    comparison(T, start, goal, res, ["A*", "Bi-directional A*"], IMG / "astar_bidirectional.png")
    dijkstra_gif(T, start, goal, res["Dijkstra"], IMG / "dijkstra.gif")


if __name__ == "__main__":
    main()
