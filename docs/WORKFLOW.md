# How we work (and how contributions are tracked)

## The loop (same for everyone, including the lead)
1. **Issue first.** Pick or create an issue from a template (Task / Bug / Model experiment). Assign it to yourself.
2. **Branch** from `main`: `feat/…`, `fix/…`, `model/…`, `data/…`, `docs/…`.
3. **Open a PR** with `Closes #<issue>` in the description. Automation then:
   - assigns you as the PR owner,
   - adds area labels (from the files you touched) and a type label (from your branch prefix),
   - requests a review from the project lead (CODEOWNERS),
   - runs CI (`api-tests`, `registry`, `no-big-files`).
4. **If a check is red:** PR page -> Checks -> Details -> read the failing step -> fix -> push to the same branch. CI re-runs by itself.
5. **The project lead reviews and merges.** Merges are squashed, so each PR becomes one commit credited to its author.
6. Closing the issue moves its card to Done on the Project board.

## What runs automatically
| What | When | Result |
|---|---|---|
| CI | every PR and push to `main` | green/red checks on the PR |
| PR labels + assignee | PR opened/updated | who owns it, which area, which type |
| Label sync | `.github/labels.json` changes on `main` | labels match the file |
| Dependency PRs (Dependabot) | Mondays | up to 3 PRs per ecosystem, reviewed like any other PR |
| **Contribution report** | Mondays 09:00 IST | an issue assigned to the lead, one table row per teammate |

Run the report any time: Actions -> "Weekly contribution report" -> Run workflow.

## Reading the report
Counts: PRs opened/merged (by author), reviews given (by reviewer), issues opened, issues closed (by assignee), commits on `main`. These show **activity**, not quality or effort. Use them to see who is blocked or quiet, then ask, rather than to rank people.
For anything deeper: repo **Insights -> Contributors**, **Pulse**, and the Project board.

## Getting credited (important)
GitHub credits a commit to a person only if the commit email is verified on their account. Each teammate must run once:
```
git config --global user.name  "Your Name"
git config --global user.email "the-email-on-your-GitHub-account"
```
(or use the `<id>+<username>@users.noreply.github.com` address from GitHub -> Settings -> Emails). Commits with an unlinked email appear in the report's warning section instead of in your row.

## One-time settings the lead does in the GitHub UI
These cannot live in files:
- **Settings -> General -> Pull Requests:** allow **squash merging only**; enable **Automatically delete head branches**.
- **Settings -> Rules:** the `main` ruleset (PR required, code-owner review, status checks, restrict updates, admin bypass).
- **Projects -> New project (Board):** link it to this repo, then **Project settings -> Workflows**: turn on *Auto-add to project*, *Item closed -> Done*, *Pull request merged -> Done*.
- **Render / Cloudflare:** auto-deploy off, so merging never silently publishes.
