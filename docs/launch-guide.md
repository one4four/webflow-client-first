# Launch guide: redirects, forms, DNS and rollback

**First version (2026-12-31).** Written from the launch preparation of one site, before that site went live.
Steps marked "not yet tested" have not been proven on a real launch. Update this guide after each launch
(docs/lessons-back.md).

This covers what sits outside the build. The build's own checks are `docs/site-audit.md`,
`docs/parity.md` and `docs/launch-checks.md`; run those first.

## Rules
- The user makes every change to DNS, the registrar and the live domain. Claude reads, prepares files and
  checks. Never handle a transfer code, a password or a token.
- Going live on a custom domain is the user's call each time. Staging on webflow.io is not approval to launch.
- Start this work in the first week of the project, not the last. Each item has an owner outside the build.

## 1. Who owns what (fill in `PROJECT.md` early)
| Thing | Question to answer |
|---|---|
| Domain registrar | Which account holds the domain, and who can sign in? Is it locked? |
| DNS | Where are the nameservers, and who can edit records? |
| Email on the domain | Are there MX records? Who runs the mail? |
| Other services on the domain | Subdomains for a shop, an app, a help desk: which records do they need? |
| Old hosting | Who pays for it, and when can it be switched off? |
| Forms | Where does each form send, and who receives it? |
| Live data | Does any content come from another system (products, prices, bookings)? Who keeps it in step? |
| Search Console and analytics | Does the client have them, and who has access? |
| Webflow plan | Is a paid Site plan active on this site? A custom domain needs one. |

## 2. Before launch day
**Old site inventory.** Crawl the old site and save, per page: URL, title, description, canonical, headings,
JSON-LD, Open Graph tags. This is the baseline everything below is checked against.

**Redirect map.** One row per old URL that will not exist at the same path.
- Check what Webflow already does before writing rules. Seen on the first site: it redirects a trailing
  slash away and serves `/index.html`, so most old pages needed no rule.
- Importing a redirect CSV in Webflow replaces every existing redirect. Export first.
- Not yet tested: paths with `.html` or `.xml`, hyphens that need escaping, and the RSS address.
- Send any retired page to its closest live page, not to Home, unless nothing fits.

**SEO carryover.** Compare staging with the baseline, page by page: title, description, JSON-LD types, Open
Graph image, canonical, alt text. Faults seen on the first site, so check each one:
- structured data present on the old pages and missing on CMS template pages;
- structured data and Open Graph images pointing at old image paths that stop existing at launch;
- no Open Graph image; a template favicon; retired prices or plans still in descriptions or JSON-LD.
- Staging always shows robots Disallow and no sitemap. That is normal on webflow.io and lowers a staging
  SEO score. Check both again on the live domain.

**Speed.** Run PageSpeed on the old site and on staging for the same pages, mobile and desktop, and save
both. The new site should not be slower.

**Forms.** For every form: where it sends, who receives it, the spam check, the success and error states,
and any automation it starts. One real test submission per form, by the user, with the receiver confirming
it arrived. Check that nothing the form promises (an email, a guide) depends on an automation that does not
exist yet.

**DNS copy.** Save every record at the current provider to a dated file (the provider's own export or
screenshots, matched against public lookups). Note the TTL. Lower it a day before the switch if the
provider allows.
- If another party is editing the same zone, re-read public DNS and compare with the saved copy right
  before the switch.

## 3. Launch day (the user does each step; Claude checks)
1. Take a Webflow backup.
2. In Webflow: add the custom domain, choose the default (root or www), and copy the records Webflow shows
   in Site settings > Publishing. Use those values, not values from memory or from this guide.
3. At the DNS provider: change only the root and `www` records. Leave every other record alone, above all
   the ones other services need.
4. Publish to the custom domain.
5. Check, on the live domain: Home and three other pages load over https; every redirect in the map answers
   301 to the right page; `robots.txt` allows crawling; `sitemap.xml` loads; the default domain redirects the
   other one; forms send; each service on a subdomain still works.
6. Submit the sitemap in Search Console.

## 4. Rollback
Decide before launch what counts as a reason to roll back, and who decides.
- Rollback is a DNS change: set the root and `www` records back to the saved values. It takes as long as
  the TTL.
- Keep the old hosting running and untouched for at least two weeks after launch.
- A Webflow fault that is not a DNS fault is fixed by restoring the backup, not by rolling back DNS.

## 5. Moving the domain to another registrar
Do this after launch, as a separate job, unless the user decides otherwise.
- A transfer can stop the old provider's nameservers answering. If DNS is hosted at the registrar being
  left, move DNS to a provider that will survive the transfer first, with every record copied, then transfer.
- Do not edit the registrant's contact details before a transfer: it can lock the domain for 60 days.
- Check whether the new registrar keeps custom nameservers and all record types before relying on it.
- Approval emails and codes go to the account owner, who may be the client. Plan for that.

## 6. After launch
Re-run the link crawl and the launch checks on the live domain only with the user's go-ahead. Watch Search
Console for crawl errors for two weeks. Add what went wrong to the project's log and send the lessons back.
