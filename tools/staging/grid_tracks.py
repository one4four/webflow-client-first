#!/usr/bin/env python3
"""Find classes that look right on the published site but break in the Webflow Designer.

The Designer gives any grid without explicit tracks a default of 2 columns by 2 rows.
Published CSS does not, so a staging comparison cannot see it.

Usage: python3 tools/staging/grid_tracks.py <published-css-file>  (the site CSS file linked from a staging page)
Lists every rule that sets display: grid without grid-template-columns or
grid-template-rows, and every breakpoint rule that changes columns without rows.
"""
import re
import sys


def rules(css, media=""):
    pos = 0
    while (brace := css.find("{", pos)) >= 0:
        selector = css[pos:brace].strip()
        depth, end = 1, brace + 1
        while depth and end < len(css):
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        body = css[brace + 1:end - 1]
        if selector.startswith("@media"):
            yield from rules(body, selector)
        elif not selector.startswith("@"):
            yield media, selector, body
        pos = end


def main(path):
    found = 0
    with open(path, encoding="utf-8") as f:
        css = f.read()
    for media, selector, body in rules(css):
        if ".w-" in selector:
            continue
        props = dict(
            (part.split(":", 1)[0].strip(), part.split(":", 1)[1].strip())
            for part in body.split(";") if ":" in part
        )
        is_grid = "grid" in props.get("display", "")
        columns, tracks = "grid-template-columns" in props, "grid-template-rows" in props
        if (is_grid and not (columns and tracks)) or (columns and not tracks):
            missing = [n for n, ok in (("columns", columns), ("rows", tracks)) if not ok]
            print(f"{media or 'base'} | {selector} | missing {', '.join(missing)}")
            found += 1
        if re.search(r"1\s*/\s*-1", props.get("grid-column", "") + props.get("grid-column-end", "")):
            print(f"{media or 'base'} | {selector} | spans 1 / -1, use span N")
            found += 1
    print(f"{found} found")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
