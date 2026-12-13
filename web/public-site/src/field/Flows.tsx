import { useEffect, useMemo, useState } from "react";
import QRCode from "qrcode";
import {
  API, Capture, CleanupResult, Refused, ReportDetails, ReportResult, Spot, getSpot, locate, postCleanup, postReport,
} from "./api";
import Camera from "./Camera";
import { enqueue } from "./queue";
import { COMPLAINT, Choice, SEVERITY, WASTE, labelOf } from "./options";

const isNetworkFailure = (e: unknown) => e instanceof TypeError || !navigator.onLine;

function Review({ capture, busy, error, onSend, onRetake }: {
  capture: Capture; busy: boolean; error: string | null; onSend: () => void; onRetake: () => void;
}) {
  const url = useMemo(() => URL.createObjectURL(capture.blob), [capture]);
  return (
    <main className="screen">
      <img className="preview" src={url} alt="Photo you just took" />
      <p className="muted">Location accuracy ±{Math.round(capture.accuracy)} m</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="actions">
        <button className="primary" disabled={busy} onClick={onSend}>{busy ? "Sending" : "Send photo"}</button>
        <button className="secondary" disabled={busy} onClick={onRetake}>Retake</button>
      </div>
    </main>
  );
}

const onPhone = () => matchMedia("(pointer: coarse)").matches || /Android|iPhone|iPad|iPod/i.test(navigator.userAgent);

/** A computer has no useful camera or GPS, so hand the person over to their phone with a QR code. */
function DesktopGate({ onBack }: { onBack: () => void }) {
  const link = `${location.origin}${location.pathname}#/report`;
  const [qr, setQr] = useState("");
  useEffect(() => { QRCode.toDataURL(link, { margin: 1, width: 220 }).then(setQr).catch(() => setQr("")); }, [link]);
  return (
    <main className="screen">
      <h1>Report from your phone</h1>
      <p>A report needs a photo taken at the spot and your exact location, so it works only on a phone. Scan this code with your phone camera.</p>
      {qr && <img className="qr" src={qr} alt="QR code that opens the report page" width={220} height={220} />}
      <p className="muted">Or open {link} on your phone.</p>
      <button className="secondary" onClick={onBack}>Back to the map</button>
    </main>
  );
}

/** Shown once before the camera, because a bad first photo is the most common reason a report is rejected. */
function Guidance({ onGo, onBack }: { onGo: () => void; onBack: () => void }) {
  return (
    <main className="screen">
      <h1>Before you take the photo</h1>
      <ul className="tips">
        <li>Stand 3 to 4 metres from the spot and keep the whole pile in view.</li>
        <li>Stay still and don't zoom. A cleaner can then take the matching photo later.</li>
        <li>Allow the camera and precise location when your phone asks. The photo can't be picked from your gallery.</li>
      </ul>
      <div className="actions">
        <button className="primary" onClick={onGo}>Got it, open the camera</button>
        <button className="secondary" onClick={onBack}>Back</button>
      </div>
    </main>
  );
}

function Options({ list, value, onPick, label }: { list: Choice[]; value?: string; onPick: (k: string) => void; label: string }) {
  return (
    <div className="opts" role="radiogroup" aria-label={label}>
      {list.map((c) => (
        <button key={c.key} role="radio" aria-checked={value === c.key} className={`opt${value === c.key ? " on" : ""}`}
          onClick={() => onPick(c.key)}>
          <strong>{c.label}</strong>
          {c.hint && <span>{c.hint}</span>}
        </button>
      ))}
    </div>
  );
}

const STEPS = ["Severity", "Waste type", "Problem", "Landmark", "Check and send"] as const;

