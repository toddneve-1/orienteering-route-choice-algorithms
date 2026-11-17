"""Figure 1: a route planner's view of the world - towns (nodes), roads (edges)
and a travel time on each road. Times are rounded and illustrative.

    python figures/road_network.py
"""
import heapq
import math
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parents[1] / "img" / "road_network.png"

TOWNS = {  # (lat, lon), approximate town centres
    "Ballarat": (-37.562, 143.850),
    "Creswick": (-37.425, 143.894),
    "Daylesford": (-37.343, 144.142),
    "Maryborough": (-37.047, 143.739),
    "Castlemaine": (-37.064, 144.217),
    "Bendigo": (-36.757, 144.279),
}
ROADS = [  # (a, b, minutes) - illustrative
    ("Ballarat", "Creswick", 20),
    ("Creswick", "Daylesford", 25),
    ("Daylesford", "Castlemaine", 35),
    ("Castlemaine", "Bendigo", 35),
    ("Creswick", "Maryborough", 40),
    ("Ballarat", "Daylesford", 50),
    ("Maryborough", "Castlemaine", 40),
    ("Maryborough", "Bendigo", 65),
]
START, END = "Ballarat", "Bendigo"

ROUTE = "#a626a4"  # orienteering course purple
ROAD, CASING, INK, MUTED, LAND = "#c9c4b8", "#ffffff", "#2b2b2b", "#6b6b6b", "#f4f1ea"


def xy(town):
    lat, lon = TOWNS[town]
    return lon * math.cos(math.radians(-37.2)), lat


def neighbours():
    g = {t: [] for t in TOWNS}
    for a, b, m in ROADS:
        g[a].append((b, m))
        g[b].append((a, m))
    return g


def all_routes(g, node, end, seen):
    """Every route that never revisits a town (what brute force would check)."""
    if node == end:
        yield [node]
        return
    for nxt, _ in g[node]:
        if nxt not in seen:
            for rest in all_routes(g, nxt, end, seen | {nxt}):
                yield [node] + rest


def dijkstra(g, start, end):
    best, prev, pq = {start: 0}, {}, [(0, start)]
    while pq:
        d, u = heapq.heappop(pq)
        if u == end:
            break
        if d > best[u]:
            continue
        for v, m in g[u]:
            if d + m < best.get(v, math.inf):
                best[v], prev[v] = d + m, u
                heapq.heappush(pq, (d + m, v))
    path = [end]
    while path[-1] != start:
        path.append(prev[path[-1]])
    return path[::-1], best[end]


def main():
    g = neighbours()
    routes = list(all_routes(g, START, END, {START}))
    path, total = dijkstra(g, START, END)
    on_path = {frozenset(p) for p in zip(path, path[1:])}

    fig, ax = plt.subplots(figsize=(7, 8), dpi=160)
    fig.patch.set_facecolor(LAND)
    ax.set_facecolor(LAND)

    for a, b, m in ROADS:
        (x1, y1), (x2, y2) = xy(a), xy(b)
        hot = frozenset((a, b)) in on_path
        ax.plot([x1, x2], [y1, y2], color=CASING, lw=9, solid_capstyle="round", zorder=1)
        ax.plot([x1, x2], [y1, y2], color=ROUTE if hot else ROAD, lw=5 if hot else 4,
                solid_capstyle="round", zorder=2)
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, f"{m} min", ha="center", va="center",
                fontsize=9, color=ROUTE if hot else INK, weight="bold" if hot else "normal",
                bbox=dict(boxstyle="round,pad=0.35", fc="white",
                          ec=ROUTE if hot else ROAD, lw=1), zorder=4)

    for t in TOWNS:
        x, y = xy(t)
        big = t in (START, END)
        ax.scatter(x, y, s=170 if big else 90, color=INK if big else "white",
                   edgecolor=INK, lw=1.5, zorder=5)
        dx = -0.012 if t in ("Maryborough", "Ballarat", "Creswick") else 0.012
        ax.text(x + dx, y + 0.012, t, fontsize=11 if big else 10,
                weight="bold" if big else "normal", color=INK,
                ha="right" if dx < 0 else "left", va="bottom", zorder=6)

    ax.set_aspect("equal")
    ax.margins(0.18)
    ax.axis("off")
    ax.set_title(f"{START} to {END}: {len(routes)} possible routes", fontsize=13,
                 color=INK, loc="left", pad=12)
    fig.text(0.04, 0.035,
             f"Fastest: {' > '.join(path)} = {total} min.\n"
             "Each road is an edge with a travel time; each town is a node. "
             "Times are illustrative.",
             fontsize=8.5, color=MUTED, va="bottom")
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    OUT.parent.mkdir(exist_ok=True)
    fig.savefig(OUT, facecolor=fig.get_facecolor())
    print("wrote", OUT, "| routes:", len(routes), "| fastest:", path, total)


if __name__ == "__main__":
    main()
