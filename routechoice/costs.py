"""Time to move from each point to each of its 16 neighbours (from contoursv3.py).

The result is an array `times` of shape (16, rows, cols): times[k, r, c] is
the time in minutes to move from (r, c) by MOVES[k]. NaN where the move would
leave the grid. Distances are in km and pace in min/km.

Pace for a move = p_0 * f(gradient along the move)
                     * (1 + |gradient across the move| * parallel_penalty)
plus the error risk (error_grid) and, optionally, the navigation modifier.
"""
import numpy as np

from .pace import P_0, f_vectorised
from scipy.ndimage import gaussian_filter

from .risk import navigation_confidence, zevenbergen_thorne

# (dr, dc): dr = row offset (+ = north), dc = column offset (+ = east)
MOVES = [(0, 1), (0, -1), (-1, 0), (1, 0),          # cardinal
         (-1, 1), (1, -1), (-1, -1), (1, 1),        # diagonal
         (-2, 1), (-1, 2), (-2, -1), (-1, -2),      # knight
         (2, 1), (1, 2), (2, -1), (1, -2)]
OPPOSITES = [MOVES.index((-dr, -dc)) for (dr, dc) in MOVES]


def _nav_mod(dr, dc, r0, r1, c0, c1, pace, p_0, dzdx, dzdy, plan_curvature, slope_magnitude,
             nav_error_flag, terrain_weight, terrain_power=1.0, terrain_gamma=1.0, contour_max=0.4,
             spur_dir=None, terrain_base=0.0):
    """Terrain risk: a penalty (min/km) for moving where there is no clear linear
    feature to follow. (terrain_base + terrain_weight * (1 - confidence)**terrain_power) * (p_0 / pace),
    in min/km at flat pace: terrain_base on a fully clear feature, terrain_base + terrain_weight on
    featureless ground (see terrain_rates for setting these from seconds per km).
    full penalty on featureless ground, none along a fully clear spur or gully, and,
    like approach risk, larger the faster you move. terrain_power > 1 increases the
    contrast between on- and off-feature moves. terrain_gamma < 1 makes confidence
    rise faster from zero (confidence**terrain_gamma), so moderately featured ground
    is much cheaper than flat, featureless ground. Never negative."""
    if not nav_error_flag:
        return np.zeros_like(pace)
    conf = navigation_confidence(dr, dc, r0, r1, c0, c1, dzdx, dzdy, plan_curvature, slope_magnitude,
                                 contour_max=contour_max, spur_dir=spur_dir)
    return (terrain_base + terrain_weight * (1 - conf ** terrain_gamma) ** terrain_power) * (p_0 / pace)


def _approach(err, pace, p_0, gradient, dr, dc, r0, r1, c0, c1, dzdx, dzdy, plan_curvature,
              slope_magnitude, approach_feature=0.0, approach_downhill=0.0, contour_max=0.4,
              spur_dir=None):
    """Approach risk (min/km): err * (p_0 / pace), as in contoursv3.py, optionally
    - lower when coming in along a clear feature: * (1 - approach_feature * confidence)
    - higher when coming in downhill: * (1 + approach_downhill * downhill gradient / 0.1)"""
    risk = err * (p_0 / pace)
    if approach_feature and dzdx is not None:
        conf = navigation_confidence(dr, dc, r0, r1, c0, c1, dzdx, dzdy, plan_curvature, slope_magnitude,
                                 contour_max=contour_max, spur_dir=spur_dir)
        risk = risk * (1 - approach_feature * conf)
    if approach_downhill:
        risk = risk * (1 + approach_downhill * np.clip(-gradient, 0, None) / 0.1)
    return risk


