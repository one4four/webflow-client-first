# Custom Code Snippets page

Every project keeps one **Custom Code Snippets** page: a single page that lists every piece of custom code the site uses, each on its own card with a **Copy** button, the exact field it is pasted into, and its size against Webflow's limit. Blake opens it, presses Copy, and pastes into Webflow (or a third-party tool) without hunting through files or chat history.

It does not loosen the custom-code rules. Code still needs Blake's approval of the specific snippet first (README §15a, §23d). This page is where approved code lives once it is approved.

## What the page must have

One card per destination field, grouped by where it goes:

- **Site Settings > Custom Code**: Head code, Footer code.
- **Page Settings > Custom Code** per page: Inside head tag, Before body tag.
- **Page Settings > SEO**: JSON-LD schema, wrapped in a `<script type="application/ld+json">` tag.
- **Code Embeds** on the canvas: page, section and Navigator name of the embed.
- **Elsewhere**: third-party tools (form providers, analytics, Finsweet attributes, Zapier, CMS item fields), with the tool and the field named.

Each card shows:

1. An id in braces (`{A}`, `{B}` ...) so chat can say "re-paste {B}".
2. A title and **Paste into:** the exact click path, for example `Site Settings > Custom Code > Footer code`.
3. The mode: **Replace the whole field** (default: the card holds the full contents of that field) or **Add to what is there** (only for a field shared with code the project does not own, such as a client's analytics tag).
4. A one-line note: what the code does, and why it is not native.
5. A **Copy** button with a "Copied" state and a fallback for browsers that block the clipboard API.
6. The character count against the field limit (50,000 for site, page and Code Embed fields), with a bar that turns amber past 85% and red past the limit.
7. A preview of the code, and the source file names.
8. A **Mark pasted** button. The page remembers, per browser, which version of each card was pasted, and shows **Needs paste** or **Changed, re-paste** when the code has changed since.

At the top: project and site name, when the page was built, and optional numbered paste steps (for example "paste {A} to {D} in one sitting, then publish to staging and run the review checklist"). At the bottom: optional load-order notes.

The page is self-contained: all code is inlined, nothing is fetched, so it works opened from disk, as a Claude artifact, or as a Claude Design page.

## Where things live (project copy of this starter)

```
custom-code/
  snippets.json     # the manifest: one entry per card
  site-head.html    # readable sources, one file per concern. Edit these only.
  site.css
  site.js
  home-footer.js
  ...
  snippets.html     # generated page. Never edit by hand.
```

- The readable files in `custom-code/` are the **only** source of truth. The code in Webflow is a copy of them.
- Every source file opens with a comment saying what it does and why it is not native (CLAUDE.md, Built for handoff).
- `scripts/new-project.sh` creates `custom-code/snippets.json` and an empty page.
- `scripts/build-snippets.py` rebuilds `custom-code/snippets.html`. `--check` prints the sizes without writing.

### Manifest format

```json
{
  "project": "Client Website",
  "site": "Client Site",
  "limit": 50000,
  "steps": ["Paste {A} and {B} in one sitting.", "Publish to staging, hard refresh, run the review checklist."],
  "footer": "Load order: {A} site head, {C} page head, page content, {B} site footer, {D} page footer.",
  "snippets": [
    { "id": "A", "group": "Site Settings > Custom Code", "title": "Site head code",
      "dest": "Site Settings > Custom Code > Head code.", "mode": "replace",
      "note": "Preconnects and base CSS the Style panel cannot express.",
      "parts": ["site-head.html", { "file": "site.css", "wrap": "style" }] },
    { "id": "B", "group": "Site Settings > Custom Code", "title": "Site footer code",
      "dest": "Site Settings > Custom Code > Footer code.", "mode": "replace",
      "note": "Global scripts.",
      "parts": [{ "file": "site.js", "wrap": "script", "minify": true }] },
    { "id": "C", "group": "Home > Page Settings > SEO", "title": "Home JSON-LD schema",
      "dest": "Home > Page Settings > SEO > JSON-LD schema.", "mode": "replace",
      "parts": [{ "file": "schema-home.json", "wrap": "ldjson" }] }
  ]
}
```

- `parts` are joined with a blank line. `wrap` is `style`, `script` or `ldjson`; leave it out for a file that already carries its own tags.
- `minify: true` runs terser through `npx` when Node is available. Use it only when a field is near the limit; the readable file stays the source.
- `mode` is `replace` (default) or `add`.
- `status: "live"` marks a card whose code was read from Webflow and is live now: it shows **Live** instead of **Needs paste** until someone marks it or the code changes. Remove `status` when you edit the source, so the card asks for a paste again.

## Keeping it current

- **Any change to custom code updates the page in the same turn**: edit the source file, run `python3 scripts/build-snippets.py`, commit both, and say in chat which cards need re-pasting (for example "re-paste {B} and {D}").
- **New approved snippet**: add the source file and a manifest entry, rebuild, and name the new card in chat.
- **Retired code**: remove the card and move the source to `custom-code/_retired/`. Say which field to clear in Webflow.
- **Code found in Webflow that is not on the page** (an audit, or code someone else pasted): copy it into a source file and a card before changing anything, so the page always matches what is live.
- A field over the limit is a defect to report in chat, with the fix: minify, split across head and footer, or move code to the page that uses it.
- After a paste, verify through the API where it can read the field (custom code reads can 404 or 406; then ask Blake to confirm the paste).

## Publishing the page so Blake can open it

Publish `custom-code/snippets.html` as a Claude artifact named `<Project> | Custom Code Snippets` (private to Blake), and record the link in `PROJECT.md` under "Custom code snippets page". Republish the same artifact after every rebuild; never make a second one. In a Claude Design project, the page can live as a design-canvas page instead; it follows the same card rules.

## Projects that are not a copy of this starter

Some client projects run without a repo (for example a Claude project working on a client's own Webflow workspace). They still get the page:

1. Keep the readable sources in the project's files folder, under `custom-code/`, with the same manifest.
2. Build the page from `templates/custom-code-snippets.html` in this repo: put the manifest's data, with each snippet's full `code`, as JSON in the `snippet-data` block (replace `/*__SNIPPET_DATA__*/`), escaping every `</` as `<\/`. Running `scripts/build-snippets.py` from a checkout of this repo, pointed at a folder laid out as above, does this for you.
3. Publish it as an artifact, as above, and keep its link in the project's context doc or memory.

## First build on an existing site

1. Read every custom-code field: Site Settings head and footer, each page's head and footer and JSON-LD, every Code Embed (search the page tree for `HtmlEmbed`), and third-party tools Blake names. Where the API cannot read a field, ask Blake to paste its contents.
2. Save each field's contents verbatim as a source file. Do not clean up or rewrite code while inventorying.
3. Write the manifest, build the page, publish it, and post the link with a list of the cards and anything that looks wrong (over limit, duplicate libraries, code that could be native). Fixes are separate, approved steps.
