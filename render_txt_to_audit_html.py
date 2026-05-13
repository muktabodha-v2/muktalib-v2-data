#!/usr/bin/env python3
"""
render_txt_to_audit_html.py

Audit tool for promoting old-stratum texts to the v2 pipeline.

Reads content/IAST/*.htm, transliterates via skrutable, and overwrites
content/DEV/, HK/, VH/. The output will NOT be correct (English spans are
mangled, no XML markup awareness), but diffing it against the original
old-stratum HTML reveals three categories of discrepancy useful for review:

  (a) Mangled English — expected; ignorable.
  (b) Transliteration differences between the old v1 system and skrutable.
  (c) Differences from inconsistent handling of asterisk-prefixed lines in
      the old transliteration system.

Once a text has been audited and a txt_DEV source prepared, promote it to
the v2 pipeline (render_txt_to_xml.py + render_xml_to_html.py) instead.

Usage:
  python render_txt_to_audit_html.py [--verbose] [root_folder]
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('root', nargs='?', default='.', help='Project root folder (default: .)')
    parser.add_argument('--verbose', action='store_true',
                        help='Print one line per file instead of a tqdm progress bar')
    args = parser.parse_args()

    v1(Path(args.root).resolve(), verbose=args.verbose)


if __name__ == '__main__':
    main()
