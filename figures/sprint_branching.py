"""Figures for high branching on the sprint leg (8 to 9).

  img/sprint_network.png         where the routes split and rejoin (the eight drawn routes plus
                                 every other sensible route up to 3 min)
  img/sprint_network_search.png  Dijkstra vs bi-directional on that network of branches
  img/sprint_off_edge.png        Dijkstra, bi-directional and A* when the search may run off the map

    python figures/sprint_branching.py
"""
import heapq
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage as ndi
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

from _common import IMG
from routechoice.report import mmss
from routechoice.sprint import M_PER_PX, Sprint
from sprint import ROUTES, circles, map_axes

SAME_M = 3.0      # routes within 3 m of each other are on the same line
JUNCTION_M = 12   # splits and merges within 12 m are the same junction
# finding more routes: the fastest route through each of a grid of points, kept if it is
LIMIT_S = 180     # no slower than 3 min,
GRID_M = 6        # (points every 6 m)
WINDOW_S = 15     # locally fastest: the 15 s either side of the point is within
WINDOW_TOL_S = 1  # 1 s of the fastest way between its ends (no detours out to the point and back),
NEW_M = 25        # and adds at least 25 m of line
NEW_GAP_M = 8     # more than 8 m from every route already kept


def walk(pred, a, b):
    p = [b]
    while p[-1] != a:
        p.append(pred[p[-1]])
    return p


def more_routes(sp, seeds):
    """Other sensible routes from 8 to 9 (see the settings above), beyond the seed routes."""
    s, g = sp.node("8"), sp.node("9")
    dS, pS = sp.time_from(s)
    dG, pG = sp.time_to(g)
    r, c = np.divmod(np.arange(sp.ny * sp.nx), sp.nx)
    k = int(GRID_M / sp.cell)
    cand = np.nonzero((dS + dG <= LIMIT_S) & (r % k == 0) & (c % k == 0))[0]
    cand = cand[np.argsort((dS + dG)[cand])]
    kept = [np.c_[sp.pixel(n)] * M_PER_PX for n, _ in seeds]
    union = cKDTree(np.concatenate(kept))
    found = []
    for w in cand:
        fw = walk(pS, s, w)[::-1]
        nodes = np.array(fw + walk(pG, g, w)[1:])
        secs = np.r_[dS[fw], dS[w] + dG[w] - dG[nodes[len(fw):]]]
        tw = secs[len(fw) - 1]
        i, j = np.searchsorted(secs, tw - WINDOW_S), min(np.searchsorted(secs, tw + WINDOW_S), len(nodes) - 1)
        if secs[j] - secs[i] > dijkstra(sp.G, indices=int(nodes[i]), limit=3 * WINDOW_S)[nodes[j]] + WINDOW_TOL_S:
            continue
        x, y, _ = resampled(sp, nodes, secs)
        P = np.c_[x, y] * M_PER_PX
        novel = np.r_[0, (union.query(P)[0] > NEW_GAP_M).astype(int), 0]
        st, en = np.nonzero(np.diff(novel) == 1)[0], np.nonzero(np.diff(novel) == -1)[0]
        if len(st) == 0 or (en - st).max() < NEW_M:
            continue
        kept.append(P)
        union = cKDTree(np.concatenate(kept))
        found.append((nodes, secs))
    return found


def resampled(sp, nodes, secs, step_m=1.0):
    x, y = sp.pixel(nodes)
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]) * M_PER_PX
    s = np.arange(0, d[-1], step_m)
    return np.interp(s, d, x), np.interp(s, d, y), np.interp(s, d, secs)


def junctions(R):
    """Points where any two routes come together or separate, clustered."""
    names, pts = list(R), []
    trees = {n: cKDTree(np.c_[R[n][0], R[n][1]]) for n in names}
    for a in names:
        for b in names:
            if a == b:
                continue
            (xa, ya, _), (xb, yb, _) = R[a], R[b]
            near = trees[b].query(np.c_[xa, ya])[0] < SAME_M / M_PER_PX
            near = ndi.binary_closing(ndi.binary_opening(near, np.ones(6)), np.ones(6))   # ignore flickers under 6 m
            for i in np.nonzero(np.diff(near.astype(int)))[0]:
                pts.append((xa[i], ya[i]))
    P, lab, k = np.array(pts), -np.ones(len(pts), int), 0
    for i in range(len(P)):
        if lab[i] >= 0:
            continue
        lab[i], todo = k, [i]
        while todo:
            j = todo.pop()
            for m in np.nonzero((lab < 0) & (np.hypot(*(P - P[j]).T) < JUNCTION_M / M_PER_PX))[0]:
                lab[m] = k
                todo.append(m)
        k += 1
    return [P[lab == i].mean(0) for i in range(k)]


