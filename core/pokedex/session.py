"""What the search screen remembers: committed tags plus the text in the box.

The search bar and the filter sheet both go through this, so they always
agree. It is plain Python, so every interaction can be tested without a UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from core.pokedex.filters import Filters, apply, clauses_of, remove
from core.pokedex.parser import Vocabulary, replace_tail


@dataclass
class SearchSession:
    filters: Filters = field(default_factory=Filters)  # committed tags and sort
    query: str = ""  # text in the search box, not yet turned into tags
    input_version: int = 0  # bumped whenever the app rewrites the box

    def _set_query(self, text: str) -> None:
        self.query = text
        self.input_version += 1

    def type(self, text: str) -> None:
        self.query = text

    def effective(self, vocab: Vocabulary) -> Filters:
        """Committed tags plus a live preview of what is typed."""
        parsed = vocab.parse(self.query)
        out = apply(self.filters, parsed.clauses)
        out.text = parsed.text
        return out

    def tags(self, vocab: Vocabulary) -> list[tuple[str, str]]:
        return [(c.id, vocab.label(c)) for c in clauses_of(self.filters)]

    def commit(self, vocab: Vocabulary, text: str) -> None:
        parsed = vocab.parse(text)
        self.filters = apply(self.filters, parsed.clauses)
        self._set_query(parsed.text)

    def remove(self, tag_id: str) -> None:
        self.filters = remove(self.filters, tag_id)

    def pop(self) -> None:
        tags = clauses_of(self.filters)
        if tags:
            self.remove(tags[-1].id)

    def pick(self, vocab: Vocabulary, key: str, replace: int) -> None:
        self.commit(vocab, replace_tail(self.query, replace, key))

    def add_example(self, vocab: Vocabulary, example: str) -> None:
        self.commit(vocab, f"{self.query} {example}".strip())

    def draft(self, vocab: Vocabulary) -> Filters:
        """A copy for the filter sheet to edit; text is the name search."""
        return self.effective(vocab)

    def apply_sheet(self, draft: Filters) -> None:
        self.filters = draft.copy()
        self.filters.text = ""
        self._set_query(draft.text.strip())

    def start_like(self, name: str) -> None:
        self.filters = Filters(like=name)
        self._set_query("")

    def handle(self, vocab: Vocabulary, event: dict) -> str | None:
        """Apply one search-bar event. Every event carries the box's current text.

        Returns "open_filters" when the bar asks for the filter sheet.
        """
        kind = event["type"]
        self.type(event.get("text", self.query))
        if kind == "commit":
            self.commit(vocab, self.query)
        elif kind == "remove":
            self.remove(event["id"])
        elif kind == "pop":
            self.pop()
        elif kind == "pick":
            self.pick(vocab, event["key"], event["replace"])
        elif kind == "example":
            self.add_example(vocab, event["example"])
        elif kind == "filters":
            return "open_filters"
        return None
