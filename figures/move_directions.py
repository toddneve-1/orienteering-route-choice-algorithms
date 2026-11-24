"""Figure: how far you get in the same time on open flat ground, by the number of move
directions allowed from each point (8, 16 or 48).

  img/move_directions.png

    python figures/move_directions.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

from _common import IMG
from routechoice.sprint import directions

N = 121          # cells across
TIMES = (16, 32, 48)


def distance_grid(moves):
    """Grid distance (in cells) from the centre of an open N x N grid."""
    idx = np.arange(N * N).reshape(N, N)
    rows, cols, vals = [], [], []
    for dr, dc in moves:
        r0, c0 = np.mgrid[max(0, -dr):min(N, N - dr), max(0, -dc):min(N, N - dc)]
        rows.append(idx[r0, c0].ravel()); cols.append(idx[r0 + dr, c0 + dc].ravel())
        vals.append(np.full(r0.size, np.hypot(dr, dc)))
    G = csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(N * N, N * N))
    return dijkstra(G, indices=N * N // 2).reshape(N, N)


def worst_extra(moves):
    """Largest extra distance (fraction) for any straight line, using the two nearest directions."""
    ang = np.sort(np.arctan2([m[0] for m in moves], [m[1] for m in moves]))
    gaps = np.diff(np.append(ang, ang[0] + 2 * np.pi))
    return 1 / np.cos(gaps.max() / 2) - 1


def main():
    c = N // 2
    fig, axes = plt.subplots(1, 3, figsize=(14, 5), dpi=130)
    for ax, (reach, name) in zip(axes, [(1, "8 directions"), (2, "16 directions"), (4, "48 directions")]):
        moves = directions(reach)
        D = distance_grid(moves)
        yy, xx = np.mgrid[:N, :N]
        ax.contour(xx - c, yy - c, D, levels=TIMES, colors="#dc0000", linewidths=1.8)
        for r in TIMES:
            ax.add_patch(plt.Circle((0, 0), r, fill=False, ls="--", lw=1, ec="#555555"))
        for dr, dc in moves:   # the move directions from the centre
            h = np.hypot(dr, dc)
            ax.plot([0, 10 * dc / h], [0, 10 * dr / h], color="#1d3557", lw=0.8)
        ax.set_xlim(-c, c); ax.set_ylim(-c, c); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([])
        extra = worst_extra(moves)
        ax.set_title(f"{name}: up to {100 * extra:.1f}% further", loc="left", fontsize=11)
        print(f"{name}: worst extra distance {100 * extra:.2f}%")
    axes[0].plot([], [], color="#dc0000", lw=1.8, label="Points reached in the same time")
    axes[0].plot([], [], color="#555555", ls="--", lw=1, label="True circle (any direction)")
    axes[0].legend(loc="lower left", fontsize=9, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.01, wspace=0.04)
    fig.savefig(IMG / "move_directions.png")
    print("wrote", IMG / "move_directions.png")


if __name__ == "__main__":
    main()
