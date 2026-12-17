# ML

| Folder or file | What it is |
|---|---|
| `workspace/model1_coverage/` | Model 1: waste coverage (training, data tools, demo app) |
| `workspace/model2_semantic/` | Model 2: waste tags (demo apps, splits) |
| `tools/` | Export to ONNX and check the model registry |
| `data/` | Dataset manifest. Photos stay on Drive |
| `labels.yaml` | Label names used everywhere |

See `workspace/README.md` for the files you copy in by hand, and `CONTRIBUTING.md` for the workflow.
Check the registry with `python ml/tools/validate_registry.py`.
