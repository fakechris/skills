# Repository Guidelines

## Project Structure & Module Organization
Each skill lives in its own top-level folder (for example, `dingtalk-login/`, `reveal-md-deck-builder/`). The entrypoint for a skill is `SKILL.md`, which includes YAML front matter (`name`, `description`). Optional subfolders are common:

- `references/` for long-form docs
- `assets/` for templates, CSS/JS, and static files
- `scripts/` for helper automation
- `templates/` for starter content

## Build, Test, and Development Commands
There is no global build. Run scripts within the relevant skill directory:

- `python takahashi-md-polish/scripts/init_deck.py <target-dir>`: scaffold a Takahashi deck from templates.
- `python takahashi-md-polish/scripts/auto_format.py source.md --in-place`: format Takahashi-style Markdown.
- `python takahashi-md-polish/scripts/check_layout.py --url http://127.0.0.1:1949/slide.html`: validate slide layout (requires Playwright).
- `python reveal-md-deck-builder/scripts/visual_check.py --url http://localhost:8000/index.html`: capture Reveal.js screenshots.

## Coding Style & Naming Conventions
- Markdown: start skill files with YAML front matter and use clear headings/numbered steps.
- Indentation: 2 spaces in YAML, 4 spaces in Python scripts.
- Naming: skill directories use kebab-case; helper scripts use snake_case; keep assets in dedicated subfolders.

## Testing Guidelines
There is no dedicated test suite in this repo. Validate changes by running the relevant helper script or manually reviewing generated output (for example, decks or screenshots). For Playwright-based checks, ensure browsers are installed before running.

## Commit & Pull Request Guidelines
This workspace has no `.git` history, so no commit message convention is enforced here. If you contribute via a git repo, follow your org's standards and include a brief description, affected skill name, and any generated outputs (for example, `_screens/` images).

## Security & Configuration Tips
Do not commit secrets or tokens in examples. Use placeholder values and document required environment variables or endpoints when adding scripts that access external services.
