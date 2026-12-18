#!/usr/bin/env python3
"""Read-back gate: compare what was sent to Webflow with what Webflow holds.

Runs in two places:

  gate   BEFORE a whtml/element build. Fails if the HTML about to be sent has
         anything the importer is known to drop or corrupt (stripped-icon
         placeholders, inline elements nested in inline elements, a section
         root that lost its colour-mode class).

         python3 tools/spec/readback_check.py gate <section.html>... [--spec-page page.html]

  diff   AFTER the build, per section, against a Webflow element tree saved
         from data_element_tool get_all_elements / query_elements (JSON).
         Fails on: text that differs, importer placeholders (##INLINE..,
         data-svg), and missing svg / img / video / link / heading / form
         counts. Optional --styles (query_styles JSON with properties) also
         checks that every section whose spec carries a colour mode has a
         colour and background bound on its section class.

         python3 tools/spec/readback_check.py diff <section.html> <webflow-tree.json> [--styles styles.json]

Exit code 0 = clean, 1 = defects (printed as a table). Standard library only.
Why it exists (EH, Dec 18 2026): 31 icons were stripped and never re-added,
a headline came back as "Your life. ##INLINE0##", and 45 sections lost their
colour-mode paint. Every one of those passed a style read-back. None would
have passed this.
"""
import json
import re
import sys
from html.parser import HTMLParser

INLINE = {"a", "abbr", "b", "bdi", "bdo", "cite", "code", "data", "dfn", "em", "i", "kbd",
          "mark", "q", "s", "samp", "small", "span", "strong", "sub", "sup", "time", "u", "var"}
TEXT = {"p", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "label", "figcaption", "dt", "dd"}
BLOCK = {"div", "section", "ul", "ol", "nav", "header", "footer", "figure", "form", "table", "aside", "article"}
COUNT_TAGS = {"svg", "img", "video", "a", "h1", "h2", "h3", "h4", "h5", "h6", "form",
              "input", "textarea", "select", "button", "ul", "ol", "li", "em", "strong", "span"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source",
        "track", "wbr", "path", "circle", "rect", "line", "polyline", "polygon", "ellipse", "use", "stop"}
PLACEHOLDER_RE = re.compile(r"##INLINE\d*##")


def norm(text):
    return re.sub(r"[\s\u200b]+", " ", text).strip()


