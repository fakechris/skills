#!/usr/bin/env python3
import argparse
import shutil
from pathlib import Path


def parse_args():
    parser = argparse.ArgumentParser(description='Initialize a Takahashi deck from template assets')
    parser.add_argument('target', help='Target directory (created if missing)')
    parser.add_argument('--force', action='store_true', help='Overwrite existing files')
    return parser.parse_args()


def main():
    args = parse_args()
    target = Path(args.target)
    template_dir = Path(__file__).resolve().parents[1] / 'assets' / 'template'

    target.mkdir(parents=True, exist_ok=True)

    for name in ('slide.html', 'takahashi.js', 'style.css', 'printpdf.js', 'package.json'):
        src = template_dir / name
        dest = target / name
        if dest.exists() and not args.force:
            raise SystemExit(f"Refusing to overwrite {dest}. Use --force.")
        shutil.copy2(src, dest)

    source_md = target / 'source.md'
    if not source_md.exists() or args.force:
        source_md.write_text(
            "# **Title**\\\\Subtitle\n\n"
            "# **Key Message**\\\\Second Line\n\n"
            "# ![](/image.png)\n",
            encoding='utf-8'
        )

    print(f"Initialized deck in {target}")


if __name__ == '__main__':
    main()
