"""Load the terrain and set up the grid.

Coordinates follow contoursv3.py: X and Y are kilometres from the centre of the
area, row 0 is the southern edge (np.flipud), and maps are rotated so magnetic
north is up. Route calculations use the unrotated grid; the rotated
coordinates (X_rot, Y_rot) are only for drawing.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import rasterio
from pyproj import CRS, Transformer

DATA = Path(__file__).resolve().parents[1] / "data" / "golden_plains_lidar_3m.tif"


@dataclass
class Terrain:
    elevation: np.ndarray   # metres, row 0 = south
    X: np.ndarray           # km east of centre
    Y: np.ndarray           # km north of centre
    X_rot: np.ndarray       # km, rotated so magnetic north is up (for drawing)
    Y_rot: np.ndarray
    cell_m: float
    centre_lat: float
    centre_lon: float
    declination: float      # degrees east of true north
    rotation: float         # degrees: grid north -> magnetic north
    crs: object = None      # grid (MGA) coordinate system
    centre_e: float = 0.0   # grid metres of X = Y = 0
    centre_n: float = 0.0

    def index_of(self, lat, lon):
        """Grid (row, col) of the point nearest a latitude/longitude."""
        e, n = Transformer.from_crs("EPSG:4326", self.crs, always_xy=True).transform(lon, lat)
        return closest((e - self.centre_e) / 1000, (n - self.centre_n) / 1000, self.X, self.Y)

    def latlon_of(self, index):
        e = self.X[index] * 1000 + self.centre_e
        n = self.Y[index] * 1000 + self.centre_n
        lon, lat = Transformer.from_crs(self.crs, "EPSG:4326", always_xy=True).transform(e, n)
        return lat, lon


def magnetic_declination(lat, lon, alt_m, year=2025):
    import pyIGRF  # pyIGRF 0.3.3 (1.0.0 is missing its coefficients file)
    return pyIGRF.igrf_value(lat, lon, alt_m / 1000, year)[0]


def grid_convergence(lat, lon, crs):
    """Angle (degrees, clockwise) from grid north to true north at a point."""
    to_grid = Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    e0, n0 = to_grid.transform(lon, lat)
    e1, n1 = to_grid.transform(lon, lat + 0.01)
    return np.degrees(np.arctan2(e1 - e0, n1 - n0))


def rotate(X, Y, angle_deg):
    """Rotate so the direction `angle_deg` clockwise of grid north points up
    (same formula as contoursv3.py)."""
    d = np.radians(angle_deg)
    cos_d, sin_d = np.cos(d), np.sin(d)
    return cos_d * X - sin_d * Y, sin_d * X + cos_d * Y


def closest(x, y, X, Y):
    dist = (X - x) ** 2 + (Y - y) ** 2
    i, j = np.unravel_index(np.argmin(dist), X.shape)
    return int(i), int(j)


def load_terrain(path=DATA, year=2025):
    """Terrain from a single DEM file (default: the Golden Plains sample)."""
    with rasterio.open(path) as src:
        elevation = src.read(1).astype(float)
        t, crs = src.transform, CRS.from_user_input(src.crs)
    return terrain_from_grid(elevation, t, crs, year)


def terrain_at(lat, lon, size_km=2.0, cell_m=None, source="vicmap10", year=2025):
    """Terrain for a square of size_km around any point (see sources.elevation_around)."""
    from .sources import elevation_around
    elevation, t, crs = elevation_around(lat, lon, size_km, cell_m, source)
    return terrain_from_grid(elevation, t, crs, year)


def terrain_from_grid(elevation, t, crs, year=2025):
    """elevation: north-up array (row 0 = north) with affine transform t in crs."""
    crs = CRS.from_user_input(crs)
    elevation = np.flipud(elevation)  # row 0 = south, as in contoursv3.py
    rows, cols = elevation.shape
    cell_m = t.a

    # centre of the area, in grid (MGA) metres and lat/lon
    e_c = t.c + cell_m * cols / 2
    n_c = t.f + t.e * rows / 2
    lon_c, lat_c = Transformer.from_crs(crs, "EPSG:4326", always_xy=True).transform(e_c, n_c)

    x = (t.c + cell_m * (np.arange(cols) + 0.5) - e_c) / 1000
    y = (t.f + t.e * rows + cell_m * (np.arange(rows) + 0.5) - n_c) / 1000
    X, Y = np.meshgrid(x, y)

    alt = float(elevation[rows // 2, cols // 2])
    declination = magnetic_declination(lat_c, lon_c, alt, year)
    # Magnetic north relative to grid north = declination + grid convergence.
    rotation = declination + grid_convergence(lat_c, lon_c, crs)
    X_rot, Y_rot = rotate(X, Y, rotation)

    return Terrain(elevation, X, Y, X_rot, Y_rot, cell_m, lat_c, lon_c, declination, rotation,
                   crs, e_c, n_c)
