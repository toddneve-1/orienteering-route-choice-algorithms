import { chart, mmss, num, pct, plotDefaults, tip } from "../assets/charts.js";

const load = (name) => fetch(`data/${name}.json`).then((r) => r.json());

const [share, area, routes, runners, pace, skill] = await Promise.all(
  ["search_share", "area_over_time", "network_routes", "runners", "pace", "skill"].map(load));

// 1. Main chart: share of Dijkstra's search, by case
{
  const cases = [...new Set(share.map((d) => d.case))];
  const searches = ["A*", "Bi-directional"];
  chart("chart-share", {
    series: searches,
    build: ({ width, color, theme, small }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 300, marginLeft: small ? 92 : 110, marginRight: 44, marginTop: 30,
      x: { domain: [0, 1.12], tickFormat: "%", label: "Share of Dijkstra's search →", grid: true, ticks: small ? 3 : 6 },
      y: { label: null, domain: searches },
      fy: { label: null, domain: cases, axis: null, padding: 0.32 },
      color,
      marks: [
        Plot.gridX({ stroke: theme.grid, strokeOpacity: 1, ticks: small ? 3 : 6 }),
        Plot.barX(share, { x: "share", y: "search", fy: "case", fill: "search", insetTop: 3, insetBottom: 3 }),
        Plot.text(share, { x: "share", y: "search", fy: "case", text: (d) => pct(d.share), dx: 5,
          textAnchor: "start", fill: theme.text, fontWeight: 600 }),
        Plot.text(cases, { fy: (d) => d, text: (d) => d, frameAnchor: "top-left", dy: -16,
          dx: -(small ? 92 : 110), textAnchor: "start", fill: theme.text, fontWeight: 600 }),
        Plot.ruleX([1], { stroke: theme.ref, strokeDasharray: "4,3", strokeWidth: 1.5 }),
        Plot.text([cases[0]], { fy: (d) => d, x: 1, text: () => "Dijkstra = 100%", frameAnchor: "top",
          dy: -16, textAnchor: "middle", fill: theme.muted }),
        Plot.tip(share, Plot.pointerY({ x: "share", y: "search", fy: "case", ...tip(),
          title: (d) => `${d.case}\n${d.search}: ${pct(d.share)} of Dijkstra\n${num(d.searched)} ${d.unit === "m2" ? "m²" : "points"} searched` })),
      ],
    }),
    columns: [
      { key: "case", label: "Leg" }, { key: "search", label: "Search" },
      { key: "searched", label: "Searched", num: true, format: (v, r) => `${num(v)} ${r.unit === "m2" ? "m²" : "points"}` },
      { key: "share", label: "Share of Dijkstra", num: true, format: pct },
    ],
    rows: share,
  });
}

// 2. Sprint: area searched over time, map only vs allowed off the map
{
  const series = ["Allowed off the map", "Map only"];
  const rows = area.rows;
  const last = series.map((s) => rows.filter((d) => d.series === s).at(-1));
  const wide = rows.filter((d) => d.series === "Map only").map((d) => ({
    seconds: d.seconds, map: d.m2, off: rows.find((e) => e.seconds === d.seconds && e.series !== "Map only").m2,
  }));
  chart("chart-area", {
    series,
    build: ({ width, color, theme, small }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 320, marginLeft: 56, marginRight: 16,
      x: { label: "Time since leaving 8 →", tickFormat: (s) => mmss(s), ticks: 6, labelAnchor: "right", labelOffset: 38 },
      y: { label: "↑ Area searched (thousand m²)", tickFormat: (v) => num(v / 1000), grid: false },
      color,
      marks: [
        Plot.gridY({ stroke: theme.grid, strokeOpacity: 1 }),
        Plot.ruleY([area.open_m2], { stroke: theme.ref, strokeDasharray: "4,3", strokeWidth: 1.5 }),
        Plot.text([area.open_m2], { y: (d) => d, frameAnchor: "left", dy: -8, dx: 4, textAnchor: "start",
          text: () => `All open ground on the map: ${num(area.open_m2)} m²`, fill: theme.muted }),
        Plot.line(rows, { x: "seconds", y: "m2", stroke: "series", strokeWidth: 2 }),
        small ? null : Plot.text(last.filter((d) => d.series !== "Map only"), { x: "seconds", y: "m2", text: "series", dx: -8, dy: -10, textAnchor: "end", fill: theme.text }),
        small ? null : Plot.text(last.filter((d) => d.series === "Map only"), { x: "seconds", y: "m2", text: "series", dx: -8, dy: 14, textAnchor: "end", fill: theme.text }),
        Plot.ruleX(wide, Plot.pointerX({ x: "seconds", stroke: theme.ref, strokeWidth: 1 })),
        Plot.dot(rows, Plot.pointerX({ x: "seconds", y: "m2", fill: "series", r: 4, stroke: theme.card })),
        Plot.tip(wide, Plot.pointerX({ x: "seconds", y: "off", ...tip(),
          title: (d) => `${mmss(d.seconds)} after leaving 8\nAllowed off the map: ${num(d.off)} m²\nMap only: ${num(d.map)} m²` })),
      ],
    }),
    columns: [
      { key: "seconds", label: "Time", num: true, format: mmss },
      { key: "map", label: "Map only (m²)", num: true, format: num },
      { key: "off", label: "Allowed off the map (m²)", num: true, format: num },
    ],
    rows: wide.filter((d) => d.seconds % 10 === 0 || d.seconds === wide.at(-1).seconds),
  });
}

