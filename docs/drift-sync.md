# Keeping Claude in sync when Webflow changes (drift)

Webflow will change outside our builds: Blake in the Designer, the Designer sidebar Claude, the client in the Editor, and CMS content every week. The spec is only useful if it stays true, so drift is pulled back into Claude on a schedule and before every build. Nothing is ever overwritten blindly.

## Who owns what
| Layer | Source of truth | Drift handling |
|---|---|---|
| Variables, modes, classes, component definitions and variants | **Spec** (Claude) | Every difference is reported with a recommendation: accept into the spec, or revert in Webflow. Blake picks. |
| Page structure (which section components, in what order) | **Spec** until handoff, then **Webflow** | Before handoff: report and ask. After handoff: accept automatically into the spec and list it in the report. |
| Content: component prop values, page copy, SEO fields, images | **Webflow** once a page is built | Accepted automatically into the spec mirror, so the prototype shows the live copy. Only listed if it breaks a rule (for example an empty required prop or a `#` link). |
| CMS schema (collections, fields) | **Spec** | Report and ask, like classes. |
| CMS items | **Webflow**, always | Never pushed from Claude after launch. Pulled into a read-only mirror (`spec/cms-mirror/`) so the prototype and the diff see real items. |

## How drift is found
1. **Cheap check first.** `get_site` gives `lastUpdated`. If it hasn't moved since the last pull, stop: nothing changed. This keeps the scheduled check cheap.
2. **Snapshot.** Read Webflow back (variables, styles, components with props and variants, pages with depth-3 element trees, CMS schema, CMS items changed since the last pull) into the same JSON shape as the spec: `wfspec snapshot` (Phase 2 tooling, shared with build verification).
3. **Diff.** `wfspec diff spec/ snapshot/` sorts every difference by layer, using the ownership table above.
4. **Who made it.** Activity logs (who changed what) are Enterprise-only. On other plans the report says what changed and when it was last seen unchanged, not who changed it. Blake's own Designer sessions and every sidebar Claude prompt end with a short "what I changed" note in the thread, so most changes already have an owner.

## When it runs
- **Before every build session**, always. The compiler refuses to push while there is unreconciled drift on anything it would touch. This is what protects client and sidebar edits from being overwritten.
- **Right after every Designer sidebar pass** (README 23e already requires the read-back).
- **On a schedule** per project: daily while the site is being built, weekly after handoff during the support window, then monthly or never, as Blake decides per client.

## The report
Posted in the project thread, short:
- **Accepted automatically:** content and CMS changes (counts, plus anything that breaks a rule).
- **Needs your call:** each style, component, variable or structure difference with "accept into spec" or "revert in Webflow", one recommendation each, on a decision card when there are several.
- After Blake picks, accepted items update the spec in a PR; reverts are compiled and pushed, then read back.

## Optional later: webhooks
Webflow webhooks (CMS item created/changed/deleted, site publish, page metadata) can trigger the check sooner. They need a receiver, for example a Supabase edge function, and they don't fire for unpublished Designer edits, so the scheduled snapshot stays the backbone either way.
