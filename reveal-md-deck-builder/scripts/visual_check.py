import argparse
import pathlib
import time
from playwright.sync_api import sync_playwright


def parse_args():
    parser = argparse.ArgumentParser(description="Capture slide screenshots via Reveal.js API")
    parser.add_argument("--url", default="http://localhost:8000/index.html")
    parser.add_argument("--out", default="_screens")
    parser.add_argument("--wait", type=int, default=300, help="ms to wait after slide change")
    return parser.parse_args()


def main():
    args = parse_args()
    out_dir = pathlib.Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(args.url, wait_until="networkidle")

        indices = page.evaluate(
            """
            () => {
              if (!window.Reveal) return [];
              return window.Reveal.getSlides().map((slide) => {
                const idx = window.Reveal.getIndices(slide);
                return [idx.h, idx.v];
              });
            }
            """
        )

        seen = set()
        for h, v in indices:
            key = (h, v)
            if key in seen:
                continue
            seen.add(key)
            page.evaluate("([h, v]) => window.Reveal.slide(h, v)", [h, v])
            time.sleep(args.wait / 1000)
            filename = out_dir / f"slide-h{h}-v{v}.png"
            page.screenshot(path=str(filename))

        browser.close()


if __name__ == "__main__":
    main()
