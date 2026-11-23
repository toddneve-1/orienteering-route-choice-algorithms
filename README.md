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
<summary>How the time between points is worked out</summary>

The time for each move is the distance multiplied by the pace. Pace depends on:

- **Gradient along the move:** fastest slightly downhill (about 10%), slower uphill and on steep downhill. How much slower uphill depends on the runner.
- **Gradient across the move:** running diagonally across a slope is slower (`parallel_penalty`).

![Pace by gradient for three runners](img/pace_curve.png)

The grid is the Golden Plains LiDAR averaged to points 3 m apart (2 m for the risk examples), which keeps the gullies and spurs without the noise of the raw 0.5 m data. Code: [`routechoice/pace.py`](routechoice/pace.py) and [`routechoice/costs.py`](routechoice/costs.py).

</details>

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

The area used below is 2 km × 2 km with points 3 m apart: a 666 × 666 grid, about 440,000 points. So we need to reduce the number of options.

## 4. Build up the route piece by piece (Dijkstra)

There is overlap in the possible routes. Wherever there is overlap, we can break the routes down into smaller segments and work out which way is faster for that segment. Any route which follows the slower way for that segment is discarded, because we know it will necessarily be slower.

In practice:

- Expand outwards from the start along all possible paths.
- Prioritise which ones to look at first using a queue, based on shortest travel time.
- Keep track of the fastest way to each point.
- Keep going until we reach the target, and all other paths have run over the best time to the target.

![Dijkstra expanding outwards from the start until it reaches the control](img/dijkstra.gif)

The shaded area is every point the search has worked out the fastest time to. It expands from the start until it reaches the control.

**Principle:** build up the best route piece by piece, instead of considering every route. This reduces the work because worse routes are discarded straight away (based on a short segment) rather than after considering the whole route.

**How long does it take?** In a sense, you are expanding out in rings. This part is very different to how you would do it. You would likely have the intuition that going backwards is very rarely the best way, but the computer has nothing like that.

## 5. Heuristic (A\*)

We can use a heuristic to guide the search towards the goal. The heuristic is an estimate of how long it will take to get to the goal from where you are now. We intentionally pick an estimate that is less than or equal to the actual time.

It has two functions:

1. **Refines the queue:** we start by exploring promising directions, according to the heuristic.
2. **Bounds the search:** directions that will necessarily take longer to reach the goal are cut off.

![Area searched by Dijkstra vs A*](img/astar.png)

On this leg A\* finds the same route while searching about 40% as many points.

The heuristic used is the straight line to the control at the pace for its average gradient. That doesn't always give the optimal route, but the difference is small. It also needs to be quick to calculate: it's worked out every time a point is reached. Written with NumPy, each estimate took about 30 microseconds and A\* ended up slower than Dijkstra. Written with plain Python maths for single values, it takes about 0.3 microseconds and A\* is faster.

On the map: intuition only helps if it's quick to apply.

**Principle:** use some sense of the fast direction to guide your search for the best route, and eliminate bad routes early.

| A heuristic saves more time where… | A heuristic will likely not help much where… |
|---|---|
| The heuristic is more accurate | There is a lot of branching (you still need to calculate the branches anyway) |
| The space is bigger (i.e. the route is longer) | An "obvious" path is blocked |
| **Orienteering:** a long leg. Requires good intuition for the terrain | **Orienteering:** a sprint race. You may need to accept more of a brute-force approach |

## 6. Bi-directional

Another limitation, easier to see with Dijkstra, is that the explored area is very large. It can be limited by exploring from both the start and the end, until the two circles meet. The number of options to consider is far smaller. The trade-off is the processing overhead of running two calculations.

![Area searched by Dijkstra vs bi-directional](img/bidirectional.png)

Green is searched from the start, orange from the control. The two searches stop once they meet and no better route is possible.

This is a little different to the concept of an attack point (which is more about navigation than the fastest route), but you get the idea. You find the best route by combining the best exit from the start with the best entry to the finish.

| Works well with… | Does not work well with… |
|---|---|
| High branching | Short routes with low branching: better to just visualise the whole route |
| Large areas (long route choices) | |
| **Orienteering:** legs (especially long legs) with various options. Not limited to any type of race | |

It's a similar concept in your mind. Tracing two routes, one from the start and one backwards from the control, and finding where they meet, can be more mentally intensive than tracing one route from start to finish. The point is to think about when it's worth doing one vs the other.

When you are already using a heuristic, bi-directional has diminishing returns, because the heuristic has already limited the search area.

![Area searched by A* vs bi-directional A*](img/astar_bidirectional.png)

With the heuristic, both searches head towards each other and overlap through the middle. Together they search more points than A\* on its own (205,178 vs 152,006).

## 7. Heuristic vs bi-directional

