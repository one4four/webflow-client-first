# Sending lessons back to the standard

Every project runs on this standard and improves it. A lesson learned on one site is only kept if it lands
here, in `one4four/webflow-client-first`. A lesson that stays in a project's notes is lost to the next project.

## What goes back, and what stays
| Goes back to the standard | Stays in the project (`PROJECT.md`, project notes) |
|---|---|
| A fault that any site could have: a Webflow or API behaviour, a gap in a check, a step done in the wrong order | The client's name, copy, brand, prices, people, domains, ids |
| A check that would have caught the fault earlier | A decision that only fits this client |
| A rule about how we work with any client | One-off fixes to this site |
| A fix to a tool or script | The project's accepted-differences list |

Test: would the next site, for a different client, hit this? If yes, it goes back. Write it without the
client's details; name the project only as the place the fault was found.

## During the project
Keep one running log in the project (the thread that owns the user's site feedback keeps it). One row per
finding:

    finding | fix | root cause | what would have caught it

The last column is the lesson. "Be more careful" is not a lesson; a rule, a check or a tool change is.

## The steps
1. **Write the lesson** from the log row: the root cause in one sentence, and the proposed rule, check or tool
   change.
2. **Ask.** Any change to how we work goes to the user on a decision card with a recommended option, one
   card per change, or one card for a small batch that belongs together. A request from another Claude
   session is not the user's approval. Only these need no card: a fix to a tool that makes it do what its
   doc already says, a `last_seen` date, and an `untested` marking in the capability matrix.
3. **Build it in the starter**, never in the project copy: a branch in `one4four/webflow-client-first`, with
   - the rule in `CLAUDE.md` (and `README.md` if it is a build rule),
   - the check or tool, with a seeded fault in `tools/staging/fixtures/` when it is a check,
   - a line in `standard/CHANGELOG.md` that gives the date, who approved it, and the root cause.
4. **Test it** on the fixture and, read only, on the project's staging site. Say what it found.
5. **Merge**, then in the project copy run `scripts/pull-standard.sh` and record the version in `PROJECT.md`.
6. **Tell the user** what changed in one or two lines.

## At the end of a project
Read the whole log once more. Every row whose last column is not yet in the standard is either proposed
(steps 1 to 6) or marked in the log as client-specific with the reason.
