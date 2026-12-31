#!/usr/bin/env python3
"""wfspec: the One4Four prototype-to-Webflow toolchain.

Phase 1 ships one command:

    python3 -I tools/wfspec.py lint <site-dir> [--json out.json] [--md out.md] [--ignore GLOB ...]

`lint` reads every .css and .html file in a prototype (or a spec-rendered page) and reports
everything Webflow cannot build natively, or that our standard forbids, before anyone builds it.
Each finding carries the door it needs from standard/capability-matrix.json (api, designer,
embed, not-native). Exit code 1 when there are errors, so it can gate a build.

Standard library only. Rules are listed in RULES below and documented in docs/linter.md.
"""
import argparse
import fnmatch
import json
import os
import re
import sys
from collections import Counter, defaultdict
from html.parser import HTMLParser

HERE = os.path.dirname(os.path.abspath(__file__))
MATRIX = os.path.join(HERE, "..", "standard", "capability-matrix.json")

# rule id: (severity, title, capability-matrix id or None)
RULES = {
    "WF001": ("error", "Raw colour on a class (link a semantic variable)", None),
    "WF002": ("error", "Primitive colour variable on a class (link a Colour Mode token)", None),
    "WF003": ("info", "Shorthand property (compiler expands to longhands)", "styles.longhand"),
    "WF004": ("info", "row-gap/column-gap (compiler writes grid-row-gap/grid-column-gap)", "styles.gap"),
    "WF010": ("error", "::before/::after (not native: real element or approved embed)", "styles.pseudo-element"),
    "WF011": ("warning", "box-shadow (Designer pass item)", "styles.box-shadow"),
    "WF012": ("warning", "@keyframes/animation (rebuild as IX3, or approved embed)", "styles.keyframes"),
    "WF013": ("error", "!important (not native)", "styles.important"),
    "WF014": ("error", "Media query outside Webflow breakpoints", "styles.breakpoints"),
    "WF015": ("error", "Selector Webflow cannot express (descendant, child, sibling, :not, attribute...)", "styles.descendant-selector"),
    "WF016": ("error", "vw font-size outside a heading/display style (README 20)", None),
    "WF017": ("warning", "px length other than 1-2px borders/hairlines or shadows (use rem)", None),
    "WF018": ("error", "Line-height unitless or % (README 12b: rem/em variable on the 0.125 grid)", None),
    "WF019": ("warning", "vh unit (use min-height in svh/dvh)", None),
    "WF020": ("warning", "clamp()/min()/max() (display type only, README 20)", None),
    "WF021": ("warning", "Class name not Client-First (lowercase, hyphens, one underscore folder)", None),
    "WF030": ("error", "Inline style attribute (every style is a class)", "elements.inline-style"),
    "WF031": ("error", "<style> block inside a page", None),
    "WF032": ("warning", "Page script (custom code: needs an approved snippet)", None),
    "WF033": ("warning", "Class used in HTML but defined in no stylesheet (Webflow drops unknown classes)", "elements.whtml"),
    "WF034": ("warning", "Div with no class (README 3a: no unnamed Div Blocks)", None),
    "WF035": ("warning", "More than 2 is-* combos on one element", None),
    "WF036": ("error", "Inline element nested in an inline that also holds text, inside a text element (whtml writes ##INLINE##)", "elements.whtml"),
    "WF037": ("error", "Block element inside a text element (importer splits the paragraph and orphans the rest)", "elements.whtml"),
    "WF038": ("error", "Stripped-asset placeholder (data-svg) left in the spec", None),
    "WF039": ("warning", "Webflow runtime default not overridden (w-dropdown margins, dropdown icon position, toggle padding)", None),
    "WF040": ("error", "Attribute/wildcard rule paints colour (compiler must carry it onto each class: compile_styles --site)", None),
    "WF041": ("error", "Grid without explicit columns and rows (the Designer canvas defaults it to 2 x 2; published CSS does not)", None),
    "WF042": ("error", "grid-column 1 / -1 (use span N at each breakpoint)", None),
    "WF043": ("error", "Fieldset styled as a grid (the Designer canvas cannot lay it out: use wrapping flex)", None),
    "WF044": ("error", "Video with no <source> (the Designer canvas shows a 75px placeholder box)", "elements.whtml"),
    "WF045": ("warning", "Empty span: build it with data_whtml_builder (native Span), never a custom-tag element, or the Designer canvas shows a 75px box", "elements.whtml"),
    "WF046": ("error", "Text tag used as a wrapper: a span holding only elements, no text of its own (Webflow builds a text element: use a div)", "elements.whtml"),
    "WF047": ("warning", "SVG vector-effect (the import drops it and line weights scale with the icon: set it on the shapes after the build)", "elements.whtml"),
}

