export interface Rep { name: string; role: "MP" | "MLA" | "corporator"; constituency: string }
export interface PublicSpot {
  id: number; lat: number; lon: number; status: "open" | "cleaned" | "disputed";
  first_reported_at: string; ward: string | null; severity: string | null; representatives: Rep[];
  seen_count?: number; not_garbage_count?: number; waste_tags?: string[] | null;
}
export interface Stats { open_spots: number; cleaned_spots: number; total_spots: number; verified_cleanups: number }
export interface SpotPhoto { id: number; kind: "before" | "after"; photo_url: string; captured_at: string }
export interface WardCount { id: number; name: string; open_spots: number; cleaned_spots: number }

// Empty in local dev (Vite proxies /api). Set VITE_API_URL to the deployed API address in production.
export const API: string = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

const get = async <T,>(url: string): Promise<T> => {
  const r = await fetch(`${API}${url}`);
  if (!r.ok) throw new Error(String(r.status));
  return r.json() as Promise<T>;
};
// Link people share. Served by the API so WhatsApp and X can show the photo; it then opens the map on that spot.
export const shareUrl = (id: number) => API ? `${API}/share/${id}` : `${location.origin}${location.pathname}#/spot/${id}`;
export const fetchSpots = () => get<PublicSpot[]>("/api/v1/public/spots");
export const fetchStats = () => get<Stats>("/api/v1/public/stats");
export const fetchWards = () => get<WardCount[]>("/api/v1/public/wards");
export const fetchPhotos = (id: number) =>
  get<{ reports: SpotPhoto[] }>(`/api/v1/spots/${id}`).then((d) => d.reports.map((r) => ({ ...r, photo_url: /^https?:\/\//.test(r.photo_url) ? r.photo_url : `${API}${r.photo_url}` })));

// "I saw this too" / "Not garbage?": one vote per device. The browser makes a random id for itself and
// keeps it; the server stores only a hash of it, so no account, phone number or name is involved.
let memoryId = "";
export const deviceId = () => {
  try {
    let d = localStorage.getItem("ev.device");
    if (!d) { d = crypto.randomUUID().replace(/-/g, ""); localStorage.setItem("ev.device", d); }
    return d;
  } catch {
    return memoryId || (memoryId = crypto.randomUUID().replace(/-/g, ""));
  }
};
export interface SignalResult { seen_count: number; not_garbage_count: number; disputed: boolean }
export type NotGarbageReason = "not_waste" | "already_cleaned" | "wrong_place" | "other";
export const REASONS: [NotGarbageReason, string][] = [
  ["not_waste", "It is not waste"], ["already_cleaned", "Already cleaned"], ["wrong_place", "Wrong place on the map"], ["other", "Something else"],
];
export const sendSignal = async (id: number, kind: "seen" | "not-garbage", reason?: NotGarbageReason): Promise<SignalResult> => {
  const r = await fetch(`${API}/api/v1/public/spots/${id}/${kind}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ device: deviceId(), ...(reason ? { reason } : {}) }),
  });
  if (!r.ok) throw new Error(String(r.status));
  return r.json() as Promise<SignalResult>;
};
const KEY = "ev.signals";
export const signalsDone = (): string[] => { try { return JSON.parse(localStorage.getItem(KEY) ?? "[]"); } catch { return []; } };
export const rememberSignal = (k: string) => { try { localStorage.setItem(KEY, JSON.stringify([...new Set([...signalsDone(), k])])); } catch { /* private window */ } };

export interface Analytics {
  totals: { total: number; open: number; cleared: number; avg_days_open: string | null; avg_days_to_clear: string | null; oldest_open_days: number | null };
  period_compare: { new_30: number; new_prev_30: number; cleared_30: number; cleared_prev_30: number };
  weekly: { week: string; reported: number; cleared: number }[];
  ageing: { under_week: number; one_to_four_weeks: number; one_to_three_months: number; over_three_months: number };
  worst_wards: { id: number; name: string; open: number; cleared: number; avg_days_open: string | null }[];
  cleanest_wards: { id: number; name: string; open: number; cleared: number; cleared_pct: string | null }[];
  stale_backlog: { id: number; ward: string | null; days_open: number }[];
  repeat_hotspots: { id: number; ward: string | null; times_reported: number; days_since_first: number }[];
  fastest_fixes: { id: number; ward: string | null; days_to_clear: string }[];
  types: { waste_type: { key: string; n: number }[]; complaint_type: { key: string; n: number }[] };
  city_streak_days: number;
  daily: { day: string; filed: number; cleared: number; open: number }[];
  latest_report_at: string | null;
}
export const fetchAnalytics = () => get<Analytics>("/api/v1/public/analytics");
export const exportUrl = (name: "wards" | "spots") => `${API}/api/v1/public/export/${name}.csv`;

// ---- Moderator console. The token is the MODERATOR_TOKEN secret set on the API; it is kept for this tab only.
export interface ModCleanup { id: number; spot_id: number; created_at: string; ward: string | null; before_url: string; after_url: string;
  gps_ok: boolean; time_ok: boolean; hash_ok: boolean; orb_ok: boolean; distance_m: number | null; orb_inliers: number | null }
export interface ModDisputed { id: number; ward: string | null; first_reported_at: string; not_garbage_count: number; reasons: NotGarbageReason[]; photo_url: string | null }
export interface ModQueue { cleanups: ModCleanup[]; disputed: ModDisputed[] }
export const modFetch = async <T,>(token: string, path: string, body?: unknown): Promise<T> => {
  const r = await fetch(`${API}/api/v1/mod${path}`, {
    method: body ? "POST" : "GET",
    headers: { Authorization: `Bearer ${token}`, ...(body ? { "Content-Type": "application/json" } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(String(r.status));
  return r.json() as Promise<T>;
};