def cardinal_times(elevation, X, Y, p_0, f_vectorised, dr, dc, error_grid, parallel_penalty=0.8,
                   dzdx=None, dzdy=None, plan_curvature=None, slope_magnitude=None,
                   nav_error_flag=True, terrain_weight=0.5,
                   terrain_power=1.0, terrain_gamma=1.0, approach_feature=0.0, approach_downhill=0.0,
                   contour_max=0.4, spur_dir=None, terrain_base=0.0):
    rows, cols = elevation.shape

    if dc != 0:  # horizontal move (right/left)
        r0, r1 = 1, rows - 1
        c0, c1 = (0, cols - 1) if dc > 0 else (1, cols)

        dz_dir = (elevation[1:-1, 1:] - elevation[1:-1, :-1]) / (X[1:-1, 1:] - X[1:-1, :-1]) / 1000
        if dc < 0:
            dz_dir = -dz_dir

        mid_ele = (elevation[:, :-1] + elevation[:, 1:]) / 2
        Y_ = (Y[:, :-1] + Y[:, 1:]) / 2
        dz_perp = (mid_ele[2:, :] - mid_ele[:-2, :]) / (Y_[2:, :] - Y_[:-2, :]) / 1000

        dist = X[1:-1, 1:] - X[1:-1, :-1]
        err = error_grid[r0:r1, c0:c1]

        pace = p_0 * f_vectorised(dz_dir) * (1 + np.abs(dz_perp) * parallel_penalty)
        error_risk = _approach(err, pace, p_0, dz_dir, dr, dc, r0, r1, c0, c1, dzdx, dzdy,
                               plan_curvature, slope_magnitude, approach_feature, approach_downhill,
                               contour_max, spur_dir)

        nav_mod = _nav_mod(dr, dc, r0, r1, c0, c1, pace, p_0, dzdx, dzdy, plan_curvature,
                           slope_magnitude, nav_error_flag, terrain_weight, terrain_power, terrain_gamma,
                           contour_max, spur_dir, terrain_base)

        t = (pace + error_risk + nav_mod) * dist

        result = np.full((rows, cols), np.nan)
        if dc > 0:
            result[1:-1, :-1] = t
        else:
            result[1:-1, 1:] = t

    else:  # vertical move (up/down)
        r0, r1 = (0, rows - 1) if dr > 0 else (1, rows)
        c0, c1 = 1, cols - 1

        dz_dir = (elevation[1:, 1:-1] - elevation[:-1, 1:-1]) / (Y[1:, 1:-1] - Y[:-1, 1:-1]) / 1000
        if dr < 0:
            dz_dir = -dz_dir

        mid_ele = (elevation[:-1, :] + elevation[1:, :]) / 2
        X_ = (X[:-1, :] + X[1:, :]) / 2
        dz_perp = (mid_ele[:, 2:] - mid_ele[:, :-2]) / (X_[:, 2:] - X_[:, :-2]) / 1000

        dist = Y[1:, 1:-1] - Y[:-1, 1:-1]
        err = error_grid[r0:r1, c0:c1]

        pace = p_0 * f_vectorised(dz_dir) * (1 + np.abs(dz_perp) * parallel_penalty)
        error_risk = _approach(err, pace, p_0, dz_dir, dr, dc, r0, r1, c0, c1, dzdx, dzdy,
                               plan_curvature, slope_magnitude, approach_feature, approach_downhill,
                               contour_max, spur_dir)

        nav_mod = _nav_mod(dr, dc, r0, r1, c0, c1, pace, p_0, dzdx, dzdy, plan_curvature,
                           slope_magnitude, nav_error_flag, terrain_weight, terrain_power, terrain_gamma,
                           contour_max, spur_dir, terrain_base)

        t = (pace + error_risk + nav_mod) * dist

        result = np.full((rows, cols), np.nan)
        if dr > 0:
            result[:-1, 1:-1] = t
        else:
            result[1:, 1:-1] = t

    return result


def diagonal_times(elevation, X, Y, p_0, f_vectorised, dr, dc, error_grid, parallel_penalty=0.8,
                   dzdx=None, dzdy=None, plan_curvature=None, slope_magnitude=None,
                   nav_error_flag=True, terrain_weight=0.5,
                   terrain_power=1.0, terrain_gamma=1.0, approach_feature=0.0, approach_downhill=0.0,
                   contour_max=0.4, spur_dir=None, terrain_base=0.0):

    rows, cols = elevation.shape

    r0 = max(0, -dr)
    r1 = rows - max(0, dr)
    c0 = max(0, -dc)
    c1 = cols - max(0, dc)

    dz_bl_tr = (elevation[:-1, 1:] - elevation[1:, :-1])
    d_ = np.sqrt((X[:-1, 1:] - X[1:, :-1])**2 + (Y[:-1, 1:] - Y[1:, :-1])**2)
    dz_dir = dz_bl_tr / d_ / 1000
    dz_perp = (elevation[1:, 1:] - elevation[:-1, :-1]) / d_ / 1000

    if dr == -1 and dc == 1:
        dz_d, dz_p = dz_dir, dz_perp
    elif dr == 1 and dc == -1:
        dz_d, dz_p = -dz_dir, -dz_perp
    elif dr == 1 and dc == 1:
        dz_d, dz_p = dz_perp, -dz_dir
    else:  # dr == -1, dc == -1
        dz_d, dz_p = -dz_perp, dz_dir

    pace = p_0 * f_vectorised(dz_d) * (1 + np.abs(dz_p) * parallel_penalty)
    error_risk = _approach(error_grid[r0:r1, c0:c1], pace, p_0, dz_d, dr, dc, r0, r1, c0, c1, dzdx, dzdy,
                           plan_curvature, slope_magnitude, approach_feature, approach_downhill,
                               contour_max, spur_dir)

    nav_mod = _nav_mod(dr, dc, r0, r1, c0, c1, pace, p_0, dzdx, dzdy, plan_curvature,
                       slope_magnitude, nav_error_flag, terrain_weight, terrain_power, terrain_gamma,
                           contour_max, spur_dir, terrain_base)

    t = (pace + error_risk + nav_mod) * d_

    row = np.full((1, t.shape[1]), np.nan)
    col = np.full((t.shape[0] + 1, 1), np.nan)

    if dr == -1:
        result = np.concatenate((row, t), axis=0)
    else:
        result = np.concatenate((t, row), axis=0)

    if dc == 1:
        result = np.concatenate((result, col), axis=1)
    else:
        result = np.concatenate((col, result), axis=1)

    return result


