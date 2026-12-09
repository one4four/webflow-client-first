#!/usr/bin/env python3
"""Builds the project's Custom Code Snippets page (standard: docs/custom-code-snippets.md).

Reads custom-code/snippets.json and the readable source files it lists, then writes
custom-code/snippets.html: one self-contained page with a Copy button per snippet.

Usage (from the project copy's root):
  python3 scripts/build-snippets.py            # build custom-code/snippets.html
  python3 scripts/build-snippets.py --check    # print sizes only, write nothing
  python3 scripts/build-snippets.py --dir /path/to/custom-code   # a folder outside this repo

Each snippet's parts are joined with a blank line. A part can be wrapped:
  "style"  -> <style> ... </style>
  "script" -> <script> ... </script>
  "ldjson" -> <script type="application/ld+json"> ... </script>
"minify": true on a script part runs `npx --yes terser` when Node is available;
otherwise the readable code is used and a warning is printed.
Standard library only.
"""
import argparse
import datetime
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "templates", "custom-code-snippets.html")
CODE_DIR = os.path.join(ROOT, "custom-code")
MARKER = "/*__SNIPPET_DATA__*/"


def minify(code, name):
    if not shutil.which("npx"):
        print(f"  warning: npx not found, {name} left readable", file=sys.stderr)
        return code
    try:
        out = subprocess.run(
            ["npx", "--yes", "terser", "--compress", "passes=2", "--mangle", "--format", "comments=false"],
            input=code, capture_output=True, text=True, check=True, timeout=120,
        ).stdout
        return f"/* {name}, minified. Readable source: custom-code/{name} */\n{out.strip()}"
    except Exception as exc:  # keep the page buildable if terser fails
        print(f"  warning: terser failed on {name} ({exc}), left readable", file=sys.stderr)
        return code


def wrap(body, kind):
    if kind == "style":
        return f"<style>\n{body}\n</style>"
    if kind == "script":
        return f"<script>\n{body}\n</script>"
    if kind == "ldjson":
        return f'<script type="application/ld+json">\n{body}\n</script>'
    return body


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="print sizes, write nothing")
    ap.add_argument("--dir", help="custom-code folder to build (default: ./custom-code in this repo)")
    args = ap.parse_args()
    global CODE_DIR
    if args.dir:
        CODE_DIR = os.path.abspath(args.dir)
    manifest_path = os.path.join(CODE_DIR, "snippets.json")
    output_path = os.path.join(CODE_DIR, "snippets.html")

    with open(manifest_path, encoding="utf-8") as f:
        manifest = json.load(f)
    limit = int(manifest.get("limit", 50000))
    problems = 0
    snippets = []
    for s in manifest.get("snippets", []):
        parts, sources, newest = [], [], 0.0
        for p in s.get("parts", []):
            p = {"file": p} if isinstance(p, str) else p
            path = os.path.join(CODE_DIR, p["file"])
            if not os.path.exists(path):
                print(f"  missing source for {{{s['id']}}}: custom-code/{p['file']}", file=sys.stderr)
                problems += 1
                continue
            with open(path, encoding="utf-8") as f:
                body = f.read().strip()
            if p.get("minify"):
                body = minify(body, p["file"])
            parts.append(wrap(body, p.get("wrap")))
            sources.append(p["file"])
            newest = max(newest, os.path.getmtime(path))
        code = "\n\n".join(parts) + "\n"
        if len(code) > limit:
            problems += 1
        flag = "OVER LIMIT" if len(code) > limit else ("near limit" if len(code) > limit * 0.85 else "ok")
        print(f"{{{s['id']}}} {s['title']}: {len(code):,} / {limit:,} chars ({flag})")
        snippets.append({
            "id": s["id"], "group": s.get("group", "Snippets"), "title": s["title"],
            "dest": s["dest"], "mode": s.get("mode", "replace"), "note": s.get("note", ""),
            "status": s.get("status", ""),
            "sources": sources, "code": code,
            "updated": datetime.datetime.fromtimestamp(newest).strftime("%b %-d, %Y") if newest else "",
        })

    if args.check:
        return 1 if problems else 0

    data = {
        "project": manifest.get("project", ""), "site": manifest.get("site", ""),
        "intro": manifest.get("intro", ""), "steps": manifest.get("steps", []),
        "footer": manifest.get("footer", ""), "limit": limit,
        "sourceNote": "custom-code/", "snippets": snippets,
        "built": datetime.datetime.now().strftime("%b %-d, %Y %-I:%M %p"),
    }
    # Escape "</" so code containing </script> cannot close the JSON block early.
    payload = json.dumps(data, ensure_ascii=False, indent=1).replace("</", "<\\/")
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    if MARKER not in html:
        sys.exit("Template marker not found in templates/custom-code-snippets.html")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html.replace(MARKER, payload, 1))
    print(f"Wrote {output_path} ({len(snippets)} snippets).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
