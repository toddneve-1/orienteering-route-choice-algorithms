"""High branching: a made-up sprint area (buildings, walls with gaps, passages).

This is a synthetic urban layout, not a real place: it only needs lots of
buildings and dead ends so that many routes branch and many are blocked.

  img/sprint.png  where Dijkstra, A*, bi-directional and bi-directional A* search

    python figures/sprint.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

from _common import IMG, rc
from routechoice import report
from routechoice.costs import MOVES
from routechoice.report import mmss
from routechoice.terrain import Terrain

CELL = 2.0     # metres
SIZE = 800     # metres (leg of ~500 m in the middle, so the searches have room to spread)


def make_area(seed=4):
    n = int(SIZE / CELL)
    rng = np.random.default_rng(seed)
    blocked = np.zeros((n, n), bool)
    # city blocks between streets; each block filled with buildings, courtyards and walls
    edges = np.cumsum(rng.integers(28, 46, 40))
    edges = edges[edges < n - 10]
    lines = np.r_[0, edges, n]
    for r0, r1 in zip(lines[:-1], lines[1:]):
        for c0, c1 in zip(lines[:-1], lines[1:]):
            a, b, c, d = r0 + 4, r1 - 4, c0 + 4, c1 - 4          # 8 m streets
            if b - a < 6 or d - c < 6:
                continue
            kind = rng.random()
            if kind < 0.15:
                continue                                         # open square / park
            blocked[a:b, c:d] = True
            if kind < 0.75:                                      # courtyard with passages in
                blocked[a + 4:b - 4, c + 4:d - 4] = False
                for _ in range(rng.integers(1, 3)):
                    side = rng.integers(4)
                    if side == 0: k = rng.integers(c + 4, d - 6); blocked[a:a + 4, k:k + 3] = False
                    if side == 1: k = rng.integers(c + 4, d - 6); blocked[b - 4:b, k:k + 3] = False
                    if side == 2: k = rng.integers(a + 4, b - 6); blocked[k:k + 3, c:c + 4] = False
                    if side == 3: k = rng.integers(a + 4, b - 6); blocked[k:k + 3, d - 4:d] = False
            if rng.random() < 0.5:                               # a passage straight through
                if rng.random() < 0.5:
                    k = rng.integers(a + 2, b - 4); blocked[k:k + 2, c:d] = False
                else:
                    k = rng.integers(c + 2, d - 4); blocked[a:b, k:k + 2] = False
    # a few long walls across streets, with occasional gaps
    for _ in range(14):
        r = rng.integers(10, n - 10); c0 = rng.integers(0, n // 2); L = rng.integers(40, 120)
        wall = np.zeros(n, bool); wall[c0:c0 + L] = True
        for g in rng.integers(c0, c0 + L, 2):
            wall[g:g + 3] = False
        blocked[r, wall] = True
    return blocked


def terrain(blocked):
    n = blocked.shape[0]
    x = (np.arange(n) + 0.5) * CELL / 1000 - SIZE / 2000
    X, Y = np.meshgrid(x, x)
    elevation = 100 + 3 * (Y - Y.min()) / (Y.max() - Y.min())   # gentle 3 m rise to the north
    return Terrain(elevation, X, Y, X, Y, CELL, 0.0, 0.0, 0.0, 0.0)


def block_moves(times, blocked):
    """No move may end in a building or cut through one (including corners)."""
    out = times.copy()
    n = blocked.shape[0]
    pad = np.pad(blocked, 3, constant_values=True)
    for k, (dr, dc) in enumerate(MOVES):
        hit = np.zeros_like(blocked)
        for t in np.linspace(0, 1, 7)[1:]:
            for rr, cc in {(int(np.floor(t * dr)), int(np.floor(t * dc))), (int(np.ceil(t * dr)), int(np.ceil(t * dc)))}:
                hit |= pad[3 + rr:3 + rr + n, 3 + cc:3 + cc + n]
        out[k][hit | blocked] = np.nan
    return out


def main():
    blocked = make_area()
    T = terrain(blocked)
    times = block_moves(rc.build_move_costs(T.elevation, T.X, T.Y), blocked)
    # a leg where the direct line is blocked by buildings (chosen from a scan of 20 legs;
    # on typical legs A* searches about 15% of what Dijkstra does, here about 25%)
    start, goal = (106, 211), (275, 150)
    res = report.run_searches(T, start, goal, times)
    print("\n" + report.results_table(res) + "\n")

    cmap = ListedColormap(["#ffffff", "#8c8c8c"])
    fig, axes = plt.subplots(2, 2, figsize=(13, 13.6), dpi=110)
    for ax, name in zip(axes.ravel(), report.SEARCHES):
        r = res[name]
        ax.pcolormesh(T.X, T.Y, blocked, cmap=cmap, shading="auto", zorder=0, rasterized=True)
        size = report._dot_size(T, SIZE / 2000) * 1.6
        if isinstance(r["explored"], list):
            rp_explored(ax, T, r["explored"], report.FORWARD, size)
        else:
            rp_explored(ax, T, r["explored"][0], report.FORWARD, size)
            rp_explored(ax, T, r["explored"][1], report.BACKWARD, size)
        rows, cols = zip(*r["path"])
        ax.plot(T.X[rows, cols], T.Y[rows, cols], color=report.ROUTE, lw=2.4, zorder=5)
        for p, mk in ((start, "^"), (goal, "o")):
            ax.plot(T.X[p], T.Y[p], mk, ms=18, mfc="none", mec="#a626a4", mew=2.5, zorder=6)
        ax.set_xlim(-0.36, 0.30); ax.set_ylim(-0.38, 0.28)
        ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        k = report.n_points(r["explored"])
        ax.set_title(f"{name}: {k:,} points searched, "
                     f"route {mmss(r['cost'])}", loc="left", fontsize=10.5)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.96, wspace=0.03, hspace=0.07)
    fig.savefig(IMG / "sprint.png")
    print("wrote", IMG / "sprint.png")


def rp_explored(ax, T, pts, color, size):
    if pts:
        rows, cols = zip(*pts)
        ax.scatter(T.X[rows, cols], T.Y[rows, cols], s=size, color=color, alpha=0.45, linewidths=0, zorder=2, rasterized=True)


if __name__ == "__main__":
    main()
