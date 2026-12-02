"""Layering rules that the code layout alone can't enforce."""

import re
from pathlib import Path

CORE = Path(__file__).resolve().parent.parent / "core"


def test_core_never_imports_streamlit():
    imports_streamlit = re.compile(r"^\s*(import|from)\s+streamlit\b", re.MULTILINE)

    offenders = [p.name for p in CORE.rglob("*.py") if imports_streamlit.search(p.read_text())]

    assert offenders == []