| | Heuristic | Bi-directional |
|---|---|---|
| **Strength** | Accurate heuristic | High branching |
| **Weakness** | High branching; obvious path is blocked | Short routes |
| **Both** | Space is large | |

- Both help more the longer the leg gets.
- The more branching, the more helpful bi-directional becomes and the less helpful the heuristic becomes.

On the leg above (1.4 km, corner to corner):

| Search | Points searched | Time | Route |
|---|---:|---:|---:|
| Dijkstra | 378,885 | 3.4 s | 10:59 |
| A\* | 152,006 | 2.6 s | 10:59 |
| Bi-directional | 280,872 | 4.4 s | 10:59 |
| Bi-directional A\* | 205,178 | 5.1 s | 10:59 |

Times are on one computer and will vary. All four find the same route. Bi-directional searches fewer points than Dijkstra, but running two searches costs more per point, so it's no faster here. Adding bi-directional on top of A\* makes it slower: the heuristic has already limited the search area.

### High branching: a sprint area

A sprint area has far more branching: buildings, courtyards, passages and walls, with many dead ends. The area below is made up (not a real place), but has that kind of layout. The control sits in a courtyard that can only be entered from the north, so the obvious line is blocked.

![Area searched by each search in a made-up sprint area](img/sprint.png)

| Search | Points searched | Route |
|---|---:|---:|
| Dijkstra | 71,963 | 2:39 |
| A\* | 17,948 | 2:39 |
| Bi-directional | 38,131 | 2:39 |
| Bi-directional A\* | 13,090 | 2:39 |

