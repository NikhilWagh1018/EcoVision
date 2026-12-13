import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
if not (ROOT / "ml/labels.yaml").exists():  # e.g. inside the API Docker image
    pytest.skip("ml/ not present", allow_module_level=True)
sys.path.insert(0, str(ROOT / "ml/tools"))
from validate_registry import validate  # noqa: E402


def test_registry_matches_label_schema():
    assert validate(ROOT) == []
