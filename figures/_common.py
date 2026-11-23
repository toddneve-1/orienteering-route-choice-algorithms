"""Shared set-up for the algorithm figures: terrain, leg and default runner."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import routechoice as rc  # noqa: E402

IMG = ROOT / "img"
SURROUNDS = 0.8                     # map shows +/- 0.8 km around the centre (magnetic north up)
START_XY, GOAL_XY = (-0.5, -0.5), (0.5, 0.5)   # km on the map, corner to corner


def setup():
    T = rc.load_terrain()
    start = rc.closest(*START_XY, T.X_rot, T.Y_rot)
    goal = rc.closest(*GOAL_XY, T.X_rot, T.Y_rot)
    return T, start, goal

# Risk settings used in the README figures (see routechoice/risk.py and costs.py)
APPROACH = dict(skill_parameter=8, ramp_m=150, outer_multiplier=0)    # approach risk zone
APPROACH_KW = dict(approach_feature=0.8, approach_downhill=1.0)       # easier along features, harder downhill
FLOOR_SCALE = 0.15                                                      # k: scales the risk every route pays
LONG_LEG = ((-37.468814, 143.917490), (-37.479690, 143.919915))         # start, control (lat, lon)


def load_long_leg():
    T = rc.load_terrain(ROOT / "data" / "golden_plains_2m.tif")
    M = rc.load_terrain(ROOT / "data" / "golden_plains_4m.tif")
    return T, M, T.index_of(*LONG_LEG[0]), T.index_of(*LONG_LEG[1])
