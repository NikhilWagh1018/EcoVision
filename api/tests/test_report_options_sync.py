"""The phone form keeps its own copy of the answer lists (it must work offline). This fails if the copies drift apart."""
import re
from pathlib import Path

from app.services import report_rules as rules

SRC = Path(__file__).resolve().parents[2] / "web/public-site/src/field/options.ts"


def keys(name: str) -> set[str]:
    block = re.search(rf"export const {name}: Choice\[\] = \[(.*?)\n\];", SRC.read_text(), re.S).group(1)
    return set(re.findall(r'key: "([^"]+)"', block))


def test_form_lists_match_the_api():
    assert keys("SEVERITY") == set(rules.SEVERITY_USER)
    assert keys("WASTE") == set(rules.WASTE_TYPES)
    assert keys("COMPLAINT") == set(rules.COMPLAINT_TYPES)
