import { useEffect, useState } from "react";
import { Analytics, exportUrl, fetchAnalytics } from "./api";
import { Top } from "./WardPages";
import TimeChart from "./TimeChart";
import { COMPLAINT, WASTE, labelOf } from "./field/options";

const n = (v: number | string | null | undefined) => (v === null || v === undefined ? "n/a" : String(Number(v)));

/** Horizontal bars drawn with plain CSS. The label and number are text, so colour is never the only signal. */
function Bars({ rows }: { rows: { label: string; value: number; href?: string }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  return (
    <ul className="an-bars">
      {rows.map((r) => (
        <li key={r.label}>
          {r.href ? <a href={r.href}>{r.label}</a> : <span>{r.label}</span>}
          <i style={{ width: `${(r.value / max) * 100}%` }} /><b>{r.value}</b>
        </li>
      ))}
    </ul>
  );
}

const ago = (iso: string | null) => {
  if (!iso) return "no reports yet";
  const h = Math.floor((Date.now() - new Date(iso).getTime()) / 3600000);
  return h < 1 ? "less than an hour ago" : h < 48 ? `${h} hours ago` : `${Math.floor(h / 24)} days ago`;
};

const SECTIONS: [string, string][] = [
  ["an-top", "Overview"], ["an-time", "Over time"], ["an-age", "Waiting time"], ["an-worst", "Worst wards"], ["an-best", "Cleanest wards"],
  ["an-stale", "Backlog"], ["an-repeat", "Hot spots"], ["an-types", "Problem types"], ["an-data", "Open data"],
];
// Page links use the address hash for routing, so these scroll with a click handler instead of #anchors.
const jump = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

export default function AnalyticsPage() {
  const [a, setA] = useState<Analytics | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => { fetchAnalytics().then(setA).catch(() => setError(true)); }, []);

  return (
    <div className="wp">
      <Top />
      <div className="wp-body an-wide">
        <p className="wp-back"><a href="#/">Back to the map</a></p>
        <h2 id="an-top" className="an-title">The data behind Pune&apos;s garbage problem</h2>
        <p className="wp-sub">Live numbers from citizen reports on EcoVision. {a ? `Latest report: ${ago(a.latest_report_at)}.` : ""}</p>
        {error && <p className="wp-msg" role="alert">Could not load the insights. Check your connection and reload.</p>}
        {!a && !error && <p className="wp-msg">Loading</p>}
        {a && (
          <>
            <nav className="an-chips" aria-label="Sections">
              {SECTIONS.map(([id, label]) => <button key={id} onClick={() => jump(id)}>{label}</button>)}
            </nav>

            <div className="an-streak">
              <span aria-hidden="true">{a.city_streak_days > 0 ? "\u{1F525}" : "\u25CB"}</span>
              <div>
                <b>{a.city_streak_days > 0 ? `${a.city_streak_days}-day cleanup streak` : "No active streak"}</b>
                <p>{a.city_streak_days > 0 ? "A verified cleanup every day. One more today keeps the chain going." : "One verified cleanup today starts a new chain."}</p>
              </div>
            </div>

            <div className="an-tiles">
              <div><span>Total reports</span><b>{a.totals.total}</b></div>
              <div><span>Unresolved</span><b className="red">{a.totals.open}</b></div>
              <div><span>Resolved</span><b className="green">{a.totals.cleared}</b></div>
              <div><span>Resolution rate</span><b>{a.totals.total ? ((100 * a.totals.cleared) / a.totals.total).toFixed(1) : "0"}<small>%</small></b></div>
              <div><span>Avg days to clean</span><b>{n(a.totals.avg_days_to_clear)}<small>d</small></b></div>
            </div>

            <div id="an-time"><TimeChart daily={a.daily ?? []} openNow={a.totals.open} avgDaysToClear={a.totals.avg_days_to_clear} /></div>

            <h3 id="an-age">How long open spots have waited</h3>
            <Bars rows={[
              { label: "Under a week", value: a.ageing.under_week }, { label: "1 to 4 weeks", value: a.ageing.one_to_four_weeks },
              { label: "1 to 3 months", value: a.ageing.one_to_three_months }, { label: "Over 3 months", value: a.ageing.over_three_months },
            ]} />

            <h3 id="an-worst">Worst wards</h3>
            <p className="wp-note">Most open spots, then longest wait.</p>
            <Bars rows={a.worst_wards.map((w) => ({ label: `${w.name} (${n(w.avg_days_open)} days avg)`, value: w.open, href: `#/ward/${w.id}` }))} />

            <h3 id="an-best">Cleanest wards</h3>
            <p className="wp-note">Share of reported spots that have been cleared.</p>
            <Bars rows={a.cleanest_wards.map((w) => ({ label: w.name, value: Number(w.cleared_pct ?? 0), href: `#/ward/${w.id}` }))} />

            <h3 id="an-stale">Waiting the longest</h3>
            <ul className="wp-spots">
              {a.stale_backlog.map((s) => <li key={s.id}><a href={`#/spot/${s.id}`}><i style={{ background: "#B3261E" }} /><span>Spot {s.id}{s.ward ? `, ${s.ward}` : ""}<small>{s.days_open} days open</small></span></a></li>)}
            </ul>

            <h3 id="an-repeat">Reported again and again</h3>
            {a.repeat_hotspots.length === 0 ? <p className="wp-note">No spot has been reported more than once yet.</p> : (
              <ul className="wp-spots">
                {a.repeat_hotspots.map((s) => <li key={s.id}><a href={`#/spot/${s.id}`}><i style={{ background: "#D98A00" }} /><span>Spot {s.id}{s.ward ? `, ${s.ward}` : ""}<small>Reported {s.times_reported} times, first {s.days_since_first} days ago</small></span></a></li>)}
              </ul>
            )}

            <h3>Fastest fixes, last 30 days</h3>
            {a.fastest_fixes.length === 0 ? <p className="wp-note">No cleanups in the last 30 days.</p> : (
              <ul className="wp-spots">
                {a.fastest_fixes.map((s) => <li key={s.id}><a href={`#/spot/${s.id}`}><i style={{ background: "#2E8B57" }} /><span>Spot {s.id}{s.ward ? `, ${s.ward}` : ""}<small>Cleared in {n(s.days_to_clear)} days</small></span></a></li>)}
              </ul>
            )}

            {(a.types.waste_type.length > 0 || a.types.complaint_type.length > 0) && (
              <>
                <h3 id="an-types">What people report</h3>
                <Bars rows={a.types.waste_type.map((t) => ({ label: labelOf(WASTE, t.key) || t.key, value: t.n }))} />
                <p className="wp-note">By problem</p>
                <Bars rows={a.types.complaint_type.map((t) => ({ label: labelOf(COMPLAINT, t.key) || t.key, value: t.n }))} />
              </>
            )}

            <h3 id="an-data">Open data</h3>
            <p className="wp-note">Free to use. Locations are rounded to about 11 metres and dates have no times. Photos and reporters are never included.</p>
            <p className="an-dl">
              <a className="sharebtn-lite" href={exportUrl("wards")} download>Download ward counts (CSV)</a>
              <a className="sharebtn-lite" href={exportUrl("spots")} download>Download every spot (CSV)</a>
            </p>
          </>
        )}
      </div>
    </div>
  );
}
