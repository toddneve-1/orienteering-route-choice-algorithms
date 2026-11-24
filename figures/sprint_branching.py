"""Figures for high branching on the sprint leg (8 to 9).

  img/sprint_network.png   where the eight routes split and rejoin, and a combination none of them took
  img/sprint_off_edge.png  Dijkstra, bi-directional and A* when the search may run off the map

    python figures/sprint_branching.py
"""
from collections import defaultdict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import ndimage as ndi

from _common import IMG
from routechoice.report import mmss
from routechoice.sprint import M_PER_PX, Sprint
from sprint import ROUTES, circles, map_axes

SAME_M = 3.0      # routes within 3 m of each other are on the same line
JUNCTION_M = 12   # splits and merges within 12 m are the same junction


def resampled(sp, nodes, secs, step_m=1.0):
    x, y = sp.pixel(nodes)
    d = np.concatenate([[0], np.cumsum(np.hypot(np.diff(x), np.diff(y)))]) * M_PER_PX
    s = np.arange(0, d[-1], step_m)
    return np.interp(s, d, x), np.interp(s, d, y), np.interp(s, d, secs)


def junctions(R):
    """Points where any two routes come together or separate, clustered."""
    names, pts = list(R), []
    for a in names:
        for b in names:
            if a == b:
                continue
            (xa, ya, _), (xb, yb, _) = R[a], R[b]
            near = np.hypot(xa[:, None] - xb[None], ya[:, None] - yb[None]).min(1) < SAME_M / M_PER_PX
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
    R = {}
    for name, via, _ in ROUTES:
        if name == "E":          # same line as the fastest
            continue
        R[name] = resampled(sp, *sp.route("8", "9", via=via))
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
                if (e[0], e[1]) == (u, v) and np.hypot(xy[:, None, 0] - e[3][None, :, 0],
                                                       xy[:, None, 1] - e[3][None, :, 1]).min(1).mean() < 4 / M_PER_PX:
                    e[2].append(name)
                    break
            else:
                edges.append([u, v, [name], xy, t[i1] - t[i0]])
    return N, edges


def all_combinations(edges):
    out = defaultdict(list)
    for k, e in enumerate(edges):
        out[e[0]].append(k)
    found = []

    def walk(u, path):
        if u == 1:
            found.append(path)
            return
        for k in out[u]:
            walk(edges[k][1], path + [k])
    walk(0, [])
    return sorted((sum(edges[k][4] for k in p), p) for p in found)


def network_figure(sp):
    N, edges = network(sp)
    combos = all_combinations(edges)
    drawn = {tuple(sorted(set(e[2][0] for e in edges)))}
    used = [tuple(k for k in p) for _, p in combos]
    # combinations that none of the eight routes follow from start to finish
    route_paths = defaultdict(list)
    for k, e in enumerate(edges):
        for r in e[2]:
            route_paths[r].append(k)
    known = {tuple(sorted(v)) for v in route_paths.values()}
    new = [(t, p) for t, p in combos if tuple(sorted(p)) not in known]
    splits = {u for u in range(len(N)) if sum(e[0] == u for e in edges) > 1}
    merges = {v for v in range(len(N)) if sum(e[1] == v for e in edges) > 1}
    print(f"  {len(N) - 2} junctions ({len(splits)} splits), {len(edges)} segments, "
          f"{len(combos)} complete routes, {len(new)} not among the eight")
    for t, p in combos:
        print(f"    {mmss(t / 60)}{'  (new)' if (t, p) in new else ''}")
    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=150)
    map_axes(ax, sp)
    for u, v, routes, xy, _ in edges:
        ax.plot(xy[:, 0], xy[:, 1], color="#1d3557", lw=1.5 + 1.2 * len(routes), alpha=0.85,
                solid_capstyle="round", zorder=8)
    for t, p in new[:1]:
        xy = np.concatenate([edges[k][3] for k in p])
        ax.plot(xy[:, 0], xy[:, 1], color="#f0c800", lw=2.2, ls="--", zorder=9,
                label=f"A combination none of the eight took: {mmss(t / 60)}")
    for k, (px, py) in enumerate(N[2:], start=2):
        col = "#e63946" if k in splits else "#2a9d8f"
        ax.plot(px, py, "o", ms=11, color=col, mec="white", mew=1.5, zorder=12)
    ax.plot([], [], "o", color="#e63946", label="Split (a decision)")
    ax.plot([], [], "o", color="#2a9d8f", label="Merge (routes rejoin)")
    ax.plot([], [], color="#1d3557", lw=3, label="Segment (thicker = used by more routes)")
    circles(ax)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=2, fontsize=10, frameon=False)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.1)
    fig.savefig(IMG / "sprint_network.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_network.png")
    return new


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
    network_figure(sp)
    off_edge_figure()


if __name__ == "__main__":
    main()
