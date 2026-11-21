"""Route searches over the move-cost array (from contoursv3.py).

All searches take `move_cost` of shape (16, rows, cols) from costs.build_move_costs
and return (path, cost). With explored=True they also return the points
processed, in order (for bi-directional searches: (forward, backward)).

Changes from contoursv3.py:
- Routes are rebuilt from a record of where each point was reached from
  (predecessors), instead of copying the whole path into every queue entry.
- A* skips outdated queue entries.
- Bi-directional searches stop as soon as no better route is possible.
- reachable_area uses its move_cost argument (it read a global before).
"""
import heapq
import math

import numpy as np

from .costs import MOVES, OPPOSITES
from .pace import P_0, make_scalar_pace


def _rebuild(prev, end):
    path = [end]
    while prev.get(path[-1]) is not None:
        path.append(prev[path[-1]])
    return path[::-1]


def path_cost(path, move_cost):
    """Total time of a path, adding up the move costs."""
    return float(sum(move_cost[MOVES.index((b[0] - a[0], b[1] - a[1])), a[0], a[1]]
                     for a, b in zip(path, path[1:])))


def dijkstra_directional(start, goal, move_cost, explored=False):
    depth, rows, cols = move_cost.shape
    visited = set()
    order = []
    min_cost = np.full((rows, cols), np.inf)
    min_cost[start] = 0
    prev = {start: None}
    heap = [(0, start)]

    while heap:
        cost, (r, c) = heapq.heappop(heap)
        if (r, c) in visited:
            continue
        visited.add((r, c))
        order.append((r, c))
        if (r, c) == goal:
            path = _rebuild(prev, goal)
            return (path, cost, order) if explored else (path, cost)
        for (dr, dc), step_cost in zip(MOVES, move_cost[:, r, c]):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                new_cost = cost + step_cost
                if new_cost < min_cost[nr, nc]:
                    min_cost[nr, nc] = new_cost
                    prev[(nr, nc)] = (r, c)
                    heapq.heappush(heap, (new_cost, (nr, nc)))
    return (None, np.inf, order) if explored else (None, np.inf)


def astar_directional(start, goal, move_cost, heuristic_fn, explored=False):
    depth, rows, cols = move_cost.shape
    visited = {start: 0}
    prev = {start: None}
    order = []
    heap = [(heuristic_fn(start, goal), 0, start)]  # (f = g + h, g, (r, c))

    while heap:
        f, g, (r, c) = heapq.heappop(heap)
        if g > visited[(r, c)]:
            continue  # outdated entry: a faster way to (r, c) was already found
        order.append((r, c))
        if (r, c) == goal:
            path = _rebuild(prev, goal)
            return (path, g, order) if explored else (path, g)

        for (dr, dc), step_cost in zip(MOVES, move_cost[:, r, c]):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                move = (nr, nc)
                new_cost = g + step_cost
                if new_cost < visited.get(move, np.inf):
                    visited[move] = new_cost
                    prev[move] = (r, c)
                    h = 0 if move == goal else heuristic_fn(move, goal)
                    heapq.heappush(heap, (new_cost + h, new_cost, move))

    return (None, np.inf, order) if explored else (None, np.inf)


