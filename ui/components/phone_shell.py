"""The phone-sized app shell: status bar, bottom tab bar and the CSS that frames them.

On desktop the app is drawn inside a smartphone-sized frame, so every screen is
designed at phone size. On a real phone the frame is dropped and the app fills
the screen. All of the visual work lives in ``phone_shell.css``; this module only
renders the pieces the stylesheet hooks into (via ``st.container`` keys).
"""

from pathlib import Path

import streamlit as st

_STYLESHEET = Path(__file__).with_name("phone_shell.css")

_STATUS_BAR = """
<div class="phone-statusbar">
  <span class="phone-time">9:41</span>
  <span class="phone-island"></span>
  <span class="phone-icons">
    <span class="phone-icon">signal_cellular_alt</span>
    <span class="phone-icon">wifi</span>
    <span class="phone-icon">battery_full</span>
  </span>
</div>
"""


def render_phone_shell(pages: list[st.Page], current: st.Page) -> None:
    """Frame the app as a phone and render one bottom tab per page.

    The tab for ``current`` gets the ``phone-tab-active`` key so the stylesheet
    can highlight it.
    """
    st.html(f"<style>{_STYLESHEET.read_text()}</style>")

    with st.container(key="phone-statusbar"):
        st.html(_STATUS_BAR)

    with st.container(key="phone-tabbar"):
        for index, (column, page) in enumerate(zip(st.columns(len(pages)), pages)):
            is_active = page.url_path == current.url_path
            with column.container(key="phone-tab-active" if is_active else f"phone-tab-{index}"):
                st.page_link(page)
