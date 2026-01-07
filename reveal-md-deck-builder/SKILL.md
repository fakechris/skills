---
name: reveal-md-deck-builder
description: Create reveal-md slide decks from scratch with a 2D layout (horizontal sections, vertical stacks). Use when drafting a new Markdown PPT, building an outline, brainstorming content, sourcing images, and validating layout with Playwright.
---

# Reveal-MD Deck Builder

Create a reveal-md deck end-to-end: interactive outline, content expansion, image sourcing, rendering, and visual QA.

## Quick start

1. Create a new deck folder and copy templates:
   - `templates/deck.md` -> `your-deck.md`
   - `templates/preproc.js` -> `preproc.js`
   - `templates/reveal-md.json` -> `reveal-md.json`
   - `assets/*` -> `assets/`
2. Add images to `static/` and reference with `![](static/...)`.
3. Preview:
   ```bash
   reveal-md --preprocessor preproc.js your-deck.md
   ```

## Inputs to ask for (interactive)

- Topic, audience, and time limit
- Desired tone (strategic, technical, narrative)
- Must-include facts or slides
- Existing assets or brand constraints
- Whether online image sourcing is allowed

## Layout model (2D)

- Horizontal sections (x-axis): `# Section Title`
- Vertical stacks (y-axis): `## Sub-slide`
- Separators are injected by `preproc.js` using `-~~-` (horizontal) and `-~-` (vertical)

Recommended rhythm per section:
1. Hook (why care)
2. Evidence (data, visual, demo)
3. Implication (so what)
4. Transition (next section)

## Workflow

1. **Scoping**: confirm goal, duration, audience, and constraints.
2. **Outline**: draft 4–6 horizontal sections. For each, define 2–4 vertical slides.
3. **Content expansion**: convert each sub-slide to one clear sentence + 2–4 bullets.
4. **Visual plan**: mark slides that need images or diagrams.
5. **Draft Markdown**: fill `your-deck.md` using the template style.
6. **Assets**:
   - Copy `assets/base.css` and `assets/base.js`.
   - Reference them from `reveal-md.json`.
   - Use `assets/slide-template.html` for two-column layouts.
7. **Render**: `reveal-md --preprocessor preproc.js your-deck.md`.
8. **Visual QA**: run Playwright screenshots (below).

## Image sourcing

- Ask permission before downloading external images.
- Save to `static/` with descriptive, lowercase names.
- Prefer local files; add `<!-- .element ... -->` only when sizing needs manual control.

## Playwright visual check

Requirements:
```bash
python -m pip install playwright
python -m playwright install chromium
```

Serve the static site, then capture screenshots:
```bash
python -m http.server --directory _site 8000
python scripts/visual_check.py --url http://localhost:8000/index.html --out _screens
```

## Files this Skill provides

- `assets/base.css`: black-theme-friendly layout + image scaling
- `assets/base.js`: minimal slide index hook
- `assets/slide-template.html`: two-column HTML block
- `templates/deck.md`: starter deck
- `templates/preproc.js`: separator injector (`#` -> horizontal, `##` -> vertical)
- `templates/reveal-md.json`: includes base assets
- `scripts/visual_check.py`: Playwright screenshot automation

## Best practices

- One idea per slide; fewer words, larger type.
- Use vertical stacks for step-by-step flows.
- Keep image-heavy slides to a single visual.
- Use `Note:` blocks for speaker cues.
