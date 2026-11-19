"""Map drawing (from contoursv3.py): smoothed contours, magnetic north lines,
start triangle, control circle and routes. Coordinates are km, rotated so
magnetic north is up (Terrain.X_rot / Y_rot)."""
import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter1d

CONTOUR = "saddlebrown"
COURSE = "#a626a4"  # orienteering course purple
NORTH = "#2f6fbf"


def close_contour_if_internal(segment,
                              x_limits,
                              y_limits,
                              tolerance=0.02,
                              end_pts=0.1):
    """Close the contour loop if it doesn't touch map boundaries."""
    x_min, x_max = x_limits
    y_min, y_max = y_limits

    # Check if any point touches the boundary (within a tolerance)
    x_first = segment[0][0]
    x_final = segment[-1][0]
    y_first = segment[0][1]
    y_final = segment[-1][1]

    touches_boundary = (
        abs(x_first-x_min) < tolerance or
        abs(x_first-x_max) < tolerance or
        abs(x_final-x_min) < tolerance or
        abs(x_final-x_max) < tolerance or
        abs(y_first-y_min) < tolerance or
        abs(y_first-y_max) < tolerance or
        abs(y_final-y_min) < tolerance or
        abs(y_final-y_max) < tolerance
        )

    # Close the loop only if it doesn't touch the boundary
    dist = np.linalg.norm(segment[0]-segment[-1])
    if (dist < tolerance):
        return 'wrap'
    if (touches_boundary or
        (np.linalg.norm(segment[0]-segment[-1]) > end_pts)):
        return 'nearest'

    return 'wrap'


def map_area(terrain, surrounds):
    """Elevation masked to the square map area (contoursv3.py: elevation_filtered)."""
    limit = surrounds * 1.01
    mask = ((terrain.X_rot >= -limit) & (terrain.X_rot <= limit) &
            (terrain.Y_rot >= -limit) & (terrain.Y_rot <= limit))
    return np.ma.array(terrain.elevation, mask=~mask)


def smoothed_contours(ax, terrain, surrounds, spacing=5, sigma=1.5, color=CONTOUR, lw=0.8):
    """5 m contours, each line smoothed with a Gaussian filter (contoursv3.py)."""
    elevation_filtered = map_area(terrain, surrounds)
    min_elev = np.floor(np.min(elevation_filtered) / spacing) * spacing
    max_elev = np.ceil(np.max(elevation_filtered) / spacing) * spacing
    levels = np.arange(min_elev, max_elev + spacing, spacing)

    fig_tmp = plt.figure()
    contour = fig_tmp.gca().contour(terrain.X_rot, terrain.Y_rot, elevation_filtered, levels=levels)
    plt.close(fig_tmp)

    limits = (-surrounds, surrounds)
    for level_segments in contour.allsegs:
        for segment in level_segments:
            if len(segment) >= 6:  # Skip segments that are too short
                mode = close_contour_if_internal(segment, limits, limits)
                x_smooth = gaussian_filter1d(segment[:, 0], sigma=sigma, mode=mode)
                y_smooth = gaussian_filter1d(segment[:, 1], sigma=sigma, mode=mode)
                if mode == 'wrap':
                    x_smooth = np.append(x_smooth, x_smooth[0])
                    y_smooth = np.append(y_smooth, y_smooth[0])
                ax.plot(x_smooth, y_smooth, color=color, linewidth=lw, zorder=1)


def north_lines(ax, surrounds, num_arrows=5, color=NORTH):
    delta = 2*surrounds/num_arrows/2
    x_positions = np.linspace(-surrounds+delta, surrounds-delta, num_arrows)
    for x in x_positions:
        ax.arrow(x, -surrounds, 0, 2*surrounds, color=color, alpha=0.6,
                 head_width=surrounds/25, head_length=surrounds/25,
                 length_includes_head=True, zorder=2)


def course(ax, terrain, start, goal, color=COURSE, markersize=26, radius=0.06):
    """Start triangle, control circle and the line between them (contoursv3.py)."""
    x1, y1 = terrain.X_rot[start], terrain.Y_rot[start]
    x2, y2 = terrain.X_rot[goal], terrain.Y_rot[goal]
    dx, dy = x2 - x1, y2 - y1
    rot_x = np.degrees(np.arctan2(dx, dy))
    dist = np.hypot(dx, dy)
    ux, uy = dx / dist, dy / dist
    ax.plot(x1, y1, marker=(3, 0, -rot_x), markersize=markersize*1.2, markeredgewidth=2,
            color=color, linestyle='None', fillstyle='none', zorder=6)
    ax.plot(x2, y2, marker='o', markersize=markersize, markeredgewidth=2,
            markerfacecolor='none', color=color, zorder=6)
    ax.plot([x1 + radius*ux*1.1, x2 - radius*ux], [y1 + radius*uy*1.1, y2 - radius*uy],
            color=color, linewidth=2, zorder=6)


def route(ax, terrain, path, **kw):
    rows, cols = zip(*path)
    ax.plot(terrain.X_rot[rows, cols], terrain.Y_rot[rows, cols], **kw)


def explored(ax, terrain, points, color, alpha=0.35, size=1.0):
    if points:
        rows, cols = zip(*points)
        ax.scatter(terrain.X_rot[rows, cols], terrain.Y_rot[rows, cols], s=size,
                   color=color, alpha=alpha, linewidths=0, zorder=3, rasterized=True)


def base_map(terrain, surrounds, ax=None, north=True, title=None):
    if ax is None:
        fig, ax = plt.subplots(figsize=(8, 8), dpi=150)
    smoothed_contours(ax, terrain, surrounds)
    if north:
        north_lines(ax, surrounds)
    ax.set_xlim(-surrounds, surrounds)
    ax.set_ylim(-surrounds, surrounds)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    if title:
        ax.set_title(title, fontsize=11, loc="left")
    return ax
