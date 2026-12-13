# Contributing to EcoVision

Four people, one repo. These rules exist so nobody breaks production by accident.

## Ground rules
1. **Never push to `main`.** Work on a branch, open a pull request (PR), get one approval. Merging to `main` redeploys the live API.
2. **Branch names:** `feat/…` app features, `fix/…` bugs, `model/…` model training or export, `data/…` manifest or label-schema changes, `docs/…`.
3. **Small PRs.** One idea per PR. If the diff needs a walkthrough, split it.
4. **CI must be green** before merging (API tests + registry validation).
5. **Commit messages:** imperative and specific ("Add coverage ONNX export"), not "update" or "fix".

## Who owns what
Ownership is enforced by `.github/CODEOWNERS`: the owner must approve changes in their area.

| Area | Path | Owner |
|---|---|---|
| Models 1 and 2 | `ml/models/` | @pranavpeshkar7 |
| API, web, database, registry | `api/`, `web/`, `db/` | @NikhilWagh1018 |
| Data and labelling | `ml/data/` | _to be assigned_ |
| Docs and model cards | `docs/` | _to be assigned_ |

## The three contracts (change them only by PR)
1. **Label schema**: `ml/labels.yaml`. Every label string used anywhere comes from here.
2. **Model registry**: `api/weights/registry.yaml`. Declares each model's file, input size, normalisation, outputs and labels. The API reads it.
3. **Model card**: `docs/model_cards/<name>.md`. Required before a model can be `active`.

## Adding or updating a model
1. Train in `ml/models/<name>/` on a `model/<name>-<change>` branch.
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
