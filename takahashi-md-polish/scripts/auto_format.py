#!/usr/bin/env python3
import argparse
import difflib
import re
from pathlib import Path

EMPH_RE = re.compile(r'(\*\*.+?\*\*|\*.+?\*|\+.+?\+)')
BREAK_CHARS = set('，、,;；:： 。')

NUMBER_RE = re.compile(
    r'(?<![A-Za-z0-9])\d+(?:[./-]\d+)*(?:\.\d+)?%?'
    r'(?:万元|亿元|万|亿|次|年|月|日|人|笔|个|家|项|版|页|%|次)?'
)
ACRONYM_RE = re.compile(r'(?<![A-Z0-9])[A-Z]{2,6}(?![A-Z0-9])')


def strip_markers(text: str) -> str:
    return text.replace('**', '').replace('*', '').replace('+', '')


def weighted_len(text: str) -> int:
    plain = strip_markers(text)
    ascii_count = 0
    non_ascii_count = 0
    for ch in plain:
        if ord(ch) <= 127:
            ascii_count += 1
        else:
            non_ascii_count += 1
    return non_ascii_count + (ascii_count + 1) // 2


def max_line_len(text: str) -> int:
    parts = text.split('\\')
    return max((weighted_len(part) for part in parts), default=0)


def split_preserve_emph(text: str):
    return re.split(EMPH_RE, text)


def apply_bold_numbers(text: str) -> str:
    def repl(match: re.Match) -> str:
        return f"**{match.group(0)}**"
    return NUMBER_RE.sub(repl, text)


def apply_bold_acronyms(text: str) -> str:
    def repl(match: re.Match) -> str:
        return f"**{match.group(0)}**"
    return ACRONYM_RE.sub(repl, text)


def apply_bold_keywords(text: str, keywords) -> str:
    if not keywords:
        return text
    pattern = re.compile('(' + '|'.join(map(re.escape, keywords)) + ')')
    return pattern.sub(r'**\1**', text)


def apply_bold(text: str, bold_numbers: bool, bold_acronyms: bool, keywords) -> str:
    parts = split_preserve_emph(text)
    out = []
    for part in parts:
        if not part:
            continue
        if EMPH_RE.fullmatch(part):
            out.append(part)
            continue
        if bold_numbers:
            part = apply_bold_numbers(part)
        if bold_acronyms:
            part = apply_bold_acronyms(part)
        if keywords:
            part = apply_bold_keywords(part, keywords)
        out.append(part)
    return ''.join(out)


def tokenize(text: str):
    tokens = []
    i = 0
    while i < len(text):
        if text.startswith('**', i):
            j = text.find('**', i + 2)
            if j == -1:
                tokens.append(text[i:])
                break
            tokens.append(text[i:j + 2])
            i = j + 2
            continue
        if text[i] in '*+':
            ch = text[i]
            j = text.find(ch, i + 1)
            if j == -1:
                tokens.append(text[i:])
                break
            tokens.append(text[i:j + 1])
            i = j + 1
            continue
        if text[i] in BREAK_CHARS:
            tokens.append(text[i])
            i += 1
            continue
        j = i
        while j < len(text):
            if text.startswith('**', j) or text[j] in '*+' or text[j] in BREAK_CHARS:
                break
            j += 1
        tokens.append(text[i:j])
        i = j
    return [t for t in tokens if t]


def is_break_token(token: str) -> bool:
    return len(token) == 1 and token in BREAK_CHARS


def insert_breaks(text: str, max_len: int) -> str:
    if not text:
        return text
    tokens = tokenize(text)
    lines = []
    current = []
    current_len = 0
    last_break = -1

    def flush(idx=None):
        nonlocal current, current_len, last_break
        if idx is None:
            line_tokens = current
            current = []
            current_len = 0
            last_break = -1
        else:
            line_tokens = current[:idx + 1]
            current = current[idx + 1:]
            current_len = sum(weighted_len(t) for t in current)
            last_break = max((i for i, t in enumerate(current) if is_break_token(t)), default=-1)
        return ''.join(line_tokens).strip()

    for token in tokens:
        token_len = weighted_len(token)
        if current and current_len + token_len > max_len:
            if last_break >= 0:
                lines.append(flush(last_break))
            else:
                lines.append(flush())
        current.append(token)
        current_len += token_len
        if is_break_token(token):
            last_break = len(current) - 1
    if current:
        lines.append(''.join(current).strip())
    return '\\\\'.join([line for line in lines if line])


def process_line(line: str, args) -> str:
    if line.startswith('# ![](') or line.startswith('![]('):
        return line
    prefix = None
    if line.startswith('# '):
        prefix = '# '
    elif line.startswith('- '):
        prefix = '- '
    if prefix is None:
        return line

    content = line[len(prefix):]
    if '![](' in content:
        return line

    content = apply_bold(content, args.bold_numbers, args.bold_acronyms, args.keywords)
    if args.reflow or '\\' not in content:
        content = insert_breaks(content.replace('\\', ''), args.max_line_len)
    return prefix + content


def parse_args():
    parser = argparse.ArgumentParser(description='Auto-format Takahashi-style source.md')
    parser.add_argument('source', type=Path, help='Path to source.md')
    parser.add_argument('--output', type=Path, help='Write formatted output to this file')
    parser.add_argument('--in-place', action='store_true', help='Rewrite source.md in place')
    parser.add_argument('--dry-run', action='store_true', help='Print unified diff only')
    parser.add_argument('--max-line-len', type=int, default=14, help='Max weighted line length')
    parser.add_argument('--reflow', action='store_true', help='Recompute all \\ breaks')
    parser.add_argument('--bold-numbers', action='store_true', help='Bold numeric tokens')
    parser.add_argument('--bold-acronyms', action='store_true', help='Bold A-Z acronyms')
    parser.add_argument('--keywords', type=str, default='', help='Comma-separated keywords to bold')
    return parser.parse_args()


def main():
    args = parse_args()
    args.keywords = [k for k in (args.keywords.split(',') if args.keywords else []) if k]

    text = args.source.read_text(encoding='utf-8')
    lines = text.splitlines()
    out_lines = []
    in_code = False

    for line in lines:
        if line.startswith('```'):
            in_code = not in_code
            out_lines.append(line)
            continue
        if in_code:
            out_lines.append(line)
            continue
        out_lines.append(process_line(line, args))

    new_text = '\n'.join(out_lines) + ('\n' if text.endswith('\n') else '')

    if args.dry_run:
        diff = difflib.unified_diff(
            text.splitlines(),
            new_text.splitlines(),
            fromfile=str(args.source),
            tofile=str(args.source),
            lineterm=''
        )
        print('\n'.join(diff))
        return

    if args.in_place:
        args.source.write_text(new_text, encoding='utf-8')
        return
    if args.output:
        args.output.write_text(new_text, encoding='utf-8')
        return

    print(new_text)


if __name__ == '__main__':
    main()
