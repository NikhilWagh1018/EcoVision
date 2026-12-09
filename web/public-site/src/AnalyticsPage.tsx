import { useEffect, useState } from "react";
import { Analytics, exportUrl, fetchAnalytics } from "./api";
import { Top } from "./WardPages";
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

function Change({ now, before, goodWhenUp }: { now: number; before: number; goodWhenUp: boolean }) {
  const diff = now - before;
  const good = diff === 0 ? null : (diff > 0) === goodWhenUp;
  return (
    <small className={good === null ? "" : good ? "up" : "down"}>
      {diff === 0 ? "Same as the 30 days before" : `${diff > 0 ? "Up" : "Down"} ${Math.abs(diff)} from the 30 days before (${before})`}
    </small>
  );
}

/** Last 12 weeks as paired columns. Each column has a text label with its numbers, so colour is not the only signal. */
function Weekly({ rows }: { rows: Analytics["weekly"] }) {
  const max = Math.max(1, ...rows.flatMap((w) => [w.reported, w.cleared]));
  return (
    <>
      <div className="an-weekly" role="img" aria-label={`Per week, reported: ${rows.map((w) => w.reported).join(", ")}. Cleared: ${rows.map((w) => w.cleared).join(", ")}.`}>
        {rows.map((w) => (
          <div key={w.week} title={`Week of ${w.week}: ${w.reported} reported, ${w.cleared} cleared`}>
            <i className="rep" style={{ height: `${(w.reported / max) * 100}%` }} />
            <i className="clr" style={{ height: `${(w.cleared / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <p className="wp-note"><span className="key rep" /> Reported <span className="key clr" /> Cleared. Oldest week on the left, this week on the right.</p>
    </>
  );
}

const ago = (iso: string | null) => {
  if (!iso) return "no reports yet";
  const h = Math.floor((Date.now() - new Date(iso).getTime()) / 3600000);
  return h < 1 ? "less than an hour ago" : h < 48 ? `${h} hours ago` : `${Math.floor(h / 24)} days ago`;
};

export default function AnalyticsPage() {
  const [a, setA] = useState<Analytics | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => { fetchAnalytics().then(setA).catch(() => setError(true)); }, []);

  return (
    <div className="wp">
      <Top />
      <div className="wp-body">
        <p className="wp-back"><a href="#/">Back to the map</a></p>
        <h2>Pune waste insights</h2>
        <p className="wp-sub">{a ? `Latest report: ${ago(a.latest_report_at)}. ` : ""}Built from citizen reports on EcoVision.</p>
        {error && <p className="wp-msg" role="alert">Could not load the insights. Check your connection and reload.</p>}
        {!a && !error && <p className="wp-msg">Loading</p>}
        {a && (
          <>
            <div className="wp-stats an-stats">
              <div><b className="red">{a.totals.open}</b><span>Open now</span></div>
              <div><b>{a.totals.cleared}</b><span>Cleared</span></div>
              <div><b>{n(a.totals.avg_days_open)}</b><span>Days open, on average</span></div>
              <div><b>{n(a.totals.avg_days_to_clear)}</b><span>Days to clear, on average</span></div>
              <div><b>{n(a.totals.oldest_open_days)}</b><span>Oldest open spot (days)</span></div>
              <div><b>{a.city_streak_days}</b><span>Days in a row with a cleanup</span></div>
            </div>

            <h3>Last 30 days</h3>
            <div className="an-compare">
              <div><b>{a.period_compare.new_30}</b> new spots<Change now={a.period_compare.new_30} before={a.period_compare.new_prev_30} goodWhenUp={false} /></div>
              <div><b>{a.period_compare.cleared_30}</b> cleared<Change now={a.period_compare.cleared_30} before={a.period_compare.cleared_prev_30} goodWhenUp /></div>
            </div>

            <h3>Reported and cleared, per week</h3>
            <Weekly rows={a.weekly} />

            <h3>How long open spots have waited</h3>
            <Bars rows={[
              { label: "Under a week", value: a.ageing.under_week }, { label: "1 to 4 weeks", value: a.ageing.one_to_four_weeks },
              { label: "1 to 3 months", value: a.ageing.one_to_three_months }, { label: "Over 3 months", value: a.ageing.over_three_months },
            ]} />

            <h3>Worst wards</h3>
            <p className="wp-note">Most open spots, then longest wait.</p>
            <Bars rows={a.worst_wards.map((w) => ({ label: `${w.name} (${n(w.avg_days_open)} days avg)`, value: w.open, href: `#/ward/${w.id}` }))} />

            <h3>Cleanest wards</h3>
            <p className="wp-note">Share of reported spots that have been cleared.</p>
            <Bars rows={a.cleanest_wards.map((w) => ({ label: w.name, value: Number(w.cleared_pct ?? 0), href: `#/ward/${w.id}` }))} />

            <h3>Waiting the longest</h3>
            <ul className="wp-spots">
              {a.stale_backlog.map((s) => <li key={s.id}><a href={`#/spot/${s.id}`}><i style={{ background: "#B3261E" }} /><span>Spot {s.id}{s.ward ? `, ${s.ward}` : ""}<small>{s.days_open} days open</small></span></a></li>)}
            </ul>

            <h3>Reported again and again</h3>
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
                <h3>What people report</h3>
                <Bars rows={a.types.waste_type.map((t) => ({ label: labelOf(WASTE, t.key) || t.key, value: t.n }))} />
                <p className="wp-note">By problem</p>
                <Bars rows={a.types.complaint_type.map((t) => ({ label: labelOf(COMPLAINT, t.key) || t.key, value: t.n }))} />
              </>
            )}

            <h3>Open data</h3>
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
