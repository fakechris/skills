# Renderer Notes (takahashi.js + slide.html)

## Parsing Rules
- Title: `# ` -> `<h1>`
- Subtitle: `- ` -> `<h2>` (must follow a title)
- Fullscreen image: `# ![](/img.png)`
- Title + image: `![](/img.png)` immediately after a title slide
- Code block: fenced ```lang

Unsupported Markdown is ignored.

## Emphasis & Line Breaks
- `**bold**` -> `<b>` (red via CSS)
- `*italic*` -> `<i>` (red via CSS)
- `+strike+` -> `<s>`
- `\\` -> `<br/>`
- `body { white-space: nowrap; }` so only explicit `\\` breaks lines

## Sizing Logic
- Slide size: `slideHeight = min(window.innerHeight, window.innerWidth)`
- Slide width: `slideWidth = slideHeight * 4/3` (4:3 frame)
- Initial H1/H2 size: `(slideHeight / maxLineLen) * 1.5`
- `maxLineLen` is computed by:
  - Split by `<br>` into lines
  - Strip HTML tags
  - Convert every 2 ASCII chars into 1 unit
  - `len = non_ascii_count + ceil(ascii_count / 2)`
- `render()` then shrinks font size if width/height exceed the slide

## PDF Layout (printpdf.js)
- `page.pdf` uses A4 landscape, margin 0
- A4 landscape is ~842.88×595.92pt; slide height becomes ~595.92
- Slide width is ~793.22pt (4:3), leaving ~24.8pt margins left/right
- Text is centered inside the slide; long lines reduce font size

## Practical Implications
- Break long titles with `\\` to keep `maxLineLen` small and font size readable.
- Avoid overlong single-line headings; the renderer will shrink font size instead of wrapping.
