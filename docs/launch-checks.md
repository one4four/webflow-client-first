# Launch checks

Seven checks approved by Blake on 2026-12-31. Each one is a fault found on Elevation Health after the build had
passed read-back, the link crawl and the parity checks.

## When
- After any staging publish that changes structure or styles: the script, without the scan.
- Before each launch: the script with `--axe` and `--external`, and the two checks by hand.

## The script
    npm pack axe-core && tar xzf axe-core-*.tgz        # in a scratch folder
    node tools/staging/launch_checks.js https://<site>.webflow.io pages.txt \
      --axe <scratch>/package/axe.min.js --external --md launch-checks.md

| Check | Finds | Fix |
|---|---|---|
| `unnamed-div` | A wrapper div with no class, at any level | Name it, or delete it (README 3a) |
| `empty-link` | A link that goes nowhere, folded and hidden lists included | Set the link. In a nested collection list this can need the Designer |
| `missing-photo` | An image with no source, or one that does not load | Fill the CMS image field, or hide the element when it is empty |
| `label` | A field whose label does not select it | Set the label's For to the field's ID |
| `focus` | A link, button or field with no brand outline | `focus-visible` state (README 10a) |
| `sideways-row` | A row that scrolls sideways with no fade | Mask fade on the row |
| `cut-list` | A fixed height that slices through a list or text | Show whole items, the rest behind a button |
| `dead-link` | An outside link that answers 404 or 410 | Correct it in the CMS |
| `axe:...` | Accessibility scan findings | Fix natively. Scan the prototype too: faint colours start there |

`--ignore` takes a regex for differences the user has agreed to. The last lines say what did not run or could
not be reached: those are not passes.

## By hand
1. **CMS items.** For every collection that feeds a card: no empty image, no price that differs from its source,
   no link to an item the source has removed. If the source changes on its own, propose an update job.
2. **One shared class per control.** List each repeated control (topic buttons, filters, arrows, tabs) and the
   class it uses on each page. Two classes for one control is a finding (README 10a).

## Fixture
`tools/staging/fixtures/launch/` has one seeded fault per check, each marked `_bad`, next to a correct version.
Serve the folder and run the script on `/index.html` after changing it: every `_bad` item is reported.