def bidirectional_dijkstra(start, goal, move_cost, explored=False):
    depth, rows, cols = move_cost.shape
    f_cost = np.full((rows, cols), np.inf); f_cost[start] = 0
    b_cost = np.full((rows, cols), np.inf); b_cost[goal] = 0
    f_prev, b_prev = {start: None}, {goal: None}   # b_prev points towards the goal
    f_done, b_done = set(), set()
    f_order, b_order = [], []
    f_heap, b_heap = [(0, start)], [(0, goal)]
    best_cost, meet = np.inf, None

    while f_heap and b_heap:
        # Stop early: any route not yet found passes through both frontiers,
        # so costs at least (cheapest forward point + cheapest backward point).
        if f_heap[0][0] + b_heap[0][0] >= best_cost:
            break

        # Forward step
        f_c, (r, c) = heapq.heappop(f_heap)
        if (r, c) not in f_done:
            f_done.add((r, c)); f_order.append((r, c))
            for (dr, dc), step_cost in zip(MOVES, move_cost[:, r, c]):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    new_cost = f_c + step_cost
                    if new_cost < f_cost[nr, nc]:
                        f_cost[nr, nc] = new_cost
                        f_prev[(nr, nc)] = (r, c)
                        heapq.heappush(f_heap, (new_cost, (nr, nc)))
                    total = new_cost + b_cost[nr, nc]   # meeting point
                    if total < best_cost:
                        best_cost, meet = total, ((r, c), (nr, nc))

        # Backward step
        b_c, (r, c) = heapq.heappop(b_heap)
        if (r, c) not in b_done:
            b_done.add((r, c)); b_order.append((r, c))
            for i, (dr, dc) in zip(OPPOSITES, MOVES):
                nr, nc = r + dr, c + dc
                if 0 <= nr < rows and 0 <= nc < cols:
                    step_cost = move_cost[i, nr, nc]    # cost of moving (nr, nc) -> (r, c)
                    new_cost = b_c + step_cost
                    if new_cost < b_cost[nr, nc]:
                        b_cost[nr, nc] = new_cost
                        b_prev[(nr, nc)] = (r, c)
                        heapq.heappush(b_heap, (new_cost, (nr, nc)))
                    total = new_cost + f_cost[nr, nc]
                    if total < best_cost:
                        best_cost, meet = total, ((nr, nc), (r, c))

    if start == goal:
        path = [start]
    elif meet is None:
        return (None, np.inf, (f_order, b_order)) if explored else (None, np.inf)
    else:
        path = _rebuild(f_prev, meet[0]) + _rebuild(b_prev, meet[1])[::-1]
    cost = path_cost(path, move_cost)
    return (path, cost, (f_order, b_order)) if explored else (path, cost)


def astar_bidirectional(start, goal, move_cost, heuristic_fn, explored=False):
    """heuristic_fn(a, b) estimates the time from a to b. The forward search uses
    heuristic_fn(point, goal), the backward search heuristic_fn(start, point)."""
    depth, rows, cols = move_cost.shape
    f_g, b_g = {start: 0}, {goal: 0}
    f_prev, b_prev = {start: None}, {goal: None}
    f_done, b_done = set(), set()
    f_order, b_order = [], []
    f_heap = [(heuristic_fn(start, goal), 0, start)]
    b_heap = [(heuristic_fn(start, goal), 0, goal)]
    best_cost, meet = np.inf, None

    while f_heap and b_heap:
        # Stop early: nothing left in either queue can beat the best route found.
        if f_heap[0][0] >= best_cost or b_heap[0][0] >= best_cost:
            break

        # Expand forward
        _, g, cur = heapq.heappop(f_heap)
        if cur not in f_done and g <= f_g[cur]:
            f_done.add(cur); f_order.append(cur)
            for (dr, dc), step_cost in zip(MOVES, move_cost[:, cur[0], cur[1]]):
                move = (cur[0] + dr, cur[1] + dc)
                if 0 <= move[0] < rows and 0 <= move[1] < cols:
                    new_cost = g + step_cost
                    if new_cost < f_g.get(move, np.inf):
                        f_g[move] = new_cost
                        f_prev[move] = cur
                        h = 0 if move == goal else heuristic_fn(move, goal)
                        heapq.heappush(f_heap, (new_cost + h, new_cost, move))
                    if move in b_g and new_cost + b_g[move] < best_cost:   # meeting point
                        best_cost, meet = new_cost + b_g[move], (cur, move)

        # Expand backward
        _, g, cur = heapq.heappop(b_heap)
        if cur not in b_done and g <= b_g[cur]:
            b_done.add(cur); b_order.append(cur)
            for i, (dr, dc) in zip(OPPOSITES, MOVES):
                move = (cur[0] + dr, cur[1] + dc)
                if 0 <= move[0] < rows and 0 <= move[1] < cols:
                    new_cost = g + move_cost[i, move[0], move[1]]
                    if new_cost < b_g.get(move, np.inf):
                        b_g[move] = new_cost
                        b_prev[move] = cur
                        h = 0 if move == start else heuristic_fn(start, move)
                        heapq.heappush(b_heap, (new_cost + h, new_cost, move))
                    if move in f_g and new_cost + f_g[move] < best_cost:
                        best_cost, meet = new_cost + f_g[move], (move, cur)

    if start == goal:
        path = [start]
    elif meet is None:
        return (None, np.inf, (f_order, b_order)) if explored else (None, np.inf)
    else:
        path = _rebuild(f_prev, meet[0]) + _rebuild(b_prev, meet[1])[::-1]
    cost = path_cost(path, move_cost)
    return (path, cost, (f_order, b_order)) if explored else (path, cost)


