# Parity checks: prototype against the Webflow site

Four checks that close the ways a build passed every earlier check and still drifted from the prototype.
All of them read; none of them writes to Webflow. They need Playwright and a staging publish on webflow.io
(never a custom domain).

Why they exist (Elevation Health, Dec 2026): the site passed read-back, the link crawl and the section height
compare, and an element-by-element compare still found 695 grouped differences across 32 pages.

| When | Check | What it catches that nothing else did |
|---|---|---|
| Before the build, with the linter | `tools/spec/js_dom_diff.js` | Parts of the prototype that exist only because a script ran. The spec is read with scripts off, so these never reached Webflow and nobody was told. |
| As soon as the Style Guide page is on staging, before any page | `tools/staging/tag_defaults.js` | Bare tag styles (lists, paragraphs, form controls, images) that differ between the prototype reset and Webflow. Every element of that tag drifts and no class is to blame. |
| After every staging publish | `tools/staging/link_crawl.py --expect pages.txt` | A prototype page that is missing, unlinked or empty on staging. |
| After every staging publish | `tools/staging/parity.js` | Element by element: missing and extra elements, item counts, tags, text, links that became `#`, missing alt, about 60 computed style properties, at 1440, 991, 767 and 479. |

## Script-made parts
    node tools/spec/js_dom_diff.js <prototypeBase> pages.txt --md script-made.md
Loads each page with scripts off and on and lists what was added, removed or had a class switched, plus inline
handlers. Every row gets a decision before the first Webflow call: native element, Webflow Interaction,
approved snippet, or dropped with the user's yes. Bake script-built markup into the prototype HTML where it
is static content (a menu, a product row).

## Tag defaults
    node tools/staging/tag_defaults.js https://<site>.webflow.io/ <prototypePage> --md tag-defaults.md
Fix each row once: in the Webflow tag style (README section 5) or in the prototype reset. Never per class.

## Expected pages
    python3 tools/staging/link_crawl.py https://<site>.webflow.io --expect pages.txt
`pages.txt` is one staging path per line (a pairs file works). Empty means no `section_` class or under 400
characters of text outside nav and footer (`--min-text`).

## Element parity
    node tools/staging/parity.js https://<site>.webflow.io <prototypeBase> pairs.txt \
      --accept accepted.txt --md parity.md --out parity.json
`pairs.txt`: `<staging path> <prototype path>` per line. Elements are matched by section, class chain
(`w-*` ignored) and order. Findings are grouped by class and property and folded across sections and widths.

The accepted list is how a deliberate difference stops being reported. One line each:

    <kind> :: <regex on "section | class"> :: <property or *> :: <reason>

A reason is required. A line is added only for a difference the user has seen and agreed to, or one that is
a named Designer-pass or embed item. The file lives with the project (`parity-accepted.txt`), so the list of
everything that differs from the prototype is in one place and reviewable.

Exit code 1 while any finding is not on the accepted list.

Limits, so nobody reads a pass as more than it is:
- Hover, focus and open states are not compared, and neither are interactions or animation.
- The site fonts do not load in the cloud container, so text is measured in the fallback font on both sides.
- It compares against the prototype files it is given. Check they are the current prototype first.
- It does not see the Designer canvas. That look is still a person or the Designer sidebar.

Fixture: `tools/staging/fixtures/` holds a small prototype (`cp/`) and a site copy with the Elevation Health
faults seeded (`ws/`). Serve both and run each tool against them after changing a tool.

## Hover parity

`node tools/staging/hover_parity.js` hovers every link, button and card twice in the prototype and on staging and compares what changes on the element and inside it. The second hover matters: an interaction built as two separate timelines plays once and then stops. It reports `missing` (the prototype reacts, staging does not) and `plays once`. Usage is in the file's header. Run it after every staging publish.

## Click pass

Hover and rest states do not show what a click does. For every control on both versions, at desktop, tablet and phone, compare three things: the result (what is shown, how many items, whether several can be on), the timing, and the destination. Click form labels too: the words should select the field. Never submit a form that reaches real people.

## Launch checks

`docs/launch-checks.md`: faults parity cannot see, because the prototype has them too.

## Real fonts

`tools/staging/real_fonts.js` gives a Playwright page the site's uploaded fonts when their usual host is blocked. Call `realFonts(page)` before `goto` and `fontsLoaded(page)` after it. The scripts here already do. A check that ran on a stand-in font proves nothing about sizes or line breaks.