def knight_times(elevation, X, Y, p_0, f_vectorised, dr, dc, error_grid, parallel_penalty=0.8,
                 dzdx=None, dzdy=None, plan_curvature=None, slope_magnitude=None,
                 nav_error_flag=True, terrain_weight=0.5,
                   terrain_power=1.0, terrain_gamma=1.0, approach_feature=0.0, approach_downhill=0.0,
                   contour_max=0.4, spur_dir=None, terrain_base=0.0):

    rows, cols = elevation.shape
    dr_p, dc_p = -dc, dr
    r0 = max(0, -dr, -dr_p, 1)
    r1 = rows - max(0, dr, dr_p, 1)
    c0 = max(0, -dc, -dc_p, 1)
    c1 = cols - max(0, dc, dc_p, 1)

    ele_src = elevation[r0      : r1,      c0      : c1     ]
    ele_dst = elevation[r0 + dr : r1 + dr, c0 + dc : c1 + dc]

    dX_dir = (X[r0 + dr : r1 + dr, c0 + dc : c1 + dc] - X[r0:r1, c0:c1]) * 1000
    dY_dir = (Y[r0 + dr : r1 + dr, c0 + dc : c1 + dc] - Y[r0:r1, c0:c1]) * 1000
    d_dir = np.sqrt(dX_dir**2 + dY_dir**2)

    dz_dir = (ele_dst - ele_src) / d_dir

    # local terrain-plane derivatives for the perpendicular gradient calc
    local_dzdx = (elevation[r0     : r1,     c0 + 1 : c1 + 1] -
                  elevation[r0     : r1,     c0 - 1 : c1 - 1]) / (
                 (X      [r0     : r1,     c0 + 1 : c1 + 1] -
                  X      [r0     : r1,     c0 - 1 : c1 - 1]) * 1000)

    local_dzdy = (elevation[r0 + 1 : r1 + 1, c0     : c1    ] -
                  elevation[r0 - 1 : r1 - 1, c0     : c1    ]) / (
                 (Y      [r0 + 1 : r1 + 1, c0     : c1    ] -
                  Y      [r0 - 1 : r1 - 1, c0     : c1    ]) * 1000)

    dx_cell = (X[r0, c0 + 1] - X[r0, c0 - 1]) / 2 * 1000
    dy_cell = (Y[r0 + 1, c0] - Y[r0 - 1, c0]) / 2 * 1000

    perp_x = dc_p * dx_cell
    perp_y = dr_p * dy_cell
    perp_mag = np.sqrt(perp_x**2 + perp_y**2)
    perp_ux = perp_x / perp_mag
    perp_uy = perp_y / perp_mag

    dz_perp = local_dzdx * perp_ux + local_dzdy * perp_uy

    pace = p_0 * f_vectorised(dz_dir) * (1 + np.abs(dz_perp) * parallel_penalty)
    error_risk = _approach(error_grid[r0:r1, c0:c1], pace, p_0, dz_dir, dr, dc, r0, r1, c0, c1, dzdx, dzdy,
                           plan_curvature, slope_magnitude, approach_feature, approach_downhill,
                               contour_max, spur_dir)

    nav_mod = _nav_mod(dr, dc, r0, r1, c0, c1, pace, p_0, dzdx, dzdy, plan_curvature,
                       slope_magnitude, nav_error_flag, terrain_weight, terrain_power, terrain_gamma,
                           contour_max, spur_dir, terrain_base)

    t = (pace + error_risk + nav_mod) * d_dir / 1000
    result = np.full(elevation.shape, np.nan)
    result[r0:r1, c0:c1] = t
    return result


