# Spec extraction from an existing prototype

Used once per project when a prototype already exists (Elevation Health pilot). They read the **rendered** prototype, so the spec starts from the effective values after every patch, not from guesses.

Serve the prototype (`python3 -I -m http.server 8765 --directory <site>`), then:
- `node extract_tokens.js http://127.0.0.1:8765/index.html tokens-raw.json`: every custom property, resolved per colour-mode class.
- `node extract_type.js <url> type-raw.json`: type scale and layout utilities at 1440 / 991 / 767 / 479.
- `node extract_styles.js <url> styles-raw.json`: every CSS rule as longhands (the browser expands shorthands), with media and state.
- `python3 -I outline.py <site-dir> outline.json`: element structure of every section on every page, repeats collapsed.

Playwright must be available (`require('playwright')`). New projects that start on the prototype kit don't need these.
