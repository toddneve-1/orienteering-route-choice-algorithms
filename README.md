# What Google Maps Can Teach Us About Route Choice in Orienteering

At the outset, I would caveat that there are clearly differences in how a computer operates compared to a human brain. Nonetheless, there is a lot we can learn from how a computer optimises route choice. Focus on the general principles (spoiler: they are often quite fundamental), and keep an open mind.

## Principles

| Principle | In short |
|---|---|
| **Build up the best route piece by piece** | Especially where there is overlap between routes |
| **Heuristic** | Develop your intuition to help guide your search for the fastest route. More or less always used, but be aware of its limits: high branching, obvious path is blocked |
| **Bi-directional** | Consider your exit from the start and your entry to the control. More effective the longer the leg and the more branching it has |
| **Risk vs reward** | Factor in the chance of making a mistake when deciding the best route for you. Consider your risk appetite for the race |
| **Know yourself** | The best route depends on the runner: how well you climb, how well you navigate |
| **Pre-calculate** | Work out the hard parts before you need them, e.g. the best way into a control from every side |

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

### How many directions?

With points on a grid, a route can only head in the directions the moves allow. A line at any other angle has to zig-zag between the two nearest directions, which makes it longer than it really is.

![Points reached in the same time on open flat ground, with 8, 16 and 48 move directions](img/move_directions.png)

