# Pre-launch site audit

Every Webflow site runs Webflow's MCP site audits before any publish, staging included. Approved by Blake on 2026-12-22 after the Elevation Health trial.

## When
- Before the first staging publish, and again before the live publish.
- After any large build pass (new pages, CMS templates, form changes).

## How
Use the project's own `webflow-<slug>` server, `audit_tools`, with only this site's id. All four audits are read-only.

1. `audit_page_settings` (site): meta title, meta description and schema markup on every page, CMS templates included.
2. `audit_invalid_styles` (site): styles that would block or break publishing.
3. `audit_asset_alt_text` (site): assets with no alt text.
4. `audit_accessibility` (per page): duplicate ids, links and buttons with no accessible name, skipped heading levels, missing alt. Run it on every static page and every CMS template.

## Then
- Fix every finding, or name it in chat with the reason it stays (for example: internal Style Guide, Components and Starter pages are excluded from search instead of given SEO).
- Fix natively. Schema markup goes in the page's JSON-LD setting (`data_pages_write_tool` `bulk_update_pages_schema_markup`), never a custom code embed. CMS templates bind SEO title and description to CMS fields.
- Decorative icons and logos are marked decorative; photos get descriptive alt text.
- Record the result (counts before and after) in `PROJECT.md` or the project files.

## What it does not cover
It reads saved Designer content only. It does not check the published site, colour contrast, keyboard use or layout, so the Playwright staging checks still run.

## Seen on the EH trial (2026-12-22)
36 page-settings problems (20 pages with no schema, 8 with no meta title or description), 0 invalid styles, 78 assets with no alt, 6 form checkboxes sharing one id, 2 links with no readable name. Native JSON-LD write worked.
