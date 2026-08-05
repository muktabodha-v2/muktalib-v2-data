#!/usr/bin/env python3
"""
render_txt_dev_to_txt_hk.py

Transliterates a single Devanagari .txt file to Harvard-Kyoto.
Sigil markup is preserved verbatim, including the angle brackets:

  <<...>>      Inline English span  → kept as <<...>>
  <<<...>>>    Block English        → kept as <<<...>>>
  <Title>      Section marker       → title text transliterated, brackets kept

Usage:
  python utils/render_txt_dev_to_txt_hk.py --input input.txt --output output.txt
"""

import argparse
import re
from pathlib import Path

from skrutable.transliteration import Transliterator


# ---------------------------------------------------------------------------
# Tokenizer (same sigil grammar as render_txt_to_xml.py)
# ---------------------------------------------------------------------------

_SIGIL_RE = re.compile(
    r'<<<(.*?)>>>'   # triple: block english
    r'|<<(.*?)>>'    # double: inline english
    r'|<([^<>]+)>',  # single: section marker
    re.DOTALL,
)

_SECTION_LINE_RE = re.compile(r'^\s*<([^<>]+)>\s*$')


def tokenize(src: str) -> list:
    """Split src into typed tokens: ('text'|'section'|'en_inline'|'en_block', content)."""
    tokens = []
    pos = 0
    for m in _SIGIL_RE.finditer(src):
        if m.start() > pos:
            tokens.append(('text', src[pos:m.start()]))
        if m.group(1) is not None:
            tokens.append(('en_block', m.group(1)))
        elif m.group(2) is not None:
            tokens.append(('en_inline', m.group(2)))
        else:
            raw = m.group(3)
            line_start = src.rfind('\n', 0, m.start()) + 1
            line_end_pos = src.find('\n', m.end())
            line_end_pos = line_end_pos if line_end_pos != -1 else len(src)
            line = src[line_start:line_end_pos]
            if _SECTION_LINE_RE.match(line):
                tokens.append(('section', raw.strip()))
            else:
                tokens.append(('text', m.group(0)))
        pos = m.end()
    if pos < len(src):
        tokens.append(('text', src[pos:]))
    return tokens


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def render(tokens: list, T: Transliterator) -> str:
    parts = []
    for kind, content in tokens:
        if kind == 'text':
            parts.append(T.transliterate(content, preserve_anunasika=True))
        elif kind == 'section':
            parts.append('<' + T.transliterate(content, preserve_anunasika=True) + '>')
        elif kind == 'en_inline':
            parts.append('<<' + content + '>>')
        elif kind == 'en_block':
            parts.append('<<<' + content + '>>>')
    return ''.join(parts)


# ---------------------------------------------------------------------------
# File-level processing
# ---------------------------------------------------------------------------

def process_file(txt_path: Path, out_path: Path, T: Transliterator) -> None:
    raw = txt_path.read_text(encoding='utf-8').lstrip('﻿')
    tokens = tokenize(raw)
    result = render(tokens, T)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(result, encoding='utf-8')


# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('--input', required=True, help='Input Devanagari .txt file')
    parser.add_argument('--output', required=True, help='Output Harvard-Kyoto .txt file')
    args = parser.parse_args()

    T = Transliterator(from_scheme='DEV', to_scheme='HK')
    in_path = Path(args.input).resolve()
    out_path = Path(args.output).resolve()
    process_file(in_path, out_path, T)
    print(f'Wrote {out_path}')


if __name__ == '__main__':
    main()
