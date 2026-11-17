"""Figure 2: the same leg solved on a coarse (50 m) and a fine (5 m) grid of points.

Terrain: Golden Plains LiDAR (data/golden_plains_lidar_2m.tif, lightly smoothed).
Movement: from each point you may step to 16 neighbours (8 compass directions
plus the 8 "knight's moves"). The time for a step is the distance divided by a
running speed that depends on the slope (Tobler's hiking function), integrated
along the step, so uphill and downhill differ (the graph is directional).

This is a simple stand-in for the project's own cost model, purely to show the
effect of grid spacing.

    python figures/grid_resolution.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.collections import LineCollection
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / "data" / "golden_plains_lidar_2m.tif"
OUT = ROOT / "img" / "grid_resolution.png"

START = (226800, 5848650)   # easting, northing (GDA2020 / MGA zone 55)
FINISH = (226250, 5848700)
COARSE, FINE = 50, 5        # grid spacing, metres
MOVES = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1),
         (2, 1), (1, 2), (-1, 2), (-2, 1), (-2, -1), (-1, -2), (1, -2), (2, -1)]

PURPLE, COARSE_C, BROWN, INK = "#a626a4", "#1f77b4", "#c98b5a", "#2b2b2b"


def load_dem():
    with rasterio.open(DEM) as src:
        z = src.read(1).astype(float)
        t = src.transform
    z = gaussian_filter(z, 1.0)  # 2 m sigma on a 2 m grid: removes ruts and logs only
    return z, t


def sampler(z, t):
    """Elevation at arbitrary (E, N) via bilinear interpolation."""
    def f(e, n):
        col = (np.asarray(e) - t.c) / t.a - 0.5
        row = (np.asarray(n) - t.f) / t.e - 0.5
        return map_coordinates(z, [row, col], order=1, mode="nearest")
    return f


def tobler_kmh(slope):
    return 6.0 * np.exp(-3.5 * np.abs(slope + 0.05))


def solve(z_at, spacing, x0, y0, size):
    n = int(size // spacing) + 1
    xs, ys = x0 + np.arange(n) * spacing, y0 + np.arange(n) * spacing
    idx = lambda i, j: j * n + i  # i = column (east), j = row (north)

    rows, cols, costs = [], [], []
    ii, jj = np.meshgrid(np.arange(n), np.arange(n))
    ii, jj = ii.ravel(), jj.ravel()
    for di, dj in MOVES:
        ok = (ii + di >= 0) & (ii + di < n) & (jj + dj >= 0) & (jj + dj < n)
        a_i, a_j, b_i, b_j = ii[ok], jj[ok], ii[ok] + di, jj[ok] + dj
        length = spacing * np.hypot(di, dj)
        k = max(2, int(np.ceil(length / 2)))  # sample the terrain every ~2 m
        t = np.linspace(0, 1, k + 1)[:, None]
        e = xs[a_i] + t * (xs[b_i] - xs[a_i])
        nn = ys[a_j] + t * (ys[b_j] - ys[a_j])
        h = z_at(e.ravel(), nn.ravel()).reshape(e.shape)
        seg = length / k
        slope = np.diff(h, axis=0) / seg
        secs = (seg / (tobler_kmh(slope) / 3.6)).sum(axis=0)
        rows.append(idx(a_i, a_j)); cols.append(idx(b_i, b_j)); costs.append(secs)

    g = csr_matrix((np.concatenate(costs), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(n * n, n * n))
    s = idx(round((START[0] - x0) / spacing), round((START[1] - y0) / spacing))
    f = idx(round((FINISH[0] - x0) / spacing), round((FINISH[1] - y0) / spacing))
    dist, pred = dijkstra(g, directed=True, indices=s, return_predecessors=True)
    path = [f]
    while path[-1] != s:
        path.append(pred[path[-1]])
    path = path[::-1]
    pts = np.array([(xs[p % n], ys[p // n]) for p in path])
    return pts, dist[f], (xs, ys)


def main():
    z, t = load_dem()
    z_at = sampler(z, t)
    x0, y0, size = t.c, t.f + t.e * z.shape[0], t.a * z.shape[1]

    coarse, t_coarse, (cx, cy) = solve(z_at, COARSE, x0, y0, size)
    fine, t_fine, _ = solve(z_at, FINE, x0, y0, size)

    fig, ax = plt.subplots(figsize=(8, 8.4), dpi=150)
    ex = x0 + (np.arange(z.shape[1]) + 0.5) * t.a
    ny = t.f + (np.arange(z.shape[0]) + 0.5) * t.e
    levels = np.arange(450, 530, 5)
    ax.contour(ex, ny, z, levels=levels, colors=BROWN, linewidths=0.6)
    ax.contour(ex, ny, z, levels=levels[levels % 25 == 0], colors=BROWN, linewidths=1.2)

    gx, gy = np.meshgrid(cx, cy)
    ax.scatter(gx, gy, s=3, color="#9a9a9a", zorder=2, label=None)
    ax.plot(*coarse.T, "-o", color=COARSE_C, lw=2, ms=4, zorder=3,
            label=f"{COARSE} m grid: {t_coarse / 60:.1f} min")
    ax.plot(*fine.T, color=PURPLE, lw=2.4, zorder=4,
            label=f"{FINE} m grid: {t_fine / 60:.1f} min")

    # orienteering start triangle and finish double circle
    ax.scatter(*START, marker="^", s=320, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)
    ax.scatter(*FINISH, s=330, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)
    ax.scatter(*FINISH, s=120, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)

    ax.set_xlim(x0, x0 + size)
    ax.set_ylim(y0, y0 + size)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.legend(loc="lower right", fontsize=9, framealpha=0.95)
    ax.set_title("Same leg, two grid spacings (grey dots = the 50 m grid)", fontsize=11,
                 color=INK, loc="left")
    ax.text(0, -0.03, "1 km x 1 km, Golden Plains LiDAR, 5 m contours. "
            "Running speed from slope only (Tobler's hiking function).",
            transform=ax.transAxes, fontsize=7.5, color="#6b6b6b", va="top")
    fig.tight_layout()
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT)
    print(f"wrote {OUT} | coarse {t_coarse/60:.2f} min, fine {t_fine/60:.2f} min")


if __name__ == "__main__":
    main()
