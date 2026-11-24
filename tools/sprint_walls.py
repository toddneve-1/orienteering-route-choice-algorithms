"""Add the map's thick black lines (uncrossable walls and fences) to the sprint barrier map.

Black lines at least 5 pixels wide are taken as uncrossable; thinner black lines (path
edges, crossable walls, outlines) are left open. Marked passages (class 7) stay open.

    python tools/sprint_walls.py
"""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

DATA = Path(__file__).resolve().parents[1] / "data" / "sprint"


def thick_black(img, width=5):
    black = img.max(-1) < 90
    r = (width - 1) / 2
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1]
    disk = (xx / (r + 0.5)) ** 2 + (yy / (r + 0.5)) ** 2 <= 1
    thick = ndi.binary_opening(black, disk)                       # keeps lines at least `width` wide
    return ndi.binary_closing(thick, np.ones((5, 5)))             # bridge small breaks


def main():
    img = np.asarray(Image.open(DATA / "map.webp").convert("RGB")).astype(int)
    c = np.asarray(Image.open(DATA / "barriers.png")).copy()
    walls = thick_black(img) & (c == 0)
    c[walls] = 3
    Image.fromarray(c).save(DATA / "barriers.png", optimize=True)
    print("wall pixels added:", int(walls.sum()))


if __name__ == "__main__":
    main()
