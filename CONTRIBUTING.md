# Contributing to EcoVision

Four people, one repo. These rules exist so nobody breaks production by accident.

## Roles
- **Project lead (@NikhilWagh1018):** reviews every PR, is the only person who merges to `main`, and decides what goes live.
- **Contributors (everyone else):** same workflow as the lead. Branch, build, open a PR, read the CI results, fix your own errors, respond to review comments. You never merge to `main`.

The day-to-day loop and contribution tracking are described in `docs/WORKFLOW.md`.

## Ground rules
1. **Never push to `main`.** Work on a branch and open a pull request (PR). Only the project lead merges.
2. **Branch names:** `feat/…` app features, `fix/…` bugs, `model/…` model training or export, `data/…` manifest or label-schema changes, `docs/…`.
3. **Small PRs.** One idea per PR. If the diff needs a walkthrough, split it.
4. **CI must be green** before merging (API tests + registry validation).
5. **Commit messages:** imperative and specific ("Add coverage ONNX export"), not "update" or "fix".

## Who is working on what
Not enforced by GitHub, tracked in the open so anyone can see it. Every task is an Issue with an assignee.

| Area | Path | Focus |
|---|---|---|
| Models 1 and 2 | `ml/workspace/` | @pranavpeshkar7 |
| Data and labelling | `ml/data/` | _to be assigned_ |
| Docs, model cards, testing | `docs/` | _to be assigned_ |
| API, web, database, registry | `api/`, `web/`, `db/` | @NikhilWagh1018 |

## When CI fails on your PR
1. Open your PR, scroll to **Checks**, click **Details** next to the red check.
2. Read the failing step; the error is usually in the last lines of the log.
3. Reproduce it locally (`cd api && python -m pytest -q`, `python ml/tools/validate_registry.py`), fix, commit and push to the same branch. CI re-runs by itself.
4. Still stuck after 30 minutes? Comment on the PR with the log lines and ask.

## The three contracts (change them only by PR)
1. **Label schema**: `ml/labels.yaml`. Every label string used anywhere comes from here.
2. **Model registry**: `api/weights/registry.yaml`. Declares each model's file, input size, normalisation, outputs and labels. The API reads it.
3. **Model card**: `docs/model_cards/<name>.md`. Required before a model can be `active`.

## Adding or updating a model
1. Train in `ml/workspace/<model>/` on a `model/<name>-<change>` branch.
2. Export to ONNX. Check the exported file reproduces the PyTorch output on 10 sample images.
3. Attach the `.onnx` to a **GitHub Release** tagged `<name>-vX.Y.Z`. Never commit weights.
4. Update the registry entry (version, file, status) and the model card (data version, metrics, failure cases).
5. Open a PR. CI validates the registry against the label schema.

## Data rules
- Images are never committed. Share them via the team Drive or a Hugging Face dataset.
- Every image gets a row in `ml/data/manifest.csv` (source, location_id, split, label status).
- **Split by `location_id`, never by random image.** Repeat photos of one spot look alike, so random splits leak and inflate accuracy.
- Strip faces and number plates before sharing images outside the team.

## Local setup
```
cd api && pip install -r requirements.txt && pytest
python ml/tools/validate_registry.py
```
Training needs PyTorch and lives outside `api/requirements.txt`; see `ml/README.md`.
