#!/usr/bin/env python3
"""
render_txt_to_html.py

Pipeline modes, selectable via --mode:

  v2  (default)
    content/txt_DEV/*.txt → content/DEV/ (raw), IAST/, HK/, VH/ (transliterated)

  v1  (deprecated — do not use)
    Reads .htm from content/IAST/, generates content/DEV/, HK/, VH/.
    Not used because the old bulk corpus data has inherent transliteration problems.

Usage:
  python render_txt_to_html.py [--mode {v2,v1}] [--verbose] [root_folder]
"""

import argparse
import re
from pathlib import Path

from skrutable.transliteration import Transliterator
from tqdm import tqdm

FOOTER = (
    '\n\n<span><br /><br /></span><span><br /><br /></span><span><br /><br /></span>'
    'E-texts may be viewed only online or downloaded for private study.'
    '<br /><span><br /><br /></span>          </pre>\n     </div>\n</body>\n</html>'
)

def wrap_content(text):
    return '<br />  \n          <pre>\n' + text + FOOTER


def extract_body(raw_htm):
    """Split an .htm file into (prefix, body, suffix) around the <pre> content block."""
    match = re.match(r'^(<br />\s*\n\s*<pre>\n)(.*?)(\n\n<span>.*)', raw_htm, re.DOTALL)
    if match:
        return match.group(1), match.group(2), match.group(3)
    return '', raw_htm, ''


# ---------------------------------------------------------------------------
# v2: content/txt_DEV/*.txt → content/DEV/, IAST/, HK/, VH/
# ---------------------------------------------------------------------------

def v2(root, verbose=False):
    T_dev_iast = Transliterator(from_scheme='DEV', to_scheme='IAST')
    T_dev_hk   = Transliterator(from_scheme='DEV', to_scheme='HK')
    T_dev_vh   = Transliterator(from_scheme='DEV', to_scheme='VH')

    src_dir = root / 'content' / 'txt_DEV'
    txt_files = list(src_dir.glob('*.txt'))
    if not txt_files:
        print(f'v2: no .txt files found in {src_dir}')
        return

    it = txt_files if verbose else tqdm(txt_files, desc='v2')
    for txt_file in it:
        raw = txt_file.read_text(encoding='utf-8').lstrip('﻿')
        stem_iast = txt_file.stem  # filenames are already in IAST

        iast_text = T_dev_iast.transliterate(raw, preserve_anunasika=True)
        hk_text   = T_dev_hk.transliterate(raw,   preserve_anunasika=True)
        vh_text   = T_dev_vh.transliterate(raw,   preserve_anunasika=True)

        for scheme, text in [('DEV', raw), ('IAST', iast_text), ('HK', hk_text), ('VH', vh_text)]:
            out_dir = root / 'content' / scheme
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / (stem_iast + '.htm')).write_text(wrap_content(text), encoding='utf-8')

        if verbose:
            print(f'v2: {txt_file.name} → DEV/ IAST/ HK/ VH/')

    if verbose:
        print(f'\nv2: processed {len(txt_files)} files.')


# ---------------------------------------------------------------------------
# v1 (deprecated): content/IAST/*.htm → content/DEV/, HK/, VH/
# ---------------------------------------------------------------------------

def v1(root, verbose=False):
    T_iast_dev = Transliterator(from_scheme='IAST', to_scheme='DEV')
    T_iast_hk  = Transliterator(from_scheme='IAST', to_scheme='HK')
    T_iast_vh  = Transliterator(from_scheme='IAST', to_scheme='VH')

    iast_dir = root / 'content' / 'IAST'
    targets = {'DEV': T_iast_dev, 'HK': T_iast_hk, 'VH': T_iast_vh}

    htm_files = list(iast_dir.glob('*.htm'))
    if not htm_files:
        print(f'v1: no .htm files found in {iast_dir}')
        return

    it = htm_files if verbose else tqdm(htm_files, desc='v1')
    for iast_file in it:
        raw_htm = iast_file.read_text(encoding='utf-8')
        prefix, body, suffix = extract_body(raw_htm)
        for scheme, T in targets.items():
            out_dir = root / 'content' / scheme
            out_dir.mkdir(parents=True, exist_ok=True)
            out_file = out_dir / iast_file.name
            out_file.write_text(prefix + T.transliterate(body, preserve_anunasika=True, avoid_virama_indic_scripts=False) + suffix, encoding='utf-8')
        if verbose:
            print(f'v1: {iast_file.name} → DEV/ HK/ VH/')

    if verbose:
        print(f'\nv1: processed {len(htm_files)} files.')


# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?', default='.', help='Project root folder (default: .)')
    parser.add_argument('--mode', choices=['v2', 'v1'], default='v2',
                        help='Pipeline mode (default: v2)')
    parser.add_argument('--verbose', action='store_true',
                        help='Print one line per file instead of a tqdm progress bar')
    args = parser.parse_args()

    root = Path(args.root).resolve()

    if args.mode == 'v2':
        v2(root, verbose=args.verbose)
    elif args.mode == 'v1':
        v1(root, verbose=args.verbose)


if __name__ == '__main__':
    main()
