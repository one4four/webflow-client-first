# Refactor passes: make a prototype Webflow-native with zero visual change

Each pass is idempotent and is accepted only when `tools/visual-diff.js` reports every screenshot identical to the baseline of the original prototype (pass 7's colour snapping is the one deliberate exception and is reported).

| Pass | Script | What it does |
|---|---|---|
| 1 | `pass01_inline_styles.py` | inline `style=""` attributes become classes |
| 3 | `pass03_colour_tokens.py` | primitive or raw colours on classes become Colour Mode tokens, only where a token has the same value in every mode the class is used in; the rest go to an unresolved list |
| 5 | `pass05_flatten.py plan`, `pass05_apply.js`, `pass05_flatten.py css` | `::before`/`::after` become real `aria-hidden` spans (`x_marker`, `x_tail`; counters become real numbers; `nth-child` colour cycles become `is-alt-N` combos); descendant and child selectors become combo or `[component]_[element]` classes |
| 6 | `pass06_dead_rules.js` | removes component rules that match nothing on any page with JavaScript on, unless a script names the class; tags, colour modes, rich text and utilities are never removed |
| 7 | `pass07_tokens_snap.py` | adds the project's extra semantic tokens (`extra-tokens.json`, also read by pass 3) and snaps off-palette colours to the nearest primitive; then re-extract tokens and rerun pass 3 |

Learned the hard way:
- Serve the site over http and always restore the working copy and restart the server before a rerun; a pass that reads computed styles is not safe to rerun on its own output.
- With JavaScript off, `DOMContentLoaded` fires before stylesheets load. Wait for `load` before reading computed styles.
- A screenshot run occasionally differs at one width on every page by about 0.01 percent. Reshoot before debugging.
