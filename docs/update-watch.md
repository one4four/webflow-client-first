# Weekly Webflow update watch

Keeps the standard current as Webflow, Client-First and Relume change. Runs as a weekly scheduled task in the One4Four project thread "Improve prototype to Webflow fidelity system", so the report lands where Blake reads it.

## Every Webflow session (not only weekly)
Blake's rule (2026-12-18): every Webflow project checks https://webflow.com/updates at the start of each Webflow work session, before the first Webflow call. Read the newest entries since `last_seen` for `webflow-product-updates`. Name any release that touches the work about to start in chat, and treat process changes exactly like the weekly run (asked, never applied). Update `last_seen` in the next watch PR, not by hand in a project copy.

## Each run
1. Read `standard/watch-sources.json`. For each source, fetch what changed since `last_seen`.
2. Sort each new item into one of four kinds:
   - **Capability change**: a new tool, action or Designer feature that touches a row in `standard/capability-matrix.json` (for example a Designer-only item becoming API). Mark the row `untested` with the source and date in a PR. Never mark it `api` until a sandbox test passes.
   - **Breaking change**: a renamed or removed tool/action our docs, skills or `tools/wfspec.py` rely on.
   - **Process opportunity**: a new skill, best practice or feature that could change how we build (for example Agent Instructions, a new verification tool).
   - **No action**: logged in the report only.
3. Report in the thread, short: what changed, which rows or docs it touches, and what is proposed.
4. **Any change to how we work is asked, never applied.** Each proposed process change goes to Blake as a decision card with a recommended option. Only `last_seen` updates and `untested` markings go straight into a PR; README, CLAUDE.md, skills and lint rules change only after Blake picks.
5. Sandbox tests (to promote an `untested` row) need a disposable Webflow sandbox site and are listed for Blake to approve; they are never run on a client site.
6. When a row changes status, add a line to `standard/CHANGELOG.md`, bump `standard/VERSION`, and list which past projects are affected (`PROJECT.md` records the version each was built on).

## Rules
- Read-only on Webflow sites. Never publish. Never edit a client project from the watch.
- Quiet weeks get a one-line report.