def network(sp):
    """Route network: nodes (8, 9 and junctions) and segments, each with the routes that use it."""
    R, seeds = {}, []
    for name, via, _ in ROUTES:
        if name == "E":          # same line as the fastest
            continue
        seeds.append(sp.route("8", "9", via=via))
        R[name] = resampled(sp, *seeds[-1])
    extra = more_routes(sp, seeds)
    for i, (nodes, secs) in enumerate(extra):
        R[f"x{i}"] = resampled(sp, nodes, secs)
    print(f"  {len(seeds)} drawn routes + {len(extra)} more up to {mmss(LIMIT_S / 60)}")
    x8, y8 = (float(v) for v in sp.pixel(sp.node("8")))
    x9, y9 = (float(v) for v in sp.pixel(sp.node("9")))
    far = lambda p: min(np.hypot(p[0] - x8, p[1] - y8), np.hypot(p[0] - x9, p[1] - y9)) > 15 / M_PER_PX
    N = np.array([(x8, y8), (x9, y9)] + [p for p in junctions(R) if far(p)])
    edges = []                    # [u, v, routes, xy, seconds]
    for name, (x, y, t) in R.items():
        D = np.hypot(x[:, None] - N[None, :, 0], y[:, None] - N[None, :, 1])
        seq = sorted((int(np.argmin(D[:, k])), k) for k in range(len(N)) if D[:, k].min() < 8 / M_PER_PX)
        for (i0, u), (i1, v) in zip(seq, seq[1:]):
            xy = np.c_[x[i0:i1 + 1], y[i0:i1 + 1]]
            for e in edges:
                if (e[0], e[1]) == (u, v) and cKDTree(e[3]).query(xy)[0].mean() < 4 / M_PER_PX:
                    e[2].append(name)
                    break
            else:
                edges.append([u, v, [name], xy, t[i1] - t[i0]])
    return N, edges


def all_combinations(edges, limit=LIMIT_S):
    """Every way from 8 (node 0) to 9 (node 1) along the segments that never revisits a
    junction and takes no longer than `limit` seconds, fastest first."""
    out = defaultdict(list)
    for k, e in enumerate(edges):
        out[e[0]].append(k)
    found = []

    def walk_(u, path, seen, t):
        if u == 1:
            found.append((t, path))
            return
        for k in out[u]:
            v, dt = edges[k][1], edges[k][4]
            if v not in seen and t + dt <= limit:
                walk_(v, path + [k], seen | {v}, t + dt)
    walk_(0, [], {0}, 0.0)
    return sorted(found)


def network_figure(sp, N, edges):
    combos = all_combinations(edges)
    route_paths = defaultdict(list)
    for k, e in enumerate(edges):
        for r in e[2]:
            route_paths[r].append(k)
    known = {tuple(sorted(v)) for v in route_paths.values()}
    new = [(t, p) for t, p in combos if tuple(sorted(p)) not in known]
    splits = {u for u in range(len(N)) if sum(e[0] == u for e in edges) > 1}
    ts = np.array([t for t, _ in combos])
    print(f"  {len(N) - 2} junctions ({len(splits)} splits), {len(edges)} segments, {len(combos)} complete routes "
          f"up to {mmss(LIMIT_S / 60)} ({(ts <= ts[0] + 10).sum()} within 10 s of the fastest, "
          f"{(ts <= ts[0] + 20).sum()} within 20 s), {len(new)} not among the routes found")
    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=150)
    map_axes(ax, sp)
    for u, v, routes, xy, _ in edges:
        ax.plot(xy[:, 0], xy[:, 1], color="#1d3557", lw=1.2 + 0.5 * min(len(routes), 8), alpha=0.85,
                solid_capstyle="round", zorder=8)
    for t, p in new[:1]:
        xy = np.concatenate([edges[k][3] for k in p])
        ax.plot(xy[:, 0], xy[:, 1], color="#f0c800", lw=2.2, ls="--", zorder=9,
                label=f"Fastest combination that none of the routes found took: {mmss(t / 60)}")
    for k, (px, py) in enumerate(N[2:], start=2):
        col = "#e63946" if k in splits else "#2a9d8f"
        ax.plot(px, py, "o", ms=9, color=col, mec="white", mew=1.3, zorder=12)
    ax.plot([], [], "o", color="#e63946", label="Split (a decision)")
    ax.plot([], [], "o", color="#2a9d8f", label="Merge (routes rejoin)")
    ax.plot([], [], color="#1d3557", lw=3, label="Segment (thicker = used by more routes)")
    circles(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, fontsize=10, frameon=False)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.1)
    fig.savefig(IMG / "sprint_network.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_network.png")
    return combos, new


