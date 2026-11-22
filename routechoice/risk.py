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
        skill_parameter=5,
        ramp_m=None):
    """ramp_distance is a share of the largest distance on the map (contoursv3.py);
    ramp_m, if given, sets the ramp radius in metres instead (independent of map size)."""

    # Distance to goal
    dist_to_goal = np.hypot(
        X_rot - X_rot[goal],
        Y_rot - Y_rot[goal]
    )

    if ramp_m is not None:
        dist_norm, ramp_distance = dist_to_goal * 1000, ramp_m
    else:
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


def contour_strength(slope, scale=0.10, full_slope=0.40, max_conf=0.4):
    """Confidence from following a contour, by cross slope: an asinh curve, so it
    rises steadily from zero on gentle slopes (little to feel, so higher risk) and
    flattens on steeper ones, reaching max_conf at full_slope and capped there.
    scale sets where it changes from rising steadily to flattening."""
    return max_conf * np.clip(np.arcsinh(slope / scale) / np.arcsinh(full_slope / scale), 0, 1)


def spur_gully_strength(plan_curvature, slope, k_spur_gully=300):
    """Confidence from following a spur or gully when moving straight up/down it."""
    return np.clip(np.abs(plan_curvature) * slope * k_spur_gully, 0, 1)


def navigation_confidence(dr, dc, r0, r1, c0, c1,
                          dzdx, dzdy, plan_curvature, slope_magnitude,
                          k_spur_gully=300,
                          contour_slope_threshold=0.03,
                          contour_max=0.15,
                          spur_angle_deg=30.0,
                          spur_dir=None):
    """
    Confidence (0-1) that a move is easy to navigate: following a spur or gully
    (moving up/down a slope where it curves across) or following a contour.

    Same terms as navigation_error (contoursv3.py), with weights re-scaled so the
    confidence spreads from 0 to 1 instead of saturating. Use with derivatives of
    a surface smoothed to feature scale (about 10 m): with that input,
    |curvature| * slope reaches 1/k_spur_gully on the most defined 5% of spurs and
    gullies. Contour following grows with the cross slope (see contour_strength)
    and is worth at most 0.4 of a clear spur or gully (contours are harder to hold).
    """
    move_mag = np.sqrt(dr**2 + dc**2)
    move_ux = dc / move_mag
    move_uy = dr / move_mag

    gx = dzdx[r0:r1, c0:c1]
    gy = dzdy[r0:r1, c0:c1]
    slope_mag = slope_magnitude[r0:r1, c0:c1]
    curv = plan_curvature[r0:r1, c0:c1]

    safe_slope = np.where(slope_mag > 1e-9, slope_mag, 1e-9)
    alignment = move_ux * gx / safe_slope + move_uy * gy / safe_slope
    dz_move = gx * move_ux + gy * move_uy

    # direction falloff: full straight up/down the fall line, exp(-(angle / spur_angle_deg)^2)
    # off it (about 0.37 at spur_angle_deg, 0.11 at 45 degrees for 30, ~0 across the slope)
    spur_align = alignment
    if spur_dir is not None:   # direction from the cell the spur/gully strength came from
        ux, uy = spur_dir
        spur_align = move_ux * ux[r0:r1, c0:c1] + move_uy * uy[r0:r1, c0:c1]
    angle = np.degrees(np.arccos(np.clip(np.abs(spur_align), 0, 1)))
    direction = np.exp(-(angle / spur_angle_deg) ** 2)
    spur_gully_confidence = direction * np.abs(curv) * slope_mag * k_spur_gully
    on_contour = np.exp(-np.abs(dz_move) / contour_slope_threshold)
    contour_confidence = on_contour * contour_strength(slope_mag, max_conf=contour_max)

    return np.nan_to_num(np.clip(spur_gully_confidence + contour_confidence, 0, 1))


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
