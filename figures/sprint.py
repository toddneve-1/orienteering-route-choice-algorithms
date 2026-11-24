"""Figures for the sprint example (leg 8 to 9, flat ground, buildings and barriers).

  img/sprint_routes.png      eight routes within about 20 s of each other (high branching)
  img/sprint_race.gif        the same routes racing, with the Dijkstra search spreading
  img/sprint_time_steps.png  area searched by Dijkstra after 30 s, 1 min, ...
  img/sprint_search.png      area searched: Dijkstra, A* and bi-directional
  img/sprint_precalc.png     time to 9 from everywhere, and the extra time through each point

    python figures/sprint.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Circle
from PIL import Image, ImageDraw, ImageFont

from _common import IMG
from routechoice.report import mmss
from routechoice.sprint import CIRCLE_R, CIRCLE_W, CIRCLES, COURSE, Sprint

VIEW = (60, 1960, 180, 1240)          # x0, x1, y0, y1 of the map shown (pixels)
SEARCH = np.array([0, 140, 217])      # searched area colour
# Each route is the fastest one through its points (map pixels), in order.
ROUTES = [
    ("A", [(688, 263)], "#e67800"),                                  # north, round the top of the big building
    ("B", [(700, 636)], "#009646"),                                  # along the passage south of the wall
    ("C", [(766, 582), (1020, 490), (1210, 295)], "#c800a0"),        # as the fastest, then north to join A
    ("D", [(444, 1019)], "#5a3cc8"),                                 # south-west, then east along the bottom
    ("E", [(1197, 577)], "#00aabe"),                                 # through the gap below 4
    ("F", [(1030, 630), (1009, 829)], "#8c5a1e"),       # along B's passage, then down from 4 beside the building
    ("G", [(1363, 1158)], "#f0c800"),                                # south, past 1
    ("Fastest", [], "#dc0000"),
]


def rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))


def map_axes(ax, sp, base=None):
    x0, x1, y0, y1 = VIEW
    img = sp.img if base is None else base
    ax.imshow(img[y0:y1, x0:x1], extent=(x0, x1, y1, y0), interpolation="lanczos")
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0)
    ax.set_xticks([]); ax.set_yticks([])


def circles(ax, lw=2.6):
    """Control circles on top of the routes."""
    for x, y in CIRCLES:
        ax.add_patch(Circle((x, y), CIRCLE_R, fill=False, ec=np.array(COURSE) / 255, lw=lw, zorder=20))


def shade(sp, mask, colour=SEARCH, alpha=0.45):
    """Map image with the cells in `mask` shaded."""
    base = sp.img.astype(float)
    m = sp.to_pixels(mask)
    out = base.copy()
    out[m] = base[m] * (1 - alpha) + colour * alpha
    return out.astype(np.uint8)


def plot_route(ax, sp, nodes, **kw):
    x, y = sp.pixel(nodes)
    ax.plot(x, y, solid_capstyle="round", **kw)


def all_routes(sp):
    out = []
    for name, via, col in ROUTES:
        nodes, secs = sp.route("8", "9", via=via)
        out.append((name, via, col, nodes, secs))
        print(f"  {name:8s} {mmss(secs[-1] / 60)}  {sp.length_m(nodes):.0f} m")
    return out


def routes_figure(sp, routes):
    fig, ax = plt.subplots(figsize=(12, 7.5), dpi=150)
    map_axes(ax, sp)
    order = sorted(routes, key=lambda r: r[4][-1])
    for name, via, col, nodes, secs in routes[::-1]:
        lw = 3.2 if name == "Fastest" else 2.6
        plot_route(ax, sp, nodes, color=col, lw=lw, zorder=10 if name == "Fastest" else 8)
    circles(ax)
    handles = [Line2D([], [], color=col, lw=3) for name, via, col, nodes, secs in order]
    labels = [f"{name}: {mmss(secs[-1] / 60)}" + (" (same line as fastest)" if name == "E" else "")
              for name, via, col, nodes, secs in order]
    ax.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, -0.01), ncol=4, fontsize=10,
              frameon=False)
    ax.set_title("Leg 8 to 9: eight routes (flat ground, 5 min/km, 1:4000 assumed)", loc="left", fontsize=11)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.95, bottom=0.1)
    fig.savefig(IMG / "sprint_routes.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_routes.png")


def race_gif(sp, routes, step=2.0):
    x0, x1, y0, y1 = VIEW
    d8 = sp.time_from(sp.node("8"))[0]
    Dpx = sp.to_pixels(d8)
    best = min(r[4][-1] for r in routes)
    base = sp.img.astype(float)
    font = ImageFont.truetype("DejaVuSans-Bold.ttf", 34) if _has_font() else ImageFont.load_default()

    def xy(q):
        x, y = sp.pixel(q)
        return float(x) - x0, float(y) - y0

    def upto(nodes, secs, t):
        n = np.searchsorted(secs, t, side="right")
        pts = [xy(q) for q in nodes[:max(n, 1)]]
        if 0 < n < len(nodes):
            a, b = np.array(xy(nodes[n - 1])), np.array(xy(nodes[n]))
            pts.append(tuple(a + (t - secs[n - 1]) / (secs[n] - secs[n - 1]) * (b - a)))
        return pts

    frames = []
    for t in list(np.arange(0, best, step)) + [best]:
        fr = np.where((Dpx <= t)[..., None], base * 0.6 + SEARCH * 0.4, base).astype(np.uint8)
        im = Image.fromarray(fr[y0:y1, x0:x1])
        dr = ImageDraw.Draw(im)
        heads = []
        for name, via, col, nodes, secs in routes:
            pts = upto(nodes, secs, t)
            if len(pts) > 1:
                dr.line(pts, fill=rgb(col), width=8, joint="curve")
            heads.append((pts[-1], rgb(col)))
        for x, y in CIRCLES:   # control circles on top of the lines
            x, y = x - x0, y - y0
            dr.ellipse([x - CIRCLE_R, y - CIRCLE_R, x + CIRCLE_R, y + CIRCLE_R], outline=COURSE, width=CIRCLE_W + 2)
        for (hx, hy), col in heads:
            dr.ellipse([hx - 11, hy - 11, hx + 11, hy + 11], fill=col, outline=(0, 0, 0), width=2)
        s = int(round(t))
        dr.rectangle([10, 10, 420, 64], fill=(255, 255, 255))
        dr.text((22, 16), f"Race 8 → 9:  {s // 60}:{s % 60:02d}", fill=(20, 20, 20), font=font)
        frames.append(im.resize((im.width // 2, im.height // 2), Image.LANCZOS))
    # one palette for every frame, from the first and last frames plus the exact route colours
    w = frames[0].width
    swatch = Image.new("RGB", (w, 40))
    sd = ImageDraw.Draw(swatch)
    cols = [rgb(r[2]) for r in routes] + [COURSE, (0, 0, 0), (255, 255, 255)]
    for i, col in enumerate(cols):
        sd.rectangle([i * w // len(cols), 0, (i + 1) * w // len(cols), 40], fill=col)
    sample = Image.new("RGB", (w, frames[0].height * 2 + 40))
    sample.paste(frames[0], (0, 0)); sample.paste(frames[-1], (0, frames[0].height)); sample.paste(swatch, (0, 2 * frames[0].height))
    pal = sample.quantize(colors=160, method=Image.MEDIANCUT)
    frames = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    out = IMG / "sprint_race.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=[80] * (len(frames) - 1) + [4000],
                   loop=0, optimize=True)
    print("wrote", out, len(frames), "frames")


def _has_font():
    try:
        ImageFont.truetype("DejaVuSans-Bold.ttf", 10)
        return True
    except OSError:
        return False


def time_steps_figure(sp, fastest):
    d8 = sp.time_from(sp.node("8"))[0]
    best = fastest[4][-1]
    steps = [30, 60, 90, 120, best]
    fig, axes = plt.subplots(3, 2, figsize=(13, 11.2), dpi=120)
    cell_m2 = sp.cell ** 2
    for ax, t in zip(axes.ravel(), steps):
        map_axes(ax, sp, shade(sp, d8 <= t))
        area = np.sum(d8 <= t) * cell_m2
        if t == best:
            plot_route(ax, sp, fastest[3], color="#dc0000", lw=2.6, zorder=10)
            ax.set_title(f"{mmss(t / 60)}: control 9 reached ({area:,.0f} m² searched)", loc="left", fontsize=11)
        else:
            ax.set_title(f"{mmss(t / 60)} ({area:,.0f} m² searched)", loc="left", fontsize=11)
        circles(ax, lw=2)
    # all steps together as bands
    ax = axes[2, 1]
    base = sp.img.astype(float)
    cmap = plt.get_cmap("viridis")
    out = base.copy()
    edges = [0, 30, 60, 90, 120, best]
    Dpx = sp.to_pixels(d8)
    for i, (a, b) in enumerate(zip(edges, edges[1:])):
        m = (Dpx > a) & (Dpx <= b)
        out[m] = base[m] * 0.45 + np.array(cmap(i / 4)[:3]) * 255 * 0.55
    map_axes(ax, sp, out.astype(np.uint8))
    plot_route(ax, sp, fastest[3], color="#dc0000", lw=2.6, zorder=10)
    circles(ax, lw=2)
    ax.set_title("30 s bands (purple = first 30 s, yellow = last)", loc="left", fontsize=11)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.97, bottom=0.01, wspace=0.03, hspace=0.1)
    fig.savefig(IMG / "sprint_time_steps.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_time_steps.png")


def search_sets(sp):
    """Cells each search has to settle before it can stop (flat pace, so the straight
    line at that pace never overestimates and A* is exact)."""
    s, g = sp.node("8"), sp.node("9")
    dS, dG = sp.time_from(s)[0], sp.time_to(g)[0]
    best = dS[g]
    h = sp.straight_line(np.arange(sp.ny * sp.nx), g)
    return best, {
        "Dijkstra": (dS <= best,),
        "A*": (dS + h <= best,),
        "Bi-directional": (dS <= best / 2, dG <= best / 2),
    }


def search_figure(sp, fastest):
    best, sets = search_sets(sp)
    s, g = sp.node("8"), sp.node("9")
    n_dij = int(np.sum(sets["Dijkstra"][0]))
    fig, axes = plt.subplots(1, 3, figsize=(19, 4.1), dpi=120)
    rows = []
    for ax, (name, masks) in zip(axes, sets.items()):
        if len(masks) == 1:
            img = shade(sp, masks[0])
        else:
            img = shade(sp, masks[0], np.array([42, 157, 70]))
            img = shade_on(sp, img, masks[1], np.array([240, 130, 20]))
        map_axes(ax, sp, img)
        n = int(np.sum(np.logical_or.reduce(masks)))
        rows.append((name, n))
        plot_route(ax, sp, fastest[3], color="#dc0000", lw=2.2, zorder=10)
        if name == "A*":
            (xs, ys), (xg, yg) = sp.pixel(s), sp.pixel(g)
            ax.plot([xs, xg], [ys, yg], color="black", lw=1.4, ls="--", zorder=11)
        circles(ax, lw=1.6)
        share = "" if name == "Dijkstra" else f" ({100 * n / n_dij:.0f}% of Dijkstra)"
        ax.set_title(f"{name}: {n:,} points{share}", loc="left", fontsize=11)
    fig.subplots_adjust(left=0.005, right=0.995, top=0.92, bottom=0.01, wspace=0.02)
    fig.savefig(IMG / "sprint_search.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_search.png")
    for name, n in rows:
        print(f"  {name:15s} {n:,} points ({100 * n / n_dij:.0f}%)")


def shade_on(sp, img, mask, colour, alpha=0.45):
    m = sp.to_pixels(mask)
    out = img.astype(float)
    out[m] = out[m] * (1 - alpha) + colour * alpha
    return out.astype(np.uint8)


def precalc_figure(sp, fastest):
    s, g = sp.node("8"), sp.node("9")
    dS, dG = sp.time_from(s)[0], sp.time_to(g)[0]
    best = dS[g]
    fig, axes = plt.subplots(1, 2, figsize=(17, 5.2), dpi=120)
    x0, x1, y0, y1 = VIEW
    # left: time to 9 from everywhere
    ax = axes[0]
    map_axes(ax, sp)
    T9 = sp.to_pixels(np.where(np.isfinite(dG), dG, np.nan))[y0:y1, x0:x1]
    T9 = np.ma.masked_invalid(np.where(sp.to_pixels(sp.blocked)[y0:y1, x0:x1], np.nan, T9))
    im = ax.imshow(T9, extent=(x0, x1, y1, y0), cmap="viridis_r", alpha=0.55, vmin=0, vmax=180, zorder=3)
    cs = ax.contour(np.arange(x0, x1), np.arange(y0, y1), T9.filled(np.nan), levels=np.arange(30, 181, 30),
                    colors="black", linewidths=0.8, zorder=4)
    ax.clabel(cs, fmt=lambda v: mmss(v / 60), fontsize=8)
    circles(ax, lw=1.8)
    ax.set_title("Pre-calculated: time to 9 from every point", loc="left", fontsize=11)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01, label="seconds to 9")
    # right: extra time to go through each point (time from 8 + time to 9 - fastest)
    ax = axes[1]
    map_axes(ax, sp)
    extra = sp.to_pixels(dS + dG - best)[y0:y1, x0:x1]
    extra = np.ma.masked_where(~np.isfinite(extra) | (extra > 30), extra)
    im = ax.imshow(extra, extent=(x0, x1, y1, y0), cmap="magma", alpha=0.7, vmin=0, vmax=30, zorder=3)
    plot_route(ax, sp, fastest[3], color="#00d0ff", lw=1.6, zorder=10)
    circles(ax, lw=1.8)
    ax.set_title("Extra time for the best route through each point (up to 30 s)", loc="left", fontsize=11)
    fig.colorbar(im, ax=ax, fraction=0.03, pad=0.01, label="seconds slower than the fastest route")
    fig.subplots_adjust(left=0.005, right=0.97, top=0.93, bottom=0.01, wspace=0.08)
    fig.savefig(IMG / "sprint_precalc.png")
    plt.close(fig)
    print("wrote", IMG / "sprint_precalc.png")


def main():
    sp = Sprint()
    print(f"grid {sp.nx} x {sp.ny} cells of {sp.cell} m, {len(sp.moves)} directions")
    routes = all_routes(sp)
    fastest = routes[-1]
    routes_figure(sp, routes)
    race_gif(sp, routes)
    time_steps_figure(sp, fastest)
    search_figure(sp, fastest)
    precalc_figure(sp, fastest)


if __name__ == "__main__":
    main()
