import { useCallback, useEffect, useState } from "react";
import { ModCleanup, ModDisputed, ModQueue, REASONS, modFetch } from "./api";
import "./moderate.css";

const KEY = "ev.modtoken";
const load = () => { try { return sessionStorage.getItem(KEY) ?? ""; } catch { return ""; } };
const reasonLabel = (k: string) => REASONS.find(([r]) => r === k)?.[1] ?? k;

export default function ModeratorPage() {
  const [token, setToken] = useState(load);
  const [entry, setEntry] = useState("");
  const [queue, setQueue] = useState<ModQueue | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notes, setNotes] = useState<Record<number, string>>({});

  const refresh = useCallback(async (t: string) => {
    try { setQueue(await modFetch<ModQueue>(t, "/queue")); setMsg(null); }
    catch (e) {
      const c = (e as Error).message;
      setQueue(null);
      if (c === "401") { try { sessionStorage.removeItem(KEY); } catch { /* ignore */ } setToken(""); setMsg("That token is wrong."); }
      else if (c === "503") setMsg("Moderation is switched off. Set MODERATOR_TOKEN on the API.");
      else setMsg("Could not reach the API. Try again in a minute.");
    }
  }, []);

  useEffect(() => { if (token) refresh(token); }, [token, refresh]);

  const signIn = () => {
    const t = entry.trim(); if (!t) return;
    try { sessionStorage.setItem(KEY, t); } catch { /* private mode: token lives in memory only */ }
    setEntry(""); setToken(t);
  };
  const act = async (path: string, body: object) => {
    setBusy(true);
    try { await modFetch(token, path, body); await refresh(token); }
    catch (e) { setMsg(`Could not save that (${(e as Error).message}).`); }
    setBusy(false);
  };

  return (
    <div className="mod">
      <header className="modbar">
        <a className="home" href="#/">EcoVision <span>Moderation</span></a>
        {token && <button className="linkish" onClick={() => { try { sessionStorage.removeItem(KEY); } catch { /* ignore */ } setToken(""); setQueue(null); }}>Sign out</button>}
      </header>
      {msg && <p className="modmsg" role="status">{msg}</p>}
      {!token && (
        <form className="modlogin" onSubmit={(e) => { e.preventDefault(); signIn(); }}>
          <label>Moderator token<input type="password" autoComplete="off" value={entry} onChange={(e) => setEntry(e.target.value)} /></label>
          <button className="primary" type="submit">Open the queue</button>
        </form>
      )}
      {token && !queue && !msg && <p className="meta">Loading…</p>}
      {queue && (
        <>
          <h2>Cleanups to confirm <span className="count">{queue.cleanups.length}</span></h2>
          {queue.cleanups.length === 0 && <p className="meta">Nothing waiting.</p>}
          {queue.cleanups.map((c: ModCleanup) => (
            <section className="modcard" key={c.id}>
              <p className="meta">Spot #{c.spot_id}{c.ward ? ` · ${c.ward}` : ""} · {new Date(c.created_at).toLocaleString()}</p>
              <div className="pair">
                <figure><img src={c.before_url} alt="Before" loading="lazy" /><figcaption>Before</figcaption></figure>
                <figure><img src={c.after_url} alt="After" loading="lazy" /><figcaption>After</figcaption></figure>
              </div>
              <p className="checks">
                {([["Place", c.gps_ok], ["Time", c.time_ok], ["New photo", c.hash_ok], ["Same view", c.orb_ok]] as [string, boolean][])
                  .map(([l, ok]) => <span key={l} className={ok ? "ok" : "bad"}>{ok ? "✓" : "✗"} {l}</span>)}
                {c.distance_m != null && <span> · {Math.round(c.distance_m)} m away</span>}
              </p>
              <input placeholder="Note (optional, max 300 characters)" maxLength={300} value={notes[c.id] ?? ""} onChange={(e) => setNotes({ ...notes, [c.id]: e.target.value })} />
              <div className="two">
                <button disabled={busy} onClick={() => act(`/cleanups/${c.id}/decide`, { decision: "reject", note: notes[c.id] || null })}>Reject</button>
                <button className="primary" disabled={busy} onClick={() => act(`/cleanups/${c.id}/decide`, { decision: "approve", note: notes[c.id] || null })}>Approve cleanup</button>
              </div>
            </section>
          ))}
          <h2>Spots people say are not garbage <span className="count">{queue.disputed.length}</span></h2>
          {queue.disputed.length === 0 && <p className="meta">Nothing disputed.</p>}
          {queue.disputed.map((d: ModDisputed) => (
            <section className="modcard" key={d.id}>
              <p className="meta">Spot #{d.id}{d.ward ? ` · ${d.ward}` : ""} · {d.not_garbage_count} people disagree</p>
              {d.photo_url && <img className="one" src={d.photo_url} alt="Reported waste" loading="lazy" />}
              {d.reasons.length > 0 && <p className="checks">{Array.from(new Set(d.reasons)).map((r) => <span key={r}>{reasonLabel(r)} ×{d.reasons.filter((x) => x === r).length}</span>)}</p>}
              <div className="two">
                <button disabled={busy} onClick={() => act(`/spots/${d.id}/decide`, { decision: "keep_open" })}>It is garbage, keep open</button>
                <button className="primary" disabled={busy} onClick={() => act(`/spots/${d.id}/decide`, { decision: "remove" })}>Remove from map</button>
              </div>
            </section>
          ))}
        </>
      )}
    </div>
  );
}
