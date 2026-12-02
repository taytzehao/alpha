"""Shared look: colours, small HTML snippets and page CSS.

Every value that came from data goes through ``esc`` before it is put in HTML.
"""

from __future__ import annotations

from html import escape

import streamlit as st

TYPE_TINT = {
    "normal": "#EFEFE8", "fire": "#FDE7DA", "water": "#DDEBFC", "electric": "#FBF3CC",
    "grass": "#E0F3D8", "ice": "#DDF4F4", "fighting": "#F6DEDB", "poison": "#F0E0F4",
    "ground": "#F4EAD5", "flying": "#E6E6FB", "psychic": "#FCE0EA", "bug": "#EBF2D3",
    "rock": "#EEE9D9", "ghost": "#E6E1F2", "dragon": "#E2DEFB", "dark": "#E6E2DF",
    "steel": "#E6EAEE", "fairy": "#FBE4F0",
}


def esc(value: object) -> str:
    return escape(str(value), quote=True)


def type_chip(t: str, *, tinted: bool = True, suffix: str = "") -> str:
    bg = TYPE_TINT.get(t, "#F1F2F4") if tinted else "#F1F2F4"
    return f'<span class="chip" style="background:{bg}">{esc(t.capitalize())}{esc(suffix)}</span>'


def bar_pct(value: float, top: float = 150) -> int:
    return max(4, min(100, round(value / top * 100)))