class Spec(HTMLParser):
    """Text, tag counts, nesting faults and root classes of one spec fragment."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.text, self.faults = [], [], []
        self.counts = {t: 0 for t in COUNT_TAGS}
        self.root_classes = None
        self.in_svg = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.root_classes is None and tag == "section":
            self.root_classes = (a.get("class") or "").split()
        if tag in self.counts and not self.in_svg:
            self.counts[tag] += 1
        if "data-svg" in a:
            self.faults.append(("placeholder", f"data-svg={a['data-svg']} (stripped icon never re-added)"))
        in_text = any(t in TEXT for t, _ in self.stack)
        if tag in INLINE and in_text and self.stack and self.stack[-1][0] in INLINE:
            self.stack[-1][1]["__inline_child"] = tag
        if tag in BLOCK and in_text:
            outer = next(t for t, _ in reversed(self.stack) if t in TEXT)
            self.faults.append(("block-in-text", f"<{tag}> inside <{outer}>: the importer splits the text element and orphans what follows; make the outer a div or the inner a span/svg"))
        if tag == "svg":
            self.in_svg += 1
        if tag not in VOID:
            self.stack.append((tag, a))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1][0] == tag:
            self.stack.pop()
        if tag == "svg":
            self.in_svg -= 1

    def handle_endtag(self, tag):
        if tag == "svg":
            self.in_svg -= 1
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                a = self.stack[i][1]
                if a.get("__inline_child") and a.get("__text"):
                    self.faults.append(("nested-inline", f"<{a['__inline_child']}> inside <{tag}> that also holds text: "
                                        "whtml turns it into ##INLINE##; insert the outer with its text, then append the inner"))
                del self.stack[i:]
                break

    def handle_data(self, data):
        if data.strip() and self.stack and self.stack[-1][0] in INLINE:
            self.stack[-1][1]["__text"] = True
        if not self.in_svg:
            self.text.append(data)


def parse_spec(path):
    p = Spec()
    p.feed(open(path, encoding="utf-8").read())
    return p


# Webflow element types to the tag they render
WF_TYPE_TAG = {"Image": "img", "Link": "a", "LinkBlock": "a", "Button": "a", "TextLink": "a",
               "List": "ul", "ListItem": "li", "FormForm": "form", "FormTextInput": "input",
               "FormTextarea": "textarea", "FormSelect": "select", "FormButton": "button",
               "Emphasized": "em", "Strong": "strong", "Span": "span", "Video": "video",
               "BackgroundVideoWrapper": "video"}


def walk_wf(node, out):
    t = node.get("type", "")
    settings = node.get("settings") or {}
    tag = settings.get("tag") or WF_TYPE_TAG.get(t)
    if t == "Heading":
        tag = f"h{settings.get('headingLevel', 2)}"
    if t == "DOM" and (settings.get("dom") or {}).get("tag"):
        tag = settings["dom"]["tag"]
    if tag == "svg":
        out["counts"]["svg"] = out["counts"].get("svg", 0) + 1
        return  # svg children are drawing, not content
    if tag:
        out["counts"][tag] = out["counts"].get(tag, 0) + 1
    attrs = node.get("attributes") or {}
    if "data-svg" in attrs:
        out["faults"].append(("placeholder", f"data-svg={attrs['data-svg']} still in Webflow"))
    if t == "String":
        txt = node.get("textContent", "")
        if PLACEHOLDER_RE.search(txt):
            out["faults"].append(("placeholder", f"importer placeholder in text: {txt!r}"))
        out["text"].append(txt)
        out["text"].append(" ")
    for c in node.get("children") or []:
        walk_wf(c, out)


def find_section(tree, cls):
    """First node whose styleNames start with cls (the section root)."""
    stack = [tree] if isinstance(tree, dict) else list(tree)
    while stack:
        n = stack.pop(0)
        if not isinstance(n, dict):
            continue
        if (n.get("styleNames") or [None])[0] == cls:
            return n
        for k in ("data", "matches", "children", "result"):
            v = n.get(k)
            if isinstance(v, list):
                stack.extend(v)
            elif isinstance(v, dict):
                stack.append(v)
    return None


def gate(paths):
    rows = []
    for p in paths:
        s = parse_spec(p)
        for kind, detail in s.faults:
            rows.append((p, kind, detail))
        roots = s.root_classes or []
        if roots and roots[0].startswith("section_") and not any(c.startswith("color-mode-") for c in roots):
            rows.append((p, "no-colour-mode", f"section root '{' '.join(roots)}' has no color-mode-* class: "
                         "the compiler must carry the mode (variable mode + color + background on the section class)"))
    return rows


def diff(spec_path, tree_path, styles_path=None):
    rows = []
    s = parse_spec(spec_path)
    cls = (s.root_classes or [""])[0]
    tree = json.load(open(tree_path, encoding="utf-8"))
    node = find_section(tree, cls)
    if node is None:
        return [(spec_path, "missing", f"no element with class {cls} in {tree_path}")]
    wf = {"counts": {}, "faults": [], "text": []}
    walk_wf(node, wf)
    for kind, detail in wf["faults"]:
        rows.append((cls, kind, detail))
    st, wt = norm("".join(s.text)), norm("".join(wf["text"]))
    if st != wt:
        i = next((k for k in range(min(len(st), len(wt))) if st[k] != wt[k]), min(len(st), len(wt)))
        rows.append((cls, "text", f"first difference at char {i}: spec {st[max(0, i-30):i+40]!r} / webflow {wt[max(0, i-30):i+40]!r}"))
    for tag, n in sorted(s.counts.items()):
        got = wf["counts"].get(tag, 0)
        if n and got < n:
            rows.append((cls, "count", f"<{tag}> spec {n}, webflow {got}"))
    if styles_path:
        mode = next((c for c in (s.root_classes or []) if c.startswith("color-mode-")), None)
        styles = json.load(open(styles_path, encoding="utf-8"))
        props = {}
        for m in find_all_styles(styles):
            if m.get("name") == cls and not m.get("isComboClass"):
                props = ((m.get("properties") or {}).get("base") or {}).get("properties") or {}
        if mode and mode != "color-mode-cream":
            if not any(k.startswith("---mode--") for k in props):
                rows.append((cls, "colour-mode", f"spec {mode}, no variable mode on .{cls}"))
        if mode:
            for need in ("color", "background-color"):
                if need not in props:
                    rows.append((cls, "colour-mode", f"spec {mode}, .{cls} has no {need} bound (mode switches but nothing paints)"))
    return rows


def find_all_styles(obj):
    if isinstance(obj, dict):
        if "selector" in obj and "name" in obj:
            yield obj
        for v in obj.values():
            yield from find_all_styles(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from find_all_styles(v)


def report(rows):
    if not rows:
        print("clean")
        return 0
    print("| where | kind | detail |\n|---|---|---|")
    for r in rows:
        print("| " + " | ".join(str(x).replace("|", "/") for x in r) + " |")
    print(f"\n{len(rows)} defect(s)")
    return 1


def main(argv):
    if len(argv) < 2 or argv[0] not in ("gate", "diff"):
        print(__doc__)
        return 2
    if argv[0] == "gate":
        return report(gate(argv[1:]))
    args = argv[1:]
    styles = None
    if "--styles" in args:
        i = args.index("--styles")
        styles = args[i + 1]
        del args[i:i + 2]
    return report(diff(args[0], args[1], styles))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