// 3. Sprint: every sensible route up to 3:00
{
  const rows = routes.rows;
  const f = routes.fastest;
  chart("chart-routes", {
    build: ({ width, colours, theme, small }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 230, marginTop: 30,
      x: { label: "Route time →", tickFormat: (s) => mmss(s), domain: [f - 3, 182], ticks: small ? 4 : 8, labelAnchor: "right", labelOffset: 38 },
      y: { axis: null },
      marks: [
        Plot.gridX({ stroke: theme.grid, strokeOpacity: 1, ticks: small ? 4 : 8 }),
        Plot.ruleX([f, f + 10, f + 20], { stroke: theme.ref, strokeDasharray: "4,3", strokeWidth: 1.5 }),
        Plot.text([[f, "Fastest"], [f + 10, "+10 s"], [f + 20, "+20 s"]], { x: (d) => d[0], text: (d) => d[1],
          frameAnchor: "top", dy: -18, textAnchor: "middle", fill: theme.muted }),
        Plot.dot(rows, Plot.dodgeY({ x: "seconds", r: 4.5, fill: colours[0], stroke: theme.card, strokeWidth: 0.8,
          anchor: "bottom", padding: 1, channels: { Route: (d) => `#${d.rank}`, Time: (d) => mmss(d.seconds) },
          tip: { ...tip(), format: { x: false, y: false } } })),
      ],
    }),
    columns: [{ key: "rank", label: "Rank", num: true }, { key: "seconds", label: "Time", num: true, format: mmss },
      { key: "seconds", label: "Behind fastest", num: true, format: (v) => `${Math.round(v - f)} s` }],
    rows,
  });
}

// 4. Each runner on each route
{
  const names = ["Fast uphill", "Default", "Slow uphill"];
  const series = names.map((n) => `${n}'s route`);
  const rows = runners.map((d) => ({ ...d, routeName: `${d.route}'s route`, own: d.route === d.runner }));
  chart("chart-runners", {
    series,
    build: ({ width, color, theme, small }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 230, marginLeft: small ? 96 : 140, marginRight: 24, insetLeft: 18, insetRight: 12,
      x: { label: "Time on the leg →", tickFormat: (s) => mmss(s), ticks: small ? 4 : 6, labelAnchor: "right", labelOffset: 38 },
      y: { label: null, domain: names.map((n) => `${n} runner`), tickFormat: (n) => small ? n.replace(" runner", "") : n },
      color,
      marks: [
        Plot.gridX({ stroke: theme.grid, strokeOpacity: 1, ticks: 6 }),
        Plot.ruleY(names.map((n) => `${n} runner`), {
          x1: (n) => Math.min(...rows.filter((d) => `${d.runner} runner` === n).map((d) => d.seconds)),
          x2: (n) => Math.max(...rows.filter((d) => `${d.runner} runner` === n).map((d) => d.seconds)),
          stroke: theme.grid, strokeWidth: 3 }),
        Plot.dot(rows.filter((d) => d.own), { x: "seconds", y: (d) => `${d.runner} runner`, r: 10, stroke: theme.text,
          strokeWidth: 1.5, fill: "none" }),
        Plot.dot(rows, { x: "seconds", y: (d) => `${d.runner} runner`, fill: "routeName", r: 6, stroke: theme.card,
          channels: { Runner: "runner", Route: "routeName", Time: (d) => mmss(d.seconds), Climb: (d) => `${Math.round(d.climb)} m` },
          tip: { ...tip(), format: { x: false, y: false, fill: false } } }),
      ],
    }),
    columns: [{ key: "runner", label: "Runner" }, { key: "routeName", label: "Route" },
      { key: "seconds", label: "Time", num: true, format: mmss },
      { key: "climb", label: "Climb on route", num: true, format: (v) => `${Math.round(v)} m` }],
    rows,
  });
}