CSS = """
<style>
/* Colours follow .streamlit/config.toml and switch with the system theme,
   like ui/components/phone_shell.css. */
:root {
  --pl-ink: #1F2328; --pl-muted: #5B616E; --pl-line: #D9DCE1; --pl-line-soft: #E6E8EC;
  --pl-soft: #F3F4F6; --pl-hover: #F7F8FA; --pl-track: #EEF0F3; --pl-accent: #E3350D;
  --pl-strong-bg: #EAF0FD; --pl-strong-ink: #23408E; --pl-weak-bg: #FDF0E6;
  --pl-weak-ink: #8A4510; --pl-danger: #A4281C;
}
@media (prefers-color-scheme: dark) {
  :root {
    --pl-ink: #ECEDEE; --pl-muted: #9CA3AF; --pl-line: #3A3D45; --pl-line-soft: #2C2F36;
    --pl-soft: #23252B; --pl-hover: #1E2025; --pl-track: #2C2F36; --pl-accent: #FF5A36;
    --pl-strong-bg: #1E2A45; --pl-strong-ink: #A9C1F5; --pl-weak-bg: #3A2A1C;
    --pl-weak-ink: #F3C08F; --pl-danger: #FF8A7A;
  }
}
h1 { font-size: 26px !important; font-weight: 600 !important; padding: 0 !important;
  letter-spacing: -0.01em; }
.pl-muted { color: var(--pl-muted); font-size: 12px; margin: 0; }
.chip { display: inline-block; font-size: 12px; padding: 1px 8px; border-radius: 999px;
  color: #15171C; background: #F1F2F4; margin: 0 4px 4px 0; white-space: nowrap; }
.pl-badge { font-size: 11px; font-weight: 500; padding: 1px 6px; border-radius: 4px; }
.pl-banned { background: #FDECEA; color: #A4281C; }
.pl-legal { background: #E7F4EA; color: #1E5B2A; }

/* The filter sheet opens at phone width, like the rest of the app. */
[data-testid="stDialog"] > div { width: min(390px, 100vw); }

/* Tappable rows and cards: an invisible Streamlit button stretched over the content. */
[class*="st-key-tap_"] { position: relative; }
[class*="st-key-tap_"] [class*="st-key-go_"] { position: absolute; inset: 0; z-index: 2; margin: 0; }
[class*="st-key-go_"] * { width: 100% !important; height: 100% !important; }
[class*="st-key-go_"] button { opacity: 0; }

.pl-row { display: flex; align-items: center; gap: 12px; min-height: 56px; padding: 8px 0;
  border-top: 1px solid var(--pl-line-soft); }
.st-key-results [class*="st-key-tap_"]:hover .pl-row { background: var(--pl-hover); }
.pl-row img { width: 48px; height: 48px; flex-shrink: 0; image-rendering: pixelated; }
.pl-row .who { flex: 1; min-width: 0; }
.pl-row .name { font-size: 15px; font-weight: 600; margin-right: 6px; }
.pl-row .right { flex-shrink: 0; font-size: 12px; color: var(--pl-muted); text-align: right; }
.pl-row .right::after { content: "›"; margin-left: 6px; font-size: 18px; color: var(--pl-muted); }

/* Pokémon page */
.pl-art { display: flex; align-items: center; justify-content: center; height: 200px;
  border-radius: 16px; }
.pl-art img { height: 180px; width: auto; }
.pl-name { margin: 14px 0 0; padding: 0; font-size: 30px; font-weight: 600; line-height: 1.15;
  letter-spacing: -0.01em; }
.pl-types { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.pl-types .chip { font-size: 12px; font-weight: 500; padding: 3px 12px; margin: 0; }
.pl-summary { margin: 12px 0 0; font-size: 16px; line-height: 1.5; }
.pl-h3 { margin: 12px 0 0; padding: 0; font-size: 16px; font-weight: 600; }
.pl-h2 { margin: 0; padding: 0; font-size: 21px; font-weight: 600; }
.pl-glance { margin-top: 10px; font-size: 13px; }
.pl-glance > div:first-child { display: flex; justify-content: space-between; gap: 8px; }
.pl-glance b { font-weight: 500; }
.pl-bar { height: 8px; margin-top: 4px; border-radius: 4px; background: var(--pl-track);
  overflow: hidden; }
.pl-bar i { display: block; height: 8px; border-radius: 4px; background: var(--pl-accent); }
.pl-matchups { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.pl-matchups > div { padding: 12px; border-radius: 12px; }
.pl-matchups h4 { margin: 0 0 8px; padding: 0; font-size: 13px; font-weight: 600; color: inherit; }
.pl-matchups .chip { background: #fff !important; }
.pl-matchups p { margin: 0; font-size: 12px; }
.pl-strong { background: var(--pl-strong-bg); color: var(--pl-strong-ink); }
.pl-weak { background: var(--pl-weak-bg); color: var(--pl-weak-ink); }
.pl-card { display: flex; flex-direction: column; gap: 2px; min-height: 64px; padding: 10px;
  border: 1px solid var(--pl-line); border-radius: 12px; box-sizing: border-box; }
.pl-card b { font-size: 14px; }
[class*="st-key-tap_"]:hover .pl-card { border-color: var(--pl-accent); }
/* Bleeds to the screen edges through the phone shell's side padding. */
.pl-divider { height: 8px; margin: 8px -20px 0; background: var(--pl-soft); }
@media (max-width: 480px) { .pl-divider { margin: 8px -16px 0; } }
.pl-box { padding: 12px; border: 1px solid var(--pl-line); border-radius: 12px; font-size: 13px; }
.pl-box p { margin: 6px 0 0; color: var(--pl-muted); font-size: 13px; }
.pl-note { margin-top: 8px; }
.pl-stats { width: 100%; border-collapse: collapse; font-size: 13px; }
.pl-stats th { font-size: 12px; font-weight: 400; color: var(--pl-muted); text-align: left;
  white-space: nowrap; }
.pl-stats td, .pl-stats th { padding: 4px 8px 4px 0; border: 0; }
.pl-stats .n { text-align: right; width: 44px; }
.pl-stats td:last-child { width: 100%; }
.pl-stats .total td { border-top: 1px solid var(--pl-line-soft); }
.pl-ability { margin-top: 8px; font-size: 14px; }
.pl-ability p { margin: 2px 0 0; }
.pl-taken { display: grid; grid-template-columns: 76px minmax(0, 1fr); gap: 8px;
  padding: 8px 0; border-top: 1px solid var(--pl-line-soft); font-size: 13px; }
.pl-taken .weak { color: var(--pl-weak-ink); }
.pl-taken .resist { color: var(--pl-strong-ink); }
.pl-ban-note { color: var(--pl-danger); font-size: 13px; }
</style>
"""


def inject_css() -> None:
    st.html(CSS)
