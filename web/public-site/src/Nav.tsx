import type { ReactNode } from "react";

// One navigation for every public page. It is a slim icon rail down the left on computers and tablets, and a tab bar
// along the bottom on phones. Report sits in the same place on both, so people find it without looking.
type Item = { id: string; href: string; label: string; icon: ReactNode; cta?: boolean };
const svg = (d: ReactNode) => (
  <svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{d}</svg>
);
const ITEMS: Item[] = [
  { id: "map", href: "#/", label: "Map", icon: svg(<><path d="M9 4 3 6.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5z" /><path d="M9 4v13.5M15 6.5V20" /></>) },
  { id: "know", href: "#/know", label: "Your ward", icon: svg(<><circle cx="9" cy="8" r="3.2" /><path d="M3 20c.5-3.6 3-5.5 6-5.5s5.5 1.9 6 5.5" /><path d="M16 5.2a3.2 3.2 0 0 1 0 5.6M18.5 14.8c1.5.8 2.4 2.5 2.7 5.2" /></>) },
  { id: "wards", href: "#/wards", label: "Wards", icon: svg(<><path d="M4 20V10M10 20V4M16 20v-7M21 20H3" /></>) },
  { id: "insights", href: "#/insights", label: "Insights", icon: svg(<><path d="M3 20h18" /><path d="m4 15 5-5 4 3 7-8" /></>) },
  { id: "report", href: "#/report", label: "Report", cta: true, icon: svg(<><path d="M4 8h3l1.6-2.5h6.8L17 8h3v11H4z" /><circle cx="12" cy="13.2" r="3.2" /></>) },
];

/** Which item a hash route belongs to. */
export const sectionOf = (route: string) =>
  route.startsWith("know") ? "know" : route.startsWith("ward") ? "wards" : route.startsWith("insights") ? "insights" : "map";

export default function Nav({ route }: { route: string }) {
  const on = sectionOf(route);
  return (
    <nav className="nav" aria-label="Main">
      <a className="nav-logo" href="#/" aria-label="EcoVision Pune home">E<b>V</b></a>
      <ul>
        {ITEMS.map((i) => (
          <li key={i.id} className={i.cta ? "cta" : undefined}>
            <a href={i.href} className={on === i.id ? "on" : undefined} aria-current={on === i.id ? "page" : undefined}>
              {i.icon}<span>{i.label}</span>
            </a>
          </li>
        ))}
      </ul>
    </nav>
  );
}
