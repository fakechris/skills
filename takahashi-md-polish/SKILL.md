---
name: takahashi-md-polish
description: Interactive co‑drafting and formatting for Takahashi-style slide decks (source.md). Use when you need to brainstorm from scratch, ask key questions, build slide outlines, refine content, insert ** emphasis and \\ line breaks, scaffold a new deck from an empty folder, and validate layout with Playwright based on takahashi.js rendering.
---

# Takahashi Markdown Co‑Drafting + Polish

## Goal
Help the user co‑create a complete `source.md` from zero, iterating on content first, then formatting, then validating layout. Always confirm intent and structure before applying formatting.

## Zero‑to‑deck setup (from empty directory)
- Run `python scripts/init_deck.py <target-dir>` to scaffold a new deck.
- Template assets live in `assets/template/` and include `slide.html`, `takahashi.js`, `style.css`, `printpdf.js`, and `package.json`.
- The scaffold writes a starter `source.md` that you replace during drafting.
- For PDF export, run `pnpm install` (or `npm install`) in the deck folder, then `node printpdf.js <lastSlideIndex>`.

## Workflow (interactive)
1. **Discovery (ask 3–6 questions)**
   - Audience + purpose (述职/汇报/复盘/路演?)
   - Key themes (KPI/OKR/项目/团队/风险/战略)
   - Time range + scope (年度/季度/项目周期)
   - Must‑include metrics, milestones, or images
   - Target slide count or pacing
2. **Outline pass**
   - Propose a slide list (titles only), grouped by sections.
   - Confirm order + missing sections before writing full text.
3. **Draft pass (content first)**
   - Write full slides in plain text using `#` and optional `-`.
   - Keep raw content readable; do not over‑optimize `\\` yet.
4. **Emphasis pass**
   - Ask the user to confirm highlight rules (numbers, KPI/OKR, domain keywords).
   - Apply `**` to agreed keywords/metrics only.
5. **Line‑break pass**
   - Insert `\\` to balance line length. Use consistent breaks per slide.
   - Use the formatter script only after content is approved.
6. **Layout validation**
   - Run Playwright check to flag unexpected wrapping or tiny font sizes.
   - If issues, adjust `\\` or split slides; re‑validate.

## Core questions (use these early)
- What are the 3–5 core messages you want the audience to remember?
- Which KPIs/OKRs must be emphasized in red?
- Any “must show” charts/images? Provide file names.
- Slide count target? (rough is fine)
- Preferred tone: data‑heavy / narrative / minimalist?

## Renderer constraints (must follow)
- Only `# Title`, `- Subtitle`, `# ![](/img.png)`, `![](/img.png)`, and fenced code blocks are parsed.
- `**bold**` renders red; `*italic*` and `+strike+` are supported.
- `\\` becomes `<br/>` and is the only line break mechanism.
- Slides are sized to a 4:3 frame inside A4 landscape (see `references/renderer.md`).

## Formatter script
- Always run `--help` first: `python scripts/auto_format.py --help`.
- Suggested defaults: `--max-line-len 14 --bold-numbers --bold-acronyms`.
- Add `--keywords KPI,OKR,完成,上线,增强,重写` to enforce domain highlights.
- Use `--reflow` only after the user approves the content draft.

## Playwright layout check
- Run `python scripts/check_layout.py --help` before use.
- Start server: `python3 -m http.server 1949 --directory <deck>`
- Validate: `python scripts/check_layout.py --url http://127.0.0.1:1949/slide.html`
- Fail on: `lines > expected` or font size below thresholds.

## Decision rules
- If a slide needs >3 breaks, split it into two slides.
- If h1 font size drops below 30px, shorten or split.
- Prefer multiple short slides over one dense slide.

## References
- `references/renderer.md` contains sizing logic and line‑length metric used by `takahashi.js`.
