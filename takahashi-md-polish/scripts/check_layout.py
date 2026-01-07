#!/usr/bin/env python3
import argparse
from dataclasses import dataclass
from typing import List, Optional

from playwright.sync_api import sync_playwright


@dataclass
class SlideIssue:
    index: int
    kind: str
    detail: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description='Validate Takahashi slide layout with Playwright')
    parser.add_argument('--url', default='http://127.0.0.1:1949/slide.html', help='Base slide URL')
    parser.add_argument('--first', type=int, default=0, help='First slide index')
    parser.add_argument('--last', type=int, help='Last slide index (inclusive)')
    parser.add_argument('--min-h1', type=float, default=30.0, help='Minimum h1 font size in px')
    parser.add_argument('--min-h2', type=float, default=22.0, help='Minimum h2 font size in px')
    parser.add_argument('--viewport-width', type=int, default=842, help='Viewport width')
    parser.add_argument('--viewport-height', type=int, default=595, help='Viewport height')
    parser.add_argument('--wait-ms', type=int, default=150, help='Delay after navigation')
    return parser.parse_args()


def run_check(args: argparse.Namespace) -> List[SlideIssue]:
    issues: List[SlideIssue] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={
            'width': args.viewport_width,
            'height': args.viewport_height,
        })
        page.goto(f"{args.url}#0")
        page.wait_for_selector('slide')
        total = page.evaluate('() => document.querySelectorAll("slide").length')
        last = args.last if args.last is not None else max(args.first, total - 1)

        for idx in range(args.first, last + 1):
            page.goto(f"{args.url}#{idx}")
            page.wait_for_timeout(args.wait_ms)
            result = page.evaluate(
                """
                (slideIndex) => {
                  const slide = document.getElementById(String(slideIndex));
                  if (!slide) return { slideIndex, missing: true };
                  const h1 = slide.querySelector('h1');
                  const h2 = slide.querySelector('h2');
                  const brCount = (el) => el ? (el.innerHTML.match(/<br\s*\/>/g) || []).length : 0;
                  const lineRects = (el) => el ? el.getClientRects().length : 0;
                  const fontSize = (el) => el ? parseFloat(getComputedStyle(el).fontSize) : null;
                  return {
                    slideIndex,
                    missing: false,
                    h1: h1 ? {
                      br: brCount(h1),
                      lines: lineRects(h1),
                      size: fontSize(h1)
                    } : null,
                    h2: h2 ? {
                      br: brCount(h2),
                      lines: lineRects(h2),
                      size: fontSize(h2)
                    } : null,
                  };
                }
                """,
                idx,
            )

            if result.get('missing'):
                issues.append(SlideIssue(idx, 'missing', 'slide element not found'))
                continue

            def check_block(block: Optional[dict], label: str):
                if not block:
                    return
                expected = block['br'] + 1
                actual = block['lines']
                if actual > expected:
                    issues.append(SlideIssue(idx, 'wrap', f"{label} lines {actual} > expected {expected}"))
                if label == 'h1' and block['size'] is not None and block['size'] < args.min_h1:
                    issues.append(SlideIssue(idx, 'font', f"{label} size {block['size']:.1f}px < {args.min_h1}px"))
                if label == 'h2' and block['size'] is not None and block['size'] < args.min_h2:
                    issues.append(SlideIssue(idx, 'font', f"{label} size {block['size']:.1f}px < {args.min_h2}px"))

            check_block(result.get('h1'), 'h1')
            check_block(result.get('h2'), 'h2')

        browser.close()
    return issues


def main() -> None:
    args = parse_args()
    issues = run_check(args)
    if not issues:
        print('OK: no wrapping or tiny font sizes detected')
        return

    print('Found layout issues:')
    for issue in issues:
        print(f"- slide {issue.index}: {issue.kind} ({issue.detail})")


if __name__ == '__main__':
    main()
