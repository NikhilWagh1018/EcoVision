"""Turn the training checkpoints into the ONNX files the API loads.

    pip install torch torchvision ultralytics onnx onnxslim
    python ml/tools/export_models.py --coverage best_stage4.pt --semantic ecovision_model2_best.pt

Only load checkpoints your own team trained: a .pt file can run code when it is opened.
ultralytics is AGPL-3.0; it is needed here and for training, not by the API.
"""
import argparse
import hashlib
import shutil
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "api/weights"


def export_coverage(checkpoint: str, version: str) -> Path:
    from ultralytics import YOLO
    built = YOLO(checkpoint).export(format="onnx", imgsz=1024, opset=17, simplify=True)
    return Path(shutil.move(built, OUT / f"coverage_v{version}.onnx"))


def export_semantic(checkpoint: str, version: str) -> Path:
    import torch
    from torch import nn
    from torchvision.models import mobilenet_v3_small
    ck = torch.load(checkpoint, map_location="cpu", weights_only=True)
    model = mobilenet_v3_small(weights=None)
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, len(ck["label_cols"]))
    model.load_state_dict(ck["model_state_dict"], strict=True)
    model.eval()
    out = OUT / f"semantic_v{version}.onnx"
    torch.onnx.export(model, torch.randn(1, 3, 224, 224), out, input_names=["image"],
                      output_names=["logits"], opset_version=17, dynamo=False)
    print("labels:", ck["label_cols"], "thresholds:", ck["thresholds"])
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--coverage")
    ap.add_argument("--semantic")
    ap.add_argument("--version", default="0.1.0")
    a = ap.parse_args()
    for path in [a.coverage and export_coverage(a.coverage, a.version),
                 a.semantic and export_semantic(a.semantic, a.version)]:
        if path:
            print(path.name, "sha256:", hashlib.sha256(path.read_bytes()).hexdigest())
