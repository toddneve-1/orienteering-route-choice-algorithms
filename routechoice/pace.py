"""Running pace as a function of gradient (from contoursv3.py).

The pace multiplier is 1 on flat ground. Two parabolas are fitted:
- downhill: through (low, fixed_pace), (x_min, min_pace) and (0, 1)
- uphill: from 0 to high2, matching the slope at 0 and reaching steep_slope
Beyond those it is constant (very steep downhill) or linear (steep uphill).

Gradient is rise over run (0.1 = 10%). Pace in min/km = p_0 * multiplier.

Defaults: 0.85x flat pace at -10% (fastest) and 1.8x at -40% or steeper. contoursv3.py
used 0.7x and 3.0x; those were adjusted to give a more realistic downhill curve.
"""
import numpy as np

P_0 = 5  # min/km on flat ground


def fit_parabola(x1, y1, x2, y2, x3, y3):
    A = np.array([
        [x1**2, x1, 1],
        [x2**2, x2, 1],
        [x3**2, x3, 1]
    ])
    b = np.array([y1, y2, y3])
    a, b, c = np.linalg.solve(A, b)
    return a, b, c


def make_f(low=-0.4, x_min=-0.1, high2=0.05, fixed_pace=1.8, min_pace=0.85, steep_slope=10.5):
    """Pace multiplier for arrays of gradients. Parabolas are fitted once."""
    a, b, c = fit_parabola(low, fixed_pace, x_min, min_pace, 0, 1)
    dy_high = b  # slope at x=0
    span = high2
    A = (steep_slope - dy_high) / (2 * span)
    y_high2 = A * span**2 + dy_high * span + 1

    def f(x):
        x = np.asarray(x, dtype=float)
        result = np.empty_like(x)
        mask1 = x < low
        mask2 = (x >= low) & (x < 0)
        mask3 = (x >= 0) & (x < high2)
        mask4 = x >= high2
        result[mask1] = fixed_pace
        result[mask2] = a * x[mask2]**2 + b * x[mask2] + c
        result[mask3] = A * x[mask3]**2 + dy_high * x[mask3] + 1
        result[mask4] = y_high2 + steep_slope * (x[mask4] - high2)
        return result

    return f


def make_scalar_pace(low=-0.4, x_min=-0.1, high2=0.05, fixed_pace=1.8, min_pace=0.85, steep_slope=10.5):
    """Same curve as make_f, for one number at a time (much faster for single values)."""
    a, b, c = (float(v) for v in fit_parabola(low, fixed_pace, x_min, min_pace, 0, 1))
    A = (steep_slope - b) / (2 * high2)
    y_high2 = A * high2**2 + b * high2 + 1

    def pace(x):
        if x < low:
            return fixed_pace
        if x < 0:
            return a * x * x + b * x + c
        if x < high2:
            return A * x * x + b * x + 1
        return y_high2 + steep_slope * (x - high2)

    return pace


f_vectorised = make_f()  # default runner
