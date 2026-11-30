# CLAUDE.md

## Purpose

Take-home assignment: **PokéLeague**, an app for a Pokémon battle league using PokeAPI data. Full brief: `(AZ) Take Home Assignment.pdf`.

- **Pokédex / discovery**: browse and search Pokémon by name and by attributes ("a Pokémon like this one, but…"), with a page per Pokémon linking to related ones. Mobile-first for casual fans.
- **Team building**: manual builder, plus a recommender that finds a strong team for the current season's rules. Battle simulation that explains why a team won or lost.
- **Running it**: `docker compose up` from a fresh clone, no other setup.

Hard constraints:
- League rules (bans, tier caps, etc.) are **configuration, not code**. An unseen Season 2 ruleset must yield a legal team within 2 min on 2 vCPU / 4 GB.
- The builder exports `season1-team.json` in the format given in the brief.
- Cache PokeAPI responses. Never call PokeAPI on every request.
- Scope is 12–16 hours. Prefer small, explainable decisions, and note cuts and assumptions for the README.

## Development: TDD

This repo uses test-driven development. For every feature or bug fix:

1. **Red**: write a failing test that describes the behaviour.
2. **Green**: write the minimum code that makes it pass.
3. **Refactor**: clean up while the tests stay green.

Never write production code without a failing test first. Run the full test suite before committing. Keep commits small and readable, since commit history is assessed.
