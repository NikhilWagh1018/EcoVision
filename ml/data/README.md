# Data

Images and labels are **not** stored in git (see `.gitignore`). Only `manifest.csv` is tracked.

`manifest.csv` has one row per image:

| column | meaning |
|---|---|
| `image_id` | unique, never reused (e.g. `phur_000123`) |
| `location_id` | physical spot; used for train/val/test splits |
| `split` | `train`, `val` or `test`, assigned per `location_id` |
| `source` | `field`, `app`, `public` |
| `captured_on` | YYYY-MM-DD |
| `severity` | from `ml/labels.yaml`, blank if unlabelled |
| `tags` | `;`-separated tags from `ml/labels.yaml` |
| `coverage_pct` | 0-100 if measured or mask-derived, else blank |
| `label_status` | `none`, `auto`, `reviewed` |
| `labelled_by` | handle, or `grounding-dino+sam` |

Real photos reach this table through the app: moderator corrections in the review queue (`predictions.corrected_severity`) are ready-made labels.
