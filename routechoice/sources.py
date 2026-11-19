"""Elevation for a square area around any point.

source = "vicmap10": the free Vicmap Elevation 10 m DEM (anywhere in Victoria),
                     fetched from the public Vicmap tile service.
source = file(s) or a folder: local DEM tiles, e.g. open LiDAR downloaded from
                     ELVIS (elevation.fsdf.org.au). Averaged to the cell size.

Returns elevation (north-up, row 0 = north), its affine transform and CRS
(the MGA zone of the point, GDA2020).
"""
import glob
import math
import os

import numpy as np
import rasterio
from pyproj import CRS, Transformer
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

VICMAP10 = ("https://tiles-ap1.arcgis.com/P744lA0wf4LlBZ84/arcgis/rest/services/"
            "Vicmap_10m_DEM/ImageServer/tile/{z}/{y}/{x}")
WEB_MERC_HALF = 20037508.342787  # tile origin offset (EPSG:3857)


def mga_crs(lon):
    """GDA2020 / MGA zone for a longitude (zone 54 = 138-144E, 55 = 144-150E)."""
    return CRS.from_epsg(7800 + int((lon + 180) // 6) + 1)


def fetch_vicmap10(crs, bounds, level=14):
    """Fetch and mosaic Vicmap 10 m DEM elevation tiles covering bounds (in crs)."""
    import lerc
    import requests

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
            mosaic[(r - r0) * 256:(r - r0 + 1) * 256,
                   (c - c0) * 256:(c - c0 + 1) * 256] = data[:256, :256]
    # corner-aligned samples -> shift the grid origin by half a pixel
    transform = from_origin(-WEB_MERC_HALF + c0 * tile_m - res / 2,
                            WEB_MERC_HALF - r0 * tile_m + res / 2, res, res)
    return mosaic, transform, CRS.from_epsg(3857)


def _local_files(source):
    paths = [source] if isinstance(source, (str, os.PathLike)) else list(source)
    files = []
    for p in map(str, paths):
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.tif")) + glob.glob(os.path.join(p, "*.asc")))
        else:
            files.append(p)
    if not files:
        raise SystemExit(f"No DEM files found in {source}")
    return files


def elevation_around(lat, lon, size_km=2.0, cell_m=None, source="vicmap10"):
    """Square of size_km around (lat, lon), on a grid cell_m apart, in the MGA zone."""
    crs = mga_crs(lon)
    e, n = Transformer.from_crs("EPSG:4326", crs, always_xy=True).transform(lon, lat)
    if cell_m is None:
        cell_m = 10.0 if source == "vicmap10" else 3.0
    width = int(round(size_km * 1000 / cell_m))
    half = width * cell_m / 2
    transform = from_origin(e - half, n + half, cell_m, cell_m)
    out = np.full((width, width), np.nan, np.float32)

    if source == "vicmap10":
        pad = 300
        src, st, scrs = fetch_vicmap10(crs, (e - half - pad, e + half + pad, n - half - pad, n + half + pad))
        reproject(src, out, src_transform=st, src_crs=scrs, dst_transform=transform, dst_crs=crs,
                  resampling=Resampling.bilinear, src_nodata=np.nan, dst_nodata=np.nan)
    else:
        for f in _local_files(source):
            with rasterio.open(f) as s:
                part = np.full_like(out, np.nan)
                src_res = abs(s.transform.a)
                reproject(rasterio.band(s, 1), part, dst_transform=transform, dst_crs=crs,
                          resampling=Resampling.average if cell_m > src_res else Resampling.bilinear,
                          dst_nodata=np.nan)
                out = np.where(np.isnan(out), part, out)

    missing = np.isnan(out).mean()
    if missing > 0:
        raise SystemExit(
            f"{100 * missing:.0f}% of the area has no elevation data for source {source!r}. "
            "Use source 'vicmap10' (all of Victoria), a smaller --size, or LiDAR tiles that cover the area.")
    return out.astype(float), transform, crs
