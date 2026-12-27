"""Every "Ask the Data" template must run from the committed parquet files alone."""

import pytest

from src.ask_data import TEMPLATES, answer_question


@pytest.mark.parametrize("template", TEMPLATES, ids=[t["id"] for t in TEMPLATES])
def test_template_returns_rows(template):
    matched, df = answer_question(template["title"])
    assert matched is not None
    assert len(df) > 0