def make_heuristic(elevation, X, Y, p_0=P_0, **pace_params):
    """Straight-line heuristic (heuristic_fn in contoursv3.py): time to cover the
    straight line at the pace for its average gradient. Plain Python maths for
    single values, which is about 90 times faster than NumPy here. Pass the same
    pace settings (e.g. steep_slope=16) as used for the move costs."""
    speed = make_scalar_pace(**pace_params)
    Xl, Yl, El = X.tolist(), Y.tolist(), elevation.tolist()

    def heuristic(start, end):
        (r0, c0), (r1, c1) = start, end
        run = math.hypot(Xl[r1][c1] - Xl[r0][c0], Yl[r1][c1] - Yl[r0][c0])
        if run == 0:
            return 0.0
        return p_0 * speed((El[r1][c1] - El[r0][c0]) / run / 1000) * run

    return heuristic


def reachable_area(start, max_minutes, move_cost, lim=8):
    depth, rows, cols = move_cost.shape
    visited = np.full((rows, cols), np.inf)
    visited[start] = 0
    heap = [(0, start)]

    while heap:
        time, (r, c) = heapq.heappop(heap)
        if time > max_minutes:
            continue
        for (dr, dc), cost in zip(MOVES[:lim], move_cost[:lim, r, c]):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                total_time = time + cost
                if total_time < visited[nr, nc] and total_time <= max_minutes:
                    visited[nr, nc] = total_time
                    heapq.heappush(heap, (total_time, (nr, nc)))

    return visited <= max_minutes  # Boolean array of reachable cells


def precompute_cost_to_goal(goal, move_cost):
    """Exact time from every point to the goal (Dijkstra backwards from the goal).
    Used as a 'perfect' heuristic: heuristic = lambda a, b: cost_to_goal[a]."""
    depth, rows, cols = move_cost.shape
    cost = np.full((rows, cols), np.inf)
    cost[goal] = 0
    heap = [(0, goal)]

    while heap:
        c, (r, c_) = heapq.heappop(heap)
        if c > cost[r, c_]:
            continue
        for i, (dr, dc) in enumerate(MOVES):
            nr, nc = r + dr, c_ + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                new_cost = c + move_cost[OPPOSITES[i], nr, nc]
                if new_cost < cost[nr, nc]:
                    cost[nr, nc] = new_cost
                    heapq.heappush(heap, (new_cost, (nr, nc)))
    return cost


def move_confidence(elevation, X, Y, feature_scale_m=10, feature_reach_m=0, contour_max=0.4, gamma=1.0):
    """Navigation confidence (0-1) for each of the 16 moves from every point.
    gamma < 1 makes confidence rise faster from zero (confidence**gamma)."""
    from scipy.ndimage import gaussian_filter, maximum_filter

    from .risk import navigation_confidence, zevenbergen_thorne
    cell_m = (X[0, 1] - X[0, 0]) * 1000
    smooth = gaussian_filter(elevation, feature_scale_m / cell_m) if feature_scale_m else elevation
    dzdx, dzdy, slope, curv = zevenbergen_thorne(smooth, X, Y)
    if feature_reach_m:
        size = int(2 * feature_reach_m / cell_m) + 1
        strength = maximum_filter(np.nan_to_num(np.abs(curv) * slope), size=size)
        curv = strength / np.where(slope > 1e-9, slope, 1e-9)
    rows, cols = elevation.shape
    conf = np.stack([navigation_confidence(dr, dc, 0, rows, 0, cols, dzdx, dzdy, curv, slope,
                                           contour_max=contour_max) for dr, dc in MOVES])
    return conf ** gamma if gamma != 1.0 else conf


