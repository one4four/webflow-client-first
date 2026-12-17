# Spec generation

- `node gen_styles.js <pageUrl> <styles.json>`: reads the lint-clean prototype stylesheet in a browser and writes the Webflow style model: one style per class chain (base then `is-*` combos) or tag, longhand values per breakpoint (`main`, `medium`, `small`, `tiny`, `xl`...) and state, variables kept as `var(--token)`. A later wider rule that beat an earlier narrower one in the source drops the narrower value, because in Webflow a breakpoint always beats the base. Rules that are not a Webflow style (nested selectors, off-grid media queries) are listed under `nonNative`.
- `python3 -I gen_css.py <styles.json> <out.css>`: writes the stylesheet back in the order Webflow emits it (tags, base classes, combos, then each breakpoint), without `!important`. Swap it into a copy of the site and run `tools/visual-diff.js`: identical screenshots prove the style model is complete before any Webflow call is made.

Elevation Health, 2026-12-17: 449 styles, 180 non-native rules, 128 of 128 screenshots identical.

- `node gen_pages.js <baseUrl> <pages.txt> <outDir>`: with JavaScript off, writes `pages/<slug>.json` (title, description, canonical, Open Graph, JSON-LD, and each section's element tree with its text, images and links) and `components.json` (one entry per section class: pages using it, colour modes, structure signatures, inferred props, repeated item groups). Sections with more than one structure, or hundreds of props, are the candidates for variants and CMS collections.
