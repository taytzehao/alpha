// Smart search bar: removable tags and free text in one box, plus suggestions,
// an "Enter adds …" preview and a "What you can search" panel behind an (i) button.
//
// All parsing happens in Python (core/pokedex/parser.py). This file only draws
// what Python sends in `data` and reports what the user did as an "action"
// trigger. Every action carries the box's current text.
//
// Streamlit calls the default export again whenever `data` changes, with the
// same parentElement, so the DOM is built once and then updated in place.

const SVG = {
  search: '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
  close: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>',
  info: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/></svg>',
  filters: '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12"/><circle cx="16" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="18" r="2"/></svg>',
  tag: '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12V3h9l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1"/></svg>',
};
const TYPE_DEBOUNCE_MS = 150;

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "text") node.textContent = v;
    else if (k === "html") node.innerHTML = v; // only ever our own SVG constants
    else if (k.startsWith("on")) node.addEventListener(k.slice(2), v);
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c);
  return node;
}

class SearchBar {
  constructor(root) {
    this.version = null;
    this.helpOpen = false;
    this.timer = null;

    this.tags = el("span", { class: "tags" });
    this.input = el("input", {
      type: "text",
      class: "input",
      autocomplete: "off",
      autocapitalize: "off",
      spellcheck: "false",
      enterkeyhint: "search",
      "aria-label": "Search Pokémon by name or tag",
      oninput: () => this.onInput(),
      onkeydown: (e) => this.onKey(e),
    });
    const box = el("div", { class: "box", onclick: (e) => { if (e.target === box) this.input.focus(); } }, [
      el("span", { class: "icon", html: SVG.search }),
      this.tags,
      this.input,
    ]);
    this.infoButton = el("button", {
      type: "button", class: "square", "aria-label": "What can I search?",
      "aria-expanded": "false", "aria-controls": "help", html: SVG.info,
      onclick: () => this.toggleHelp(),
    });
    this.badge = el("span", { class: "badge", hidden: "" });
    const filterButton = el("button", {
      type: "button", class: "square", "aria-label": "Open all filters", html: SVG.filters,
      onclick: () => this.send({ type: "filters" }),
    });
    filterButton.append(this.badge);

    this.suggestions = el("div", { class: "panel suggestions", hidden: "" });
    this.help = el("section", { class: "help", id: "help", hidden: "" });

    root.append(
      el("div", { class: "row" }, [box, this.infoButton, filterButton]),
      this.suggestions,
      this.help,
    );
  }

  send(action) {
    clearTimeout(this.timer);
    this.setTrigger("action", { ...action, text: this.input.value });
  }

  onInput() {
    clearTimeout(this.timer);
    this.renderSuggestions(); // hides them at once if the box is cleared
    this.timer = setTimeout(() => this.send({ type: "type" }), TYPE_DEBOUNCE_MS);
  }

  onKey(e) {
    if (e.key === "Enter") {
      e.preventDefault();
      this.send({ type: "commit" });
    } else if (e.key === "Backspace" && this.input.value === "" && this.data.tags.length) {
      this.send({ type: "pop" });
    }
  }

  toggleHelp(open = !this.helpOpen) {
    this.helpOpen = open;
    this.infoButton.setAttribute("aria-expanded", String(open));
    this.infoButton.classList.toggle("on", open);
    this.help.hidden = !open;
  }

  update(data, setTrigger) {
    this.data = data;
    this.setTrigger = setTrigger;
    if (data.input_version !== this.version) {
      this.version = data.input_version;
      this.input.value = data.query;
    }
    this.input.placeholder = data.tags.length ? "Add more…" : data.placeholder;
    this.badge.hidden = !data.tags.length;
    this.badge.textContent = data.tags.length;
    this.renderTags();
    this.renderSuggestions();
    this.renderHelp();
  }

  renderTags() {
    this.tags.replaceChildren(...this.data.tags.map((t) => el("span", { class: "tag" }, [
      el("span", { text: t.label }),
      el("button", {
        type: "button", class: "remove", "aria-label": `Remove ${t.label}`, html: SVG.close,
        onclick: () => this.send({ type: "remove", id: t.id }),
      }),
    ])));
  }

  renderSuggestions() {
    const { enter, suggestions } = this.data;
    const typing = this.input.value.trim() !== "";
    const show = typing && (enter || suggestions.length);
    this.suggestions.hidden = !show;
    if (!show) return;
    const rows = [];
    if (enter) {
      rows.push(el("button", {
        type: "button", class: "enter", onclick: () => { this.send({ type: "commit" }); this.input.focus(); },
      }, [
        el("span", { class: "muted", text: "Enter adds" }),
        ...enter.labels.map((l) => el("span", { class: "tag small", text: l })),
        ...(enter.text ? [el("span", { class: "muted", text: `+ name “${enter.text}”` })] : []),
      ]));
    }
    for (const s of suggestions) {
      rows.push(el("button", {
        type: "button", class: "suggestion",
        onclick: () => { this.send({ type: "pick", key: s.key, replace: this.data.replace }); this.input.focus(); },
      }, [
        el("span", { class: "icon", html: SVG.tag }),
        el("span", { text: s.label }),
        el("span", { class: "key", text: s.key }),
      ]));
    }
    this.suggestions.replaceChildren(...rows);
  }

  renderHelp() {
    if (this.helpRendered === this.data.help) return;
    this.helpRendered = this.data.help;
    this.help.replaceChildren(
      el("div", { class: "help-head" }, [
        el("h2", { text: "What you can search" }),
        el("button", {
          type: "button", class: "close", "aria-label": "Hide search help", html: SVG.close,
          onclick: () => this.toggleHelp(false),
        }),
      ]),
      ...this.data.help.map((h) => el("div", { class: "help-row" }, [
        el("span", { class: "muted small", text: h.category }),
        el("div", { class: "examples" }, h.examples.map((x) => el("button", {
          type: "button", class: "example", text: x,
          onclick: () => this.send({ type: "example", example: x }),
        }))),
      ])),
      el("p", {
        class: "muted small",
        text: "Press Enter to turn words into tags. Anything else searches names. "
          + "The filter button shows every option.",
      }),
    );
  }
}

export default function ({ data, parentElement, setTriggerValue }) {
  let root = parentElement.querySelector(".search-bar");
  if (!root) {
    root = el("div", { class: "search-bar" });
    parentElement.append(root);
    root.bar = new SearchBar(root);
  }
  root.bar.update(data, setTriggerValue);
}