def network_search(N, edges, both_ways):
    """Dijkstra (both_ways=False) or bi-directional Dijkstra on the network of segments.
    Returns the segments examined from each end, and the order nodes were settled."""
    fw, bw = defaultdict(list), defaultdict(list)
    for k, (u, v, _, _, t) in enumerate(edges):
        fw[u].append((v, t, k))
        bw[v].append((u, t, k))
    dist = [{0: 0.0}, {1: 0.0}]
    heap = [[(0.0, 0)], [(0.0, 1)]]
    done, seen, order = [set(), set()], [set(), set()], []
    best = np.inf
    sides = (0, 1) if both_ways else (0,)
    while True:
        tops = [heap[i][0][0] if heap[i] else np.inf for i in sides]
        if both_ways and sum(tops) >= best or not both_ways and 1 in done[0]:
            break
        i = sides[int(np.argmin(tops))]
        d, u = heapq.heappop(heap[i])
        if u in done[i]:
            continue
        done[i].add(u)
        order.append((i, u))
        for v, t, k in (fw if i == 0 else bw)[u]:
            seen[i].add(k)
            if d + t < dist[i].get(v, np.inf):
                dist[i][v] = d + t
                heapq.heappush(heap[i], (d + t, v))
            if both_ways and v in dist[1 - i]:
                best = min(best, d + t + dist[1 - i][v])
    return seen, order


def network_search_figure(sp, N, edges):
    faint = (sp.img.astype(float) * 0.35 + 255 * 0.65).astype(np.uint8)
    fig, axes = plt.subplots(1, 2, figsize=(17, 5.8), dpi=130)
    cols = [("#0a8cd9",), ("#2a9d46", "#f08214")]
    for ax, both, col, name in zip(axes, (False, True), cols, ("Dijkstra", "Bi-directional")):
        seen, order = network_search(N, edges, both)
        map_axes(ax, sp, faint)
        for u, v, _, xy, _ in edges:
            ax.plot(xy[:, 0], xy[:, 1], color="#bbbbbb", lw=1.6, zorder=5)
        for side, ks in enumerate(seen):
            for k in ks:
                xy = edges[k][3]
                ax.plot(xy[:, 0], xy[:, 1], color=col[side], lw=2.6, zorder=6 + side, solid_capstyle="round")
        ax.plot(*N[2:].T, "o", ms=5, color="#333333", zorder=9)
        n = len(seen[0] | seen[1])
        ax.set_title(f"{name}: {n} of {len(edges)} segments examined", loc="left", fontsize=11)
        print(f"  {name}: {n} of {len(edges)} segments ({len(seen[0])} from 8, {len(seen[1])} from 9)")
        if both:   # one segment back from 9: the ways in become the targets
            for u, v, _, xy, _ in edges:
                if v == 1:
                    ax.plot(*N[u], "o", ms=13, mfc="none", mec="#f08214", mew=2.5, zorder=21)
            n_in = len({u for u, v, *_ in edges if v == 1})
            ax.set_title(f"{name}: {n} of {len(edges)} segments examined "
                         f"(circled: the {n_in} targets one segment back from 9)", loc="left", fontsize=11)
        circles(ax, lw=1.6)
    axes[1].plot([], [], color="#2a9d46", lw=3, label="from 8")
    axes[1].plot([], [], color="#f08214", lw=3, label="from 9")
    axes[1].legend(loc="lower left", fontsize=9, framealpha=0.95)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.93, bottom=0.01, wspace=0.02)
    fig.savefig(IMG / "sprint_network_search.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_network_search.png")


