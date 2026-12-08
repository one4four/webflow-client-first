---
name: webflow-client-first
description: Blake's (One4Four) Webflow build standard — Finsweet Client-First in the Relume Style Guide flavour, with section Components for client handoff. Use for any Webflow build, Webflow build spec, class list, "how do I build this in Webflow" question, Webflow MCP/API work, or converting a mockup to Webflow. Brand-agnostic: brand values come from the brand's own design system.
---

# Webflow Client-First Reference

1. Read `CLAUDE.md` first. It holds the prime directives, the section done checklist and the process rules. Follow it for the whole task.
2. Before you name a class, pick a unit or build a section, read the relevant section of `README.md`, which is the full spec. Before any MCP/API build, read §19 (gotchas).
3. The `views/` HTML files are visual renderings for people. Don't read rules from them.
4. `reference/` is comparison material only. Never follow it.
5. Starting a new project or connecting one to Webflow: follow "New project setup" in `CLAUDE.md` (it runs `scripts/new-project.sh`, then `docs/webflow-project-connection.md`). In a project copy, read `PROJECT.md` for the site details.
6. Custom code: every approved snippet is a source file in `custom-code/` and a card on the project's Custom Code Snippets page. Follow `docs/custom-code-snippets.md` whenever code is added, changed, retired or found in Webflow.
7. Mockups only need to look right for the brand. Exact Client-First naming applies when converting to Webflow.