def terrain_rates(best_s_per_km=5.0, open_s_per_km=60.0):
    """Terrain risk set from two anchors, in seconds per km at flat pace:
    best_s_per_km on a fully clear spur or gully, open_s_per_km on featureless ground.
    Returns keyword arguments for build_move_costs."""
    return dict(terrain_base=best_s_per_km / 60, terrain_weight=(open_s_per_km - best_s_per_km) / 60)


def build_move_costs(elevation, X, Y, f_vectorised=f_vectorised, p_0=P_0, error_grid=None,
                     parallel_penalty=0.8, nav_error_flag=False, terrain_weight=3.0, feature_scale_m=10,
                     terrain_power=1.0, approach_feature=0.0, approach_downhill=0.0,
                     feature_reach_m=6, terrain_gamma=0.5, contour_max=0.15, feature_reach_mode="max",
                     reach_direction=True, terrain_base=0.0):
    """All 16 move times, stacked in the order of MOVES (replaces f() and g()).

    Time = risk-free time (pace * distance) + approach risk (error_grid) +
    terrain risk (nav_error_flag, terrain_weight). Terrain risk uses slope and curvature of the surface smoothed
    to feature_scale_m, as spurs and gullies are tens of metres across; pace
    still uses the full-resolution elevation."""
    if error_grid is None:
        error_grid = np.zeros_like(elevation)
    cell_m = (X[0, 1] - X[0, 0]) * 1000
    smooth = gaussian_filter(elevation, feature_scale_m / cell_m) if feature_scale_m else elevation
    dzdx, dzdy, slope_magnitude, plan_curvature = zevenbergen_thorne(smooth, X, Y)
    spur_dir = None
    if feature_reach_m:
        # let a spur or gully count from up to feature_reach_m either side of its line:
        # "max": the strongest within a square window, every cell counting fully;
        # "gauss": the strongest of strength * exp(-(d / sigma)^2) within a circle of
        # radius 2 * feature_reach_m, with sigma set so the weight halves at feature_reach_m
        q = np.nan_to_num(np.abs(plan_curvature) * slope_magnitude)
        if feature_reach_mode == "gauss":
            from scipy.ndimage import grey_dilation
            sigma = feature_reach_m / np.sqrt(np.log(2))
            R = int(np.ceil(2 * feature_reach_m / cell_m))
            yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
            d = np.hypot(xx, yy) * cell_m
            foot = d <= 2 * feature_reach_m
            strength = np.exp(grey_dilation(np.log(q + 1e-12), footprint=foot,
                                            structure=np.where(foot, -(d / sigma) ** 2, 0.0)))
        else:
            from scipy.ndimage import maximum_filter
            strength = maximum_filter(q, size=int(2 * feature_reach_m / cell_m) + 1)
            if reach_direction:
                # fall-line direction of the cell that gave the maximum
                R = int(feature_reach_m / cell_m)
                best = np.full(q.shape, -1.0)
                gx = np.zeros(q.shape); gy = np.zeros(q.shape)
                sdx, sdy = np.nan_to_num(dzdx), np.nan_to_num(dzdy)
                pad = lambda a: np.pad(a, R, mode="edge")
                qp, xp, yp = pad(q), pad(sdx), pad(sdy)
                n0, n1 = q.shape
                for di in range(-R, R + 1):
                    for dj in range(-R, R + 1):
                        qs = qp[R + di:R + di + n0, R + dj:R + dj + n1]
                        take = qs > best
                        best = np.where(take, qs, best)
                        gx = np.where(take, xp[R + di:R + di + n0, R + dj:R + dj + n1], gx)
                        gy = np.where(take, yp[R + di:R + di + n0, R + dj:R + dj + n1], gy)
                mag = np.hypot(gx, gy)
                mag = np.where(mag > 1e-9, mag, 1e-9)
                spur_dir = (gx / mag, gy / mag)
        plan_curvature = strength / np.where(slope_magnitude > 1e-9, slope_magnitude, 1e-9)
    kw = dict(dzdx=dzdx, dzdy=dzdy, plan_curvature=plan_curvature,
              slope_magnitude=slope_magnitude, nav_error_flag=nav_error_flag, terrain_weight=terrain_weight,
              terrain_power=terrain_power, terrain_gamma=terrain_gamma, contour_max=contour_max,
              spur_dir=spur_dir, terrain_base=terrain_base,
              approach_feature=approach_feature,
              approach_downhill=approach_downhill)
    layers = []
    for dr, dc in MOVES:
        if abs(dr) + abs(dc) == 1:
            fn = cardinal_times
        elif abs(dr) == abs(dc) == 1:
            fn = diagonal_times
        else:
            fn = knight_times
        layers.append(fn(elevation, X, Y, p_0, f_vectorised, dr, dc, error_grid,
                         parallel_penalty, **kw))
    return np.stack(layers)
