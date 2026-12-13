"""Check api/weights/registry.yaml against ml/labels.yaml. Run: python ml/tools/validate_registry.py"""
import re
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[2]
STATUSES = {"planned", "trained", "active"}
KINDS = {"scalar", "multilabel", "classification"}
REQUIRED = ["name", "task", "version", "file", "status", "owner", "source", "input", "output", "model_card"]


def validate(root: Path = ROOT) -> list[str]:
    errors: list[str] = []
    labels = yaml.safe_load((root / "ml/labels.yaml").read_text())
    reg = yaml.safe_load((root / "api/weights/registry.yaml").read_text())
    names = [m.get("name") for m in reg.get("models", [])]
    if len(names) != len(set(names)):
        errors.append("duplicate model names in registry")
    for m in reg.get("models", []):
        n = m.get("name", "?")
        for k in REQUIRED:
            if k not in m:
                errors.append(f"{n}: missing '{k}'")
        if m.get("status") not in STATUSES:
            errors.append(f"{n}: status must be one of {sorted(STATUSES)}")
        out = m.get("output", {})
        if out.get("kind") not in KINDS:
            errors.append(f"{n}: output.kind must be one of {sorted(KINDS)}")
        kind = out.get("kind")
        allowed = labels["tags"] if kind == "multilabel" else labels["severity"] if kind == "classification" else None
        if allowed is not None:
            bad = [x for x in m.get("labels", []) if x not in allowed]
            if bad or not m.get("labels"):
                errors.append(f"{n}: labels {bad or '(none)'} not valid for this output; allowed: {allowed}")
        if kind == "classification" and m.get("labels") != labels["severity"]:
            errors.append(f"{n}: classification labels must equal severity list in the same order")
        if m.get("status") in ("trained", "active"):
            # The weights are not in git, so record their checksum instead of looking for the file.
            if not re.fullmatch(r"[0-9a-f]{64}", str(m.get("sha256", ""))):
                errors.append(f"{n}: {m['status']} models need the sha256 of their .onnx file")
            if not (root / m.get("model_card", "")).is_file():
                errors.append(f"{n}: {m['status']} models need a model card at {m.get('model_card')}")
    return errors


if __name__ == "__main__":
    errs = validate()
    for e in errs:
        print("ERROR:", e)
    print("registry OK" if not errs else f"{len(errs)} problem(s)")
    sys.exit(1 if errs else 0)
