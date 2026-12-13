# Model card: semantic v0.1.0

- **Owner:** @pranavpeshkar7        - **Registry entry:** `api/weights/registry.yaml`
- **Weights:** GitHub Release `models-v0.1.0`
- **Source:** https://github.com/pranavpeshkar7/Model_2_Semantic_Waste_Classification (commit 32bac2f, epoch 13)

## What it does
Photo -> independent tags: bagged, loose, mixed, burnt, construction_debris (MobileNetV3-Small).

## Training data
200-image prototype: 140 train, 30 validation, 30 test (from the split files).

## Metrics (as noted in the source code)
| Metric | Value | Notes |
|---|---|---|
| Construction debris F1 | 0.353 | test set |
| Burnt | missed all 3 positive test examples | treat as not working |

## Known failure cases
No "not waste" answer: any photo can receive tags. The API skips it when the coverage model finds no waste.

## Not validated
Everything beyond the 30-photo test set.
