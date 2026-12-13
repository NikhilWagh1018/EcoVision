"""Weekly contribution report: who did what, from GitHub's own records.

Run in CI by .github/workflows/weekly-report.yml. Works locally too:
    python .github/scripts/contribution_report.py --out report.md
Env: GITHUB_REPOSITORY (owner/name), GITHUB_TOKEN (optional locally, 60 calls/h without),
     REPORT_DAYS (default 7), REPORT_END (ISO time, default now; for testing).
Standard library only.
"""
import argparse
import datetime as dt
import json
import os
import urllib.parse
import urllib.request
from collections import defaultdict

REPO = os.environ.get("GITHUB_REPOSITORY", "NikhilWagh1018/EcoVision")
TOKEN = os.environ.get("GITHUB_TOKEN")
DAYS = int(os.environ.get("REPORT_DAYS", "7"))
API = "https://api.github.com"
# Accounts left out of the tables (comma-separated, case-insensitive). "claude" appears as a
# contributor through Co-authored-by trailers but is not a teammate.
IGNORE = {x.strip().lower() for x in os.environ.get("REPORT_IGNORE", "claude").split(",") if x.strip()}


def parse(ts):
    return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")) if ts else None


END = parse(os.environ["REPORT_END"]) if os.environ.get("REPORT_END") else dt.datetime.now(dt.timezone.utc)
START = END - dt.timedelta(days=DAYS)


def get(path, **params):
    url = f"{API}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ecovision-report"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return json.load(r)


def paged(path, max_pages=10, **params):
    out = []
    for page in range(1, max_pages + 1):
        chunk = get(path, per_page=100, page=page, **params)
        out += chunk
        if len(chunk) < 100:
            break
    return out


def is_bot(user):
    return (not user or user.get("type") == "Bot" or user["login"].endswith("[bot]")
            or user["login"].lower() in IGNORE)


def in_window(ts):
    t = parse(ts)
    return t is not None and START <= t <= END


def main(out_path):
    week = defaultdict(lambda: defaultdict(int))   # login -> metric -> count (this period)
    total = defaultdict(lambda: defaultdict(int))  # login -> metric -> count (all time)
    unlinked = defaultdict(int)                    # commit author names with no GitHub account

    prs = paged("/pulls", state="all", sort="created", direction="desc")
    for pr in prs:
        if is_bot(pr["user"]):
            continue
        who = pr["user"]["login"]
        total[who]["PRs opened"] += 1
        if pr["merged_at"]:
            total[who]["PRs merged"] += 1
        if in_window(pr["created_at"]):
            week[who]["PRs opened"] += 1
        if in_window(pr["merged_at"]):
            week[who]["PRs merged"] += 1

    # Reviews given this period (only PRs touched recently, to save API calls)
    for pr in prs:
        if not (parse(pr["updated_at"]) and parse(pr["updated_at"]) >= START):
            continue
        for rv in get(f"/pulls/{pr['number']}/reviews", per_page=100):
            if is_bot(rv.get("user")) or rv["user"]["login"] == pr["user"]["login"]:
                continue
            if in_window(rv.get("submitted_at")):
                week[rv["user"]["login"]]["Reviews given"] += 1

    # Issues (the issues endpoint also returns PRs; skip those)
    for it in paged("/issues", state="all", since=START.strftime("%Y-%m-%dT%H:%M:%SZ")):
        if "pull_request" in it:
            continue
        if not is_bot(it["user"]) and in_window(it["created_at"]):
            week[it["user"]["login"]]["Issues opened"] += 1
        if it["state"] == "closed" and in_window(it["closed_at"]):
            for a in it.get("assignees", []):
                week[a["login"]]["Issues closed"] += 1

    # Commits on the default branch
    for c in paged("/commits", since=START.strftime("%Y-%m-%dT%H:%M:%SZ"),
                   until=END.strftime("%Y-%m-%dT%H:%M:%SZ")):
        if c["author"] and not is_bot(c["author"]):
            week[c["author"]["login"]]["Commits"] += 1
        elif not c["author"]:
            unlinked[c["commit"]["author"]["name"]] += 1
    for c in get("/contributors", per_page=100):
        if not is_bot(c):
            total[c["login"]]["Commits"] = c["contributions"]

    open_prs = [p for p in prs if p["state"] == "open"]

    cols = ["PRs opened", "PRs merged", "Reviews given", "Issues opened", "Issues closed", "Commits"]
    people = sorted(set(week) | set(total), key=str.lower)
    fmt = "%Y-%m-%d"
    lines = [f"## Contribution report: {START.strftime(fmt)} to {END.strftime(fmt)}", "",
             f"### This period ({DAYS} days)", "",
             "| Teammate | " + " | ".join(cols) + " |", "|---|" + "---:|" * len(cols)]
    for p in people:
        lines.append(f"| @{p} | " + " | ".join(str(week[p][c]) for c in cols) + " |")
    lines += ["", "### All time", "", "| Teammate | PRs opened | PRs merged | Commits on main |", "|---|---:|---:|---:|"]
    for p in people:
        t = total[p]
        lines.append(f"| @{p} | {t['PRs opened']} | {t['PRs merged']} | {t['Commits']} |")

    lines += ["", f"### Open pull requests ({len(open_prs)})", ""]
    if open_prs:
        lines += ["| PR | Author | Open for |", "|---|---|---:|"]
        for p in open_prs:
            age = (END - parse(p["created_at"])).days
            lines.append(f"| #{p['number']} {p['title']} | @{p['user']['login']} | {age} d |")
    else:
        lines.append("None.")

    if unlinked:
        names = ", ".join(f"{n} ({k})" for n, k in unlinked.items())
        lines += ["", "### Warning: commits not linked to a GitHub account", "",
                  f"These authors will not be credited in any table above: {names}. "
                  "Fix: `git config --global user.email` must be an email verified on that person's GitHub account "
                  "(or their `...@users.noreply.github.com` address)."]
    lines += ["", "_Counts come from GitHub's records: PRs by author, reviews by reviewer, issues closed by assignee, "
              "commits on the default branch. They show activity, not quality or effort._"]

    text = "\n".join(lines) + "\n"
    if out_path:
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="")
    main(ap.parse_args().out)
