"""Model inference with ONNX Runtime, driven by weights/registry.yaml.

Both models are optional. A missing or broken model never blocks a report: its fields stay empty.
Predictions are suggestions, so needs_review is always True until the models are validated.
"""
import logging
import os
import threading
from dataclasses import dataclass, field

import cv2
import numpy as np
import yaml
from PIL import Image, ImageOps

from ..config import settings

log = logging.getLogger("inference")

SEVERITY = ["clean", "moderate", "severe"]
TAGS = ["bagged", "loose", "mixed", "burnt", "construction_debris", "near_drain"]
MAX_SIDE = 1600  # photos are shrunk to this before measuring, as in the training demo


@dataclass
class Prediction:
    model_version: str
    severity: str | None = None
    confidence: float | None = None
    tags: list[str] = field(default_factory=list)
    coverage_pct: float | None = None
    needs_review: bool = True


_sessions: dict = {}
_lock = threading.Lock()  # one inference at a time keeps memory bounded on small servers


def _models() -> dict:
    """Registry entries that are trained and whose file is actually present."""
    try:
        with open(os.path.join(settings.model_dir, "registry.yaml"), encoding="utf-8") as f:
            entries = yaml.safe_load(f)["models"]
    except FileNotFoundError:
        return {}
    return {m["name"]: m for m in entries
            if m["status"] in ("trained", "active")
            and os.path.exists(os.path.join(settings.model_dir, m["file"]))}


def _session(file: str):
    path = os.path.join(settings.model_dir, file)
    if path not in _sessions:
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.enable_cpu_mem_arena = False  # give memory back after each photo
        _sessions[path] = ort.InferenceSession(path, opts, providers=["CPUExecutionProvider"])
    return _sessions[path]


def _run(spec: dict, x: np.ndarray) -> list[np.ndarray]:
    session = _session(spec["file"])
    return session.run(None, {session.get_inputs()[0].name: x})


def _coverage(img: Image.Image, spec: dict) -> float:
    """YOLOv8-seg: % of the photo covered by the union of all waste masks."""
    img = img.copy()
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    rgb = np.asarray(img)
    h, w = rgb.shape[:2]
    size = spec["input"]["size"][0]
    scale = min(size / h, size / w)
    nh, nw = round(h * scale), round(w * scale)
    top, left = round((size - nh) / 2 - 0.1), round((size - nw) / 2 - 0.1)
    canvas = np.full((size, size, 3), spec["input"]["pad_value"], np.uint8)
    canvas[top:top + nh, left:left + nw] = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
    x = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255.0

    boxes_out, protos = _run(spec, x)
    preds = boxes_out[0].T  # one row per candidate: cx, cy, w, h, score, 32 mask coefficients
    conf, iou = spec["output"]["confidence"], spec["output"]["iou"]
    preds = preds[preds[:, 4] > conf]
    if not len(preds):
        return 0.0
    boxes = preds[:, :4].copy()
    boxes[:, :2] -= boxes[:, 2:] / 2  # centre -> top-left corner
    keep = np.array(cv2.dnn.NMSBoxes(boxes.tolist(), preds[:, 4].tolist(), conf, iou)).reshape(-1)[:300]

    proto = protos[0]
    ph, pw = proto.shape[1:]
    flat = proto.reshape(proto.shape[0], -1)
    # the part of the mask grid that holds the photo, without the letterbox padding
    y0, y1 = round(top * ph / size), round((top + nh) * ph / size)
    x0, x1 = round(left * pw / size), round((left + nw) * pw / size)
    union = np.zeros((h, w), bool)
    for i in keep:
        mask = (preds[i, 5:] @ flat).reshape(ph, pw)[y0:y1, x0:x1]
        mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_LINEAR) > 0  # logit 0 = probability 0.5
        bx, by, bw, bh = boxes[i]
        left_px, right_px = (int(np.clip((v - left) / scale, 0, w)) for v in (bx, bx + bw))
        top_px, bottom_px = (int(np.clip((v - top) / scale, 0, h)) for v in (by, by + bh))
        union[top_px:bottom_px, left_px:right_px] |= mask[top_px:bottom_px, left_px:right_px]
    return round(100.0 * float(union.mean()), 1)


def _tags(img: Image.Image, spec: dict) -> tuple[list[str], float]:
    """Multi-label classifier: tags over the threshold, and the score of the weakest one."""
    cfg = spec["input"]
    padded = ImageOps.pad(img, tuple(cfg["size"]), method=Image.Resampling.BILINEAR, color=tuple(cfg["pad_color"]))
    x = np.asarray(padded, np.float32) / 255.0
    x = (x - np.array(cfg["mean"], np.float32)) / np.array(cfg["std"], np.float32)
    logits = _run(spec, x.transpose(2, 0, 1)[None])[0][0]
    scores = 1.0 / (1.0 + np.exp(-logits))
    found = [(label, float(s)) for label, s in zip(spec["labels"], scores) if s >= spec["output"]["threshold"]]
    return [label for label, _ in found], min((s for _, s in found), default=0.0)


def severity_from_coverage(coverage_pct: float | None) -> str | None:
    """Stand-in until a severity model exists. A photo with almost no detected waste stays unrated:
    someone reported it, so the model finding nothing is not proof that the spot is clean."""
    if coverage_pct is None or coverage_pct <= settings.clean_coverage_pct:
        return None
    return "severe" if coverage_pct >= settings.severe_coverage_pct else "moderate"


def predict(image_path: str) -> Prediction:
    models = _models()
    result = Prediction(model_version="none")
    if not {"coverage", "semantic"} & models.keys():
        return result
    used = []
    with _lock:
        try:
            with Image.open(image_path) as raw:
                img = ImageOps.exif_transpose(raw).convert("RGB")
        except Exception:
            log.exception("could not read %s", image_path)
            return result
        if "coverage" in models:
            try:
                result.coverage_pct = _coverage(img, models["coverage"])
                result.severity = severity_from_coverage(result.coverage_pct)
                used.append(f"coverage-{models['coverage']['version']}")
            except Exception:
                log.exception("coverage model failed")
        # The classifier has no "not waste" answer, so skip it when the other model sees no waste.
        nothing_seen = result.coverage_pct is not None and result.coverage_pct <= settings.clean_coverage_pct
        if "semantic" in models and not nothing_seen:
            try:
                result.tags, _ = _tags(img, models["semantic"])
                used.append(f"semantic-{models['semantic']['version']}")
            except Exception:
                log.exception("semantic model failed")
    result.model_version = "+".join(used) or "none"
    return result
