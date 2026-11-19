"""Fastest-route calculation over terrain for orienteering.

terrain   load the DEM, km grid, magnetic north rotation
pace      running pace vs gradient
risk      error risk near the control, navigation confidence
costs     time for each of the 16 moves from every point
search    Dijkstra, A*, bi-directional, reachable area, pre-calculation
plotting  smoothed contours, course symbols, routes
"""
from .costs import MOVES, build_move_costs
from .pace import P_0, f_vectorised, make_f, make_scalar_pace
from .risk import make_error_grid
from .search import (astar_bidirectional, astar_directional, bidirectional_dijkstra,
                     dijkstra_directional, make_heuristic, path_cost,
                     precompute_cost_to_goal, reachable_area)
from .terrain import Terrain, closest, load_terrain, terrain_at

__all__ = ["MOVES", "build_move_costs", "P_0", "f_vectorised", "make_f", "make_scalar_pace",
           "make_error_grid", "astar_bidirectional", "astar_directional", "bidirectional_dijkstra",
           "dijkstra_directional", "make_heuristic", "path_cost", "precompute_cost_to_goal",
           "reachable_area", "Terrain", "closest", "load_terrain", "terrain_at"]
