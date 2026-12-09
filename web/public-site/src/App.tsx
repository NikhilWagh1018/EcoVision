import { useEffect, useState } from "react";
import MapPage from "./MapPage";
import Field from "./field/Field";
import { WardPage, WardsPage } from "./WardPages";
import AnalyticsPage from "./AnalyticsPage";
import ModeratorPage from "./ModeratorPage";
import Nav from "./Nav";
import "./shell.css";
import { KnowListPage, KnowPage } from "./KnowYourWard";
import "./field/field.css";
import { hideSplash } from "./splash";

// Hash routes (work on any static host, no rewrite rules needed):
//   #/            map (landing page)      #/spot/12   map focused on spot 12
//   #/report      report a spot           #/wards     ward leaderboard
//   #/field       field-worker list       #/ward/12   one ward
//   #/cleanup/12  record a cleanup for spot 12
//   #/insights    analytics and open data   #/moderate  moderator console (needs the secret token)
//   #/know        know your ward (41 prabhags)   #/know/12  one prabhag
const routeOf = () => location.hash.replace(/^#\/?/, "").split("?")[0];

export default function App() {
  const [route, setRoute] = useState(routeOf());
  const [flash, setFlash] = useState<string | null>(null);

  useEffect(() => {
    // The map hides the splash when its tiles are ready. Every other page is ready as soon as it mounts.
    if (!/^(spot\/\d+)?$/.test(routeOf())) hideSplash();
    const failsafe = window.setTimeout(hideSplash, 8000); // e.g. the map cannot start on this phone
    return () => window.clearTimeout(failsafe);
  }, []);

  useEffect(() => {
    const on = () => { setRoute(routeOf()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const goMap = (note?: string) => { setFlash(note ?? null); location.hash = "/"; };

  const shell = (page: JSX.Element) => <div className="shell"><Nav route={route} /><div className="shellmain">{page}</div></div>;

  if (route === "report") return <Field key="report" start="report" onExit={goMap} />;
  if (route === "field") return <Field key="field" start="spots" onExit={goMap} />;
  const cleanup = route.match(/^cleanup\/(\d+)$/);
  if (cleanup) {
    const id = Number(cleanup[1]);
    return <Field key={route} start="cleanup" spotId={id} onExit={(n) => { setFlash(n ?? null); location.hash = `/spot/${id}`; }} />;
  }
  if (route === "wards") return shell(<WardsPage />);
  if (route === "insights") return shell(<AnalyticsPage />);
  if (route === "moderate") return <ModeratorPage />;
  if (route === "know") return shell(<KnowListPage />);
  const know = route.match(/^know\/(\d+)$/);
  if (know) return shell(<KnowPage key={route} n={Number(know[1])} />);
  const ward = route.match(/^ward\/(\d+)$/);
  if (ward) return shell(<WardPage key={route} id={Number(ward[1])} />);
  const spot = route.match(/^spot\/(\d+)$/);
  return shell(<MapPage key={route} flash={flash} focusSpot={spot ? Number(spot[1]) : undefined} />);
}
