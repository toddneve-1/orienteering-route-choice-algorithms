# What Google Maps Can Teach Us About Route Choice in Orienteering

Not to take things too literally: there are obviously differences in how a computer operates compared to a human brain. Focus on the general principles (spoiler: they are often quite fundamental), and keep an open mind.

## Principles

| Principle | In short |
|---|---|
| **Build up the best route piece by piece** | Especially where there is overlap between routes |
| **Heuristic** | Develop your intuition to help guide your search for the fastest route. More or less always used, but be aware of its limits: high branching, obvious path is blocked |
| **Bi-directional** | Consider your exit from the start and your entry to the control. More effective the longer the leg and the more branching it has |
| **Risk vs reward** | Factor in the chance of making a mistake when deciding the best route for you. Consider your risk appetite for the race |

## Contents

1. [How Google finds the fastest route](#1-how-google-finds-the-fastest-route)
2. [Points on an orienteering map](#2-points-on-an-orienteering-map)
3. [Why not calculate every route?](#3-why-not-calculate-every-route)
4. [Build up the route piece by piece (Dijkstra)](#4-build-up-the-route-piece-by-piece-dijkstra)
5. [Heuristic (A\*)](#5-heuristic-a)
6. [Bi-directional](#6-bi-directional)
7. [Heuristic vs bi-directional](#7-heuristic-vs-bi-directional)
8. [Ranges and risk](#8-ranges-and-risk)
9. [Pre-calculation](#9-pre-calculation)

We will build up in complexity, step by step, until we get to something which resembles how Google Maps works.

---

## 1. How Google finds the fastest route

On a basic level:

- There are points (towns, intersections) with a time between them. The time can be directional.
- It looks at the different routes possible between the start and finish, and adds up the time between points.

![Road network between six Victorian towns with travel times on each road](img/road_network.png)

## 2. Points on an orienteering map

In orienteering you are generally not restricted to lines. Nonetheless, there are some analogies:

- Some orienteers use a point-to-point framework, e.g. corner of the road, bearing to the ditch; top of the gully to the bottom of the gully.
- If you compress the points enough, it becomes closer to a continuous range of movement. If points are 50 m apart, we wouldn't expect the route to go through them. If they are a few metres apart, it becomes a much more accurate estimate. In practice, that's what is done here.

From each point you can move to 16 neighbouring points: the 8 compass directions, plus 8 knight's moves (as in chess).

![A natural route overlaid with grid points 50 m apart and 10 m apart](img/grid_resolution.png)

<details>
<summary>Terrain data</summary>

Elevation is from free government data: the Vicmap 10 m DEM for all of Victoria, and 0.5 m LiDAR where it is openly available. See [docs/terrain-data.md](docs/terrain-data.md) for sources, limitations and a comparison.

</details>

## 3. Why not calculate every route?

Computers can calculate extremely quickly, so you might think it's straightforward to calculate the time for every possible route.

The minimum rule to eliminate nonsensical routes is that you cannot revisit any point (called a *self-avoiding walk*). Even so, corner to corner on a square grid:

| Grid | Possible routes |
|---|---:|
| 2 × 2 | 2 |
| 3 × 3 | 12 |
| 7 × 7 | 575,780,564 |

A 1 km leg with points 5 m apart is a 200 × 200 grid. So we need to reduce the number of options.

## 4. Build up the route piece by piece (Dijkstra)

There is overlap in the possible routes. Wherever there is overlap, we can break the routes down into smaller segments and work out which way is faster for that segment. Any route which follows the slower way for that segment is discarded, because we know it will necessarily be slower.

In practice:

- Expand outwards from the start along all possible paths.
- Prioritise which ones to look at first using a queue, based on shortest travel time.
- Keep track of the fastest way to each point.
- Keep going until we reach the target, and all other paths have run over the best time to the target.

> **Figure to come:** Dijkstra expanding outwards from the start.

**Principle:** build up the best route piece by piece, instead of considering every route. This reduces the work because worse routes are discarded straight away (based on a short segment) rather than after considering the whole route.

**How long does it take?** In a sense, you are expanding out in rings. This part is very different to how you would do it. You would likely have the intuition that going backwards is very rarely the best way, but the computer has nothing like that.

## 5. Heuristic (A\*)

We can use a heuristic to guide the search towards the goal. The heuristic is an estimate of how long it will take to get to the goal from where you are now. We intentionally pick an estimate that is less than or equal to the actual time.

It has two functions:

1. **Refines the queue:** we start by exploring promising directions, according to the heuristic.
2. **Bounds the search:** directions that will necessarily take longer to reach the goal are cut off.

> **Figure to come:** the area Dijkstra explores vs A\*.

**Principle:** use some sense of the fast direction to guide your search for the best route, and eliminate bad routes early.

| A heuristic saves more time where… | A heuristic will likely not help much where… |
|---|---|
| The heuristic is more accurate | There is a lot of branching (you still need to calculate the branches anyway) |
| The space is bigger (i.e. the route is longer) | An "obvious" path is blocked |
| **Orienteering:** a long leg. Requires good intuition for the terrain | **Orienteering:** a sprint race. You may need to accept more of a brute-force approach |

## 6. Bi-directional

Another limitation, easier to see with Dijkstra, is that the explored area is very large. It can be limited by exploring from both the start and the end, until the two circles meet. The number of options to consider is far smaller. The trade-off is the processing overhead of running two calculations.

> **Figure to come:** one large circle vs two smaller circles.

This is a little different to the concept of an attack point (which is more about navigation than the fastest route), but you get the idea. You find the best route by combining the best exit from the start with the best entry to the finish.

| Works well with… | Does not work well with… |
|---|---|
| High branching | Short routes with low branching: better to just visualise the whole route |
| Large areas (long route choices) | |
| **Orienteering:** legs (especially long legs) with various options. Not limited to any type of race | |

It's a similar concept in your mind. Tracing two routes, one from the start and one backwards from the control, and finding where they meet, can be more mentally intensive than tracing one route from start to finish. The point is to think about when it's worth doing one vs the other.

When you are already using a heuristic, bi-directional has diminishing returns, because the heuristic has already limited the search area.

## 7. Heuristic vs bi-directional

| | Heuristic | Bi-directional |
|---|---|---|
| **Strength** | Accurate heuristic | High branching |
| **Weakness** | High branching; obvious path is blocked | Short routes |
| **Both** | Space is large | |

- Both help more the longer the leg gets.
- The more branching, the more helpful bi-directional becomes and the less helpful the heuristic becomes.

## 8. Ranges and risk

Up until now, the time between points has been fixed. In reality it can vary, e.g. with the level of traffic at different times of day.

In orienteering, the low end of the range is perfect execution, and the high end includes mistakes. We can reflect this by making certain movements riskier than others. For example:

- Moving diagonally across a slope is risky. This encourages movement up and down gullies and spurs, or along contours.
- Moving fast near the control is risky. This encourages an uphill entry into the control.

> **Figure to come:** routes that avoid diagonal slopes and a fast entry into the control.

Instead of calculating the absolute fastest route (which assumes perfect execution), we find the route that minimises **expected** travel time. So the route may choose slower options that reduce the chance of making a mistake.

**Insights:**

- In deciding to change your route, you weigh up the odds of making a mistake against the extra time. The less chance of a mistake, the better off you are simply going for the absolute fastest route.
- For this reason, it is highly individual. It depends on the situations where you tend to make mistakes.

While Google Maps does not do this, outcomes can also be weighted:

| Approach | Description | Example |
|---|---|---|
| **Risk-averse** | Avoid bad outcomes | A route which is on average 10 s faster, but carries a small risk of a 5 minute mistake, might not be worth it in a relay |
| **Risk-neutral** | Minimise average time | Like Google Maps |
| **Risk-seeking** | Chase best-case outcomes | A route which is on average 10 s slower, but has the possibility of a 10 s gain, might be worth it if you are borderline to qualify or win a race or medal |

The point is that risk vs reward can depend on your circumstances.

## 9. Pre-calculation

To some extent we can pre-calculate the best route. It is generally not feasible to calculate and store the best route between every two points. But you can pre-calculate around lines that most routes cross: natural gateways or bottlenecks.

The more you pre-calculate, the better. But if you pre-calculate everything and something changes, there is a lot of updating to do.

---

## Repository layout

| Path | Contents |
|---|---|
| `figures/` | Scripts that generate the images in this README |
| `tools/contour_map.py` | Contour map from coordinates, using the Vicmap 10 m DEM or local LiDAR tiles |
| `data/` | Terrain sample: Golden Plains LiDAR, averaged to 2 m |
| `docs/` | More detail: [terrain data](docs/terrain-data.md) |
| `img/` | Generated figures |

```bash
pip install -r requirements.txt
python figures/road_network.py
python figures/grid_resolution.py
```

## Data and credits

- **Vicmap Elevation 10m DEM:** © State of Victoria (Department of Transport and Planning), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Golden Plains 2021 LiDAR DEM (0.5 m):** © State of Victoria (Department of Transport and Planning), obtained through [ELVIS](https://elevation.fsdf.org.au/) (Geoscience Australia). Used under the open licence shown on ELVIS. `data/` holds a 2 m average of one tile.
- Travel times in the road network figure are rounded and illustrative.

## Licence

Code: [MIT](LICENSE). Data is under its own licence (above).
