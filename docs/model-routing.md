# Which Claude model, when

Blake's rule (2026-12-17): **Fable for big design and prototyping. Once a build reaches implementation, use Opus 5.5 or a smaller model, never Fable.** Fable still needs Blake's OK per project, and its budget is shared across projects, so use it only where it clearly improves the result.

| Stage | Work | Model |
|---|---|---|
| Design | Brand direction, page and section design, the clickable prototype, big redesigns after client feedback | **Fable** |
| Design | Writing the first site spec (tokens, components, variants, page composition) from an approved design | **Fable** (it decides the design system) |
| Plan | Build plans, scope calls, choosing between native options, Designer-pass prompts | Opus 5.5 |
| Build tooling | Changes to `tools/wfspec.py`, the linter, the compiler, the capability matrix | Opus 5.5 |
| Implementation | Spec edits after approval, compiling to Webflow, fixing lint errors, diagnosing API failures | Opus 5.5 |
| Implementation | Sending generated call files, read-backs, lint and diff runs, bulk CMS, small approved prototype edits | Sonnet 5.5 |
| Verify | Reviewing the structural and visual diff, deciding whether a gap is a defect | Opus 5.5 |
| Upkeep | Weekly update watch fetches and first sort, logs, formatting | Sonnet 5.5 or Haiku 5.5 (Opus 5.5 writes any proposal to Blake) |

## Rules
- A thread says which model it is on when it starts a stage, and suggests a switch when the next stage calls for a different model. It never switches to Fable without Blake's OK.
- When an implementation step turns into a design question (the prototype can't be built natively and needs a new look), stop, put the design choice to Blake, and use Fable only if he approves it for that question.
- Mechanical steps run on the smallest model that can follow the generated files exactly. The scripts carry the precision, so the model doesn't have to.
