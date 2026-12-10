"""Build the project site from committed results (results/*.csv) into site/dist/.

Never runs the models: it reads the CSVs that results/export.py wrote, turns them into
compact JSON for the charts, and fills the {{name}} placeholders in the HTML from the
same numbers, so every number on the site comes from committed results.

    python site/build.py            # writes site/dist/
    python -m http.server -d site/dist
"""
import csv
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
STATIC = Path(__file__).resolve().parent / "static"
DIST = Path(__file__).resolve().parent / "dist"
REPO = "https://github.com/toddneve-1/orienteering-route-choice-algorithms"
IMAGES = ["astar.png", "runner_routes.png"]          # Golden Plains figures (open data) shown on the site


def read(name):
    with open(RESULTS / f"{name}.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except ValueError:
                pass
    return rows


def mmss(seconds):
    s = int(round(seconds))
    return f"{s // 60}:{s % 60:02d}"


def pct(x):
    return f"{round(100 * x):d}%"


def num(x):
    return f"{int(round(x)):,}"


def build_info():
    sha = os.environ.get("GITHUB_SHA")
    if not sha:
        try:
            sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        except OSError:
            sha = ""
    return dict(commit=sha[:7], commit_url=f"{REPO}/commit/{sha}" if sha else REPO,
                date=datetime.now(timezone.utc).strftime("%-d %B %Y"))


def main():
    search = read("search_comparison")
    over_time = read("sprint_area_over_time")
    named = {r["route"]: r for r in read("sprint_named_routes")}
    net_routes = sorted(r["seconds"] for r in read("sprint_network_routes"))
    net = read("sprint_network")[0]
    runners = read("runner_routes")
    pace = read("pace_curve")
    skill = read("risk_skill")
    meta = read("sprint_meta")[0]

    S = {(r["case"], r["search"]): r for r in search}
    bush, smap, soff = "Bush leg (1.4 km, Golden Plains)", "Sprint leg, map only", "Sprint leg, allowed off the map"
    R = {(r["runner"], r["route_of"]): r for r in runners}
    K = {(r["skill"], r["route"]): r for r in skill}
    fastest = net_routes[0]
    eight = [round(r["seconds"]) for r in named.values()]
    within = lambda s: sum(1 for t in net_routes if t - fastest <= s)
    best, fast = "Best route with risk", "Fastest risk-free route"

    facts = {
        # bush leg
        "bush_dij_points": num(S[bush, "Dijkstra"]["searched"]),
        "bush_astar_points": num(S[bush, "A*"]["searched"]),
        "bush_bi_points": num(S[bush, "Bi-directional"]["searched"]),
        "bush_astar_pct": pct(S[bush, "A*"]["share_of_dijkstra"]),
        "bush_bi_pct": pct(S[bush, "Bi-directional"]["share_of_dijkstra"]),
        "bush_route": mmss(S[bush, "Dijkstra"]["route_s"]),
        # sprint searches
        "sprint_map_dij_m2": num(S[smap, "Dijkstra"]["searched"]),
        "sprint_off_dij_m2": num(S[soff, "Dijkstra"]["searched"]),
        "sprint_growth": f"{S[soff, 'Dijkstra']['searched'] / S[smap, 'Dijkstra']['searched']:.0f}",
        "sprint_map_bi_pct": pct(S[smap, "Bi-directional"]["share_of_dijkstra"]),
        "sprint_map_astar_pct": pct(S[smap, "A*"]["share_of_dijkstra"]),
        "sprint_off_bi_pct": pct(S[soff, "Bi-directional"]["share_of_dijkstra"]),
        "sprint_off_astar_pct": pct(S[soff, "A*"]["share_of_dijkstra"]),
        "sprint_open_m2": num(meta["sprint_open_m2"]),
        "sprint_map_share_open": pct(S[smap, "Dijkstra"]["searched"] / meta["sprint_open_m2"]),
        "sprint_test_fastest": mmss(meta["sprint_fastest_1m_s"]),
        # sprint routes
        "sprint_fastest": mmss(named["Fastest"]["seconds"]),
        "sprint_fastest_m": num(named["Fastest"]["length_m"]),
        "sprint_eight_spread": f"{max(eight) - min(eight)}",
        "net_routes": num(net["routes"]),
        "net_within10": num(within(10)),
        "net_within20": num(within(20)),
        "net_fastest": mmss(fastest),
        "net_junctions": num(net["junctions"]),
        "net_splits": num(net["splits"]),
        "net_segments": num(net["segments"]),
        "net_ways_in": num(net["ways_in"]),
        "net_dij_segments": num(net["dijkstra_segments"]),
        "net_bi_segments": num(net["bi_segments"]),
        # runners
        "fast_own": mmss(R["Fast uphill", "Fast uphill"]["seconds"]),
        "slow_own": mmss(R["Slow uphill", "Slow uphill"]["seconds"]),
        "slow_on_fast": mmss(R["Slow uphill", "Fast uphill"]["seconds"]),
        "slow_loss": f"{round(R['Slow uphill', 'Fast uphill']['seconds'] - R['Slow uphill', 'Slow uphill']['seconds'])}",
        "fast_loss": f"{round(R['Fast uphill', 'Slow uphill']['seconds'] - R['Fast uphill', 'Fast uphill']['seconds'])}",
        "fast_climb": num(R["Fast uphill", "Fast uphill"]["route_climb_m"]),
        "slow_climb": num(R["Slow uphill", "Slow uphill"]["route_climb_m"]),
        # navigation skill
        "skill1_best": mmss(K[1.0, best]["expected_s"]),
        "skill1_fast": mmss(K[1.0, fast]["expected_s"]),
        "skill2_best": mmss(K[2.0, best]["expected_s"]),
        "skill2_fast": mmss(K[2.0, fast]["expected_s"]),
        "skill2_gain": f"{round(K[2.0, fast]['expected_s'] - K[2.0, best]['expected_s'])}",
        "skill03_gain": f"{round(K[0.3, fast]['expected_s'] - K[0.3, best]['expected_s'])}",
        "skill2_free_extra": f"{round(K[2.0, best]['risk_free_s'] - K[2.0, fast]['risk_free_s'])}",
    }
    info = build_info()
    facts.update(build_date=info["date"], build_commit=info["commit"], commit_url=info["commit_url"], repo=REPO)

    data = {
        "search_share": [dict(case=r["case"], search=r["search"], share=r["share_of_dijkstra"], searched=r["searched"],
                              unit=r["unit"]) for r in search if r["search"] in ("A*", "Bi-directional")],
        "area_over_time": dict(open_m2=meta["sprint_open_m2"], reach_s=meta["sprint_fastest_1m_s"], rows=[
            dict(seconds=r["seconds"], series=name, m2=r[col]) for r in over_time
            for name, col in (("Map only", "map_only_m2"), ("Allowed off the map", "off_map_m2"))]),
        "network_routes": dict(fastest=fastest, rows=[dict(rank=i + 1, seconds=t) for i, t in enumerate(net_routes)]),
        "runners": [dict(runner=r["runner"], route=r["route_of"], seconds=r["seconds"], climb=r["route_climb_m"])
                    for r in runners],
        "pace": [dict(gradient=r["gradient_pct"], runner=r["runner"], pace=r["pace_min_per_km"]) for r in pace],
        "skill": [dict(skill=r["skill"], route=r["route"], expected=r["expected_s"], risk_free=r["risk_free_s"])
                  for r in skill],
    }

    if DIST.exists():
        shutil.rmtree(DIST)
    shutil.copytree(STATIC, DIST)
    for page in DIST.rglob("*.html"):
        text = page.read_text()
        missing = sorted(set(re.findall(r"{{(\w+)}}", text)) - set(facts))
        if missing:
            raise SystemExit(f"{page.relative_to(DIST)}: no result for {missing}")
        page.write_text(re.sub(r"{{(\w+)}}", lambda m: facts[m.group(1)], text))
    out = DIST / "route-choice" / "data"
    out.mkdir(parents=True, exist_ok=True)
    for name, value in data.items():
        (out / f"{name}.json").write_text(json.dumps(value, separators=(",", ":")))
    img = DIST / "route-choice" / "img"
    img.mkdir(exist_ok=True)
    for name in IMAGES:
        shutil.copy(ROOT / "img" / name, img / name)
    (DIST / ".nojekyll").write_text("")
    print(f"built {DIST} ({len(data)} data files, {len(facts)} numbers, commit {info['commit']})")


if __name__ == "__main__":
    main()
