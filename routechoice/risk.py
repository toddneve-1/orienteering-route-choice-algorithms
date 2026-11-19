"""Error risk (from contoursv3.py).

- make_error_grid: risk of a mistake, ramping up near the control.
- navigation_error: reduces risk where the terrain is easy to follow
  (along spurs and gullies, or along contours).
- zevenbergen_thorne: terrain derivatives used by navigation_error.
"""
import numpy as np

from .pace import P_0


def make_error_grid(
        X_rot, Y_rot, goal,
        outer_multiplier=0.02,
        inner_multiplier=1,
        ramp_distance=0.2,
        skill_parameter=5):

    # Distance to goal
    dist_to_goal = np.hypot(
        X_rot - X_rot[goal],
        Y_rot - Y_rot[goal]
    )

    dist_norm = dist_to_goal / dist_to_goal.max()

    # Fraction through ramp:
    # 1 at goal
    # 0 outside ramp region
    ramp = np.clip(
        (ramp_distance - dist_norm) / ramp_distance,
        0,
        1
    )

    error_grid = (
        outer_multiplier
        + (inner_multiplier - outer_multiplier) * ramp
    ) * skill_parameter

    return error_grid


def navigation_error(dr, dc, r0, r1, c0, c1,
                     pace, dzdx, dzdy, plan_curvature, slope_magnitude,
                     k_spur_gully=0.5*1000000,
                     k_contour=0.3/100,
                     contour_slope_threshold=0.03,
                     apply=True,
                     p_0=P_0):
    """
    Returns a modifier to the error risk based on navigational confidence.
    Negative values reduce error risk (easier to navigate).

    dr, dc: move direction
    r0:r1, c0:c1: source cell slice
    pace: pace array at source cells
    dzdx, dzdy: first derivatives of elevation (precomputed grids)
    plan_curvature: second derivative across slope (precomputed grid)
    slope_magnitude: sqrt(dzdx^2 + dzdy^2) (precomputed grid)
    k_spur_gully: sensitivity parameter for spur/gully following
    k_contour: sensitivity parameter for contour following
    contour_slope_threshold: how close to zero dz_dir needs to be
    """
    if not apply:
        return np.zeros_like(pace)

    # Physical move direction unit vector
    # dc = column offset -> x direction, dr = row offset -> y direction
    move_mag = np.sqrt(dr**2 + dc**2)
    move_ux = dc / move_mag   # x component (column direction)
    move_uy = dr / move_mag   # y component (row direction)

    # Terrain gradient at source cells
    gx = dzdx[r0:r1, c0:c1]
    gy = dzdy[r0:r1, c0:c1]
    slope_mag = slope_magnitude[r0:r1, c0:c1]
    curv = plan_curvature[r0:r1, c0:c1]

    # Gradient of terrain as unit vector (aspect direction)
    # Avoid division by zero on flat ground
    safe_slope = np.where(slope_mag > 1e-9, slope_mag, 1e-9)
    aspect_ux = gx / safe_slope
    aspect_uy = gy / safe_slope

    # Alignment between move direction and terrain aspect
    # dot product: 1 = moving directly upslope, -1 = directly downslope
    # 0 = moving across slope (contour following)
    alignment = move_ux * aspect_ux + move_uy * aspect_uy

    # Component of slope in move direction
    dz_move = gx * move_ux + gy * move_uy

    # --- Spur/gully following ---
    spur_gully_confidence = (
        np.abs(alignment)           # how aligned with slope direction
        * np.abs(curv)              # how defined the feature is
        * slope_mag                 # how steep (more obvious feature)
        * k_spur_gully
    )

    # --- Contour following ---
    on_contour = np.exp(-np.abs(dz_move) / contour_slope_threshold)  # smooth gate
    contour_confidence = (
        on_contour
        * slope_mag                 # steeper cross-slope = more obvious
        * k_contour
    )

    # Combined confidence — both can apply simultaneously
    total_confidence = spur_gully_confidence + contour_confidence

    # Convert to error modifier: confidence reduces error risk
    # Clamp to avoid negative error risk
    modifier = -np.clip(total_confidence, 0, 1) * (p_0 / pace)

    return modifier


def zevenbergen_thorne(elevation, X, Y):
    """Compute first derivatives and plan curvature."""
    dx = (X[0, 1] - X[0, 0]) * 1000  # cell size in metres
    dy = (Y[1, 0] - Y[0, 0]) * 1000

    dzdx = (elevation[1:-1, 2:] - elevation[1:-1, :-2]) / (2 * dx)
    dzdy = (elevation[2:, 1:-1] - elevation[:-2, 1:-1]) / (2 * dy)
    slope_magnitude = np.sqrt(dzdx**2 + dzdy**2)

    # Zevenbergen-Thorne curvature coefficients
    D = (elevation[1:-1, 2:] + elevation[1:-1, :-2] - 2*elevation[1:-1, 1:-1]) / (2 * dx**2)
    E = (elevation[2:, 1:-1] + elevation[:-2, 1:-1] - 2*elevation[1:-1, 1:-1]) / (2 * dy**2)

    # Plan curvature (across slope)
    plan_curvature = -2 * (D + E)

    # Pad to full grid size
    def pad(arr):
        result = np.full(elevation.shape, np.nan)
        result[1:-1, 1:-1] = arr
        return result

    return pad(dzdx), pad(dzdy), pad(slope_magnitude), pad(plan_curvature)
