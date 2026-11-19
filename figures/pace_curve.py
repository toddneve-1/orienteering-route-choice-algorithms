"""Figure: running pace vs gradient (routechoice.pace), for three runners.

    python figures/pace_curve.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from _common import IMG, rc

OUT = IMG / "pace_curve.png"


def main():
    g = np.linspace(-0.5, 0.5, 1001)
    fig, ax = plt.subplots(figsize=(7.5, 4.2), dpi=150)
    for steep, name, colour in [(6, "Fast uphill", "#e63946"), (10.5, "Default", "#555555"),
                                (16, "Slow uphill", "#1d3557")]:
        ax.plot(100 * g, rc.P_0 * rc.make_f(steep_slope=steep)(g), color=colour, lw=2,
                label=f"{name} (steep_slope = {steep:g})")
    ax.axhline(rc.P_0, color="#999999", lw=0.8, ls="--")
    ax.text(-49, rc.P_0 + 0.4, f"flat ground: {rc.P_0} min/km", fontsize=8, color="#666666")
    ax.set_xlabel("Gradient (%), negative = downhill")
    ax.set_ylabel("Pace (min/km)")
    ax.set_ylim(0, 40)
    ax.set_xlim(-50, 50)
    ax.grid(color="#e5e5e5", lw=0.6)
    ax.legend(fontsize=8.5, loc="upper left")
    ax.set_title("Pace by gradient", fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(OUT)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
