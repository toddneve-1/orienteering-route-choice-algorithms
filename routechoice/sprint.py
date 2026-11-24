"""Sprint legs on a scanned map: flat ground, buildings and barriers.

The map image is classified into areas you can and can't cross (data/sprint/barriers.png,
one value per pixel, see CLASSES). The ground is treated as flat, so the time for a move
is just its length at a fixed pace. Searches use scipy's Dijkstra on a sparse graph, which
is much faster than the pure Python searches in search.py for a grid this size.

    from routechoice.sprint import Sprint
    sp = Sprint()                                  # 0.5 m cells, 48 directions
    nodes, secs = sp.route("8", "9")               # fastest route, seconds at each point
    nodes, secs = sp.route("8", "9", via=[(766, 582)])   # through a point (map pixels)
"""
from functools import lru_cache
from math import gcd
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra

DATA = Path(__file__).resolve().parents[1] / "data" / "sprint"

M_PER_PX = 120 / 502   # magnetic north lines are 30 mm (120 m at an assumed 1:4000) and 502 px apart
CLASSES = {0: "open", 1: "building", 2: "out of bounds (olive green)", 3: "wall",
           4: "out of bounds (hatched)", 5: "map information box", 6: "marked barrier",
           7: "marked passage"}
BLOCKED = (1, 2, 3, 4, 5, 6)
LINES = (3, 6)        # walls and marked barriers: thin, so any part of a cell blocks it
CONTROLS = {"8": (230, 565), "9": (1787, 884)}   # control centres, map pixels
# every control circle on the map (x, y), radius CIRCLE_R px, ring CIRCLE_W px wide, in COURSE purple
CIRCLES = [(228, 564), (1786, 888), (478, 348), (934, 304), (1118, 432), (1262, 474),
           (1074, 1080), (1230, 1130), (1704, 986), (1620, 1274), (714, 2)]
CIRCLE_R, CIRCLE_W, COURSE = 50, 6, (165, 30, 200)


def directions(reach):
    """Moves to every point up to `reach` cells away whose offsets share no common factor
    (longer moves in the same direction are repeats). reach=2 gives the 16 moves used for
    terrain (8 compass directions and 8 knight's moves); reach=4 gives 48."""
    return [(dr, dc) for dr in range(-reach, reach + 1) for dc in range(-reach, reach + 1)
            if (dr, dc) != (0, 0) and gcd(abs(dr), abs(dc)) == 1]


