"""Shared set-up for the algorithm figures: terrain, leg and default runner."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import routechoice as rc  # noqa: E402

IMG = ROOT / "img"
SURROUNDS = 0.8                     # map shows +/- 0.8 km around the centre (magnetic north up)
START_XY, GOAL_XY = (-0.5, -0.5), (0.5, 0.5)   # km on the map, corner to corner

# colours
FORWARD = "#2a9d8f"   # searched from the start
BACKWARD = "#e9a23b"  # searched from the control
ROUTE = "#1d3557"


def setup():
    T = rc.load_terrain()
    start = rc.closest(*START_XY, T.X_rot, T.Y_rot)
    goal = rc.closest(*GOAL_XY, T.X_rot, T.Y_rot)
    return T, start, goal