function ReportForm({ capture, onDone, onRetake }: { capture: Capture; onDone: (note?: string) => void; onRetake: () => void }) {
  const [step, setStep] = useState(0);
  const [editing, setEditing] = useState(false); // changing one answer from the summary returns straight to the summary
  const [d, setD] = useState<ReportDetails>({});
  const [ward, setWard] = useState<{ ward: string | null; covered: boolean } | null | undefined>(undefined);
  const [result, setResult] = useState<ReportResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const url = useMemo(() => URL.createObjectURL(capture.blob), [capture]);
  const set = (k: keyof ReportDetails, v: string) => setD((o) => ({ ...o, [k]: v }));
  const outside = ward?.covered === true && ward.ward === null;

  useEffect(() => {
    if (step === 4 && ward === undefined) locate(capture.lat, capture.lon).then(setWard).catch(() => setWard(null));
  }, [step, ward, capture]);

  async function send() {
    setBusy(true); setError(null);
    const full = { ...capture, details: d };
    try {
      setResult(await postReport(full));
    } catch (e) {
      if (e instanceof Refused) setError(e.message.includes("outside") ? "This location is outside the area EcoVision covers." : e.message);
      else if (e instanceof TypeError || !navigator.onLine) {
        await enqueue({ kind: "report", capture: full });
        onDone("No signal. The report is saved on this phone and will upload when you are back online.");
      } else setError("The server could not process this report. Try again, or retake the photo.");
    } finally { setBusy(false); }
  }

  if (result) {
    return (
      <main className="screen">
        <h1>Report sent</h1>
        <p>
          {result.merged_into_existing_spot
            ? `This matches an open spot already on the map (spot ${result.spot_id}). Your photo was added to it.`
            : `A new spot (spot ${result.spot_id}) was added to the map.`}
        </p>
        <p className="muted">{result.severity ? `AI estimate: ${result.severity}. An officer will check it.` : "An officer will review the severity."}</p>
        {result.remaining_today !== null && (
          <p className="muted">You can send {result.remaining_today} more {result.remaining_today === 1 ? "report" : "reports"} today.</p>
        )}
        <a className="secondary linkbtn" href={`#/spot/${result.spot_id}`}>See it on the map</a>
        <button className="primary" onClick={() => onDone()}>Done</button>
      </main>
    );
  }

  const next = () => { setEditing(false); setStep(editing ? 4 : Math.min(4, step + 1)); };
  const back = () => (editing ? (setEditing(false), setStep(4)) : step === 0 ? onRetake() : setStep(step - 1));
  return (
    <main className="screen">
      <button className="link" onClick={back}>{editing ? "Back to summary" : step === 0 ? "Retake photo" : "Back"}</button>
      <p className="muted stepno">Step {step + 1} of 5</p>
      {step === 0 && (<><h1>How big is it?</h1>
        <Options list={SEVERITY} value={d.severity_user} label="Severity" onPick={(k) => { set("severity_user", k); next(); }} /></>)}
      {step === 1 && (<><h1>What kind of waste?</h1>
        <Options list={WASTE} value={d.waste_type} label="Waste type" onPick={(k) => { set("waste_type", k); next(); }} /></>)}
      {step === 2 && (<><h1>What is the problem?</h1>
        <Options list={COMPLAINT} value={d.complaint_type} label="Problem" onPick={(k) => { set("complaint_type", k); next(); }} /></>)}
      {step === 3 && (
        <>
          <h1>Landmark</h1>
          <p className="muted">Optional. A nearby shop, bus stop or building helps the cleaning crew find it.</p>
          <input id="landmark" className="textin" maxLength={120} value={d.landmark ?? ""} placeholder="For example: opposite the bus stop"
            onChange={(e) => set("landmark", e.target.value)} />
          <div className="actions">
            <button className="primary" onClick={next}>Next</button>
          </div>
        </>
      )}
      {step === 4 && (
        <>
          <h1>Check and send</h1>
          <img className="preview thumb" src={url} alt="Photo you just took" />
          <dl className="summary">
            {([["Severity", labelOf(SEVERITY, d.severity_user), 0], ["Waste type", labelOf(WASTE, d.waste_type), 1],
              ["Problem", labelOf(COMPLAINT, d.complaint_type), 2], ["Landmark", d.landmark || "None", 3]] as const).map(([k, v, i]) => (
              <div key={k}><dt>{k}</dt><dd>{v}<button className="link" aria-label={`Change ${k}`} onClick={() => { setEditing(true); setStep(i); }}>Change</button></dd></div>
            ))}
            <div><dt>Ward</dt><dd>{ward === undefined ? "Finding the ward" : ward?.ward ?? (outside ? "Outside the covered area" : "Not known")}</dd></div>
          </dl>
          {outside && <p className="error" role="alert">This spot is outside the area EcoVision covers, so it can't be sent.</p>}
          {error && <p className="error" role="alert">{error}</p>}
          <div className="actions">
            <button className="primary" disabled={busy || outside || ward === undefined} onClick={send}>{busy ? "Sending" : "Send report"}</button>
          </div>
        </>
      )}
    </main>
  );
}

export function ReportFlow({ onDone }: { onDone: (note?: string) => void }) {
  const [capture, setCapture] = useState<Capture | null>(null);
  const [ready, setReady] = useState(false);
  if (!onPhone()) return <DesktopGate onBack={() => onDone()} />;
  if (!ready) return <Guidance onGo={() => setReady(true)} onBack={() => onDone()} />;
  if (!capture) return <Camera title="Report a spot" onCapture={setCapture} onCancel={() => onDone()} />;
  return <ReportForm capture={capture} onDone={onDone} onRetake={() => setCapture(null)} />;
}

const VERDICT: Record<CleanupResult["verdict"], { title: string; body: string }> = {
  clean: { title: "Cleaned and verified", body: "The spot is closed. Citizens can now confirm it." },
  partial: { title: "Partly cleaned", body: "Some waste is still visible. Clear the rest and send another photo." },
  not_cleaned: { title: "Still needs cleaning", body: "The new photo still shows most of the waste." },
  rejected: { title: "Photo rejected", body: "One or more checks failed. Fix the item marked below and retake the photo at the spot." },
  pending_review: { title: "Sent for review", body: "All checks passed. A reviewer will confirm the cleanup, usually within 24 hours. The spot turns green once they approve it." },
};

const CHECKS: [keyof CleanupResult["checks"], string][] = [
  ["gps", "Taken at the registered spot"],
  ["timestamp", "Taken just now"],
  ["not_reused", "Not a reused photo"],
  ["same_scene", "Same place as the first photo"],
];

export function CleanupFlow({ spot, onDone }: { spot: Spot; onDone: (note?: string) => void }) {
  const [ghost, setGhost] = useState<string | null | undefined>(undefined);
  const [capture, setCapture] = useState<Capture | null>(null);
  const [result, setResult] = useState<CleanupResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSpot(spot.id)
      .then((d) => {
        const before = [...d.reports].reverse().find((r) => r.kind === "before" && r.photo_url);
        const u = before?.photo_url; setGhost(u ? (/^https?:\/\//.test(u) ? u : `${API}${u}`) : null);
      })
      .catch(() => setGhost(null)); // offline: camera still works, just without the outline
  }, [spot.id]);

  if (result) {
    const v = VERDICT[result.verdict];
    return (
      <main className="screen">
        <h1>{v.title}</h1>
        <p>{v.body}</p>
        <ul className="checks">
          {CHECKS.map(([k, label]) => (
            <li key={k} className={result.checks[k] ? "pass" : "fail"}>
              <span aria-hidden>{result.checks[k] ? "Passed" : "Failed"}</span> {label}
            </li>
          ))}
        </ul>
        <button className="primary" onClick={() => onDone()}>Done</button>
      </main>
    );
  }
  if (ghost === undefined) return <main className="screen"><p className="muted">Loading the first photo</p></main>;
  if (!capture) {
    return <Camera title={`Spot ${spot.id}: after photo`} ghostUrl={ghost} onCapture={setCapture} onCancel={() => onDone()} />;
  }

  async function send() {
    setBusy(true); setError(null);
    try {
      setResult(await postCleanup(spot.id, capture!));
    } catch (e) {
      if (isNetworkFailure(e)) {
        await enqueue({ kind: "cleanup", spotId: spot.id, capture: capture! });
        onDone("No signal. The cleanup photo is saved on this phone. Upload it soon: photos older than 10 minutes fail the time check.");
      } else setError("The server could not process this photo. Try again, or retake it.");
    } finally { setBusy(false); }
  }
  return <Review capture={capture} busy={busy} error={error} onSend={send} onRetake={() => setCapture(null)} />;
}
