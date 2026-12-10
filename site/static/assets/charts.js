// Shared chart helper (Observable Plot). Each chart is a <figure class="chart" id=...> with a
// title and caption in the HTML; this adds the plot, a legend for 2+ series, and a
// "Show data" table. Colours come from CSS custom properties, so charts follow the theme.

const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();
const palette = () => ["--c1", "--c2", "--c3", "--c4"].map(css);
const theme = () => ({ text: css("--text"), muted: css("--muted"), grid: css("--grid"), ref: css("--ref"),
  card: css("--card"), hairline: css("--hairline") });

export const mmss = (s) => { const r = Math.round(s); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")}`; };
export const pct = (x) => `${Math.round(100 * x)}%`;
export const num = (x) => Math.round(x).toLocaleString("en-AU");

export function plotDefaults(width) {
  const t = theme();
  return {
    width, style: { fontFamily: "inherit", fontSize: "13px", color: t.text, background: "transparent", overflow: "visible" },
  };
}

export const tip = () => { const t = theme(); return { fill: t.card, stroke: t.hairline, fontSize: 13 }; };

const charts = [];

export function chart(id, { series = [], build, columns, rows }) {
  const fig = document.getElementById(id);
  const plotEl = fig.querySelector(".plot");
  let legendEl = null;
  if (series.length > 1) {
    legendEl = document.createElement("div");
    legendEl.className = "legend";
    plotEl.before(legendEl);
  }
  const render = () => {
    const colours = palette();
    const color = { domain: series, range: colours.slice(0, Math.max(series.length, 1)) };
    if (legendEl) {
      legendEl.replaceChildren(...series.map((s, i) => {
        const span = document.createElement("span");
        const sw = document.createElement("i");
        sw.style.background = colours[i];
        span.append(sw, document.createTextNode(s));
        return span;
      }));
    }
    const width = Math.max(280, Math.floor(plotEl.clientWidth));
    plotEl.replaceChildren(build({ width, color, colours, theme: theme(), small: width < 560 }));
  };
  charts.push(render);
  render();
  if (columns) addTable(fig, columns, rows);
}

function addTable(fig, columns, rows) {
  const det = document.createElement("details");
  det.className = "data";
  const sum = document.createElement("summary");
  sum.textContent = "Show data";
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  const table = document.createElement("table");
  const head = table.createTHead().insertRow();
  for (const c of columns) {
    const th = document.createElement("th");
    th.textContent = c.label;
    if (c.num) th.className = "n";
    head.append(th);
  }
  const body = table.createTBody();
  for (const r of rows) {
    const tr = body.insertRow();
    for (const c of columns) {
      const td = tr.insertCell();
      td.textContent = c.format ? c.format(r[c.key], r) : r[c.key];
      if (c.num) td.className = "n";
    }
  }
  wrap.append(table);
  det.append(sum, wrap);
  sum.addEventListener("click", () => { sum.textContent = det.open ? "Show data" : "Hide data"; });
  fig.querySelector("figcaption").before(det);
}

let timer;
const rerender = () => { clearTimeout(timer); timer = setTimeout(() => charts.forEach((r) => r()), 120); };
window.addEventListener("resize", rerender);
document.addEventListener("themechange", rerender);
