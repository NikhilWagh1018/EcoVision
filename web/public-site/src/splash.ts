const MIN_MS = 900; // show the splash for at least this long since the page started, so it never just flashes
let done = false;

/** Fade out and remove the splash that index.html paints before any script loads. Safe to call more than once. */
export function hideSplash() {
  if (done) return;
  done = true;
  const el = document.getElementById("splash");
  if (!el) return;
  window.setTimeout(() => {
    el.classList.add("out");
    window.setTimeout(() => el.remove(), 450);
  }, Math.max(0, MIN_MS - performance.now()));
}
