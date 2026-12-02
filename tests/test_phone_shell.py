"""The phone shell's stylesheet keeps sheets (``st.dialog``) inside the phone.

AppTest does not lay pages out, so these read the stylesheet's rules: a sheet
is never taller than the phone screen, and its body scrolls inside it.
"""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "ui/components/phone_shell.css").read_text()
CSS = re.sub(r"/\*.*?\*/", "", CSS, flags=re.S)
PHONES = "@media (max-width: 480px)"
DESKTOP, PHONE = CSS[: CSS.index(PHONES)], CSS[CSS.index(PHONES):]

SHEET = '[data-testid="stDialog"] > div'
SHEET_BODY = '[data-testid="stDialog"] [role="dialog"] > div'


def rule(css: str, selector: str) -> dict[str, str]:
    """The declarations of the rule for ``selector`` in ``css``."""
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        if selector in (s.strip() for s in selectors.split(",")):
            pairs = (d.split(":", 1) for d in body.split(";") if ":" in d)
            return {k.strip(): v.strip() for k, v in pairs}
    raise AssertionError(f"no rule for {selector}")


def test_sheet_fits_inside_the_phone_screen_on_desktop():
    sheet = rule(DESKTOP, SHEET)

    assert sheet["width"] == "var(--phone-w)"
    assert "var(--screen-h)" in sheet["max-height"]
    assert sheet["margin"].endswith("var(--screen-y)")


def test_sheet_fits_the_viewport_on_phones():
    sheet = rule(PHONE, SHEET)

    assert sheet["width"] == "100%"
    assert "100dvh" in sheet["max-height"]


def test_sheet_body_scrolls_inside_the_sheet():
    body = rule(DESKTOP, SHEET_BODY)

    assert body["overflow-y"] == "auto"
    assert body["min-height"] == "0"


def test_rows_inside_a_sheet_do_not_scroll_on_their_own():
    # The filter sheet's stat rows are a few pixels taller than Streamlit's
    # no-wrap row, which then scrolls by itself and catches the wheel.
    row = rule(DESKTOP, '[data-testid="stDialog"] [data-testid="stHorizontalBlock"]')

    assert row["overflow"] == "visible"
