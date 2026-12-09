import { useState } from "react";
import { LADDER, LetterSpot, Stage, StageId, currentStage, daysToUnlock, stageLetter } from "./letter";
import { PMC_CONTACT } from "./data/pmc2026";

const KEY = (id: number) => `ev.esc.${id}`;
type Done = Partial<Record<StageId, string>>; // step -> date the person did it, as text
const read = (id: number): Done => { try { return JSON.parse(localStorage.getItem(KEY(id)) ?? "{}"); } catch { return {}; } };
const write = (id: number, d: Done) => { try { localStorage.setItem(KEY(id), JSON.stringify(d)); } catch { /* private mode: lives in memory only */ } };
const today = () => new Date().toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });

export default function Escalation({ spot, days, link, tweet, escalate }: {
  spot: LetterSpot; days: number; link: string; tweet: string; escalate: string;
}) {
  const [done, setDone] = useState<Done>(() => read(spot.id));
  const [open, setOpen] = useState<StageId | null>(null);
  const now = currentStage(days);
  const mark = (s: Stage) => { const d = { ...done }; if (d[s.id]) delete d[s.id]; else d[s.id] = today(); setDone(d); write(spot.id, d); };

  return (
    <div className="ladder">
      <span className="big">{days} days open</span>
      <p>Escalate one step at a time. Each step unlocks after the wait shown, and the letters mention what you have already done.</p>
      <ol>
        {LADDER.map((s) => {
          const wait = daysToUnlock(s, days);
          const locked = wait > 0;
          const letter = !locked ? stageLetter(s, spot, days, link, done) : null;
          return (
            <li key={s.id} className={`${s.id === now.id ? "now" : ""} ${done[s.id] ? "did" : ""} ${locked ? "locked" : ""}`}>
              <div className="lhead">
                <b>{s.step}. {s.title}</b>
                {s.id === now.id && <em>You are here</em>}
                {locked && <small>Unlocks in {wait} {wait === 1 ? "day" : "days"}</small>}
              </div>
              <p className="meta">{s.who}</p>
              {!locked && (
                <>
                  <p>{s.how}</p>
                  {s.id === "helpline" && (
                    <div className="callbtns two">
                      <a className="xbtn" href={`tel:${PMC_CONTACT.tollFreeTel}`}>Call {PMC_CONTACT.tollFree}</a>
                      <a className="xbtn" href={`${PMC_CONTACT.whatsappLink}?text=${encodeURIComponent(escalate)}`} target="_blank" rel="noreferrer">WhatsApp PMC</a>
                    </div>
                  )}
                  {letter && (
                    <>
                      <button className="linkish" onClick={() => setOpen(open === s.id ? null : s.id)}>{open === s.id ? "Hide the letter" : "See the letter"}</button>
                      {open === s.id && <pre className="lbody">{letter.body}</pre>}
                      <div className="callbtns two">
                        <a className="xbtn" href={`mailto:?subject=${encodeURIComponent(letter.subject)}&body=${encodeURIComponent(letter.body)}`}>Open in email</a>
                        <button className="xbtn" onClick={() => { navigator.clipboard?.writeText(letter.body).catch(() => undefined); }}>Copy text</button>
                      </div>
                      <p className="meta">Add the current email address from the office's own website before you send.</p>
                    </>
                  )}
                  <label className="didit"><input type="checkbox" checked={!!done[s.id]} onChange={() => mark(s)} /> {done[s.id] ? `Done on ${done[s.id]}` : "I have done this"}</label>
                </>
              )}
            </li>
          );
        })}
      </ol>
      <a className="xbtn x" href={tweet} target="_blank" rel="noreferrer">Also post it on X</a>
    </div>
  );
}
