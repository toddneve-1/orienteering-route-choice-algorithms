"""Figure for section 8: how the runner and the risk of a mistake change the route.

Left:  a runner who is fast uphill vs one who is slow uphill (make_f steep_slope 6 vs 16).
Right: no error vs error risk that ramps up near the control (make_error_grid).

    python figures/risk.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _common import IMG, SURROUNDS, rc, setup
from routechoice import plotting as rp

START_XY, GOAL_XY = (-0.30, 0.21), (0.27, -0.29)   # a leg where the choices differ
OUT = IMG / "risk.png"


def main():
    T, _, _ = setup()
    start = rc.closest(*START_XY, T.X_rot, T.Y_rot)
    goal = rc.closest(*GOAL_XY, T.X_rot, T.Y_rot)

    def route(error_grid=None, **pace):
        times = rc.build_move_costs(T.elevation, T.X, T.Y, f_vectorised=rc.make_f(**pace),
                                    error_grid=error_grid)
        return rc.dijkstra_directional(start, goal, times)

    fast, t_fast = route(steep_slope=6)
    slow, t_slow = route(steep_slope=16)
    plain, t_plain = route()
    err = rc.make_error_grid(T.X_rot, T.Y_rot, goal)
    careful, t_careful = route(error_grid=err)

    fig, axes = plt.subplots(1, 2, figsize=(13, 6.9), dpi=130)
    a, b = axes
    rp.base_map(T, SURROUNDS, ax=a, title="Runner: fast vs slow uphill")
    rp.route(a, T, fast, color="#e63946", lw=2.4, zorder=5, label=f"Fast uphill ({t_fast:.1f} min)")
    rp.route(a, T, slow, color="#1d3557", lw=2.4, zorder=5, label=f"Slow uphill ({t_slow:.1f} min)")

    rp.base_map(T, SURROUNDS, ax=b, title="Risk of a mistake near the control")
    ramp = np.ma.masked_less_equal(err, err.min() * 1.01)
    b.contourf(T.X_rot, T.Y_rot, ramp, levels=8, cmap="Oranges", alpha=0.35, zorder=2)
    rp.route(b, T, plain, color="#1d3557", lw=2.4, zorder=5, label=f"No error ({t_plain:.1f} min)")
    rp.route(b, T, careful, color="#e76f51", lw=2.4, zorder=5,
             label=f"Error risk near control ({t_careful:.1f} min expected)")

    for ax in axes:
        rp.course(ax, T, start, goal)
        ax.legend(loc="lower left", fontsize=9, framealpha=0.95)
    fig.subplots_adjust(left=0.01, right=0.99, bottom=0.01, top=0.94, wspace=0.04)
    fig.savefig(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
