"""Run the route model for any location and save the figures.

Examples
--------
# Anywhere in Victoria, free Vicmap 10 m DEM (downloaded automatically):
python explore.py --lat -37.4871 --lon 144.4175

# Choose the start and control yourself (latitude,longitude):
python explore.py --start -37.4900,144.4100 --finish -37.4830,144.4250

# Use LiDAR tiles you've downloaded from ELVIS (a file, several files or a folder):
python explore.py --lat -37.474595 --lon 143.912855 --source path/to/tiles --cell 3

Writes the figures to out/<place>/ : route, Dijkstra vs A*, Dijkstra vs
bi-directional, A* vs bi-directional A*, risk, and results.md.
"""
import argparse
import math
import re
import sys
from pathlib import Path

import numpy as np

import routechoice as rc
from routechoice import report


def latlon(text):
    try:
        lat, lon = (float(v) for v in re.split(r"[,\s]+", text.strip()))
    except ValueError:
        raise argparse.ArgumentTypeError("use LAT,LON, e.g. -37.4871,144.4175")
    return lat, lon


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lat", type=float, help="centre latitude (or give --start and --finish)")
    ap.add_argument("--lon", type=float, help="centre longitude")
    ap.add_argument("--start", type=latlon, help="start as LAT,LON (default: south-west corner)")
    ap.add_argument("--finish", type=latlon, help="control as LAT,LON (default: north-east corner)")
    ap.add_argument("--size", type=float, help="area width in km (default 2, or larger to fit the leg)")
    ap.add_argument("--cell", type=float, help="metres between grid points (default 10 for vicmap10, 3 for LiDAR)")
    ap.add_argument("--source", nargs="+", default=["vicmap10"],
                    help="'vicmap10' (all of Victoria) or LiDAR file(s) / a folder of tiles")
    ap.add_argument("--steep-slope", type=float, default=10.5,
                    help="runner: how much uphill slows you (6 = fast uphill, 16 = slow uphill)")
    ap.add_argument("--gif", action="store_true", help="also save the Dijkstra animation (slower)")
    ap.add_argument("--out", help="output folder (default out/<lat>_<lon>)")
    # allow "--start -37.49,144.41": a negative latitude would otherwise look like an option
    argv = sys.argv[1:]
    for i, tok in enumerate(argv[:-1]):
        if tok in ("--start", "--finish") and argv[i + 1].startswith("-"):
            argv[i:i + 2] = [f"{tok}={argv[i + 1]}", ""]
    a = ap.parse_args([t for t in argv if t != ""])

    if (a.start is None) != (a.finish is None):
        ap.error("give both --start and --finish, or neither")
    if a.start:
        lat = a.lat if a.lat is not None else (a.start[0] + a.finish[0]) / 2
        lon = a.lon if a.lon is not None else (a.start[1] + a.finish[1]) / 2
    elif a.lat is not None and a.lon is not None:
        lat, lon = a.lat, a.lon
    else:
        ap.error("give --lat and --lon, or --start and --finish")

    size = a.size
    if size is None:
        size = 2.0
        if a.start:  # make the area big enough to hold the leg with some room around it
            k = 111.32
            far = max(math.hypot((p[0] - lat) * k, (p[1] - lon) * k * math.cos(math.radians(lat)))
                      for p in (a.start, a.finish))
            size = max(size, 2 * (far + 0.3) / 0.75)
    source = a.source[0] if a.source == ["vicmap10"] else a.source

    print(f"Loading terrain: {size:.1f} km square around {lat:.6f}, {lon:.6f} from "
          f"{'Vicmap 10 m DEM' if source == 'vicmap10' else 'local DEM files'} ...")
    T = rc.terrain_at(lat, lon, size_km=size, cell_m=a.cell, source=source)
    n = T.elevation.shape[0]
    print(f"  grid {n} x {n} = {n * n:,} points, {T.cell_m:g} m apart; "
          f"elevation {np.nanmin(T.elevation):.0f}-{np.nanmax(T.elevation):.0f} m; "
          f"magnetic north {T.rotation:.1f} deg from grid north")
    if n * n > 1_500_000:
        print("  (large grid: the searches may take a few minutes; try a larger --cell or smaller --size)")

    surrounds = report.map_half_width(T)
    if a.start:
        start, goal = T.index_of(*a.start), T.index_of(*a.finish)
        for name, idx in (("start", start), ("finish", goal)):
            if max(abs(T.X_rot[idx]), abs(T.Y_rot[idx])) > surrounds:
                print(f"  note: the {name} is outside the map square; increase --size to see it")
    else:
        start, goal = report.default_leg(T, surrounds)
    s_lat, s_lon = T.latlon_of(start)
    g_lat, g_lon = T.latlon_of(goal)
    print(f"  start  {s_lat:.6f},{s_lon:.6f}\n  finish {g_lat:.6f},{g_lon:.6f}")

    out = Path(a.out or f"out/{lat:.4f}_{lon:.4f}")
    out.mkdir(parents=True, exist_ok=True)

    print("Running the searches ...")
    times = rc.build_move_costs(T.elevation, T.X, T.Y, f_vectorised=rc.make_f(steep_slope=a.steep_slope))
    res = report.run_searches(T, start, goal, times)
    table = report.results_table(res)
    print(table)

    d = res["Dijkstra"]
    report.route_figure(T, start, goal, d["path"], d["cost"], surrounds, out / "route.png")
    report.comparison_figure(T, start, goal, res, ["Dijkstra", "A*"], surrounds, out / "astar.png")
    report.comparison_figure(T, start, goal, res, ["Dijkstra", "Bi-directional"], surrounds,
                             out / "bidirectional.png")
    report.comparison_figure(T, start, goal, res, ["A*", "Bi-directional A*"], surrounds,
                             out / "astar_bidirectional.png")
    report.risk_figure(T, start, goal, surrounds, out / "risk.png")
    if a.gif:
        report.dijkstra_gif(T, start, goal, d, surrounds, out / "dijkstra.gif")

    (out / "results.md").write_text(
        f"# Route model results\n\n"
        f"- Centre: {lat:.6f}, {lon:.6f}\n"
        f"- Start: {s_lat:.6f}, {s_lon:.6f}\n"
        f"- Finish: {g_lat:.6f}, {g_lon:.6f}\n"
        f"- Terrain: {'Vicmap 10 m DEM' if source == 'vicmap10' else ', '.join(map(str, a.source))}; "
        f"{size:.1f} km square, points {T.cell_m:g} m apart\n"
        f"- Runner: steep_slope = {a.steep_slope:g}\n"
        f"- Magnetic declination {T.declination:.2f} deg; map rotated {T.rotation:.2f} deg from grid north\n\n"
        f"{table}\n")
    print(f"Done: figures in {out}/")


if __name__ == "__main__":
    main()
