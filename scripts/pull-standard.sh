#!/usr/bin/env bash
# Refreshes this project's copy of the build standard from the starter repo
# (one4four/webflow-client-first, main). Replaces the rule files, the tools and the
# standard folder; PROJECT.md, .mcp.json, custom-code/ and anything else
# project-specific is left alone. Review with `git diff --staged`, then commit.
#
# Safe by design:
# - A file that exists only in this project (not in the starter) is never touched.
# - It stops if any file it would replace has changes that are not committed yet,
#   so nothing is lost that git cannot give back. Commit or stash first, or pass --force.
# - Before replacing, it lists every file under these paths that this project
#   changed in its own commits, so a local edit to a tool is seen, not silently lost.
#   Local edits to the standard belong in the starter (docs/lessons-back.md).
#
# Usage: scripts/pull-standard.sh [--force]
set -euo pipefail
cd "$(dirname "$0")/.."

FORCE=0; [ "${1:-}" = "--force" ] && FORCE=1
UPSTREAM_URL="${UPSTREAM_URL:-https://github.com/one4four/webflow-client-first.git}"
RULE_PATHS=(CLAUDE.md README.md SKILL.md docs views reference templates scripts tools standard)

dirty="$(git status --porcelain -- "${RULE_PATHS[@]}" | grep -v '^??' || true)"
if [ -n "$dirty" ] && [ "$FORCE" -ne 1 ]; then
  echo "These files have changes that are not committed. Commit or stash them, or re-run with --force:" >&2
  echo "$dirty" >&2; exit 1
fi

git remote get-url upstream >/dev/null 2>&1 || git remote add upstream "$UPSTREAM_URL"
git fetch upstream main

# Files this project has that differ from the starter and that the starter also has: these get replaced.
changed="$(git diff --name-only HEAD upstream/main -- "${RULE_PATHS[@]}" | while read -r f; do
  git cat-file -e "upstream/main:$f" 2>/dev/null && git cat-file -e "HEAD:$f" 2>/dev/null && echo "$f"; done || true)"
# Of those, the ones this project edited itself (last commit to the file is not in the starter's history).
local_edits=""
for f in $changed; do
  c="$(git log -1 --format=%H -- "$f")"
  git merge-base --is-ancestor "$c" upstream/main 2>/dev/null || local_edits="$local_edits$f"$'\n'
done
if [ -n "$local_edits" ]; then
  echo "Edited in this project and about to be replaced by the starter's version (old versions stay in git history):"
  printf '%s' "$local_edits" | sed 's/^/  /'
  echo "If an edit is a real improvement, send it to the starter: docs/lessons-back.md"
fi

git checkout upstream/main -- "${RULE_PATHS[@]}"
echo "Standard updated from the starter: $(git show -s --format='%h %s' upstream/main)"
echo "Version: $(cat standard/VERSION 2>/dev/null || echo unknown). Record it in PROJECT.md. Review with: git diff --staged"