# door shown when the rule's matrix row describes the native feature, not the finding
DOOR_OVERRIDE = {"WF014": "not-native (prefers-reduced-motion: embed)", "WF033": "standard", "WF015": "not-native (combo, variant or IX3)"}

SHORTHANDS = {"flex", "transition", "padding", "margin", "border", "background", "font", "inset",
              "gap", "animation", "border-radius", "grid-area", "grid-template", "place-items",
              "place-content", "place-self", "outline", "list-style", "overflow", "text-decoration",
              "border-top", "border-bottom", "border-left", "border-right", "flex-flow", "columns"}
ALLOWED_MEDIA = {
    "(max-width:991px)", "(max-width:767px)", "(max-width:479px)",
    "(min-width:1280px)", "(min-width:1440px)", "(min-width:1920px)",
}
NATIVE_PSEUDO = {"hover", "active", "focus", "focus-visible", "focus-within", "visited",
                 "placeholder", "first-child", "last-child", "nth-child(odd)", "nth-child(even)",
                 "empty", ":placeholder"}
TAGS = {"html", "body", "h1", "h2", "h3", "h4", "h5", "h6", "p", "a", "ul", "ol", "li", "img",
        "blockquote", "figure", "figcaption", "label", "strong", "em", "small", "sup", "sub",
        "code", "pre", "hr", "button", "input", "select", "textarea", "address", "*", "svg"}
COLOR_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")
CLIENT_FIRST_RE = re.compile(r"^(is-)?[a-z0-9]+(-[a-z0-9]+)*(_[a-z0-9]+(-[a-z0-9]+)*)?$")
TEXT_TAGS = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "label", "figcaption", "dt", "dd"}
BLOCK_TAGS = {"div", "section", "ul", "ol", "nav", "header", "footer", "figure", "form", "table", "aside", "article"}
INLINE_TAGS = {"a", "abbr", "b", "cite", "code", "em", "i", "mark", "q", "s", "small", "span", "strong", "sub", "sup", "time", "u"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr",
             "path", "circle", "rect", "line", "polyline", "polygon", "ellipse", "use", "stop"}
# Webflow runtime CSS the prototype does not load: a class on these must override the listed properties
RUNTIME_DEFAULTS = {
    "w-dropdown": ("margin-left", "margin-right"),
    "w-icon-dropdown-toggle": ("position", "margin-right"),
    "w-dropdown-toggle": ("padding-right",),
}
HEADING_HINT = re.compile(r"heading|display|^h[1-6]$")


def strip_comments(css):
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def parse_css(css):
    """Yield (media, selector, body, line) for each style rule; ('@keyframes', name, body, line) too."""
    css = strip_comments(css)
    out = []

    def walk(text, offset, media):
        i, n = 0, len(text)
        while i < n:
            j = text.find("{", i)
            if j == -1:
                return
            prelude = text[i:j].strip()
            # find the matching brace
            depth, k = 1, j + 1
            while k < n and depth:
                if text[k] == "{":
                    depth += 1
                elif text[k] == "}":
                    depth -= 1
                k += 1
            body = text[j + 1:k - 1]
            line = css.count("\n", 0, offset + i + (len(text[i:j]) - len(text[i:j].lstrip()))) + 1
            # a prelude can carry a stray ';' from @import/@charset lines before it
            if ";" in prelude:
                prelude = prelude.rsplit(";", 1)[1].strip()
            if prelude.startswith("@media"):
                walk(body, offset + j + 1, prelude)
            elif prelude.startswith("@keyframes") or prelude.startswith("@-webkit-keyframes"):
                out.append((media, prelude, "", line))
            elif prelude.startswith("@supports"):
                walk(body, offset + j + 1, media)
            elif prelude.startswith("@font-face") or prelude.startswith("@page"):
                pass
            elif prelude:
                out.append((media, prelude, body, line))
            i = k

    walk(css, 0, None)
    return out


