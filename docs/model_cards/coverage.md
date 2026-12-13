# Model card: coverage v0.1.0

- **Owner:** @pranavpeshkar7        - **Registry entry:** `api/weights/registry.yaml`
- **Weights:** GitHub Release `models-v0.1.0`
- **Source:** https://github.com/pranavpeshkar7/Model_1_Waste_Coverage_Estimator (commit 18e9236, `best_stage4.pt`)

## What it does
Photo -> outlines of waste (YOLOv8s-seg, one class) -> % of the frame covered.

## Training data
Labels generated automatically with Grounding DINO + SAM. Image counts and split: to be filled in by the owner.

## Metrics (as reported in the source README)
| Metric | Value | Notes |
|---|---|---|
| Coverage mean absolute error | about 8 percentage points | against auto-generated labels, not hand-drawn ones |

## Known failure cases
- Narrow set of training scenes; unfamiliar ones (for example a flower field) can be outlined as waste.
- Leaves and branches are labelled inconsistently.
- Some masks have straight, box-like edges.

## Not validated
Not checked against hand-labelled Pune photos. Severity bands (5% and 30%) are untested guesses.
