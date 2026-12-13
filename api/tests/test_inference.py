import numpy as np
import pytest
import yaml
from PIL import Image

from app.config import settings
from app.routers.spots import decide_verdict
from app.services import inference

COVERAGE = {"name": "coverage", "status": "trained", "version": "t", "file": "c.onnx",
            "input": {"size": [1024, 1024], "pad_value": 114},
            "output": {"confidence": 0.35, "iou": 0.7}}
SEMANTIC = {"name": "semantic", "status": "trained", "version": "t", "file": "s.onnx",
            "labels": ["bagged", "loose"], "output": {"threshold": 0.5},
            "input": {"size": [224, 224], "pad_color": [124, 116, 104],
                      "mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5]}}


@pytest.fixture
def fake_models(tmp_path, monkeypatch):
    """Registry plus stand-in model outputs, so no real weights are needed."""
    (tmp_path / "registry.yaml").write_text(yaml.safe_dump({"models": [COVERAGE, SEMANTIC]}))
    for f in ("c.onnx", "s.onnx"):
        (tmp_path / f).write_bytes(b"")
    Image.new("RGB", (800, 400), "gray").save(tmp_path / "photo.jpg")
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    state = {"score": 0.9}

    def run(spec, x):
        if spec["name"] == "semantic":
            return [np.array([[2.0, -2.0]], np.float32)]
        # one detection covering the left half of the photo (which sits at y 256..768 after letterboxing)
        boxes = np.zeros((1, 37, 1), np.float32)
        boxes[0, :6, 0] = [256, 512, 512, 512, state["score"], 1.0]
        protos = np.full((1, 32, 256, 256), 0.0, np.float32)
        protos[0, 0] = 5.0
        return [boxes, protos]

    monkeypatch.setattr(inference, "_run", run)
    return str(tmp_path / "photo.jpg"), state


def test_no_models_means_no_prediction(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "model_dir", str(tmp_path))
    assert inference.predict("missing.jpg").model_version == "none"


def test_coverage_severity_and_tags(fake_models):
    photo, _ = fake_models
    p = inference.predict(photo)
    assert p.coverage_pct == pytest.approx(50, abs=1)
    assert (p.severity, p.tags, p.needs_review) == ("severe", ["bagged"], True)
    assert p.model_version == "coverage-t+semantic-t"


def test_nothing_detected_stays_unrated_and_untagged(fake_models):
    photo, state = fake_models
    state["score"] = 0.1
    p = inference.predict(photo)
    assert (p.coverage_pct, p.severity, p.tags) == (0.0, None, [])


def test_broken_model_does_not_raise(fake_models, monkeypatch):
    photo, _ = fake_models
    monkeypatch.setattr(inference, "_run", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    assert inference.predict(photo).model_version == "none"


def test_cleanups_wait_for_a_person_unless_switched_on(monkeypatch):
    pred = inference.Prediction(model_version="x", coverage_pct=0.0)
    assert decide_verdict(True, pred, 40.0) == "pending_review"
    monkeypatch.setattr(settings, "model_auto_verdict", True)
    assert decide_verdict(True, pred, 40.0) == "clean"
