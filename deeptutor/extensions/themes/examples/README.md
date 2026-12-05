# External theme pack examples

Two ready-to-copy packs that exercise every part of the theme-pack format.
Copy one into the runtime data directory and it appears under
**Settings → Appearance → External theme packs** on the next page load — no
restart and no image rebuild:

```bash
mkdir -p <data>/user/settings/themes
cp -R deeptutor/extensions/themes/examples/forest-night <data>/user/settings/themes/
```

`<data>` is the runtime data root (`DEEPTUTOR_HOME` + `/data`, or the volume
mounted at `/app/data` inside the container).

| Pack | Look | `mode` / `based_on` |
| --- | --- | --- |
| `academic-paper` | Warm paper canvas, ink-blue accent, soft scholarly shadows, paper-grain body wash | `light` / `light` |
| `forest-night` | Low-fatigue pine canvas, emerald accent, deep layered shadows | `dark` / `dark` |

## Pack layout

```
<theme-id>/
  theme.json    # required metadata (schema below)
  tokens.css    # design tokens, one `--var: value;` per line
  extra.css     # optional rules, every selector scoped to the pack
```

`theme.json`:

```json
{
  "schema_version": "deeptutor.theme/v1",
  "id": "forest-night",
  "name": { "en": "Forest Night", "zh": "深林夜读" },
  "version": "1.0.0",
  "author": "DeepTutor",
  "mode": "dark",
  "based_on": "dark",
  "preview": { "background": "#0d1a15", "primary": "#4ade80", "foreground": "#dbe7dd", "card": "#13241d" },
  "tokens_file": "tokens.css",
  "custom_css": "extra.css",
  "tokens_dark": {}
}
```

- `id` must equal the directory name and match `^[a-z0-9][a-z0-9-]{0,62}$`;
  `light`, `dark`, `snow`, `glass` and `system` are reserved for built-ins.
- `mode` is `light`, `dark` or `both`; `based_on` is `light`, `dark`, `snow` or `glass` and supplies
  the layout/scrollbar fallbacks the pack inherits while its CSS loads.
- `tokens` (an object of the same variables) can replace `tokens_file`.
- `tokens_dark` (only with `mode: "both"`) is emitted under
  `html[data-theme="<id>"].dark` so the pack can follow the OS appearance.

## Safety rules the server enforces

- Only the semantic tokens from `web/app/globals.css` and the layout tokens
  (`--dt-radius-*`, `--dt-shadow-*`, `--dt-nav-*`, `--dt-ink`, `--dt-ease`, …)
  may be declared; an unknown `--var` rejects the pack.
- `@import`, `javascript:`, `expression(`, `behavior:` and external `url(http…)`
  are rejected. Inline `url(data:…)` is allowed.
- Generated CSS is always scoped to `html[data-theme="<id>"]`; `extra.css`
  may only use selectors that start with that scope.
- A broken pack is logged and skipped; the other packs and the built-in
  themes keep working.
