"""Add the map's thick black lines (uncrossable walls and fences) to the sprint barrier map,
and passages marked by hand after the first markup.

Black lines at least 5 pixels wide are taken as uncrossable; thinner black lines (path
edges, crossable walls, outlines) are left open. Marked passages (class 7) stay open.

    python tools/sprint_walls.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

DATA = Path(__file__).resolve().parents[1] / "data" / "sprint"


# passages marked by hand (map pixels), drawn as class 7 (passable) PASSAGE_W pixels wide
PASSAGES = [
    # south-west face of the building just north-west of F: through to the path south-east
    [(975, 773), (984, 790), (994, 806), (1000, 815), (1008, 823), (1024, 831), (1047, 839),
     (1053, 848), (1060, 864), (1068, 881)],
]
PASSAGE_W = 7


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
    mask = Image.new("L", (c.shape[1], c.shape[0]), 0)
    draw = ImageDraw.Draw(mask)
    for line in PASSAGES:
        draw.line(line, fill=1, width=PASSAGE_W, joint="curve")
    c[np.asarray(mask) > 0] = 7
    Image.fromarray(c).save(DATA / "barriers.png", optimize=True)
    print("wall pixels added:", int(walls.sum()))


if __name__ == "__main__":
    main()