- With the obvious line blocked, A\* searches about 25% of what Dijkstra does. On typical legs in the same area it searches about 15%.
- Here, bi-directional A\* beats A\* on its own. That's the opposite of the forest leg above.
- Over 20 legs of similar length, the made-up sprint area did **not** favour bi-directional more than the forest did (bi-directional searched about 60% of Dijkstra's points in the sprint area, 50% in the forest). In the model, the case where bi-directional really helps is when the obvious path is blocked, rather than branching as such.

## 8. Ranges and risk

Up until now, the time between points has been fixed. In reality it can vary, e.g. with the level of traffic at different times of day.

In orienteering, the low end of the range is perfect execution (risk-free), and the high end includes mistakes. Two types of risk are added on top of the risk-free time:

- **Approach risk:** mistakes close to the control. Higher when moving fast and when coming in downhill; lower when coming in along a clear feature.
- **Terrain risk:** drifting off line when not following a clear linear feature. Lower when moving straight up or down a clear spur or gully, and a little lower when following a contour on a steep slope.

Instead of calculating the absolute fastest route (which assumes perfect execution), we find the route that minimises **expected** travel time. So the route may choose slower options that reduce the chance of making a mistake.

The example leg below is about 1.3 km, from a gully near the top of the Golden Plains area to a gully in the bottom right.

![Approach risk, terrain risk and both, on the same leg](img/risk_types.png)

At skill 1 (club level):

| | Fastest risk-free route | Best route once risk is added |
|---|---|---|
| Approach risk | 8:49 (expected 8:56) | expected 8:55 (8:50 risk-free) |
| Terrain risk | 8:49 (expected 9:34) | expected 9:22 (9:01 risk-free) |
| Both | 8:49 (expected 9:41) | expected 9:28 (9:03 risk-free) |

<details>
<summary>How the expected time is worked out</summary>

Every route on a leg carries at least some risk (the lowest of any route: the *floor*). That floor is the same whichever route you take, so it doesn't affect the choice, but it does affect the size of the expected time. Only the extra risk above the floor decides the route. So:

> expected time = risk-free time + skill × (k × floor + (route's risk − floor))

- **k = 0.15** scales the floor down to a realistic size (about 15–30 s on a leg like this for a club orienteer).
- **skill** scales everything: lower is a more skilled navigator. It makes both the floor and the gaps between routes smaller, so skilled navigators stay closer to the fastest route.

Terrain risk uses the shape of the ground smoothed over 10 m (spurs and gullies are tens of metres across), counted up to 6 m either side of a spur or gully line. Code: [`routechoice/risk.py`](routechoice/risk.py) and [`routechoice/costs.py`](routechoice/costs.py).

</details>

### Navigation skill

The same leg at three skill levels:

![The same leg at skill 0.3, 1 and 2](img/risk_skill.png)

| Skill | Best route: expected (risk-free) | Fastest risk-free route: expected |
|---|---|---|
| 0.3 (strong) | 8:59 (8:51) | 9:00 |
| 1 (club) | 9:28 (9:03) | 9:41 |
| 2 (novice) | 10:29 (9:46) | 11:19 |

- A strong navigator stays close to the fastest route.
- At club level the route moves west through the side gullies.
- A novice takes a separate line east along the high side: about a minute slower if run perfectly, but about 50 s faster on expected time.

A simpler example: three starts below a gully, each a little further from the gully's line, all going to the same point up the gully.

![Three starts at increasing distance from a gully's line, at four skill levels](img/risk_gully.png)

- **A** is on the gully's line: every skill level follows the gully.
- **B:** only the most skilled (0.1) goes straight; everyone else uses the gully (about 1 s slower if run perfectly).
- **C** is the furthest: the two more skilled levels go straight, club and novice use the gully (about 5 s slower if run perfectly).

The further the gully is from the direct line, the more skilled you need to be before going straight pays off.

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

The example below uses a wider area (about 3.9 km × 3.9 km, Wombat's Wallow, Vicmap 10 m DEM). The time to the control is worked out once, from everywhere. After that, the route from any start can be read straight off it.

![Left: time to the control from everywhere, and routes from six starts. Right: points searched on one leg](img/precalculation.png)

| | Points searched | Time |
|---|---:|---:|
| Pre-calculating the time to the control from all 152,100 points (once) | 152,100 | 1.0 s |
| Then, each route from a start | | about 2 ms |
| One leg without it: Dijkstra | 115,470 | 0.9 s |
| One leg without it: A\*, straight-line estimate | 44,047 | 0.6 s |
| One leg with it: A\*, pre-calculated times | 233 | 4 ms |

The pre-calculation costs about as much as one Dijkstra search, but then serves every start. It has to be redone if the control or the terrain changes.

On the map: learning an area's gateways and bottlenecks in advance means each leg's route choice starts half-solved.

---

## Try your own location

Run the route model for any location in Victoria and get the same figures for it:

```bash
git clone https://github.com/toddneve-1/orienteering-route-choice-algorithms
cd orienteering-route-choice-algorithms
pip install -r requirements.txt

# a 2 km square around a point; start and control in opposite corners
python explore.py --lat -37.4871 --lon 144.4175

# choose the start and control yourself (latitude,longitude)
python explore.py --start -37.4900,144.4100 --finish -37.4800,144.4260

# LiDAR tiles downloaded from ELVIS instead of the 10 m DEM
python explore.py --lat -37.4746 --lon 143.9129 --source path/to/tiles --cell 3
```

The figures go into `out/<location>/`: the route, the four search comparisons, the risk figure (add `--gif` for the Dijkstra animation) and `results.md` with the timings. Other options: `--size` (km), `--cell` (metres between points) and `--steep-slope` (the runner: 6 = fast uphill, 16 = slow uphill).

By default the elevation is the free Vicmap 10 m DEM, downloaded automatically for anywhere in Victoria. It's coarser than LiDAR (see [terrain data](docs/terrain-data.md)), so small features won't show.

## Repository layout

| Path | Contents |
|---|---|
| `explore.py` | Run the route model for any location (see above) |
| `routechoice/` | The route model: terrain, pace, risk, move costs, searches, map drawing, figures |
| `figures/` | Scripts that generate the images in this README |
| `tests/` | Checks that the searches agree and the cost model behaves |
| `tools/contour_map.py` | Contour map from coordinates, using the Vicmap 10 m DEM or local LiDAR tiles |
| `data/` | Terrain: Golden Plains LiDAR, 2 km × 2 km, averaged to 2 m, 3 m and 4 m |
| `docs/` | More detail: [terrain data](docs/terrain-data.md) |
| `img/` | Generated figures |

```bash
pip install -r requirements.txt
python figures/road_network.py
python figures/grid_resolution.py
python figures/pace_curve.py
python figures/search_comparison.py
python figures/sprint.py
python figures/risk.py
python figures/precalculation.py
python -m pytest tests
```

Using the model directly:

```python
import routechoice as rc

T = rc.load_terrain()                                    # elevation, km grid, magnetic north
start = rc.closest(-0.5, -0.5, T.X_rot, T.Y_rot)
goal = rc.closest(0.5, 0.5, T.X_rot, T.Y_rot)
times = rc.build_move_costs(T.elevation, T.X, T.Y)       # 16 moves from every point
h = rc.make_heuristic(T.elevation, T.X, T.Y)
path, minutes = rc.astar_directional(start, goal, times, h)
```

## Data and credits

- **Vicmap Elevation 10m DEM:** © State of Victoria (Department of Transport and Planning), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Golden Plains 2021 LiDAR DEM (0.5 m):** © State of Victoria (Department of Transport and Planning), obtained through [ELVIS](https://elevation.fsdf.org.au/) (Geoscience Australia). Used under the open licence shown on ELVIS. `data/` holds four tiles (2 km × 2 km) averaged to 2, 3 and 4 m.
- Travel times in the road network figure are rounded and illustrative. The sprint area is made up.

## Licence

Code: [MIT](LICENSE). Data is under its own licence (above).
