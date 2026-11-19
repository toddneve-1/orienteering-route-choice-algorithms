"""Figure for section 8: how the runner and the risk of a mistake change the route.

Left:  a runner who is fast uphill vs one who is slow uphill (make_f steep_slope 6 vs 16).
Right: no error vs error risk that ramps up near the control (make_error_grid).

    python figures/risk.py
"""
from _common import IMG, SURROUNDS, rc, setup
from routechoice import report

START_XY, GOAL_XY = (-0.30, 0.21), (0.27, -0.29)   # a leg where the choices differ


def main():
    T, _, _ = setup()
    start = rc.closest(*START_XY, T.X_rot, T.Y_rot)
    goal = rc.closest(*GOAL_XY, T.X_rot, T.Y_rot)
    report.risk_figure(T, start, goal, SURROUNDS, IMG / "risk.png")


if __name__ == "__main__":
    main()
