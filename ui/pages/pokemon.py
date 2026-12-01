"""Pokémon page: casual information first, competitive details below the divider."""

import streamlit as st

from core.pokedex.pokemon import STAT_KEYS, STAT_LABELS, display_name, stats_at_level
from core.pokedex.profile import describe, legality, weak_to
from data.pokedex_store import load_learnset
from ui.components.results import tappable
from ui.components.scroll_top import scroll_to_top_on_change
from ui.state import POKEDEX_PAGE, open_pokemon, pokedex, search_session, team
from ui.theme import TYPE_TINT, bar_pct, esc, inject_css, type_chip

dex = pokedex()
season = dex.season
inject_css()

p = dex.get(st.query_params.get("name", ""))
if p is None:
    st.title("Pokémon not found")
    st.page_link(POKEDEX_PAGE, label="Back to the Pokédex", icon="🔎")
    st.stop()


@st.cache_data(show_spinner=False)
def learnset(name: str):
    return load_learnset(name)


def section(title: str) -> None:
    st.html(f'<h3 class="pl-h3">{esc(title)}</h3>')


# ---- Header -------------------------------------------------------------
with st.container(horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
    if st.button("‹ Results", type="tertiary"):
        st.switch_page(POKEDEX_PAGE)
    st.html(f'<p class="pl-muted">#{p.dex:04d}</p>', width="content")

tint = TYPE_TINT.get(p.types[0], "#F1F2F4")
artwork = (
    f'<img src="{esc(p.artwork_url)}" alt="Official artwork of {esc(p.display_name)}">'
    if p.artwork_url else ""
)
profile = describe(p, dex.settings)
st.html(
    f'<div class="pl-art" style="background:{tint}">{artwork}</div>'
    f'<h2 class="pl-name">{esc(p.display_name)}</h2>'
    f'<div class="pl-types">{"".join(type_chip(t) for t in p.types)}'
    f'<span class="pl-muted">{esc(p.genus)}</span></div>'
    f'<p class="pl-summary">{esc(profile.summary)}</p>'
)

# ---- At a glance --------------------------------------------------------
section("At a glance")
st.html("".join(
    f'<div class="pl-glance"><div><span class="pl-muted">{esc(g.label)}</span>'
    f'<b>{esc(g.word)}</b></div><div class="pl-bar"><i style="width:{bar_pct(g.value)}%"></i>'
    f"</div></div>"
    for g in profile.glance
))

# ---- Strong against / watch out for ------------------------------------
strong = dex.chart.strong_against(p.types)
weak = weak_to(p, dex.chart)
strong_html = "".join(type_chip(t, tinted=False) for t in strong) or "<p>No type advantage</p>"
weak_html = "".join(
    type_chip(t, tinted=False, suffix=" ×4" if m >= 4 else "") for t, m in weak
) or "<p>No weaknesses</p>"
own = " and ".join(t.capitalize() for t in p.types)
st.html(
    '<div class="pl-matchups">'
    f'<div class="pl-strong"><h4>Strong against</h4>{strong_html}</div>'
    f'<div class="pl-weak"><h4>Watch out for</h4>{weak_html}</div></div>'
    f'<p class="pl-muted pl-note">Strong against = types its {esc(own)} moves hit for double damage.</p>'
)

# ---- Similar Pokémon ----------------------------------------------------
section("Similar Pokémon")
with st.container(horizontal=True, gap="small", wrap=False):
    for other, score in dex.similar(p, n=3):
        card = (
            f'<div class="pl-card"><b>{esc(other.display_name)}</b>'
            f'<span class="pl-muted">{score}% similar</span></div>'
        )
        with st.container(width="stretch"):
            if tappable(other.name, card, f"Open {other.display_name}"):
                open_pokemon(other.name)
if st.button(f"Find Pokémon like {p.display_name}, but…", width="stretch"):
    search_session().start_like(p.name)
    st.switch_page(POKEDEX_PAGE)

# ---- Competitive details ------------------------------------------------
st.html('<div class="pl-divider"></div>')
st.html(
    '<h3 class="pl-h2">Competitive details</h3>'
    f'<p class="pl-muted">{esc(season.name)} rules: level {season.level}, '
    f"IVs {season.iv}, EVs {season.ev}, neutral nature</p>"
)

legal, legal_note = legality(p, season)
badge = "pl-legal" if legal else "pl-banned"
st.html(
    f'<div class="pl-box"><div><span class="pl-badge {badge}">'
    f'{"Legal" if legal else "Banned"} in {esc(season.name)}</span>'
    f" <b>BST {p.stats.bst}</b></div><p>{esc(legal_note)}</p></div>"
)

section("Base stats")
at_level = stats_at_level(p, level=season.level, iv=season.iv, ev=season.ev)
rows = "".join(
    f'<tr><td>{STAT_LABELS[k]}</td><td class="n"><b>{p.stats[k]}</b></td>'
    f'<td class="n pl-muted">{at_level[k]}</td>'
    f'<td><div class="pl-bar"><i style="width:{bar_pct(p.stats[k])}%"></i></div></td></tr>'
    for k in STAT_KEYS
)
st.html(
    '<table class="pl-stats"><thead><tr><th>Stat</th><th class="n">Base</th>'
    f'<th class="n">Lv {season.level}</th><th></th></tr></thead><tbody>{rows}'
    f'<tr class="total"><td>BST</td><td class="n"><b>{p.stats.bst}</b></td><td></td><td></td>'
    "</tr></tbody></table>"
)

section("Abilities")
st.html("".join(
    f'<div class="pl-ability"><b>{esc(display_name(a.name))}</b>'
    f'{" <span class=pl-muted>Hidden</span>" if a.hidden else ""}'
    f'<p class="pl-muted">{esc(a.effect)}</p></div>'
    for a in p.abilities
))

section("Damage taken")
taken = dex.chart.damage_taken(p.types)
MULTIPLIERS = [(4, "4× weak", "#9A3412"), (2, "2× weak", "#9A3412"), (0.5, "½ resist", "#23408E"),
               (0.25, "¼ resist", "#23408E"), (0, "Immune", "#23408E")]
st.html("".join(
    f'<div class="pl-taken"><b style="color:{color}">{label}</b>'
    f'<div>{"".join(type_chip(t) for t in taken[m])}</div></div>'
    for m, label, color in MULTIPLIERS if taken.get(m)
))

section("Moves")
moves = learnset(p.name)
query = st.text_input("Search moves", placeholder="Search moves by name or type",
                      label_visibility="collapsed")
q = query.strip().lower().replace(" ", "-")
shown = [m for m in moves if not q or q in m.name or q in m.type]
shown.sort(key=lambda m: (m.power is None, -(m.power or 0), m.name))
st.caption(
    f"{len(shown)} of {len(moves)} moves it can learn in any game. "
    "STAB = same-type attack bonus (1.5× damage)."
)
st.dataframe(
    [
        {
            "Move": display_name(m.name),
            "Type": m.type.capitalize(),
            "Power": m.power,
            "Acc.": m.accuracy,
            "STAB": "✓" if m.type in p.types and m.power else "",
            "Cat.": m.damage_class.capitalize(),
            "How": ", ".join(
                f"Lv {m.level}" if x == "level-up" and m.level else x.replace("-", " ")
                for x in m.methods
            ),
        }
        for m in shown
    ],
    hide_index=True,
    height=360,
    column_config={"Power": st.column_config.NumberColumn(width="small"),
                   "Acc.": st.column_config.NumberColumn(width="small"),
                   "STAB": st.column_config.TextColumn(width="small")},
)

# ---- Team ---------------------------------------------------------------
my_team = team()


def add_to_team() -> None:
    my_team.append(p.name)
    st.toast(f"{p.display_name} added to your team ({len(my_team)}/{season.team_size})")


if not legal:
    st.html(f'<p class="pl-ban-note">Banned Pokémon can’t be added to a {esc(season.name)} team.</p>')
elif p.name in my_team:
    st.button("Remove from my team", width="stretch", on_click=my_team.remove, args=(p.name,))
else:
    full = len(my_team) >= season.team_size
    st.button("Add to my team", type="primary", width="stretch", disabled=full,
              on_click=add_to_team)
    if full:
        st.caption(f"Your team is full ({season.team_size}/{season.team_size}).")

scroll_to_top_on_change(p.name)
