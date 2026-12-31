# Standard changelog

Every defect found in a build gets a root cause and lands here as a lint rule, a capability-matrix row or a compiler fix (plan: https://claude.ai/artifact/1Q9E9ddZ44W3vJMjNKyHau).

## Unreleased

## 0.2.0 (2026-12-31)
Everything merged between 2026-12-17 and 2026-12-31 (pull requests 7 to 26). Record this version in each project's `PROJECT.md`.
- Connector rule (Blake, 2026-12-31): a cloud session uses the shared claude.ai Webflow connector with the project's site id only; sessions on Blake's Mac keep the project's own server. Root cause: the rule forbade the shared connector outright, but cloud sessions cannot run a project-scoped server, so they broke the rule as written.
- Four gaps for new projects (Blake, 2026-12-31, "Add all four"):
  - `scripts/pull-standard.sh` now refreshes `tools/` and `standard/` too. Root cause: the path list was written before those folders existed, so project copies never received new checks. It stops on uncommitted changes and lists project-edited files before replacing them; files only the project has are untouched.
  - `docs/lessons-back.md` and CLAUDE.md process rule 21. Root cause: there was no written way for a project to send a lesson back, so it depended on a pasted prompt.
  - CLAUDE.md process rule 19, client wording and tools stay as they are. Root cause: answers the client had written for a help chat were rewritten without asking and then had to be reverted (2026-12-31).
  - `docs/launch-guide.md` (first version) and CLAUDE.md process rule 20. Root cause: redirects, forms, DNS and ownership were worked out in the last week instead of the first. Untested on a real launch; update after the first one.
- Launch checks (Blake, 2026-12-31, from the EH launch audit): `docs/launch-checks.md`, `tools/staging/launch_checks.js` with a seeded fixture, CLAUDE.md 18, README 3a and 10a, WF034 raised from info to warning. Root cause: these faults pass read-back, the link crawl and parity because they are wrong in the prototype too, sit in a folded list, or only show to a keyboard user. The first run on EH found six controls with no brand outline and a logo link too short to tap that a hand check had missed.
- Behaviour checks (Blake, 2026-12-30, from the EH launch audit): effects and click list before the build (CLAUDE.md 14), hover and click pass after every staging publish (CLAUDE.md 17), `tools/staging/hover_parity.js`, hovers built as one timeline that plays and reverses (README 19), lint rules WF046 and WF047. Root cause: script-made behaviour in the prototype had no agreed decision before the build, and only the look at rest was compared.
- Fix: rendered checks now load the site's real fonts (`tools/staging/real_fonts.js`). They ran on a stand-in font when the font host was blocked.
- README 9: icon rule (Blake, 2026-12-17). Interface icons are inline `currentColor` SVG in one `Icon` component; illustrated icons are SVG assets on a backing element coloured by the Colour Mode; CMS icons are image fields; no PNG icons, no background dropdowns.

## 0.1.0 (2026-12-17)
- Added `standard/capability-matrix.json`: 36 rows from README 19/23c, project build notes and the Webflow MCP docs. Two rows are `untested`: component variants via API (docs list `data_component_variants_tool create_variant`; README 19 says Designer-only) and creating variable modes. Test both on a sandbox site before changing README 19.
- Added `tools/wfspec.py lint` (22 rules, `docs/linter.md`). First run on the Elevation Health prototype (32 pages): 926 errors, 246 warnings.
- Added the weekly update watch (`docs/update-watch.md`, `standard/watch-sources.json`): reports Webflow, Client-First and Relume changes in the project thread and asks Blake before any process change.
- Added `docs/model-routing.md`: Fable for big design and prototyping only, Opus 5.5 or smaller for implementation (Blake, 2026-12-17).
- Added `docs/drift-sync.md`: how Webflow-side changes (Designer, sidebar Claude, client Editor, CMS) are pulled back into the spec, who owns which layer, and the rule that the compiler never pushes over unreconciled drift.
