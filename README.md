# What Google Maps Can Teach Us About Route Choice in Orienteering

*From brute force to Dijkstra, A\* and risk: building up the fastest route, one principle at a time.*

A computer doesn't run through a forest, and a human doesn't run Dijkstra's algorithm. Don't take the comparison too literally. Focus on the general principles (spoiler: they're often quite fundamental) and keep an open mind.

## TL;DR

| Principle | What the algorithm does | What it means on the map |
|---|---|---|
| **Build up the best route piece by piece** | Throws away a slower way to any point as soon as a faster one is found | Where routes overlap, settle the shared part once. Don't re-plan the whole leg |
| **Use your intuition (heuristic)** | Searches first in the direction that looks promising | Develop a feel for the fast direction. Know when it fails: lots of branching, or the obvious path is blocked |
| **Work from both ends (bi-directional)** | Searches out from the start and back from the finish until they meet | Plan your exit from the start and your entry to the control. Pays off most on long legs with many options |
| **Risk vs reward** | Minimises *expected* time, not best-case time | Factor in the chance of a mistake, and set your risk appetite to the race |

## Contents

1. [How a route planner sees the world](#1-how-a-route-planner-sees-the-world)
2. [From roads to forest: points on a grid](#2-from-roads-to-forest-points-on-a-grid)
3. [Why not just try every route?](#3-why-not-just-try-every-route)
4. [Build the route piece by piece (Dijkstra)](#4-build-the-route-piece-by-piece-dijkstra)
5. [Use your intuition (A\*)](#5-use-your-intuition-a)
6. [Work from both ends (bi-directional search)](#6-work-from-both-ends-bi-directional-search)
7. [Heuristic vs bi-directional: when to use which](#7-heuristic-vs-bi-directional-when-to-use-which)
8. [Ranges and risk](#8-ranges-and-risk)
9. [Pre-computation](#9-pre-computation)
10. [Summary](#10-summary)

---

## 1. How a route planner sees the world

A routing engine doesn't see a map. It sees **nodes** (towns, intersections) joined by **edges** (roads), each with a **travel time**. Times can be directional: uphill and downhill, or a one-way street. Finding the fastest route means finding the chain of edges with the smallest total time.

![Road network between six Victorian towns with travel times on each road](img/road_network.png)

Even this tiny network has 8 routes from Ballarat to Bendigo that never pass through the same town twice. A real road network has millions of nodes.

## 2. From roads to forest: points on a grid

In orienteering you're not restricted to lines, but the same idea still applies:

- Many orienteers already think point to point. For example: road corner, then bearing to the ditch; top of the gully, then bottom of the gully.
- Space the points closely enough and the "network" becomes almost continuous movement. At 50 m apart you wouldn't expect to pass through every point. At a few metres apart they describe your actual line.

So the terrain becomes a grid of points. Each point links to its neighbours, and the time for each step depends on the ground (here, just the slope).

![The same leg solved on a 50 m and a 5 m grid of points](img/grid_resolution.png)

The 50 m grid can only zig-zag between its points, so it misses the line that contours around the slope. The 5 m grid finds it and is about 15% faster. The finer the grid, the more realistic the route, but the more points there are to search. That trade-off drives the rest of this article.

<details>
<summary>Where the terrain comes from</summary>

Elevation comes from free government data: a 10 m Digital Elevation Model (DEM) for all of Victoria, and 0.5 m LiDAR where it's openly available. LiDAR shows the gullies, spurs and knolls that orienteering depends on. The 10 m DEM smooths most of them away. See [docs/terrain-data.md](docs/terrain-data.md) for the sources, their limitations and a side-by-side comparison.

</details>

## 3. Why not just try every route?

Computers are fast, so why not calculate the time for every possible route and pick the best? The minimum rule is to never visit the same point twice (a *self-avoiding walk*). Even so, the number of routes explodes. For a square grid of points, corner to corner:

| Grid of points | Possible routes | Time to check them all at 1 billion routes per second |
|---|---:|---|
| 2 × 2 | 2 | instant |
| 3 × 3 | 12 | instant |
| 4 × 4 | 184 | instant |
| 5 × 5 | 8,512 | instant |
| 6 × 6 | 1,262,816 | 1 millisecond |
| 7 × 7 | 575,780,564 | 0.6 seconds |
| 8 × 8 | 789,360,053,252 | 13 minutes |
| 9 × 9 | about 3.3 × 10¹⁵ | 38 days |
| 10 × 10 | about 4.1 × 10¹⁹ | 1,300 years |
| 11 × 11 | about 1.6 × 10²⁴ | 50 million years |

A 1 km leg on a 5 m grid is 200 × 200 points. Brute force is hopeless, even for a computer. The rest of this article is about **narrowing the options down**.

<sub>Counts are [OEIS A007764](https://oeis.org/A007764), checked by brute force up to 5 × 5.</sub>

## 4. Build the route piece by piece (Dijkstra)

**The idea.** Routes overlap. Wherever two routes reach the same point, only the faster one can be part of the best route, so the slower one is thrown away immediately. There's no need to follow it to the finish.

**How it works.** Expand outwards from the start, always continuing from the point with the shortest travel time so far (a priority queue). Keep a record of the fastest known time to every point reached. Stop when the finish is reached and every other partial route already takes longer.

> **Figure coming:** Dijkstra expanding outwards from the start, generated with this project's code.

**Principle:** build up the best route piece by piece instead of considering whole routes. Bad options are discarded after a short segment, not at the end.

**On the map:** the search expands in rings, *including backwards*, because the computer has no sense of direction. You would never do that. That's the next principle.

## 5. Use your intuition (A\*)

A **heuristic** is an estimate of the time remaining from any point to the finish. It's deliberately optimistic: never more than the real time. For example, straight-line distance at your fastest running speed. It does two jobs:

1. **Prioritises the queue:** promising directions are explored first.
2. **Bounds the search:** directions that must take longer are cut off early.

> **Figure coming:** the area explored by Dijkstra vs A\* on the same leg.

**Principle:** use your sense of the fast direction to guide the search, and drop bad options early.

<details>
<summary>When the heuristic helps, and when it doesn't</summary>

| Saves the most time when… | Helps little when… |
|---|---|
| The heuristic is accurate | There's lots of branching: every branch still needs checking |
| The search space is big (a long route) | The "obvious" path is blocked |
| **Orienteering:** a long leg where you read the terrain well | **Orienteering:** a sprint race. You may have to accept a more brute-force approach |

Why "never more than the real time"? If the estimate is too high, the search can skip the true best route. An optimistic estimate guarantees the answer is still optimal.

</details>

## 6. Work from both ends (bi-directional search)

Dijkstra's explored area is a large circle. Searching from **both the start and the finish** until the two circles meet covers far less ground. Two small circles are much smaller than one big one. The cost is the overhead of running two searches at once.

> **Figure coming:** one large search circle vs two meeting circles.

**Principle:** find the best route by combining the best exit from the start with the best entry to the control. This is related to an *attack point*, though that's about navigation rather than speed.

<details>
<summary>When it helps</summary>

| Works well with… | Works poorly with… |
|---|---|
| High branching | Short routes with little branching: just picture the whole route |
| Large search areas (long route choices) | |
| **Orienteering:** legs with various options, especially long ones, in any type of race | |

The same is true in your head. Tracing one line forwards from the start and another backwards from the control, then finding where they meet, can take more mental effort than tracing one route. The skill is knowing when it's worth it.

Once a good heuristic is in use, bi-directional search has **diminishing returns**: the heuristic has already shrunk the search area.

</details>

## 7. Heuristic vs bi-directional: when to use which

| | Heuristic (A\*) | Bi-directional |
|---|---|---|
| **Strength** | Accurate heuristic | High branching |
| **Weakness** | High branching; obvious path blocked | Short routes |
| **Both** | Help more the longer the leg | |

- Both help more the longer the leg gets.
- The more branching, the more bi-directional helps and the less the heuristic does.
- Used together, bi-directional adds less than it does on its own.

## 8. Ranges and risk

So far each step has had a fixed time. In reality it varies: traffic depends on the time of day. In orienteering:

- the **low end** of the range is **perfect execution**
- the **high end** includes **mistakes**

So some movements can be made "riskier" than others in the model:

- **Running diagonally across a slope** is risky. That pushes routes up and down gullies and spurs, or along the contours.
- **Running fast near the control** is risky. That pushes routes towards an uphill entry into the control.

> **Figure coming:** fastest route vs lowest-expected-time route on the same leg. The safer route avoids diagonal slopes and a fast entry into the control.

Instead of the absolute fastest route (which assumes perfect execution), the search now **minimises expected time**. It may choose a slower line if that line reduces the chance of a mistake.

**On the map:** weigh the odds of a mistake against the extra time. The less likely you are to make mistakes, the more you should simply take the fastest route. That makes this very individual: it depends on where *you* tend to make mistakes.

**Risk appetite.** Google Maps minimises the average (risk-neutral). But the stakes of the race can change which route is best:

| Appetite | Goal | Example |
|---|---|---|
| **Risk-averse** | Avoid bad outcomes | Relay: a route 10 s faster on average, with a small risk of a 5 minute mistake, may not be worth it |
| **Risk-neutral** | Minimise average time | Like Google Maps: best over many races |
| **Risk-seeking** | Chase the best case | Borderline to qualify, or chasing a medal: a route 10 s slower on average, but with a chance of gaining 10 s, may be worth it |

## 9. Pre-computation

Routing engines don't start from scratch for every request. Part of the work is done in advance. Storing the best route between every pair of points isn't feasible, but you can pre-compute around natural **gateways and bottlenecks**: lines that most routes must cross. The more you pre-compute, the faster each query is. The cost comes when something changes, because then everything pre-computed has to be updated.

**On the map:** learn the area's gateways (bridges, gaps in fences, saddles, track junctions) before the race, so each leg's route choice starts half-solved.

## 10. Summary

1. **Build up the best route piece by piece**, especially where routes overlap.
2. **Heuristic:** develop your intuition to guide your search for the fastest route. It's used almost all the time, but know its limits: high branching and blocked obvious paths.
3. **Bi-directional:** consider your exit from the start and your entry to the control. It works best the longer the leg and the more branching it has.
4. **Risk vs reward:** factor in the chance of a mistake, and set your risk appetite to the race.

---

## Repository layout

| Path | Contents |
|---|---|
| `figures/` | Scripts that generate every image in this README |
| `tools/contour_map.py` | Contour map from coordinates: Vicmap 10 m DEM, or local LiDAR tiles |
| `data/` | Small derived terrain sample (Golden Plains LiDAR, averaged to 2 m) |
| `docs/` | Detail pages: [terrain data](docs/terrain-data.md) |
| `img/` | Generated figures |

```bash
pip install -r requirements.txt
python figures/road_network.py
python figures/grid_resolution.py
```

## Data and credits

- **Vicmap Elevation 10m DEM:** © State of Victoria (Department of Transport and Planning), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Golden Plains 2021 LiDAR DEM (0.5 m):** © State of Victoria (Department of Transport and Planning), obtained through [ELVIS](https://elevation.fsdf.org.au/) (Geoscience Australia). Used under the open licence shown on ELVIS. `data/` holds a 2 m average of one tile.
- Road travel times in Figure 1 are rounded and illustrative.

## Licence

Code: [MIT](LICENSE). Data remains under its own licence (above).
