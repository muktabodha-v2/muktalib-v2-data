#!/usr/bin/env python3
"""
render_txt_to_html.py

Two modules, selectable via --mode:

  dev-to-iast  (module 1)
    Reads .txt files from content/txt_DEV/ (Devanagari),
    transliterates DEV → IAST, writes .htm to content/IAST/.

  iast-to-schemes  (module 2)
    Reads .htm files from content/IAST/ that originated from txt_DEV
    (identified by matching stems in txt_DEV), transliterates IAST → DEV,
    HK, and VH, writes .htm to content/DEV/, content/HK/, content/VH/.

  all  (default)
    Runs module 1 then module 2.

Usage:
  python render_txt_to_html.py [--mode {dev-to-iast,iast-to-schemes,all}] [root_folder]
"""

import argparse
import re
import sys
from pathlib import Path

from skrutable.transliteration import Transliterator

FOOTER = (
    '\n\n<span><br /><br /></span><span><br /><br /></span><span><br /><br /></span>'
    'E-texts may be viewed only online or downloaded for private study.'
    '<br /><span><br /><br /></span>          </pre>\n     </div>\n</body>\n</html>'
)

def wrap_content(text):
    return '<br />  \n          <pre>\n' + text + FOOTER


def iast_stem(hk_stem, T_hk_iast):
    """Transliterate a HK filename stem (with optional 'ID - title' pattern) to IAST."""
    if ' - ' in hk_stem:
        parts = hk_stem.split(' - ', 1)
        return f'{parts[0]} - {T_hk_iast.transliterate(parts[1])}'
    return T_hk_iast.transliterate(hk_stem)


def dev_to_iast(root):
    T_dev_iast = Transliterator(from_scheme='DEV', to_scheme='IAST')
    T_hk_iast  = Transliterator(from_scheme='HK',  to_scheme='IAST')

    src_dir = root / 'content' / 'txt_DEV'
    out_dir = root / 'content' / 'IAST'
    out_dir.mkdir(parents=True, exist_ok=True)

    txt_files = list(src_dir.glob('*.txt'))
    if not txt_files:
        print(f'No .txt files found in {src_dir}')
        return

    for txt_file in txt_files:
        raw = txt_file.read_text(encoding='utf-8')
        # Strip BOM if present
        raw = raw.lstrip('\ufeff')
        transliterated = T_dev_iast.transliterate(raw, preserve_anunasika=True)
        stem = iast_stem(txt_file.stem, T_hk_iast)
        out_file = out_dir / (stem + '.htm')
        out_file.write_text(wrap_content(transliterated), encoding='utf-8')
        print(f'dev-to-iast: {txt_file.name} -> {out_file.relative_to(root)}')

    print(f'\ndev-to-iast: processed {len(txt_files)} files.')


def iast_to_schemes(root):
    T_hk_iast   = Transliterator(from_scheme='HK',   to_scheme='IAST')
    T_iast_dev  = Transliterator(from_scheme='IAST',  to_scheme='DEV')
    T_iast_hk   = Transliterator(from_scheme='IAST',  to_scheme='HK')
    T_iast_vh   = Transliterator(from_scheme='IAST',  to_scheme='VH')

    txt_dev_dir = root / 'content' / 'txt_DEV'
    iast_dir    = root / 'content' / 'IAST'

    # Build set of IAST stems that have a txt_DEV source
    source_stems = {
        iast_stem(f.stem, T_hk_iast)
        for f in txt_dev_dir.glob('*.txt')
    }

    targets = {
        'DEV': T_iast_dev,
        'HK':  T_iast_hk,
        'VH':  T_iast_vh,
    }

    count = 0
    for stem in source_stems:
        iast_file = iast_dir / (stem + '.htm')
        if not iast_file.exists():
            print(f'iast-to-schemes: WARNING {iast_file.name} not found, skipping.')
            continue

        raw_htm = iast_file.read_text(encoding='utf-8')

        # Extract just the text content between the <pre> wrapper and footer
        # to transliterate only the body, not the HTML scaffolding
        match = re.match(r'^(<br />\s*\n\s*<pre>\n)(.*?)(\n\n<span>.*)', raw_htm, re.DOTALL)
        if match:
            prefix, body, suffix = match.group(1), match.group(2), match.group(3)
        else:
            # Fallback: transliterate the whole thing
            prefix, body, suffix = '', raw_htm, ''

        for scheme, T in targets.items():
            out_dir = root / 'content' / scheme
            out_dir.mkdir(parents=True, exist_ok=True)
            transliterated_body = T.transliterate(body, preserve_anunasika=True)
            out_file = out_dir / (stem + '.htm')
            out_file.write_text(prefix + transliterated_body + suffix, encoding='utf-8')
            print(f'iast-to-schemes: {stem}.htm -> content/{scheme}/')

        count += 1

    print(f'\niast-to-schemes: processed {count} files.')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?', default='.', help='Project root folder (default: .)')
    parser.add_argument('--mode', choices=['dev-to-iast', 'iast-to-schemes', 'all'], default='all',
                        help='Which module to run (default: all)')
    args = parser.parse_args()

    root = Path(args.root).resolve()

    if args.mode in ('dev-to-iast', 'all'):
        dev_to_iast(root)

    if args.mode in ('iast-to-schemes', 'all'):
        iast_to_schemes(root)


if __name__ == '__main__':
    main()