class Sprint:
    def __init__(self, cell=0.5, reach=4, pace=5.0, image=DATA / "map.webp", barriers=DATA / "barriers.png"):
        self.cell, self.reach, self.pace = cell, reach, pace
        self.img = np.asarray(Image.open(image).convert("RGB"))
        self.classes = np.asarray(Image.open(barriers))
        self.H, self.W = self.classes.shape
        self.f = cell / M_PER_PX                      # map pixels per cell
        self.ny, self.nx = int(self.H / self.f), int(self.W / self.f)
        yy = ((np.arange(self.ny) + 0.5) * self.f).astype(int)
        xx = ((np.arange(self.nx) + 0.5) * self.f).astype(int)
        # a cell is blocked if more than half of it is a blocked area, or any of it is a
        # line barrier (wall or marked barrier), so thin lines can't be slipped through (row 0 = south)
        size = int(np.ceil(self.f))
        frac = ndi.uniform_filter(np.isin(self.classes, BLOCKED).astype(float), size=size)
        line = ndi.maximum_filter(np.isin(self.classes, LINES), size=size)
        blocked = np.flipud((frac[np.ix_(yy, xx)] > 0.5) | line[np.ix_(yy, xx)])
        off_map = ndi.binary_opening(self.img.astype(int).min(-1) > 240, np.ones((15, 15)))  # white margin
        self.blocked = blocked | np.flipud(off_map[np.ix_(yy, xx)])
        self.moves = directions(reach)
        self.G = self._graph()
        self.GT = self.G.T.tocsr()
        self.open = np.nonzero(~self.blocked.ravel())[0]

    def _graph(self):
        """One edge per move that neither ends in nor passes through a blocked cell."""
        ny, nx, P = self.ny, self.nx, self.reach + 1
        pad = np.pad(self.blocked, P, constant_values=True)
        idx = np.arange(ny * nx).reshape(ny, nx)
        sec_per_cell = self.pace * 60 * self.cell / 1000
        rows, cols, vals = [], [], []
        for dr, dc in self.moves:
            hit = self.blocked.copy()
            for t in np.linspace(0, 1, 4 * self.reach + 1)[1:]:   # cells along the move, rounding both ways
                for rr, cc in {(int(np.floor(t * dr)), int(np.floor(t * dc))), (int(np.ceil(t * dr)), int(np.ceil(t * dc)))}:
                    hit |= pad[P + rr:P + rr + ny, P + cc:P + cc + nx]
            r0, c0 = np.nonzero(~hit)
            rows.append(idx[r0, c0].astype(np.int32))
            cols.append(idx[r0 + dr, c0 + dc].astype(np.int32))
            vals.append(np.full(len(r0), np.hypot(dr, dc) * sec_per_cell, np.float32))
        n = ny * nx
        return csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n))

    # --- points --------------------------------------------------------------------
    def node(self, where):
        """Nearest open cell to a control name or a map pixel (x, y)."""
        px, py = CONTROLS[where] if isinstance(where, str) else where
        r, c = int((self.H - py) / self.f), int(px / self.f)
        orr, occ = np.divmod(self.open, self.nx)
        return int(self.open[np.argmin((orr - r) ** 2 + (occ - c) ** 2)])

    def pixel(self, nodes):
        """Map pixel (x, y) of cell centres."""
        r, c = np.divmod(np.asarray(nodes), self.nx)
        return (c + 0.5) * self.f, self.H - (r + 0.5) * self.f

    def to_pixels(self, grid):
        """Spread a per-cell array over the map image."""
        ri = np.clip(((self.H - np.arange(self.H) - 0.5) / self.f).astype(int), 0, self.ny - 1)
        ci = np.clip((np.arange(self.W) / self.f).astype(int), 0, self.nx - 1)
        return np.asarray(grid).reshape(self.ny, self.nx)[np.ix_(ri, ci)]

    def straight_line(self, a, b):
        """Seconds for the straight line between two cells at the flat pace (the A* heuristic)."""
        (ra, ca), (rb, cb) = np.divmod(np.asarray(a), self.nx), np.divmod(b, self.nx)
        return np.hypot(ra - rb, ca - cb) * self.pace * 60 * self.cell / 1000

    # --- searches ------------------------------------------------------------------
    @lru_cache(maxsize=16)
    def time_from(self, node):
        """Seconds from `node` to every cell, and predecessors (Dijkstra)."""
        return dijkstra(self.G, indices=node, return_predecessors=True)

    @lru_cache(maxsize=16)
    def time_to(self, node):
        """Seconds from every cell to `node` (Dijkstra backwards), and successors."""
        return dijkstra(self.GT, indices=node, return_predecessors=True)

    @staticmethod
    def _walk(pred, a, b):
        p = [b]
        while p[-1] != a:
            p.append(pred[p[-1]])
        return p

    def route(self, start, goal, via=()):
        """Fastest route start -> each via point in turn -> goal.
        Returns the cells and the seconds elapsed at each."""
        pts = [self.node(w) for w in (start, *via, goal)]
        nodes, secs = [pts[0]], [0.0]
        for a, b in zip(pts, pts[1:]):
            d, pred = self.time_from(a)
            seg = self._walk(pred, a, b)[::-1][1:]
            t0 = secs[-1]
            nodes += seg
            secs += list(t0 + d[seg])
        return np.array(nodes), np.array(secs)

    def length_m(self, nodes):
        r, c = np.divmod(np.asarray(nodes), self.nx)
        return float(np.hypot(np.diff(r), np.diff(c)).sum() * self.cell)
