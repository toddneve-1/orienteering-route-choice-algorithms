"""Checks that the site builds from committed results and its numbers match them."""
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    with open(ROOT / "results" / f"{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


def test_site_builds_with_every_number_filled():
    subprocess.run([sys.executable, str(ROOT / "site" / "build.py")], check=True, capture_output=True)
    html = (ROOT / "site" / "dist" / "route-choice" / "index.html").read_text()
    assert "{{" not in html
    for name in ("search_share", "area_over_time", "network_routes", "runners", "pace", "skill"):
        assert (ROOT / "site" / "dist" / "route-choice" / "data" / f"{name}.json").exists()


def test_results_agree_with_readme_numbers():
    s = {(r["case"], r["search"]): float(r["share_of_dijkstra"]) for r in read("search_comparison")}
    assert round(100 * s["Bush leg (1.4 km, Golden Plains)", "A*"]) == 40
    assert round(100 * s["Sprint leg, allowed off the map", "Bi-directional"]) == 38
    assert round(100 * s["Sprint leg, allowed off the map", "A*"]) == 6
    net = read("sprint_network")[0]
    assert (int(net["routes"]), int(net["segments"])) == (70, 56)
