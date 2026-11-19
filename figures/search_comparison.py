"""Figures for sections 4-7: where each search looks.

Writes:
  img/dijkstra.gif             Dijkstra expanding out from the start
  img/astar.png                area searched: Dijkstra vs A*
  img/bidirectional.png        area searched: Dijkstra vs bi-directional
  img/astar_bidirectional.png  area searched: A* vs bi-directional A*
and prints a table of points searched and run time for all four searches.

    python figures/search_comparison.py
"""
from _common import IMG, SURROUNDS, rc, setup
from routechoice import report


def main():
    T, start, goal = setup()
    times = rc.build_move_costs(T.elevation, T.X, T.Y)
    res = report.run_searches(T, start, goal, times)
    print("\n" + report.results_table(res) + "\n")

    report.comparison_figure(T, start, goal, res, ["Dijkstra", "A*"], SURROUNDS, IMG / "astar.png")
    report.comparison_figure(T, start, goal, res, ["Dijkstra", "Bi-directional"], SURROUNDS,
                             IMG / "bidirectional.png")
    report.comparison_figure(T, start, goal, res, ["A*", "Bi-directional A*"], SURROUNDS,
                             IMG / "astar_bidirectional.png")
    report.dijkstra_gif(T, start, goal, res["Dijkstra"], SURROUNDS, IMG / "dijkstra.gif")


if __name__ == "__main__":
    main()