def dijkstra_memory(start, goal, free_cost, confidence, cell_m, terrain_weight=1.0, p_0=P_0,
                    levels=12, memory_m=75.0, explored=False, extra_cost=None):
    """Fastest route with terrain risk that remembers recent features.

    Certainty about your position is a number from 0 to `levels`. A move along a
    feature with confidence c sets it to at least c * levels; otherwise it fades by
    one level every memory_m / levels metres travelled. The terrain penalty for a
    move is terrain_weight * (1 - certainty / levels) * (p_0 / pace) * distance,
    so short gaps between features cost little and long open stretches cost the
    full amount. The search state is (point, certainty).

    free_cost: risk-free move times (16, rows, cols); confidence: move_confidence();
    extra_cost: optional other penalties per move (e.g. approach risk), added as is.
    Returns (path, total cost, risk-free cost of the path)."""
    depth, rows, cols = free_cost.shape
    step_m = [cell_m * math.hypot(dr, dc) for dr, dc in MOVES]
    fade = [max(1, int(round(d / (memory_m / levels)))) for d in step_m]
    # terrain penalty at zero certainty: terrain_weight * (p_0 / pace) * dist, with pace = t / dist
    dist_km = np.array(step_m)[:, None, None] / 1000
    full_pen = terrain_weight * p_0 * dist_km ** 2 / np.where(free_cost > 0, free_cost, np.nan)
    on_level = np.floor(np.nan_to_num(confidence) * levels).astype(np.int16)
    base = free_cost if extra_cost is None else free_cost + extra_cost

    s0 = (start[0], start[1], levels)        # start: you know where you are
    best = {s0: 0.0}
    prev = {s0: None}
    heap = [(0.0, s0)]
    order = []
    while heap:
        cost, state = heapq.heappop(heap)
        if cost > best[state]:
            continue
        r, c, lv = state
        if explored:
            order.append((r, c))
        if (r, c) == goal:
            path = []
            while state is not None:
                path.append(state[:2])
                state = prev[state]
            path = path[::-1]
            out = (path, cost, path_cost(path, free_cost))
            return out + (order,) if explored else out
        for k, (dr, dc) in enumerate(MOVES):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols:
                t = base[k, r, c]
                if t != t:   # NaN: off the grid
                    continue
                new_lv = max(int(on_level[k, r, c]), lv - fade[k])
                if new_lv < 0:
                    new_lv = 0
                new_cost = cost + t + full_pen[k, r, c] * (1 - new_lv / levels)
                ns = (nr, nc, new_lv)
                if new_cost < best.get(ns, math.inf):
                    best[ns] = new_cost
                    prev[ns] = state
                    heapq.heappush(heap, (new_cost, ns))
    return (None, math.inf, math.inf, order) if explored else (None, math.inf, math.inf)


def memory_path_cost(path, free_cost, confidence, cell_m, terrain_weight=1.0, p_0=P_0,
                     levels=12, memory_m=75.0, extra_cost=None):
    """Cost of a given path under the dijkstra_memory rule: (total, terrain penalty)."""
    lv, total, pen = levels, 0.0, 0.0
    for o, q in zip(path, path[1:]):
        k = MOVES.index((q[0] - o[0], q[1] - o[1]))
        d = cell_m * math.hypot(*MOVES[k])
        fade = max(1, int(round(d / (memory_m / levels))))
        lv = max(int(math.floor(np.nan_to_num(confidence[k, o[0], o[1]]) * levels)), lv - fade, 0)
        t = free_cost[k, o[0], o[1]]
        p = terrain_weight * p_0 * (d / 1000) ** 2 / t * (1 - lv / levels)
        total += t + p + (0 if extra_cost is None else extra_cost[k, o[0], o[1]])
        pen += p
    return total, pen