def padded(pad_m, cell=1.0, reach=2):
    """Sprint grid with open flat ground added around the map (and the white margin and
    information box opened), so the searches are not stopped by the edge of the screenshot."""
    sp = Sprint(cell=cell, reach=reach)
    s, g = divmod(sp.node("8"), sp.nx), divmod(sp.node("9"), sp.nx)
    yy = ((np.arange(sp.ny) + 0.5) * sp.f).astype(int)
    xx = ((np.arange(sp.nx) + 0.5) * sp.f).astype(int)
    white = ndi.binary_opening(sp.img.astype(int).min(-1) > 240, np.ones((15, 15)))
    onmap = np.flipud(~(white | (sp.classes == 5))[np.ix_(yy, xx)])
    p = int(pad_m / cell)
    sp.blocked = np.pad(sp.blocked & onmap, p, constant_values=False)
    sp.ny, sp.nx = sp.blocked.shape
    sp.G = sp._graph()
    sp.GT = sp.G.T.tocsr()
    return sp, p, (s[0] + p) * sp.nx + s[1] + p, (g[0] + p) * sp.nx + g[1] + p


def areas(sp, s, g):
    dS, dG = sp.time_from(s)[0], sp.time_to(g)[0]
    best = dS[g]
    h = sp.straight_line(np.arange(sp.ny * sp.nx), g)
    return best, dS, dG, {"Dijkstra": [dS <= best], "Bi-directional": [dS <= best / 2, dG <= best / 2],
                          "A*": [dS + h <= best]}


def off_edge_figure(pad_m=500):
    sp0 = Sprint(cell=1.0, reach=2)
    _, _, _, sets0 = areas(sp0, sp0.node("8"), sp0.node("9"))
    sp, p, s, g = padded(pad_m)
    best, dS, dG, sets = areas(sp, s, g)
    m2 = sp.cell ** 2
    count = lambda masks: int(np.logical_or.reduce(masks).sum())
    n0, n1 = count(sets0["Dijkstra"]), count(sets["Dijkstra"])
    print(f"  fastest {mmss(best / 60)} (1 m points, 16 directions)")
    for name in sets:
        a, b = count(sets0[name]), count(sets[name])
        print(f"  {name:15s} map only {a * m2:>9,.0f} m2 ({a / n0:.0%})   off the edge {b * m2:>9,.0f} m2 ({b / n1:.0%})")
    cols = {"Dijkstra": ["#0a8cd9"], "Bi-directional": ["#2a9d46", "#f08214"], "A*": ["#0a8cd9"]}
    fig, axes = plt.subplots(1, 3, figsize=(18, 5.6), dpi=120)
    ext = (p, p + sp.W / sp.f, p, p + sp.H / sp.f)
    crop = int(pad_m * 0.1)
    for ax, (name, masks) in zip(axes, sets.items()):
        ax.imshow(sp.img, extent=ext, zorder=1)
        ax.add_patch(plt.Rectangle((p, p), sp.W / sp.f, sp.H / sp.f, fill=False, ec="black", lw=1.2, zorder=3))
        for m, col in zip(masks, cols[name]):
            rgba = np.zeros((sp.ny, sp.nx, 4))
            rgba[m.reshape(sp.ny, sp.nx)] = list(matplotlib.colors.to_rgb(col)) + [0.45]
            ax.imshow(rgba, origin="lower", extent=(0, sp.nx, 0, sp.ny), zorder=2)
        ax.set_xlim(crop, sp.nx - crop); ax.set_ylim(crop * 2, sp.ny - crop * 2)
        ax.set_xticks([]); ax.set_yticks([])
        n = count(masks)
        share = "" if name == "Dijkstra" else f" ({n / n1:.0%} of Dijkstra)"
        ax.set_title(f"{name}: {n * m2:,.0f} m²{share}", loc="left", fontsize=11)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.92, bottom=0.01, wspace=0.02)
    fig.savefig(IMG / "sprint_off_edge.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_off_edge.png")


def main():
    sp = Sprint()
    N, edges = network(sp)
    network_figure(sp, N, edges)
    network_search_figure(sp, N, edges)
    off_edge_figure()


if __name__ == "__main__":
    main()