def declarations(body):
    for part in body.split(";"):
        if ":" not in part:
            continue
        prop, val = part.split(":", 1)
        prop, val = prop.strip().lower(), val.strip()
        if prop:
            yield prop, val


def norm_media(m):
    return re.sub(r"\s+", "", m[len("@media"):]).lower()


def selector_problems(sel):
    """Return a reason string if a single selector can't be a Webflow class/tag/state style."""
    s = sel.strip()
    if s in (":root", "html", "body") or s in TAGS:
        return None
    if re.search(r"\[[^\]]*\]", s):
        return "attribute selector"
    if re.search(r"\s*[>+~]\s*", s) or " " in s:
        return "descendant/child/sibling selector"
    m = re.match(r"^((?:\.[A-Za-z0-9_-]+)+|[a-z][a-z0-9]*)((?::{1,2}[a-z-]+(?:\([^)]*\))?)*)$", s)
    if not m:
        return "unparsed selector"
    for p in re.findall(r":{1,2}([a-z-]+(?:\([^)]*\))?)", m.group(2)):
        if p in ("before", "after"):
            continue  # WF010 handles these
        if p not in NATIVE_PSEUDO:
            return ":" + p
    return None


class PageScan(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.findings = []  # (rule, line, detail)
        self.classes = Counter()
        self.in_style = False
        self.stack = []  # [tag, has_text, inline_child]
        self.runtime = []  # (line, runtime class, own classes)
        self.fieldsets = []  # (line, classes) for WF043
        self.vector_effects = []  # lines, for WF047

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        line = self.getpos()[0]
        if "style" in a and a["style"] and a["style"].strip():
            self.findings.append(("WF030", line, f"<{tag} style=\"{a['style'][:60]}\">"))
        if tag == "style":
            self.findings.append(("WF031", line, "<style>"))
        if tag == "script":
            src = a.get("src") or "inline"
            if a.get("type") not in ("application/ld+json",):
                self.findings.append(("WF032", line, f"script {src}"))
        cls = (a.get("class") or "").split()
        for c in cls:
            self.classes[c] += 1
        if tag == "div" and not cls:
            self.findings.append(("WF034", line, "<div>"))
        if sum(1 for c in cls if c.startswith("is-")) > 2:
            self.findings.append(("WF035", line, " ".join(cls)))
        for rc in RUNTIME_DEFAULTS:
            if rc in cls:
                self.runtime.append((line, rc, [c for c in cls if not c.startswith("w-")]))
        if tag == "fieldset" and cls:
            self.fieldsets.append((line, cls))
        if self.stack and (self.stack[-1][0] != "video" or tag == "source"):
            self.stack[-1][4] = True
        if "data-svg" in a:
            self.findings.append(("WF038", line, f"data-svg={a['data-svg']}"))
        if "vector-effect" in a:
            self.vector_effects.append(line)
        if self.stack:
            self.stack[-1][5] += 1
        in_text = any(f[0] in TEXT_TAGS for f in self.stack)
        if in_text and tag in BLOCK_TAGS:
            self.findings.append(("WF037", line, f"<{tag}> in <{next(f[0] for f in reversed(self.stack) if f[0] in TEXT_TAGS)}>"))
        if in_text and tag in INLINE_TAGS and self.stack and self.stack[-1][0] in INLINE_TAGS:
            self.stack[-1][2] = tag
        if tag not in VOID_TAGS:
            self.stack.append([tag, False, None, line, False, 0, a.get("class") or ""])

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                t, has_text, child, line, content, kids, cls = self.stack[i]
                if has_text and child:
                    self.findings.append(("WF036", line, f"<{child}> inside <{t}> with text"))
                if t in ("span", "video") and not content:
                    self.findings.append(("WF045", line, "empty <span>") if t == "span" else ("WF044", line, "<video> with no <source>"))
                # a div is not valid inside a text tag, a button or a summary, so a span wrapper is right there
                if t == "span" and kids and not has_text and not any(f[0] in TEXT_TAGS | {"button", "summary"} for f in self.stack[:i]):
                    self.findings.append(("WF046", line, f"<span class=\"{cls}\"> wraps {kids} element(s)"))
                del self.stack[i:]
                break

    def handle_data(self, data):
        if data.strip() and self.stack and self.stack[-1][0] != "video":
            self.stack[-1][4] = True
        if data.strip() and self.stack and self.stack[-1][0] in INLINE_TAGS:
            self.stack[-1][1] = True


RUNTIME_SEEN = set()
CLASS_PROPS = {}  # simple .class selector -> properties it sets (for WF039)
GRID_CLASSES = set()  # classes that set display: grid (for WF043)


def lint_css(path, text, findings, defined, primitives):
    rules = parse_css(text)
    for media, prelude, body, line in rules:
        if prelude.startswith("@"):
            findings.append(("WF012", path, line, prelude[:60]))
            continue
        if media:
            nm = norm_media(media)
            if nm not in ALLOWED_MEDIA:
                rule = "WF014"
                findings.append((rule, path, line, media[:80]))
        sels = [s.strip() for s in prelude.split(",") if s.strip()]
        for s in sels:
            for c in re.findall(r"\.([A-Za-z0-9_-]+)", s):
                defined.add(c)
                if not CLIENT_FIRST_RE.match(c):
                    findings.append(("WF021", path, line, "." + c))
            if re.search(r"::?(before|after)\b", s):
                findings.append(("WF010", path, line, s[:80]))
            why = selector_problems(s)
            if why:
                findings.append(("WF015", path, line, f"{s[:70]}  ({why})"))
        is_root = all(s in (":root", "html") for s in sels)
        props_here = {pp for pp, _ in declarations(body)}
        if any("[" in x for x in sels) and props_here & {"color", "background-color", "background"}:
            findings.append(("WF040", path, line, f"{prelude[:70]}"))
        for x in sels:
            m = re.fullmatch(r"\.([A-Za-z0-9_-]+)", x)
            if m:
                CLASS_PROPS.setdefault(m.group(1), set()).update(props_here)
                if any(k in props_here for k in ("margin", "padding", "inset")):
                    CLASS_PROPS[m.group(1)].update({"margin-left", "margin-right", "padding-right", "position"})
        heading_sel = any(HEADING_HINT.search(c) for s in sels for c in re.findall(r"[.]?([A-Za-z0-9_-]+)", s))
        decl = dict(declarations(body))
        is_grid = "grid" in decl.get("display", "").lower()
        if not is_root and (is_grid or "grid-template-columns" in decl):
            missing = [n for n in ("grid-template-columns", "grid-template-rows") if n not in decl]
            if missing:
                findings.append(("WF041", path, line, f"{prelude[:60]}: add {', '.join(missing)}"))
        if is_grid:
            for x in sels:
                GRID_CLASSES.update(re.findall(r"\.([A-Za-z0-9_-]+)", x))
                if re.search(r"(^|[\s>+~])fieldset\b", x):
                    findings.append(("WF043", path, line, x[:60]))
        if re.search(r"1\s*/\s*-1", decl.get("grid-column", "") + " " + decl.get("grid-area", "")):
            findings.append(("WF042", path, line, f"{prelude[:60]} grid-column: {decl.get('grid-column', '')}"))
        for prop, val in declarations(body):
            low = val.lower()
            if prop.startswith("--"):
                continue  # token definitions are checked by the spec, not here
            if is_root:
                continue
            if "!important" in low:
                findings.append(("WF013", path, line, f"{prop}: {val[:50]}"))
            if COLOR_RE.search(val) and prop not in ("box-shadow",):
                findings.append(("WF001", path, line, f"{prop}: {val[:50]}"))
            for v in re.findall(r"var\(\s*(--[A-Za-z0-9_-]+)", val):
                if v in primitives:
                    findings.append(("WF002", path, line, f"{prop}: var({v})"))
            if prop in SHORTHANDS:
                findings.append(("WF003", path, line, f"{prop}: {val[:50]}"))
            if prop in ("row-gap", "column-gap"):
                findings.append(("WF004", path, line, prop))
            if prop == "box-shadow" and low not in ("none", "0", "initial", "unset"):
                findings.append(("WF011", path, line, f"{val[:50]}"))
            if prop in ("animation", "animation-name"):
                findings.append(("WF012", path, line, f"{prop}: {val[:50]}"))
            if prop == "font-size" and "vw" in low and not heading_sel:
                findings.append(("WF016", path, line, f"{prelude[:40]} font-size: {val}"))
            if prop not in ("box-shadow", "text-shadow") and not prop.startswith("border") and prop != "outline-offset":
                for num in re.findall(r"(-?\d*\.?\d+)px", low):
                    if abs(float(num)) > 2:
                        findings.append(("WF017", path, line, f"{prop}: {val[:50]}"))
                        break
            if prop == "line-height":
                if re.fullmatch(r"-?\d*\.?\d+", low.strip()) or low.strip().endswith("%"):
                    findings.append(("WF018", path, line, f"line-height: {val}"))
            if re.search(r"\d(vh)\b", low):
                findings.append(("WF019", path, line, f"{prop}: {val[:50]}"))
            if re.search(r"\b(clamp|min|max)\(", low):
                findings.append(("WF020", path, line, f"{prop}: {val[:50]}"))


def find_primitives(css_texts):
    """A custom property whose value is a raw colour is a primitive; one that aliases var() is semantic."""
    prims = set()
    for text in css_texts:
        for m in re.finditer(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;}{]+)", strip_comments(text)):
            name, val = m.group(1), m.group(2)
            if COLOR_RE.search(val) and "var(" not in val:
                prims.add(name)
    return prims


