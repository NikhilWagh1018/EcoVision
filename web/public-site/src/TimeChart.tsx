import { useEffect, useMemo, useRef, useState } from "react";
import type { Analytics } from "./api";

type Day = Analytics["daily"][number];
type Pt = { day: string; filed: number; cleared: number; open: number; span: number };

const RANGES = [["7d", 7], ["30d", 30], ["90d", 90], ["6m", 180], ["All", 0]] as const;
const RANGE_WORDS: Record<string, string> = { "7d": "7 days", "30d": "30 days", "90d": "90 days", "6m": "6 months" };
const RED = "#B3261E", GREEN = "#2E8B57";
const H = 240, PL = 34, PR = 10, PT = 10, PB = 26;

const fmt = (iso: string) => new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "numeric", month: "short" });

/** Smooth line through the points that never dips below or above the data (monotone cubic). */
function smooth(p: [number, number][]): string {
  const n = p.length;
  if (n === 0) return "";
  if (n === 1) return `M${p[0][0]},${p[0][1]}`;
  const dx: number[] = [], m: number[] = [], t: number[] = new Array(n).fill(0);
  for (let i = 0; i < n - 1; i++) { dx[i] = p[i + 1][0] - p[i][0]; m[i] = (p[i + 1][1] - p[i][1]) / dx[i]; }
  t[0] = m[0]; t[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) t[i] = m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2;
  for (let i = 0; i < n - 1; i++) {
    if (m[i] === 0) { t[i] = t[i + 1] = 0; continue; }
    const a = t[i] / m[i], b = t[i + 1] / m[i], s = a * a + b * b;
    if (s > 9) { const k = 3 / Math.sqrt(s); t[i] = k * a * m[i]; t[i + 1] = k * b * m[i]; }
  }
  let d = `M${p[0][0]},${p[0][1]}`;
  for (let i = 0; i < n - 1; i++) {
    const h = dx[i] / 3;
    d += `C${p[i][0] + h},${p[i][1] + t[i] * h} ${p[i + 1][0] - h},${p[i + 1][1] - t[i + 1] * h} ${p[i + 1][0]},${p[i + 1][1]}`;
  }
  return d;
}

function niceMax(max: number): { top: number; step: number } {
  const steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000];
  const step = steps.find((s) => max / s <= 4) ?? 10000;
  return { top: Math.max(step * 4, Math.ceil(max / step) * step), step };
}

/** Group days into buckets of `size` days: counts add up, "open" is the value at the end of the bucket. */
function bucket(days: Day[], size: number): Pt[] {
  const out: Pt[] = [];
  for (let i = 0; i < days.length; i += size) {
    const g = days.slice(i, i + size);
    out.push({ day: g[0].day, span: g.length, filed: g.reduce((a, d) => a + d.filed, 0), cleared: g.reduce((a, d) => a + d.cleared, 0), open: g[g.length - 1].open });
  }
  return out;
}

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(640);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => setW(Math.max(280, el.clientWidth)));
    ro.observe(el); setW(Math.max(280, el.clientWidth));
    return () => ro.disconnect();
  }, []);
  return [ref, w] as const;
}

function Delta({ now, before, goodWhenUp, label }: { now: number; before: number | null; goodWhenUp: boolean; label: string }) {
  if (before === null) return <small>{label}</small>;
  if (before === 0) return <small>{now === 0 ? "No change" : "No data before"} {label}</small>;
  const pct = Math.round(((now - before) / before) * 100);
  if (pct === 0) return <small>No change {label}</small>;
  const good = (pct > 0) === goodWhenUp;
  return <small className={good ? "up" : "down"}>{pct > 0 ? "↑" : "↓"} {Math.abs(pct)}% {label}</small>;
}

