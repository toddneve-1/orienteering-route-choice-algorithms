"""Checks that the searches agree with each other and the cost model behaves."""
import numpy as np
import pytest

import routechoice as rc
from routechoice.costs import MOVES


@pytest.fixture(scope="module")
def small():
    T = rc.load_terrain()
    sl = (slice(250, 370), slice(250, 370))   # 360 m square from the middle
    el, X, Y = T.elevation[sl], T.X[sl], T.Y[sl]
    return el, X, Y, rc.build_move_costs(el, X, Y)


LEGS = [((5, 5), (110, 110)), ((100, 10), (20, 100)), ((60, 5), (60, 114))]


@pytest.mark.parametrize("start,goal", LEGS)
def test_searches_agree(small, start, goal):
    el, X, Y, times = small
    path, ref = rc.dijkstra_directional(start, goal, times)
    assert path[0] == start and path[-1] == goal
    assert rc.path_cost(path, times) == pytest.approx(ref)

    _, c = rc.bidirectional_dijkstra(start, goal, times)
    assert c == pytest.approx(ref)

    # A flat-ground heuristic at the fastest possible pace never overestimates,
    # so A* must find the same time as Dijkstra.
    fastest = rc.P_0 * 0.7
    flat = lambda a, b: fastest * np.hypot(X[a] - X[b], Y[a] - Y[b])
    assert rc.astar_directional(start, goal, times, flat)[1] == pytest.approx(ref)
    assert rc.astar_bidirectional(start, goal, times, flat)[1] == pytest.approx(ref)

    # The straight-line heuristic can overestimate slightly: allow 1%.
    h = rc.make_heuristic(el, X, Y)
    assert rc.astar_directional(start, goal, times, h)[1] <= ref * 1.01
    assert rc.astar_bidirectional(start, goal, times, h)[1] <= ref * 1.01


def test_precomputed_cost_matches_dijkstra(small):
    el, X, Y, times = small
    goal = (60, 60)
    to_goal = rc.precompute_cost_to_goal(goal, times)
    for start in [(5, 5), (110, 30), (20, 100)]:
        assert to_goal[start] == pytest.approx(rc.dijkstra_directional(start, goal, times)[1])


def test_flat_ground_is_symmetric():
    n = 30
    x = np.arange(n) * 0.003
    X, Y = np.meshgrid(x, x)
    times = rc.build_move_costs(np.full((n, n), 100.0), X, Y)
    for k, (dr, dc) in enumerate(MOVES):
        expected = rc.P_0 * 0.003 * np.hypot(dr, dc)   # 5 min/km on flat ground
        assert np.nanmax(np.abs(times[k] - expected)) < 1e-9


def test_scalar_pace_matches_vectorised():
    x = np.linspace(-1, 1, 2001)
    pace = rc.make_scalar_pace(steep_slope=16)
    assert np.allclose([pace(v) for v in x], rc.make_f(steep_slope=16)(x))


def test_reachable_area_grows_with_time(small):
    _, _, _, times = small
    a = rc.reachable_area((60, 60), 0.5, times).sum()
    b = rc.reachable_area((60, 60), 1.0, times).sum()
    assert 0 < a < b
