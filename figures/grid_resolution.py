"""Figure 2: a natural route (like a GPS track) approximated by moving between
grid points. Points far apart = poor approximation. Points close together =
close to the real route.

The natural route is the fastest route on a 5 m grid (slope-based running speed,
Tobler's hiking function), smoothed so it looks like a GPS track. It is then
approximated on each grid by stepping to the nearest grid point as you go.

    python figures/grid_resolution.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import rasterio
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

ROOT = Path(__file__).resolve().parents[1]
DEM = ROOT / "data" / "golden_plains_lidar_2m.tif"
OUT = ROOT / "img" / "grid_resolution.png"

START = (226700, 5848600)   # easting, northing (GDA2020 / MGA zone 55)
FINISH = (226100, 5848700)
SPACINGS = (50, 10)         # grid spacing for each panel, metres
MARGIN = 60                 # map area around the route, metres
MOVES = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1),
         (2, 1), (1, 2), (-1, 2), (-2, 1), (-2, -1), (-1, -2), (1, -2), (2, -1)]

PURPLE, BLUE, BROWN, INK, MUTED = "#a626a4", "#1f77b4", "#d2a27c", "#2b2b2b", "#6b6b6b"


def load_dem():
    with rasterio.open(DEM) as src:
        z = src.read(1).astype(float)
        t = src.transform
    return gaussian_filter(z, 1.0), t


def sampler(z, t):
    def f(e, n):
        col = (np.asarray(e) - t.c) / t.a - 0.5
        row = (np.asarray(n) - t.f) / t.e - 0.5
        return map_coordinates(z, [row, col], order=1, mode="nearest")
    return f


def fastest_route(z_at, spacing, x0, y0, size):
    """Fastest route on a grid: 16 neighbours, time from slope (Tobler)."""
    n = int(size // spacing) + 1
    xs, ys = x0 + np.arange(n) * spacing, y0 + np.arange(n) * spacing
    ii, jj = (a.ravel() for a in np.meshgrid(np.arange(n), np.arange(n)))
    rows, cols, costs = [], [], []
    for di, dj in MOVES:
        ok = (ii + di >= 0) & (ii + di < n) & (jj + dj >= 0) & (jj + dj < n)
        a_i, a_j, b_i, b_j = ii[ok], jj[ok], ii[ok] + di, jj[ok] + dj
        length = spacing * np.hypot(di, dj)
        k = max(2, int(np.ceil(length / 2)))
        t = np.linspace(0, 1, k + 1)[:, None]
        e = xs[a_i] + t * (xs[b_i] - xs[a_i])
        nn = ys[a_j] + t * (ys[b_j] - ys[a_j])
        h = z_at(e.ravel(), nn.ravel()).reshape(e.shape)
        slope = np.diff(h, axis=0) / (length / k)
        speed = 6.0 * np.exp(-3.5 * np.abs(slope + 0.05)) / 3.6  # m/s
        costs.append((length / k / speed).sum(axis=0))
        rows.append(a_j * n + a_i)
        cols.append(b_j * n + b_i)
    g = csr_matrix((np.concatenate(costs), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(n * n, n * n))
    node = lambda p: round((p[1] - y0) / spacing) * n + round((p[0] - x0) / spacing)
    s, f = node(START), node(FINISH)
    _, pred = dijkstra(g, indices=s, return_predecessors=True)
    path = [f]
    while path[-1] != s:
        path.append(pred[path[-1]])
    return np.array([(xs[p % n], ys[p // n]) for p in path[::-1]], float)


def resample(line, step=1.0):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    s = np.arange(0, d[-1], step)
    return np.c_[np.interp(s, d, line[:, 0]), np.interp(s, d, line[:, 1])]


def natural_track(z_at, x0, y0, size):
    """Fastest 5 m-grid route, smoothed to look like a GPS track."""
    pts = resample(fastest_route(z_at, 5, x0, y0, size), 1.0)
    smooth = np.c_[gaussian_filter1d(pts[:, 0], 12, mode="nearest"),
                   gaussian_filter1d(pts[:, 1], 12, mode="nearest")]
    smooth[0], smooth[-1] = START, FINISH
    return smooth


def snap(track, spacing, x0, y0):
    """Follow the track, stepping to whichever grid point is nearest."""
    ij = np.round((track - (x0, y0)) / spacing).astype(int)
    keep = np.r_[True, np.any(np.diff(ij, axis=0) != 0, axis=1)]
    nodes = [tuple(p) for p in ij[keep]]
    # allow diagonal steps: drop a corner point when its neighbours touch diagonally
    out = [nodes[0]]
    for i in range(1, len(nodes) - 1):
        a, c = out[-1], nodes[i + 1]
        if max(abs(a[0] - c[0]), abs(a[1] - c[1])) > 1:
            out.append(nodes[i])
    out.append(nodes[-1])
    return np.array(out) * spacing + (x0, y0)


def mean_gap(track, line):
    """Average distance from points on the track to the grid route."""
    a, b = line[:-1], line[1:]
    ab = b - a
    ap = track[:, None, :] - a[None]
    t = np.clip((ap * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
    d = np.hypot(*(ap - t[..., None] * ab).transpose(2, 0, 1))
    return d.min(axis=1).mean()


def main():
    z, t = load_dem()
    z_at = sampler(z, t)
    x0, y0, size = t.c, t.f + t.e * z.shape[0], t.a * z.shape[1]
    track = natural_track(z_at, x0, y0, size)

    # square map area centred on the route
    (cx, cy), half = track.mean(axis=0), np.ptp(track, axis=0).max() / 2 + MARGIN
    cx = np.clip(cx, x0 + half, x0 + size - half)
    cy = np.clip(cy, y0 + half, y0 + size - half)
    xmin, xmax, ymin, ymax = cx - half, cx + half, cy - half, cy + half
    ex = x0 + (np.arange(z.shape[1]) + 0.5) * t.a
    ny = t.f + (np.arange(z.shape[0]) + 0.5) * t.e
    levels = np.arange(450, 530, 5)

    fig, axes = plt.subplots(1, len(SPACINGS), figsize=(12, 6.6), dpi=150)
    for ax, sp in zip(axes, SPACINGS):
        ax.contour(ex, ny, z, levels=levels, colors=BROWN, linewidths=0.6)
        gx = np.arange(np.ceil((xmin - x0) / sp), np.floor((xmax - x0) / sp) + 1) * sp + x0
        gy = np.arange(np.ceil((ymin - y0) / sp), np.floor((ymax - y0) / sp) + 1) * sp + y0
        GX, GY = np.meshgrid(gx, gy)
        ax.scatter(GX, GY, s=12 if sp >= 25 else 2, color="#8c8c8c", zorder=2)

        grid_route = snap(track, sp, x0, y0)
        ax.plot(*track.T, color=PURPLE, lw=2.6, zorder=3, label="Actual route (GPS track)")
        ax.plot(*grid_route.T, "-o" if sp >= 25 else "-", color=BLUE, lw=1.8, ms=5,
                zorder=4, label="Route through grid points")
        ax.scatter(*START, marker="^", s=300, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)
        ax.scatter(*FINISH, s=300, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)
        ax.scatter(*FINISH, s=110, facecolor="none", edgecolor=PURPLE, lw=2, zorder=5)

        ax.set_xlim(xmin, xmax)
        ax.set_ylim(ymin, ymax)
        ax.set_aspect("equal")
        ax.set_xticks([]); ax.set_yticks([])
        ax.set_title(f"Grid points {sp} m apart", fontsize=12, color=INK, loc="left")
        ax.text(0, -0.04, f"Average gap between the two routes: {mean_gap(track, grid_route):.1f} m",
                transform=ax.transAxes, fontsize=9, color=MUTED, va="top")

    axes[0].legend(loc="upper right", fontsize=8.5, framealpha=0.95)
    fig.tight_layout()
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
