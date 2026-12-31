# Prototype linter (`wfspec lint`)

Phase 1 of the spec-first system (plan: https://claude.ai/artifact/1Q9E9ddZ44W3vJMjNKyHau).
It finds everything in a prototype that Webflow can't build natively, or that this standard forbids, **before** the build, so nothing is improvised at build time.

## Run it
```
python3 -I tools/wfspec.py lint <prototype-site-dir> --md lint.md --json lint.json --ignore 'notes/*'
```
Exit code 1 when any error is found. Standard library only.

## What each finding means
Every rule has a **door**, read from `standard/capability-matrix.json`:
- **api**: the compiler (Phase 2) can build it. Info only.
- **designer**: native, but only in the Designer. It goes on the Designer pass list before the build starts (README 23c).
- **embed**: needs an approved snippet (directive 20) or a rebuild as an IX3 interaction.
- **not-native**: change the prototype. A combo class, a component variant, a real element or an IX3 interaction.
- **standard**: our own rule (README section named in the title).

| Rule | Severity | Check |
|---|---|---|
| WF001 | error | Raw hex/rgb/hsl on a class instead of a linked variable |
| WF002 | error | A primitive colour token (one whose value is a raw colour) used on a class instead of a Colour Mode token |
| WF003 | info | Shorthand property; the compiler expands it |
| WF004 | info | `row-gap`/`column-gap`; the compiler writes `grid-row-gap`/`grid-column-gap` |
| WF010 | error | `::before`/`::after` |
| WF011 | warning | `box-shadow` (API can't write it) |
| WF012 | warning | `@keyframes`/CSS animation |
| WF013 | error | `!important` |
| WF014 | error | Media query other than max 991/767/479 or min 1280/1440/1920 |
| WF015 | error | Descendant, child, sibling, attribute, `:not`, `:has` and other non-native selectors |
| WF016 | error | `vw` font-size outside a heading/display style |
| WF017 | warning | px lengths above 2px outside borders and shadows |
| WF018 | error | Unitless or % line-height |
| WF019 | warning | `vh` |
| WF020 | warning | `clamp()`, `min()`, `max()` |
| WF021 | warning | Class name not Client-First |
| WF030 | error | Inline `style=""` |
| WF031 | error | `<style>` block in a page |
| WF032 | warning | Page script |
| WF033 | warning | Class used in HTML but not defined in any stylesheet |
| WF034 | warning | `<div>` with no class (README 3a). Published pages are checked by `tools/staging/launch_checks.js` |
| WF035 | warning | More than two `is-*` combos on one element |
| WF036 | error | Inline element inside an inline that also holds text, in a text element (`<em>Your life. <span>Not another diet.</span></em>`): whtml writes `##INLINE0##`. Insert the outer with its text, then append the inner |
| WF037 | error | Block element (`div`, `ul`...) inside a text element: the importer splits the paragraph and orphans what follows |
| WF038 | error | `data-svg` placeholder left in the spec (a stripped asset that was never put back) |
| WF039 | error | Webflow runtime default not overridden: `.w-dropdown` auto side margins, `.w-icon-dropdown-toggle` absolute position and 20px right margin, `.w-dropdown-toggle` 40px right padding. The prototype never loads webflow.css, so it looks right there and wrong in Webflow |
| WF040 | error | Attribute or wildcard rule that paints colour (`[class*="color-mode-"]{color;background}`): Webflow cannot hold it, so `compile_styles.py --site` must carry it onto every class that uses the mode |
| WF041 | error | Grid without explicit `grid-template-columns` and `grid-template-rows`: the Designer canvas defaults it to 2 columns by 2 rows while published CSS does not. Write both at base and at every breakpoint that changes columns (one column `minmax(0px, 1fr)`, rows `auto`); `compile_styles.py` fills them in |
| WF042 | error | `grid-column: 1 / -1`: use `span N` at each breakpoint |
| WF043 | error | Fieldset styled as a grid: the Designer canvas cannot lay it out (about 1,240 rows on EH). Use wrapping flex |
| WF044 | error | Video with no `<source>`: the Designer canvas shows a 75px placeholder box. Give it a `<source>` child |
| WF045 | warning | Empty span: harmless as a native Span (made by `data_whtml_builder`), but a custom-tag (DOM) span gets a 75px box in the Designer canvas. Build it with whtml, never `BY_CUSTOM_TAG` |
| WF046 | error | Text tag used as a wrapper: a span that holds only elements and no text of its own. Webflow builds a text element, so use a div. Spans inside a text tag, button or summary are left alone, where a div is not valid |
| WF047 | warning | SVG `vector-effect`: the import drops it, so line weights scale with the icon. Set it on the shapes after the build |

### Read-back gate (`tools/spec/readback_check.py`)
The linter checks the spec. The gate checks the build input and the build output:
- `gate <section.html>...` runs on the exact HTML about to be sent to Webflow (after any stripping or rewriting). It fails on placeholders, WF036/WF037 shapes and a section root with no colour mode.
- `diff <section.html> <webflow-tree.json> [--styles styles.json]` runs on the tree read back from Webflow right after each section is built (save `get_all_elements` / `query_elements` with `children_depth: -1`). It fails on any text difference, importer placeholders, missing svg / img / video / link / heading / form counts and, with `--styles`, a colour-mode section whose class does not bind `color` and `background-color`.
A section is not built until `diff` prints `clean`. Its output goes into the build report as-is.

## Known limits (v0.1)
- Rules in the approved Global Styles embed (Relume resets such as `*::before`, `.heading-style-h1 em`) are flagged like any other rule. An `--allow` list for the approved embed is planned.
- It lints CSS and HTML text. It does not render pages, so layout drift is the visual diff's job (Phase 3).
- When a finding is a false positive, fix the rule here and add a line to `standard/CHANGELOG.md`, never silence it in a project.
