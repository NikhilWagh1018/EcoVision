import { useEffect, useRef, useState } from "react";
import type { Capture } from "./api";

interface Props {
  title: string;
  /** Earlier photo shown faintly over the live view so the worker can match the framing. */
  ghostUrl?: string | null;
  onCapture: (c: Capture) => void;
  onCancel: () => void;
}

/** Average brightness of a 32x32 copy of the frame, 0 to 255. Under 35 is a lens cap, a pocket or night with no light. */
function isDark(v: HTMLVideoElement): boolean {
  const c = document.createElement("canvas");
  c.width = c.height = 32;
  const ctx = c.getContext("2d");
  if (!ctx) return false;
  ctx.drawImage(v, 0, 0, 32, 32);
  const d = ctx.getImageData(0, 0, 32, 32).data;
  let sum = 0;
  for (let i = 0; i < d.length; i += 4) sum += 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2];
  return sum / (d.length / 4) < 35;
}

/** Bold white edge lines (with a dark halo) traced from the first photo, so the framing can be matched on bright and dark scenes.
 *  Throws if the browser will not let us read the picture's pixels (no CORS headers on the photo host). */
function edgeOutline(img: HTMLImageElement): string {
  const w = 540, h = Math.max(1, Math.round((w * img.naturalHeight) / img.naturalWidth));
  const src = document.createElement("canvas");
  src.width = w; src.height = h;
  const sctx = src.getContext("2d", { willReadFrequently: true })!;
  sctx.drawImage(img, 0, 0, w, h);
  const px = sctx.getImageData(0, 0, w, h).data; // throws on a tainted canvas
  const g = new Float32Array(w * h);
  for (let i = 0; i < w * h; i++) g[i] = 0.299 * px[i * 4] + 0.587 * px[i * 4 + 1] + 0.114 * px[i * 4 + 2];
  const b = new Float32Array(w * h); // 3x3 blur to ignore grass and gravel noise
  for (let y = 1; y < h - 1; y++) for (let x = 1; x < w - 1; x++) {
    const i = y * w + x;
    b[i] = (g[i - w - 1] + g[i - w] + g[i - w + 1] + g[i - 1] + g[i] + g[i + 1] + g[i + w - 1] + g[i + w] + g[i + w + 1]) / 9;
  }
  const mag = new Float32Array(w * h);
  for (let y = 2; y < h - 2; y++) for (let x = 2; x < w - 2; x++) {
    const i = y * w + x;
    const gx = -b[i - w - 1] - 2 * b[i - 1] - b[i + w - 1] + b[i - w + 1] + 2 * b[i + 1] + b[i + w + 1];
    const gy = -b[i - w - 1] - 2 * b[i - w] - b[i - w + 1] + b[i + w - 1] + 2 * b[i + w] + b[i + w + 1];
    mag[i] = Math.hypot(gx, gy);
  }
  // keep the strongest ~9% of pixels, so a plain and a busy photo both give a readable drawing
  const sorted = Float32Array.from(mag).sort();
  const cut = Math.max(25, sorted[Math.floor(sorted.length * 0.91)]);
  const lines = document.createElement("canvas");
  lines.width = w; lines.height = h;
  const lctx = lines.getContext("2d")!;
  const out = lctx.createImageData(w, h);
  for (let i = 0; i < w * h; i++) {
    if (mag[i] >= cut) { out.data[i * 4] = out.data[i * 4 + 1] = out.data[i * 4 + 2] = 255; out.data[i * 4 + 3] = 255; }
  }
  lctx.putImageData(out, 0, 0);
  const fin = document.createElement("canvas");
  fin.width = w; fin.height = h;
  const fctx = fin.getContext("2d")!;
  fctx.shadowColor = "rgba(0,0,0,0.95)"; fctx.shadowBlur = 4;
  fctx.drawImage(lines, 0, 0);
  fctx.drawImage(lines, 1, 0); fctx.drawImage(lines, 0, 1); // thicken
  return fin.toDataURL("image/png");
}