def lint(site, ignore):
    files = []
    for root, dirs, names in os.walk(site):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for n in names:
            p = os.path.join(root, n)
            rel = os.path.relpath(p, site)
            if any(fnmatch.fnmatch(rel, g) for g in ignore):
                continue
            if n.endswith((".css", ".html")):
                files.append((rel, p))
    css = {rel: open(p, encoding="utf-8", errors="replace").read() for rel, p in files if rel.endswith(".css")}
    primitives = find_primitives(css.values())
    findings, defined = [], set()
    for rel, text in css.items():
        lint_css(rel, text, findings, defined, primitives)
    used = Counter()
    pages = 0
    for rel, p in files:
        if not rel.endswith(".html"):
            continue
        pages += 1
        scan = PageScan()
        text = open(p, encoding="utf-8", errors="replace").read()
        # page-level <style> blocks also define classes
        for block in re.findall(r"<style[^>]*>(.*?)</style>", text, flags=re.S | re.I):
            for c in re.findall(r"\.([A-Za-z][A-Za-z0-9_-]*)", strip_comments(block)):
                defined.add(c)
        try:
            scan.feed(text)
        except Exception as e:  # malformed page: report, carry on
            findings.append(("WF031", rel, 0, f"parse error {e}"))
        for rule, line, detail in scan.findings:
            findings.append((rule, rel, line, detail))
        for line, rc, own in scan.runtime:
            key = (rc, tuple(own))
            if key in RUNTIME_SEEN:
                continue
            RUNTIME_SEEN.add(key)
            have = set().union(*(CLASS_PROPS.get(c, set()) for c in own)) if own else set()
            missing = [pp for pp in RUNTIME_DEFAULTS[rc] if pp not in have]
            if missing:
                findings.append(("WF039", rel, line, f".{rc} on .{'.'.join(own) or '(no class)'}: override {', '.join(missing)}"))
        if scan.vector_effects:
            findings.append(("WF047", rel, scan.vector_effects[0], f"{len(scan.vector_effects)} shape(s) on this page"))
        for line, cls in scan.fieldsets:
            if GRID_CLASSES & set(cls):
                findings.append(("WF043", rel, line, "fieldset ." + ".".join(cls)))
        used.update(scan.classes)
    for c, n in sorted(used.items()):
        if c not in defined and not c.startswith(("w-", "w--")):
            findings.append(("WF033", "(pages)", 0, f".{c} used {n}x"))
    return {
        "site": os.path.abspath(site),
        "pages": pages,
        "stylesheets": len(css),
        "classes_defined": len(defined),
        "classes_used": len(used),
        "primitive_tokens": sorted(primitives),
        "findings": [{"rule": r, "file": f, "line": l, "detail": d} for r, f, l, d in findings],
    }