| Directions from each point | Worst extra distance |
|---|---:|
| 8 (compass) | 8.2% |
| 16 (compass + knight's moves) | 2.7% |
| 48 (every point up to 4 away) | 0.8% |

In the bush, 16 directions are plenty: you rarely run a perfectly straight line for long, and the error is small next to everything else. On a sprint map the paths are straight and run at any angle. With 16 directions, routes cut corners into the grass to make up the angle. The sprint example below uses 48.

### The best route depends on the runner

A strong climber and a weak climber, on the same leg (about 1.3 km, Golden Plains):

![Fastest route for a fast, default and slow uphill runner, with height profiles and each runner's time on each route](img/runner_routes.png)

- The **fast uphill** runner goes straight over the top: 46 m of climb, 8:07.
- The **slow uphill** runner goes around the side of the hill: 28 m of climb, 9:22.
- On the fast climber's route, the slow climber would take 10:02: 40 s slower than going around.
- On the slow climber's route, the fast climber would take 8:30: 23 s slower than going over.

Same map, same leg, different best route. Nobody else's route choice is necessarily right for you.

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

### On a sprint map

The same search on a sprint leg (8 to 9, about 380 m in a straight line), with buildings, walls and out-of-bounds areas that can't be crossed. The ground is treated as flat, so time is just distance at 5 min/km. The shaded area is everywhere the search has reached by each time.

![Area searched by Dijkstra on the sprint leg after 30 s, 1 min, 1:30, 2 min and when it reaches 9](img/sprint_time_steps.png)

| Time | Area searched |
|---|---:|
| 0:30 | 9,775 m² |
| 1:00 | 22,027 m² |
| 1:30 | 37,364 m² |
| 2:00 | 51,503 m² |
| 2:23 (reaches 9) | 58,527 m² |

The rings are no longer round: they flow along the streets and passages and stop at buildings. By the time the search reaches 9 it has covered most of the map, including the whole area back behind 8.

<details>
<summary>How the sprint map was set up</summary>

The map is a screenshot of the course in Livelox. Each pixel is sorted into areas you can and can't cross: buildings, olive green and hatched out-of-bounds areas, and uncrossable walls (black lines at least 5 pixels wide; thinner black lines such as path edges can be crossed). Walls and hand-marked barriers block every point they touch, so a route can't slip through a thin line. Passable canopies (light grey) are open. Barriers that aren't clear from the colours alone (e.g. fences and walls drawn as thin lines, uncrossable edges of passages) were marked by hand, as were some passages through them. The scale is assumed to be 1:4000 (the magnetic north lines are 502 pixels apart, taken as 120 m). Points are 0.5 m apart, with 48 move directions. Code: [`routechoice/sprint.py`](routechoice/sprint.py); figures: [`figures/sprint.py`](figures/sprint.py).

</details>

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

### When the obvious line is blocked

On the sprint leg the straight line from 8 to 9 (dashed) runs through buildings. The heuristic keeps pulling the search towards it, but the actual route has to go around.

![Area searched on the sprint leg by Dijkstra, A* and bi-directional](img/sprint_search.png)

| Search | Points searched |
|---|---:|
| Dijkstra | 234,109 |
| A\* | 142,798 (61%) |
| Bi-directional | 222,212 (95%) |

On the Golden Plains leg A\* searched about 40% of Dijkstra's points; here it is 61%. The heuristic still helps, but less: the straight line is a poor guide when buildings are in the way.

These numbers flatter Dijkstra and bi-directional, though. By the time Dijkstra reaches 9 it has covered about 80% of the open ground on the screenshot: it has simply run out of map. See [the next section](#searches-that-run-off-the-map) for what happens when it doesn't.

For the sprint, points searched are counted as the points each search has to settle before it can stop (worked out from the times to and from every point), rather than timed runs of the searches.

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

### Searches that run off the map

On the sprint leg (previous section), bi-directional seemed to save very little: 95% of Dijkstra's points. But the map is only a screenshot. Dijkstra from 8 reaches its edges well before it reaches 9, so it stops growing, and both searches end up covering most of the map anyway.

As a test, the map was surrounded with 500 m of open flat ground (no buildings) so the searches could keep going:

![Dijkstra, bi-directional and A* when the search can run off the edge of the map](img/sprint_off_edge.png)

| Search | Map only | Allowed off the map |
|---|---:|---:|
| Dijkstra | 56,901 m² | 617,039 m² |
| Bi-directional | 50,728 m² (89%) | 237,359 m² (**38%**) |
| A\* | 36,517 m² (64%) | 36,809 m² (**6%**) |

(Points 1 m apart with 16 directions for this test, to keep the larger grid manageable; the fastest route is 2:29 either way and stays on the map.)

- Dijkstra grows about elevenfold, almost all of it off the map, mostly back behind 8 and away from 9.
- Bi-directional drops to 38%: each half only needs to reach halfway.
- A\* barely changes: it never wanted to leave the map. Against an unlimited Dijkstra it searches 6%.

The real surroundings have buildings too, so the true figures are somewhere between the two columns. Either way, the edge of the map was hiding the saving: bi-directional does help on this leg.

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

### High branching

A sprint leg is the classic case: lots of ways around the buildings, many of them close in time. These are eight routes from 8 to 9, each the fastest route through a chosen point:

![Eight routes from 8 to 9, all within 19 s of each other](img/sprint_routes.png)

| Route | Time | Length |
|---|---:|---:|
| Fastest (along the south side of the big building, then through the gap below 4) | 2:23 | 476 m |
| E (through the gap below 4: the same line as the fastest) | 2:23 | 477 m |
| B (along the passage south of the wall) | 2:25 | 483 m |
| G (south, past 1) | 2:25 | 484 m |
| C (as the fastest, then north to join A) | 2:31 | 502 m |
| D (south-west, then east along the bottom) | 2:35 | 515 m |
| A (north, around the top of the big building) | 2:39 | 529 m |
| F (along B's passage, then down from 4 beside the building) | 2:42 | 541 m |

Three quite different lines (fastest, B and G) are within 2 s of each other, and all eight are within 19 s. The same routes, racing, with the Dijkstra search spreading behind them:

![The eight routes racing from 8 to 9, with the area searched by Dijkstra](img/sprint_race.gif)

### Where the routes split and rejoin

The eight routes above are only a sample. To get the wider picture, the fastest route through each of about 1,500 points on the map was found, and kept if it:

- takes no longer than 3:00,
- doesn't double back or detour out to its point and back (the 15 s either side of the point is within 1 s of the fastest way between those two ends), and
- adds at least 25 m of line more than 8 m from every route already kept.

That adds 14 routes to the seven distinct ones drawn above. Tracing where they all separate and come back together gives a network of 31 junctions (21 of them decisions) and 56 segments:

![All sensible routes from 8 to 9 as a network of junctions and segments](img/sprint_network.png)

Joining the pieces up gives **70 complete routes** up to 3:00: 26 within 10 s of the fastest, 54 within 20 s. Most of them are combinations that none of the 21 routes took: they fall straight out of joining the best pieces. The fastest such combination (dashed) is 2:22, level with the fastest route. That is the [piece by piece](#4-build-up-the-route-piece-by-piece-dijkstra) principle working on real route choices.

### Searching the branches instead of the map

Running Dijkstra and bi-directional Dijkstra on the network of branches, rather than the map, counts route options instead of area:

![Dijkstra and bi-directional Dijkstra on the network of branches](img/sprint_network_search.png)

| Search | Segments examined |
|---|---:|
| Dijkstra | 55 of 56 |
| Bi-directional | 56 of 56 (30 from 8, 37 from 9) |

- **Working back from 9 quickly simplifies the problem.** One segment back from 9 there are just two ways in (circled): down the east side from the north, and up from 10, each 5–6 s from 9. The question becomes: what is the best way from 8 to either of those two points?
- **But on the branches themselves, nothing is saved.** Every branch here is a sensible option, so whichever way you search, you have to weigh up nearly all of them.

Together with the [off-the-map test](#searches-that-run-off-the-map) (bi-directional 38% of Dijkstra's area, A\* 6%): the savings come from what *isn't* a sensible branch, i.e. ground behind the start, past the control, dead ends. The sensible branches can't be skipped by any method.

The shape of the branching matters:

- **Wide branching that rejoins quickly** (this leg): lots of options side by side, but each route only passes a few decisions before the options merge again. Piece by piece is what pays: at each merge, keep the faster piece and drop the other.
- **Deep branching** (many decisions one after another, without rejoining): with *b* choices at each of *d* decisions there are about *b*ᵈ routes. Two searches meeting in the middle only compare about 2 × *b*^(*d*/2) halves: with 3 choices at each of 6 decisions, 729 routes vs 54 halves. This is where bi-directional pays, in your head as well as in the computer: best exits from the start and best entries to the control, joined up. This leg is wide rather than deep.

What high branching means for the searches:

- **The heuristic helps less.** The straight line says little about which way around the buildings is faster, and many branches have to be checked anyway (61% of Dijkstra's points on the map, vs 40% in the bush).
- **Bi-directional helps by cutting out ground that leads nowhere** (38% of Dijkstra's area once the map edge is out of the way), and working backwards from the control quickly finds the entries that matter (see [pre-calculation](#9-pre-calculation)). Among the sensible branches it saves nothing.
- **Small differences decide it.** With routes this close, small things count: a tight corner, a few extra metres around a wall. In the model the margins are seconds; on the day, execution (and not hesitating) matters as much as the choice.

**Orienteering:** in a sprint, you may need a more brute-force approach: quickly check several options rather than trusting one obvious line. With 26 routes within 10 s of each other on this leg, no method gets out of weighing up the real options. It also pays to accept that several routes are about equal and commit to one.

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

### Navigation and running together

Navigation skill and running ability both move the route. The same leg, for a strong or novice navigator who is either fast or slow uphill:

![Best route on the same leg for a strong or novice navigator, fast or slow uphill](img/risk_runner.png)

| | Fast uphill | Slow uphill |
|---|---|---|
| **Strong navigator (skill 0.3)** | 8:16 expected (8:08 risk-free), 48 m climb | 9:31 expected (9:22 risk-free), 29 m climb |
| **Novice navigator (skill 2)** | 9:43 expected (9:05 risk-free), 77 m climb | 11:00 expected (10:13 risk-free), 45 m climb |

- The strong navigators take close to their own fastest risk-free route: straight over the hill if fast uphill, around it if slow.
- The novice who is fast uphill takes a new line further east: 77 m of climb, but less chance of a mistake. Being fast uphill makes that safer line affordable.
- The novice who is slow uphill can't afford the climb, and stays around the west side, close to their fastest risk-free route.

So two runners with the same navigation can sensibly take different routes, and so can two runners with the same fitness.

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

An example in the code: `precompute_cost_to_goal` works out the exact time from every point to the control in one go. Used as the heuristic, A\* then goes almost straight to the control. But the work has been done in advance, and it has to be redone if the control or the terrain changes.

### Sprint example: the way into 9 from everywhere

On the sprint leg, one backwards search from 9 gives the time to 9 from every point (left). Combined with one search forwards from 8, the best route through *any* point is then instant: time from 8 + time to 9. This is the idea behind the routes through chosen points in the [high branching](#high-branching) example, and it shows at a glance which parts of the map are worth considering (right).

![Time to 9 from every point, and the extra time for the best route through each point](img/sprint_precalc.png)

- **Left:** the time to 9 from anywhere on the map, in 30 s steps. Once you know this, the rest of the route from wherever you end up is already worked out.
- **Right:** how much slower the best route through each point is than the fastest route. Dark = within a few seconds. The dark corridors are the real options: there are several, all close.

On the day, this is like knowing the best way into the control from each side before you get there, so that when you reach any of the corridors the rest is already decided.

> **To revisit:** an example of pre-calculated routes over a broader area, such as Wombat's Wallow. Not done yet.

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
| `routechoice/` | The route model: terrain, pace, risk, move costs, searches, map drawing, figures; `sprint.py` for sprint maps |
| `figures/` | Scripts that generate the images in this README |
| `tests/` | Checks that the searches agree and the cost model behaves |
| `tools/contour_map.py` | Contour map from coordinates, using the Vicmap 10 m DEM or local LiDAR tiles |
| `tools/sprint_walls.py` | Adds the sprint map's thick black lines (uncrossable walls) to its barrier map |
| `data/` | Terrain: Golden Plains LiDAR, 2 km × 2 km, averaged to 2 m, 3 m and 4 m. `data/sprint/`: the sprint map and its barrier classes |
| `docs/` | More detail: [terrain data](docs/terrain-data.md) |
| `img/` | Generated figures |
| `results/` | Results the project site reads (`python results/export.py` runs the models and writes them) |
| `site/` | The project site: `python site/build.py` builds it from `results/` into `site/dist/`; deployed to GitHub Pages on every push to `main` |

```bash
pip install -r requirements.txt
python figures/road_network.py
python figures/grid_resolution.py
python figures/pace_curve.py
python figures/search_comparison.py
python figures/risk.py
python figures/move_directions.py
python figures/runner.py
python figures/sprint.py
python figures/sprint_branching.py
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

On the sprint map:

```python
from routechoice.sprint import Sprint

sp = Sprint()                                            # 0.5 m points, 48 directions, flat at 5 min/km
nodes, seconds = sp.route("8", "9")                      # fastest route
nodes, seconds = sp.route("8", "9", via=[(766, 582)])    # fastest route through a point (map pixels)
```

## Data and credits

- **Vicmap Elevation 10m DEM:** © State of Victoria (Department of Transport and Planning), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Golden Plains 2021 LiDAR DEM (0.5 m):** © State of Victoria (Department of Transport and Planning), obtained through [ELVIS](https://elevation.fsdf.org.au/) (Geoscience Australia). Used under the open licence shown on ELVIS. `data/` holds four tiles (2 km × 2 km) averaged to 2, 3 and 4 m.
- Travel times in the road network figure are rounded and illustrative.
- **Sprint map** (`data/sprint/`, sprint figures): screenshot of a course in Livelox; the map remains the property of its owner and is used here for illustration only.

> **To confirm:** the credit line for the sprint map (club, mapper, event), and that it can stay in the public repository.

## Licence

Code: [MIT](LICENSE). Data and the sprint map are under their own terms (above).
