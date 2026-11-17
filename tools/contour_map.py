"""Contour-only map of a small area from a DEM.

Sources:
  vicmap10  - Vicmap Elevation 10m DEM (free, CC BY), fetched from the public
              Vicmap tile service. Works for anywhere in Victoria.
  <file>    - any local GeoTIFF / ESRI ASCII grid, e.g. an open LiDAR DEM
              downloaded manually from ELVIS (elevation.fsdf.org.au).

Raw values only: no smoothing, no filtering.

Usage:
  python contour_map.py --lat -37.472971 --lon 143.910153 --source vicmap10
  python contour_map.py --lat -37.472971 --lon 143.910153 --source path/to/dem.asc
"""
import argparse
import math

import lerc
import matplotlib.pyplot as plt
import numpy as np
import rasterio
import requests
from matplotlib.ticker import MultipleLocator
from pyproj import CRS, Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

VICMAP10 = ("https://tiles-ap1.arcgis.com/P744lA0wf4LlBZ84/arcgis/rest/services/"
            "Vicmap_10m_DEM/ImageServer/tile/{z}/{y}/{x}")
WEB_MERC_HALF = 20037508.342787  # tile origin offset (EPSG:3857)


def mga_crs(lon):
    """GDA2020 / MGA zone for a longitude (zone 54 = 138-144E, 55 = 144-150E)."""
    zone = int((lon + 180) // 6) + 1
    return CRS.from_epsg(7800 + zone)  # EPSG:7854 / 7855 / 7856


def target_grid(lat, lon, size_m, cell_m, crs=None, snap=None):
    """Square grid of size_m centred on the point, in MGA metres.

    snap=(x0, y0): align cell edges with a source raster's pixel grid, so
    nearest-neighbour sampling copies the raw cells unchanged.
    """
    crs = crs or mga_crs(lon)
    e, n = Transformer.from_crs(4326, crs, always_xy=True).transform(lon, lat)
    half = size_m / 2
    if snap:
        e = snap[0] + round((e - half - snap[0]) / cell_m) * cell_m + half
        n = snap[1] + round((n + half - snap[1]) / cell_m) * cell_m - half
    width = height = int(round(size_m / cell_m))
    transform = from_origin(e - half, n + half, cell_m, cell_m)
    return crs, transform, width, height, (e - half, e + half, n - half, n + half)


def fetch_vicmap10(crs, bounds, level=14):
    """Fetch and mosaic LERC elevation tiles covering the bounds (EPSG:3857)."""
    xmin, xmax, ymin, ymax = bounds
    to_merc = Transformer.from_crs(crs, 3857, always_xy=True)
    xs, ys = to_merc.transform([xmin, xmax, xmin, xmax], [ymin, ymin, ymax, ymax])
    res = 2 * WEB_MERC_HALF / 256 / 2 ** level
    tile_m = 256 * res
    c0 = int((min(xs) + WEB_MERC_HALF) // tile_m)
    c1 = int((max(xs) + WEB_MERC_HALF) // tile_m)
    r0 = int((WEB_MERC_HALF - max(ys)) // tile_m)
    r1 = int((WEB_MERC_HALF - min(ys)) // tile_m)

    mosaic = np.full(((r1 - r0 + 1) * 256, (c1 - c0 + 1) * 256), np.nan, np.float32)
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            resp = requests.get(VICMAP10.format(z=level, y=r, x=c), timeout=60)
            resp.raise_for_status()
            # Esri elevation tiles are 257x257: samples sit on tile corners and
            # the last row/column duplicates the neighbouring tile's first.
            _, data, mask = lerc.decode(resp.content)
            n = int(round(math.sqrt(np.asarray(data).size)))
            data = np.asarray(data, np.float32).reshape(n, n)
            if mask is not None:
                data[np.asarray(mask).reshape(n, n) == 0] = np.nan
            data = data[:256, :256]
            mosaic[(r - r0) * 256:(r - r0 + 1) * 256,
                   (c - c0) * 256:(c - c0 + 1) * 256] = data
    # corner-aligned samples -> shift the grid origin by half a pixel
    transform = from_origin(-WEB_MERC_HALF + c0 * tile_m - res / 2,
                            WEB_MERC_HALF - r0 * tile_m + res / 2, res, res)
    return mosaic, transform, CRS.from_epsg(3857)


def load_local(paths):
    """One file, several files or a folder of tiles -> one mosaic (raw values)."""
    import glob
    import os
    from rasterio.merge import merge

    files = []
    for p in paths:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.tif")) + glob.glob(os.path.join(p, "*.asc")))
        else:
            files.append(p)
    if not files:
        raise SystemExit("No DEM files found.")
    srcs = [rasterio.open(f) for f in files]
    data, transform = merge(srcs, nodata=np.nan, dtype="float32")
    crs = srcs[0].crs
    for s_ in srcs:
        s_.close()
    return data[0], transform, crs


def to_grid(src, src_transform, src_crs, crs, transform, width, height, resampling):
    out = np.full((height, width), np.nan, np.float32)
    reproject(src, out, src_transform=src_transform, src_crs=src_crs,
              dst_transform=transform, dst_crs=crs, resampling=resampling,
              src_nodata=np.nan, dst_nodata=np.nan)
    return out


def smooth(dem, sigma_m, cell_m):
    """Gaussian blur with sigma in metres; NaN-aware (gaps don't bleed in)."""
    from scipy.ndimage import gaussian_filter
    valid = np.isfinite(dem)
    sig = sigma_m / cell_m
    num = gaussian_filter(np.where(valid, dem, 0.0), sig, mode="nearest")
    den = gaussian_filter(valid.astype(float), sig, mode="nearest")
    out = num / np.where(den > 0, den, np.nan)
    out[~valid] = np.nan
    return out.astype(np.float32)


def contour_lines(x, y, dem, levels, min_loop):
    """Contour lines per level; closed loops smaller than min_loop m are dropped."""
    import contourpy
    gen = contourpy.contour_generator(x, y, dem, line_type="Separate")
    out, dropped = {}, 0
    for lev in levels:
        keep = []
        for ln in gen.lines(lev):
            closed = len(ln) > 2 and np.allclose(ln[0], ln[-1])
            if closed and min_loop:
                span = np.hypot(*(ln.max(axis=0) - ln.min(axis=0)))
                if span < min_loop:
                    dropped += 1
                    continue
            keep.append(ln)
        out[lev] = keep
    return out, dropped


def draw(dem, extent, interval, title, out_png, centre, offset=0.0, min_loop=0.0, note=""):
    xmin, xmax, ymin, ymax = extent
    h, w = dem.shape
    x = np.linspace(xmin, xmax, w, endpoint=False) + (xmax - xmin) / w / 2
    y = np.linspace(ymin, ymax, h, endpoint=False) + (ymax - ymin) / h / 2
    dem_up = dem[::-1]  # rows south -> north to match ascending y

    # contour heights are offset + k*interval (e.g. offset 2 -> 452, 457, 462...)
    lo = math.floor((np.nanmin(dem) - offset) / interval) * interval + offset
    hi = math.ceil((np.nanmax(dem) - offset) / interval) * interval + offset
    levels = np.arange(lo, hi + interval, interval)
    index = levels[np.isclose((levels - offset) % (interval * 5), 0)]  # every 5th line

    brown = "#b0581d"
    fig, ax = plt.subplots(figsize=(8, 8.6), dpi=150)
    from matplotlib.collections import LineCollection
    lines, dropped = contour_lines(x, y, dem_up, levels, min_loop)
    for lev, segs in lines.items():
        is_index = np.isclose((lev - offset) % (interval * 5), 0)
        ax.add_collection(LineCollection(segs, colors=brown, linewidths=1.3 if is_index else 0.6))
        if is_index and segs:  # one label on the longest line
            ln = max(segs, key=len)
            px, py = ln[len(ln) // 2]
            ax.text(px, py, f"{lev:g}", fontsize=6, color=brown, ha="center", va="center",
                    bbox=dict(fc="white", ec="none", pad=0.5))
    if dropped:
        note += f"; {dropped} loops < {min_loop:g} m removed"
    ax.plot(*centre, marker="o", ms=14, mfc="none", mec="#a626a4", mew=1.5)

    ax.set_xlim(xmin, xmax)
    ax.set_ylim(ymin, ymax)
    ax.set_aspect("equal")
    ax.xaxis.set_major_locator(MultipleLocator(250))
    ax.yaxis.set_major_locator(MultipleLocator(250))
    ax.tick_params(labelsize=6)
    ax.ticklabel_format(style="plain", useOffset=False)
    ax.grid(color="#cccccc", lw=0.4)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel(f"Easting (m), {interval:g} m contours (offset +{offset:g} m), "
                  f"index every {interval*5:g} m; "
                  f"elevation range {np.nanmin(dem):.1f}-{np.nanmax(dem):.1f} m{note}", fontsize=7)
    fig.tight_layout()
    fig.savefig(out_png)
    print("wrote", out_png)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lat", type=float, required=True)
    ap.add_argument("--lon", type=float, required=True)
    ap.add_argument("--size", type=float, default=1000, help="square side, metres")
    ap.add_argument("--interval", type=float, default=5)
    ap.add_argument("--offset", type=float, default=0,
                    help="shift contour heights, e.g. 2 -> 452, 457, 462 m")
    ap.add_argument("--source", nargs="+", default=["vicmap10"],
                    help="'vicmap10', or local DEM file(s) / a folder of tiles")
    ap.add_argument("--epsg", type=int, help="output CRS (default: MGA zone of the point, "
                    "or the LiDAR files' own CRS)")
    ap.add_argument("--cell", type=float, help="output cell size (default: native-ish)")
    ap.add_argument("--out", default="contours.png")
    ap.add_argument("--title", default=None)
    ap.add_argument("--smooth", type=float, default=0,
                    help="Gaussian blur, sigma in metres (e.g. 2). 0 = raw data")
    ap.add_argument("--min-loop", type=float, default=0,
                    help="drop closed contour loops smaller than this many metres across")
    a = ap.parse_args()

    out_crs = CRS.from_epsg(a.epsg) if a.epsg else None
    if a.source == ["vicmap10"]:
        cell = a.cell or 10
        crs, transform, w, h, ext = target_grid(a.lat, a.lon, a.size, cell, out_crs)
        pad = 200  # fetch a margin so the edges are fully covered
        src, st, scrs = fetch_vicmap10(crs, (ext[0] - pad, ext[1] + pad, ext[2] - pad, ext[3] + pad))
        resampling = Resampling.bilinear  # tiles are in Web Mercator, must regrid once
        title = a.title or "Vicmap Elevation 10 m DEM"
    else:
        src, st, scrs = load_local(a.source)
        cell = a.cell or abs(st.a)
        same = out_crs is None or out_crs == scrs
        crs, transform, w, h, ext = target_grid(
            a.lat, a.lon, a.size, cell, out_crs or scrs,
            snap=(st.c, st.f) if same and cell == abs(st.a) else None)
        resampling = Resampling.nearest  # aligned grid: copies raw cells
        title = a.title or f"LiDAR DEM ({cell:g} m)"

    dem = to_grid(src, st, scrs, crs, transform, w, h, resampling)
    if np.isnan(dem).all():
        raise SystemExit("No data in this area for the chosen source.")
    note = ""
    if a.smooth:
        dem = smooth(dem, a.smooth, cell)
        note = f"; smoothed (Gaussian sigma {a.smooth:g} m)"
    centre = Transformer.from_crs(4326, crs, always_xy=True).transform(a.lon, a.lat)
    draw(dem, ext, a.interval, f"{title}  ({a.size:g} m x {a.size:g} m, {CRS.from_user_input(crs).name})",
         a.out, centre, a.offset, a.min_loop, note)


if __name__ == "__main__":
    main()
