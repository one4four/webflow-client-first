# Designer sidebar handoff

The Webflow Designer has a Claude sidebar with direct control of the canvas, but no context from the project thread. Every item the API cannot do, every approved custom-code paste and every visual QA goes to it as a self-contained prompt. README §23e says when; this file says how.

## Session opener (paste once per Designer session)

Keep this block in the project's files as `designer-context.md` and paste it, don't retype it.

```
Project context for this session.
Site: <site name> (<staging URL>). Page: <page name> (<slug>). Mockup: <link>.
Build standard: Finsweet Client-First, Relume style guide. Custom classes [block]_[element],
utilities with dashes, variants as is-* combos. Sections are section_[name] with the
.section-bg combo, one per section.
Tokens: colours only from the "<Brand>" and "Color Schemes (new)" variable collections
(modes: <list>). Never type a hex. Type and spacing from "Typography (new)" and
"UI Styles (new)". Line-height from a variable, never unitless.
Rules: native Webflow first (styles, classes, interactions, components). No custom code
unless the prompt pastes an approved snippet. Padding, margin and gap only in the Style
panel's native controls, never in Custom Properties. Never publish; stage only.
Do not touch: <client edits / sections to leave alone>.
When done with each item, select the element and leave it selected so I can check it.
```

## Per-item prompt

One prompt per item, in build order. Fill every line; "see above" is not context the sidebar has.

```
Item <n> of <total>: <one-line goal>.
Where: page <name> > section <section class> > <Navigator name or class chain>.
Change: <property> from <current value> to <target value> [token: <collection / token name>],
at breakpoint <Desktop / Tablet / Mobile landscape / Mobile portrait> [and pseudo/state].
Keep: <classes, settings or children that must not change>.
Check: <what I should see on canvas or in Preview when it is right>.
```

Examples of items that belong here:
- Slider settings: Autoplay on, delay 6000 ms, infinite loop, animation and nav shape.
- Tab Current state styling on the tab link class.
- Element ids the API cannot set (component-map conflict).
- Image props on component instances.
- CMS date format on a bound text block.
- Approved custom code: point to its card on the Custom Code Snippets page by id ("paste card {D} into Home > Page settings > Custom code > Before </body>, replacing the whole field") rather than retyping the snippet in the prompt.
- Visual QA: "Open Preview at Desktop, Tablet, Mobile landscape, Mobile portrait. For each, compare <section> with the mockup link and tell me every difference you see, as class.property: mockup vs canvas."

## After the Designer pass

The thread reads the affected classes and elements back through the API and posts the diff again (README §23b). The pass is not finished until the thread has confirmed it.
