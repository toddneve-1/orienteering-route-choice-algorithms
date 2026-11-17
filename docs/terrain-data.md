# Terrain data

[Back to the article](../README.md)

Route finding over open terrain needs elevation. This project uses free government data only.

## Sources

| Source | Resolution | Coverage | Access |
|---|---|---|---|
| **Vicmap Elevation 10m DEM** | 10 m | All of Victoria | Free (CC BY 4.0). Fetched automatically by `tools/contour_map.py` |
| **Open LiDAR DEMs via [ELVIS](https://elevation.fsdf.org.au/)** | 0.5–1 m | Patchy: only some surveys are open | Free. Manual download (ELVIS emails a link) |
| Geoscience Australia national 5 m LiDAR DEM | 5 m | Mostly coastal areas, floodplains and towns | Free, but it didn't cover any of the orienteering areas we checked |
| Vicmap LiDAR / 1m DEM services | 0.5–1 m | About 60% of Victoria | **Paid licence**: not used |

Victoria publishes a footprint layer showing, for any location, which LiDAR survey covers it and whether it is *Open* or *Licensed*. Most modern LiDAR around central Victoria is licensed. Golden Plains (2020–21, 0.5 m) is open.

## 10 m DEM vs LiDAR

Same 1 km square at Golden Plains, 5 m contours:

![10 m DEM, raw LiDAR and smoothed LiDAR contours side by side](../img/terrain_comparison.png)

- **10 m DEM (left):** gets the big landforms right, but was built mostly from 1960s–90s contours (±5 m). Features smaller than the original contour interval were never captured.
- **Raw LiDAR (middle):** gullies, small spurs and knolls the 10 m DEM misses. Also "noise": in reality, centimetre-scale bumps (ruts, logs, old diggings) on flat ground.
- **Smoothed LiDAR (right):** a 2 m Gaussian blur, with contour loops under 10 m across removed. It reads like a map and keeps the real detail, though it also removes genuine small pits and knolls.

## Things to keep in mind

- **A DEM is processed, not raw.** LiDAR returns are classified as ground or not ground, then gridded. Misclassification creates false bumps (scrub, logs) or removes real ones (rocks, cliff edges). Gaps under dense vegetation or water are interpolated.
- **"±10 cm" is measured on open, hard ground.** Accuracy is worse under thick vegetation, which is often exactly where orienteering happens.
- **Bare earth only.** There's no vegetation, so no runnability. The point cloud does contain vegetation returns, which is a possible future extension.
- **Snapshot in time.** Earthworks, dams and tracks may have changed since the survey.
- **Flat ground magnifies everything.** A contour moves sideways by about the height change divided by the slope: 10 cm on a 2% slope moves it 5 m. That's why contours on gentle ground change shape when the contour heights are shifted by a metre or two:

![Contours shifted up 2 m](../img/contour_offset_2m.png)

- **Route finding should use the grid itself, not the drawn contours.** Use cells of a few metres, about the scale a runner feels slope, so ruts and logs don't distort travel times.

## Try it

```bash
# 10 m DEM, anywhere in Victoria
python tools/contour_map.py --lat -37.469947 --lon 143.907394 --source vicmap10 --epsg 7855 --out map.png

# LiDAR tiles downloaded from ELVIS (file or folder), smoothed
python tools/contour_map.py --lat -37.469947 --lon 143.907394 --source path/to/tiles --smooth 2 --min-loop 10 --out map.png
```

Options: `--size` (metres, default 1000), `--interval` (default 5), `--offset` (shift contour heights), `--smooth` (Gaussian sigma in metres), `--min-loop` (drop small closed loops).
