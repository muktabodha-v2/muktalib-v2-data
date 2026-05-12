#!/usr/bin/env python3
"""
render_txt_to_xml.py

Converts content/txt_DEV/*.txt to content/xml_DEV/*.xml.

Sigil markup recognized in source .txt files:

  {Title}          Standalone line. TOC/structural section marker.
                   → <section n="Title"/>  (self-closing; text follows as siblings)

  {{...}}          Inline English span (may span lines).
                   → <en>...</en>

  {{{...}}}        Block English (multiline editorial note, etc.).
                   → <en type="block">...</en>

Everything else is treated as Sanskrit (Devanagari) and passed through verbatim.

Usage:
  python render_txt_to_xml.py [--verbose] [root_folder]
  python render_txt_to_xml.py --file path/to/file.txt [out.xml]
"""

import argparse
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from tqdm import tqdm


# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

# Token types: ('section', title) | ('en_block', text) | ('en_inline', text) | ('text', text)

_SIGIL_RE = re.compile(
    r'\{\{\{(.*?)\}\}\}'   # triple: block english
    r'|\{\{(.*?)\}\}'      # double: inline english
    r'|\{([^{}]+)\}',      # single: section marker
    re.DOTALL,
)

_SECTION_LINE_RE = re.compile(r'^\s*\{([^{}]+)\}\s*$')


def tokenize(src: str) -> list:
    """Split src into a flat list of typed tokens."""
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
            # A single-brace token is a section marker only if it occupies its own line.
            # Check the surrounding source to see if the match is the sole non-whitespace
            # content on its line.
            line_start = src.rfind('\n', 0, m.start()) + 1
            line_end_pos = src.find('\n', m.end())
            line_end_pos = line_end_pos if line_end_pos != -1 else len(src)
            line = src[line_start:line_end_pos]
            if _SECTION_LINE_RE.match(line):
                tokens.append(('section', raw.strip()))
            else:
                # Not a standalone line — treat as literal text (not yet a defined inline sigil)
                tokens.append(('text', m.group(0)))
        pos = m.end()
    if pos < len(src):
        tokens.append(('text', src[pos:]))
    return tokens


# ---------------------------------------------------------------------------
# XML builder
# ---------------------------------------------------------------------------

def build_xml(tokens: list, stem: str) -> ET.Element:
    root = ET.Element('text', name=stem)
    for kind, content in tokens:
        if kind == 'text':
            _append_text(root, content)
        elif kind == 'en_inline':
            en = ET.SubElement(root, 'en')
            en.text = content
        elif kind == 'en_block':
            en = ET.SubElement(root, 'en', type='block')
            en.text = content
        elif kind == 'section':
            ET.SubElement(root, 'section', n=content)
    return root


def _append_text(parent: ET.Element, text: str) -> None:
    """Append raw text to parent, handling ET's text/tail split."""
    if len(parent) == 0:
        parent.text = (parent.text or '') + text
    else:
        last = parent[-1]
        last.tail = (last.tail or '') + text


# ---------------------------------------------------------------------------
# Serializer (ET doesn't pretty-print well; keep it simple)
# ---------------------------------------------------------------------------

def _indent(elem: ET.Element, level: int = 0) -> None:
    pad = '\n' + '  ' * level
    if len(elem):
        if not elem.text or not elem.text.strip():
            elem.text = pad + '  '
        for child in elem:
            _indent(child, level + 1)
            if not child.tail or not child.tail.strip():
                child.tail = pad + '  '
        if not child.tail or not child.tail.strip():
            child.tail = pad
    elif level and (not elem.tail or not elem.tail.strip()):
        elem.tail = pad


def serialize(root: ET.Element) -> str:
    # Do NOT indent — the content is whitespace-sensitive Sanskrit text.
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding='unicode')


# ---------------------------------------------------------------------------
# File-level processing
# ---------------------------------------------------------------------------

def process_file(txt_path: Path, out_path: Path) -> None:
    raw = txt_path.read_text(encoding='utf-8').lstrip('﻿')
    stem = txt_path.stem
    tokens = tokenize(raw)
    root = build_xml(tokens, stem)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(serialize(root), encoding='utf-8')


# ---------------------------------------------------------------------------
# Batch mode
# ---------------------------------------------------------------------------

def run_batch(root_dir: Path, verbose: bool = False) -> None:
    src_dir = root_dir / 'content' / 'txt_DEV'
    out_dir = root_dir / 'content' / 'xml_DEV'
    txt_files = sorted(src_dir.glob('*.txt'))
    if not txt_files:
        print(f'No .txt files found in {src_dir}')
        return
    it = txt_files if verbose else tqdm(txt_files, desc='txt→xml')
    for txt_file in it:
        out_path = out_dir / (txt_file.stem + '.xml')
        process_file(txt_file, out_path)
        if verbose:
            print(f'  {txt_file.name} → {out_path.name}')
    if verbose:
        print(f'\nProcessed {len(txt_files)} files → {out_dir}')


# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('root', nargs='?', default='.', help='Project root (default: .)')
    parser.add_argument('--file', metavar='TXT', help='Process a single .txt file')
    parser.add_argument('--out', metavar='XML', help='Output path for --file mode')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()

    if args.file:
        txt_path = Path(args.file).resolve()
        out_path = Path(args.out).resolve() if args.out else txt_path.with_suffix('.xml')
        process_file(txt_path, out_path)
        print(f'Wrote {out_path}')
    else:
        run_batch(Path(args.root).resolve(), verbose=args.verbose)


if __name__ == '__main__':
    main()