def summarise(report, matrix):
    by_rule = Counter(f["rule"] for f in report["findings"])
    status = {i["id"]: i["status"] for i in matrix.get("items", [])}
    rows = []
    for rule, n in sorted(by_rule.items()):
        sev, title, cap = RULES[rule]
        rows.append({"rule": rule, "severity": sev, "count": n, "title": title,
                     "door": DOOR_OVERRIDE.get(rule) or (status.get(cap, "standard") if cap else "standard")})
    return rows


def to_markdown(report, rows):
    sev_n = Counter()
    for r in rows:
        sev_n[r["severity"]] += r["count"]
    out = [f"# wfspec lint report", "",
           f"Site: `{report['site']}`  ",
           f"{report['pages']} pages, {report['stylesheets']} stylesheets, "
           f"{report['classes_defined']} classes defined, {report['classes_used']} used in pages, "
           f"{len(report['primitive_tokens'])} primitive colour tokens.", "",
           f"**{sev_n['error']} errors, {sev_n['warning']} warnings, {sev_n['info']} info.**", "",
           "| Rule | Severity | Count | Door | What |", "|---|---|---|---|---|"]
    for r in sorted(rows, key=lambda r: ({"error": 0, "warning": 1, "info": 2}[r["severity"]], -r["count"])):
        out.append(f"| {r['rule']} | {r['severity']} | {r['count']} | {r['door']} | {r['title']} |")
    out += ["", "Door: api = compiler can build it; designer = Designer pass item; embed = needs an approved snippet; "
            "not-native = redesign; standard = our own rule (README).", ""]
    grouped = defaultdict(list)
    for f in report["findings"]:
        grouped[f["rule"]].append(f)
    for rule in sorted(grouped):
        items = grouped[rule]
        out.append(f"## {rule} {RULES[rule][1]} ({len(items)})")
        for f in items[:15]:
            loc = f"{f['file']}:{f['line']}" if f["line"] else f["file"]
            out.append(f"- `{loc}` {f['detail']}")
        if len(items) > 15:
            out.append(f"- ...and {len(items) - 15} more (see the JSON report)")
        out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="wfspec")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("lint", help="lint a prototype folder against Webflow capabilities and the standard")
    lp.add_argument("site")
    lp.add_argument("--json")
    lp.add_argument("--md")
    lp.add_argument("--ignore", nargs="*", default=[], help="glob(s) relative to the site, e.g. 'notes/*'")
    args = ap.parse_args(argv)
    matrix = json.load(open(MATRIX)) if os.path.exists(MATRIX) else {}
    report = lint(args.site, args.ignore)
    rows = summarise(report, matrix)
    report["summary"] = rows
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(report, fh, indent=1)
    md = to_markdown(report, rows)
    if args.md:
        with open(args.md, "w") as fh:
            fh.write(md)
    else:
        print(md.split("\n## ")[0])
    return 1 if any(r["severity"] == "error" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
