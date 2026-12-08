from pathlib import Path

import pytest

from pilot0.notion import PROPERTIES

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("doc", ["scribe/SKILL.md", "README.md"])
def test_skill_and_readme_list_every_schema_property(doc):
    text = (ROOT / doc).read_text()
    missing = [p for p in PROPERTIES if f"`{p}`" not in text]
    assert not missing, f"{doc} does not list: {missing}"


def test_properties_cover_the_row_mapping():
    from pilot0.notion import LIST_FIELDS, SELECT_FIELDS, TEXT_FIELDS

    for name in (*TEXT_FIELDS, *SELECT_FIELDS, *LIST_FIELDS, "Intake ID", "NEW key", "Observed at", "Nearest claims",
                 "Belief ID", "Truth state", "Read at", "Intake outcome", "Intake detail"):
        assert name in PROPERTIES
    assert len(PROPERTIES) == len(set(PROPERTIES))