/** "Reports over time": range buttons, Filed & resolved / Open reports tabs, hover or tap for the numbers of one day. */
export default function TimeChart({ daily, openNow, avgDaysToClear }: { daily: Day[]; openNow: number; avgDaysToClear: string | null }) {
  const [range, setRange] = useState<(typeof RANGES)[number][0]>("30d");
  const [tab, setTab] = useState<"flow" | "open">("flow");
  const [hover, setHover] = useState<number | null>(null);
  const [wrap, W] = useWidth();

  const { cur, prev, pts, label } = useMemo(() => {
    const first = Math.max(0, daily.findIndex((d) => d.filed > 0 || d.open > 0));
    const n = RANGES.find((r) => r[0] === range)![1];
    const start = n === 0 ? first : Math.max(0, daily.length - n);
    const cur = daily.slice(start);
    const prev = n === 0 || start - n < 0 ? null : daily.slice(start - n, start);
    return { cur, prev, pts: bucket(cur, cur.length > 90 ? 7 : 1), label: n === 0 ? "since the start" : `vs previous ${RANGE_WORDS[range]}` };
  }, [daily, range]);

  const sum = (a: Day[] | null, k: "filed" | "cleared") => (a ? a.reduce((s, d) => s + d[k], 0) : null);
  const filed = sum(cur, "filed")!, cleared = sum(cur, "cleared")!;
  const openThen = prev ? prev[prev.length - 1].open : null;

  const series = tab === "flow"
    ? [{ key: "filed" as const, name: "Reports filed", color: RED, area: true }, { key: "cleared" as const, name: "Resolved", color: GREEN, area: true }]
    : [{ key: "open" as const, name: "Open reports", color: RED, area: true }];
  const { top, step } = niceMax(Math.max(1, ...pts.flatMap((p) => series.map((s) => p[s.key]))));
  const pw = W - PL - PR, ph = H - PT - PB;
  const x = (i: number) => PL + (pts.length <= 1 ? pw / 2 : (i / (pts.length - 1)) * pw);
  const y = (v: number) => PT + ph - (v / top) * ph;
  const ticks = Array.from({ length: top / step + 1 }, (_, i) => i * step);
  const nLabels = Math.min(W < 500 ? 4 : 6, pts.length);
  const labelAt = pts.length <= 1 ? [0] : Array.from(new Set(Array.from({ length: nLabels }, (_, i) => Math.round((i * (pts.length - 1)) / (nLabels - 1)))));

  function move(e: React.PointerEvent<SVGSVGElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.round(((e.clientX - r.left - PL) / pw) * (pts.length - 1));
    setHover(Math.min(pts.length - 1, Math.max(0, i)));
  }
  const hp = hover === null ? null : pts[Math.min(hover, pts.length - 1)];
  const summary = `${tab === "flow" ? `${filed} reports filed and ${cleared} resolved` : `${openNow} open reports now`} over ${label === "since the start" ? "all time" : `the last ${RANGE_WORDS[range]}`}.`;

  return (
    <section className="tc" aria-label="Reports over time">
      <div className="tc-head">
        <div><h3>Reports over time</h3><p className="wp-note">{tab === "flow" ? "Daily reports filed and resolved" : "Spots still waiting for a cleanup, day by day"}</p></div>
        <div className="tc-seg" role="group" aria-label="Time range">
          {RANGES.map(([r]) => <button key={r} className={r === range ? "on" : ""} aria-pressed={r === range} onClick={() => { setRange(r); setHover(null); }}>{r}</button>)}
        </div>
      </div>

      <div className="tc-kpis">
        <div><span>Filed, {range === "All" ? "all time" : `last ${range}`}</span><b>{filed}</b><Delta now={filed} before={sum(prev, "filed")} goodWhenUp={false} label={label} /></div>
        <div><span>Resolved, {range === "All" ? "all time" : `last ${range}`}</span><b>{cleared}</b><Delta now={cleared} before={sum(prev, "cleared")} goodWhenUp label={label} /></div>
        <div><span>Open reports now</span><b>{openNow}</b><Delta now={openNow} before={openThen} goodWhenUp={false} label={label} /></div>
        <div><span>Avg days to clean</span><b>{avgDaysToClear ?? "n/a"}</b><small>Across all cleared spots</small></div>
      </div>

      <div className="tc-tabs" role="tablist">
        <button role="tab" aria-selected={tab === "flow"} className={tab === "flow" ? "on" : ""} onClick={() => setTab("flow")}>Filed &amp; resolved</button>
        <button role="tab" aria-selected={tab === "open"} className={tab === "open" ? "on" : ""} onClick={() => setTab("open")}>Open reports</button>
      </div>

      <div className="tc-plot" ref={wrap}>
        <svg width={W} height={H} role="img" aria-label={summary} onPointerMove={move} onPointerDown={move} onPointerLeave={() => setHover(null)}>
          <defs>
            {series.map((s) => (
              <linearGradient key={s.key} id={`tc-${s.key}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0" stopColor={s.color} stopOpacity=".16" /><stop offset="1" stopColor={s.color} stopOpacity="0" />
              </linearGradient>
            ))}
          </defs>
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PL} x2={W - PR} y1={y(t)} y2={y(t)} stroke="#E3ECEE" strokeWidth="1" />
              <text x={PL - 6} y={y(t) + 3} textAnchor="end" className="tc-ax">{t}</text>
            </g>
          ))}
          {labelAt.map((i) => <text key={i} x={x(i)} y={H - 7} textAnchor={i === 0 ? "start" : i === pts.length - 1 ? "end" : "middle"} className="tc-ax">{fmt(pts[i].day)}</text>)}
          {series.map((s) => {
            const xy = pts.map((p, i) => [x(i), y(p[s.key])] as [number, number]);
            const line = smooth(xy);
            return (
              <g key={s.key}>
                {s.area && xy.length > 1 && <path d={`${line}L${xy[xy.length - 1][0]},${y(0)}L${xy[0][0]},${y(0)}Z`} fill={`url(#tc-${s.key})`} />}
                <path d={line} fill="none" stroke={s.color} strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round" />
              </g>
            );
          })}
          {hover !== null && hp && (
            <g>
              <line x1={x(hover)} x2={x(hover)} y1={PT} y2={y(0)} stroke="#8AA0A5" strokeDasharray="3 3" />
              {series.map((s) => <circle key={s.key} cx={x(hover)} cy={y(hp[s.key])} r="4" fill="#fff" stroke={s.color} strokeWidth="2" />)}
            </g>
          )}
        </svg>
        {hover !== null && hp && (
          <div className="tc-tip" style={{ left: Math.min(Math.max(x(hover), 70), W - 70) }}>
            <b>{hp.span > 1 ? `${fmt(hp.day)}, ${hp.span} days` : fmt(hp.day)}</b>
            {series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.name} <strong>{hp[s.key]}</strong></span>)}
          </div>
        )}
      </div>

      <p className="tc-legend">{series.map((s) => <span key={s.key}><i style={{ background: s.color }} />{s.name}</span>)}</p>
      <table className="sr-only">
        <caption>{summary}</caption>
        <thead><tr><th>Date</th><th>Filed</th><th>Resolved</th><th>Open</th></tr></thead>
        <tbody>{pts.map((p) => <tr key={p.day}><td>{p.day}</td><td>{p.filed}</td><td>{p.cleared}</td><td>{p.open}</td></tr>)}</tbody>
      </table>
    </section>
  );
}