// 5. Pace by gradient
{
  const series = ["Fast uphill", "Default", "Slow uphill"];
  const wide = [...new Set(pace.map((d) => d.gradient))].map((g) => {
    const r = { gradient: g };
    for (const d of pace.filter((e) => e.gradient === g)) r[d.runner] = d.pace;
    return r;
  });
  chart("chart-pace", {
    series,
    build: ({ width, color, theme }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 300, marginLeft: 50,
      x: { label: "Gradient (%, negative = downhill) →", domain: [-50, 50], labelAnchor: "right", labelOffset: 38 },
      y: { label: "↑ Pace (min/km)", domain: [0, 25], clamp: false },
      color, clip: true,
      marks: [
        Plot.gridY({ stroke: theme.grid, strokeOpacity: 1 }),
        Plot.ruleY([5], { stroke: theme.ref, strokeDasharray: "4,3", strokeWidth: 1.5 }),
        Plot.text([5], { y: (d) => d, frameAnchor: "left", dx: 4, dy: -8, textAnchor: "start",
          text: () => "Flat ground: 5 min/km", fill: theme.muted }),
        Plot.line(pace, { x: "gradient", y: "pace", stroke: "runner", strokeWidth: 2 }),
        Plot.ruleX(wide, Plot.pointerX({ x: "gradient", stroke: theme.ref, strokeWidth: 1 })),
        Plot.dot(pace, Plot.pointerX({ x: "gradient", y: "pace", fill: "runner", r: 4, stroke: theme.card })),
        Plot.tip(wide, Plot.pointerX({ x: "gradient", y: () => 22, ...tip(),
          title: (d) => `Gradient ${d.gradient}%\n` + series.map((s) => `${s}: ${d[s].toFixed(1)} min/km`).join("\n") })),
      ],
    }),
    columns: [{ key: "gradient", label: "Gradient (%)", num: true },
      ...series.map((s) => ({ key: s, label: `${s} (min/km)`, num: true, format: (v) => v.toFixed(2) }))],
    rows: wide.filter((d) => Math.round(d.gradient) % 5 === 0),
  });
}

// 6. Navigation skill
{
  const series = ["Best route with risk", "Fastest risk-free route"];
  const last = series.map((s) => skill.filter((d) => d.route === s).at(-1));
  chart("chart-skill", {
    series,
    build: ({ width, color, theme, small }) => Plot.plot({
      ...plotDefaults(width), marginBottom: 46,
      height: 300, marginLeft: 52, marginRight: small ? 16 : 170,
      x: { label: "Navigation skill (lower = stronger) →", ticks: [0.3, 0.5, 1, 1.5, 2], labelAnchor: "right", labelOffset: 38 },
      y: { label: "↑ Expected time", tickFormat: (s) => mmss(s), ticks: 6 },
      color,
      marks: [
        Plot.gridY({ stroke: theme.grid, strokeOpacity: 1, ticks: 6 }),
        Plot.line(skill, { x: "skill", y: "expected", stroke: "route", strokeWidth: 2 }),
        Plot.dot(skill, { x: "skill", y: "expected", fill: "route", r: 4.5, stroke: theme.card,
          channels: { Route: "route", Skill: "skill", Expected: (d) => mmss(d.expected), "If run perfectly": (d) => mmss(d.risk_free) },
          tip: { ...tip(), format: { fill: false, x: false, y: false } } }),
        small ? null : Plot.text(last, { x: "skill", y: "expected", text: "route", dx: 10, textAnchor: "start", fill: theme.text }),
      ],
    }),
    columns: [{ key: "skill", label: "Skill", num: true }, { key: "route", label: "Route" },
      { key: "expected", label: "Expected", num: true, format: mmss },
      { key: "risk_free", label: "If run perfectly", num: true, format: mmss }],
    rows: skill,
  });
}