export default function Camera({ title, ghostUrl, onCapture, onCancel }: Props) {
  const video = useRef<HTMLVideoElement>(null);
  const fix = useRef<GeolocationPosition | null>(null);
  const [gpsAccuracy, setGpsAccuracy] = useState<number | null>(null);
  const [camError, setCamError] = useState<string | null>(null);
  const [ghostOpacity, setGhostOpacity] = useState(0.85);
  const [ghostOn, setGhostOn] = useState(true);
  const [warn, setWarn] = useState<string | null>(null);
  // The first photo can fail to load (server asleep, photo gone, bad address). Say so on screen instead of showing a broken icon.
  const [ghostTry, setGhostTry] = useState(0);
  const [ghostBroken, setGhostBroken] = useState(false);
  const ghostSrc = ghostUrl ? `${ghostUrl}${ghostUrl.includes("?") ? "&" : "?"}t=${ghostTry}` : null;
  // "lines" = edge drawing of the first photo (default, easiest to line up); "photo" = the faded photo itself.
  const [ghostMode, setGhostMode] = useState<"lines" | "photo">("lines");
  const [edgeUrl, setEdgeUrl] = useState<string | null>(null);
  const [ghostReady, setGhostReady] = useState(false);

  useEffect(() => {
    if (!ghostSrc) return;
    let dead = false;
    setEdgeUrl(null); setGhostReady(false);
    const usePhoto = () => { setGhostMode("photo"); setGhostOpacity(0.4); setGhostReady(true); };
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      if (dead) return;
      try { setEdgeUrl(edgeOutline(img)); setGhostMode("lines"); setGhostOpacity(0.85); setGhostReady(true); }
      catch { usePhoto(); }
    };
    img.onerror = () => { // the host sends no CORS headers: the plain photo still works, only the line drawing is lost
      const plain = new Image();
      plain.onload = () => { if (!dead) usePhoto(); };
      plain.onerror = () => { if (!dead) setGhostBroken(true); };
      plain.src = ghostSrc;
    };
    img.src = ghostSrc;
    return () => { dead = true; };
  }, [ghostSrc]);

  useEffect(() => {
    let stream: MediaStream | undefined;
    navigator.mediaDevices
      ?.getUserMedia({ video: { facingMode: { ideal: "environment" }, width: { ideal: 1920 } }, audio: false })
      .then((s) => {
        stream = s;
        if (video.current) video.current.srcObject = s;
        // Lock zoom at 1x where the phone allows it, so photos taken on different days frame the spot the same way.
        const track = s.getVideoTracks()[0];
        if (track && "zoom" in (track.getCapabilities?.() ?? {})) track.applyConstraints({ advanced: [{ zoom: 1 } as MediaTrackConstraintSet] }).catch(() => {});
      })
      .catch(() => setCamError("Camera is blocked. Allow camera access in your browser settings, then reopen this screen."));
    const watch = navigator.geolocation.watchPosition(
      (p) => {
        fix.current = p;
        setGpsAccuracy(Math.round(p.coords.accuracy));
      },
      () => setGpsAccuracy(null),
      { enableHighAccuracy: true, maximumAge: 2000 }
    );
    return () => {
      stream?.getTracks().forEach((t) => t.stop());
      navigator.geolocation.clearWatch(watch);
    };
  }, []);

  // Over 100 m the phone only has an approximate fix (cell tower or wifi). The ward and the spot merge would be wrong.
  const vague = gpsAccuracy !== null && gpsAccuracy > 100;
  const ready = gpsAccuracy !== null && !vague && !camError;

  function shoot() {
    const v = video.current, pos = fix.current;
    if (!v || !pos || !v.videoWidth) return;
    const scale = Math.min(1, 1600 / Math.max(v.videoWidth, v.videoHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(v.videoWidth * scale);
    canvas.height = Math.round(v.videoHeight * scale);
    canvas.getContext("2d")!.drawImage(v, 0, 0, canvas.width, canvas.height);
    if (isDark(v)) { setWarn("The photo is too dark to judge. Move to better light and try again."); return; }
    setWarn(null);
    canvas.toBlob(
      (blob) =>
        blob &&
        onCapture({
          blob,
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracy: pos.coords.accuracy,
          capturedAt: new Date().toISOString(),
        }),
      "image/jpeg",
      0.85
    );
  }

  return (
    <div className="camera">
      <video ref={video} autoPlay playsInline muted />
      {ghostSrc && ghostOn && !ghostBroken && ghostReady && (
        <img className="ghost" src={ghostMode === "lines" && edgeUrl ? edgeUrl : ghostSrc} alt="" style={{ opacity: ghostOpacity }}
          onError={() => setGhostBroken(true)} />
      )}
      <div className="camera-top">
        <button className="chip" onClick={onCancel}>Back</button>
        <strong>{title}</strong>
        <span role="status" className={`chip ${gpsAccuracy !== null && gpsAccuracy <= 20 ? "ok" : "warn"}`}>
          {gpsAccuracy === null ? "Finding location" : vague ? `Location ±${gpsAccuracy} m` : `Location locked ±${gpsAccuracy} m`}
        </span>
      </div>
      {camError && <p className="camera-error">{camError}</p>}
      {vague && <p className="camera-error">Your phone only has an approximate location. Turn on precise location in settings, then wait a few seconds.</p>}
      {warn && <p className="camera-error" role="alert">{warn}</p>}
      <div className="camera-bottom">
        <p className="hint">
          {ghostUrl && ghostBroken
            ? "The first photo could not be loaded. You can still take the photo from the same spot."
            : ghostUrl
            ? "Line up the faint outline with the same spot, then take the photo."
            : "Stand 3 to 4 metres from the spot, stay still and don't zoom. Keep the whole pile in view."}
        </p>
        {ghostUrl && ghostBroken && (
          <div className="ghost-controls">
            <button className="chip" onClick={() => { setGhostBroken(false); setGhostTry((n) => n + 1); }}>Try loading it again</button>
            <small className="ghost-url">{ghostUrl}</small>
          </div>
        )}
        {ghostUrl && !ghostBroken && (
          <div className="ghost-controls">
            <label>
              Outline
              <input type="range" min={0.2} max={1} step={0.05} value={ghostOpacity}
                onChange={(e) => setGhostOpacity(Number(e.target.value))} />
            </label>
            {edgeUrl && (
              <button className="chip" onClick={() => { const m = ghostMode === "lines" ? "photo" : "lines"; setGhostMode(m); setGhostOpacity(m === "lines" ? 0.85 : 0.4); }}>
                {ghostMode === "lines" ? "Show photo" : "Show lines"}
              </button>
            )}
            <button className="chip" onClick={() => setGhostOn((g) => !g)}>{ghostOn ? "Hide outline" : "Show outline"}</button>
          </div>
        )}
        <button className="shutter" disabled={!ready} onClick={shoot} aria-label="Take photo" />
      </div>
    </div>
  );
}
