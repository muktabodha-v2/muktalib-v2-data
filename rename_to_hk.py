#!/usr/bin/env python3
"""
rename_to_hk.py

Two-phase script for converting IAST filenames to HK across all content
directories and metadata.json.

  Phase 1 (default): print the full old → new mapping for audit.
  Phase 2 (--apply):  rename files and update metadata.json.

Usage:
  python rename_to_hk.py           # audit: print all changes
  python rename_to_hk.py --apply   # execute renames + update metadata.json
"""

import argparse
import json
import re
from pathlib import Path

from skrutable.transliteration import Transliterator

DATA_DIR = Path(__file__).parent.resolve()
METADATA_JSON = DATA_DIR / 'metadata.json'
CONTENT_DIRS = [
    DATA_DIR / 'content' / 'HK',
    DATA_DIR / 'content' / 'IAST',
    DATA_DIR / 'content' / 'DEV',
    DATA_DIR / 'content' / 'VH',
]
METADATA_DIR = DATA_DIR / 'metadata'

IAST_CHARS = set('āīūṛṝḷṃḥśṣṭḍṇñṅ')

t = Transliterator()

# English words that may appear in filenames and should not be transliterated
_ENGLISH_WORDS = {
    'alias', 'and', 'ascribed', 'attribute', 'attributed', 'by', 'called',
    'catalog', 'chapters', 'commentary', 'compiler', 'end', 'from', 'of',
    'part', 'record', 'rescension', 'son', 'text', 'the', 'to', 'unknown',
    'version', 'volume', 'with',
}


def _find_english(filename):
    tokens = re.split(r'[\s,\-]+', filename)
    found = [t for t in tokens if t.lower() in _ENGLISH_WORDS]
    return ', '.join(found) if found else ''


def to_hk(filename):
    m = re.match(r'^([A-Z]\d{5}[a-z]?)(.*)(\.htm)$', filename)
    if not m:
        raise ValueError(f"Unexpected filename format: {filename!r}")
    catalog, middle, ext = m.group(1), m.group(2), m.group(3)
    hk_middle = t.transliterate(middle, from_scheme='IAST', to_scheme='HK')
    return catalog + hk_middle + ext


def build_mapping(data):
    mapping = {}
    for v in data.values():
        fn = v.get('filename', '')
        if any(c in fn for c in IAST_CHARS):
            mapping[fn] = to_hk(fn)
    return mapping


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--apply', action='store_true',
                        help='Execute renames and update metadata.json')
    args = parser.parse_args()

    with open(METADATA_JSON) as f:
        data = json.load(f)

    mapping = build_mapping(data)

    if not mapping:
        print("No IAST filenames found — nothing to do.")
        return

    # Check for collisions
    new_names = list(mapping.values())
    if len(new_names) != len(set(new_names)):
        from collections import Counter
        dupes = {k: v for k, v in Counter(new_names).items() if v > 1}
        print(f"ERROR: collisions detected: {dupes}")
        return

    if not args.apply:
        out_path = DATA_DIR / 'rename_to_hk_audit.tsv'
        rows = [('OLD FILENAME', 'NEW FILENAME', 'ENGLISH WORDS DETECTED')]
        for old, new in sorted(mapping.items()):
            rows.append((old, new, _find_english(old)))
        lines = ['\t'.join(r) for r in rows]
        lines.append(f"\n{len(mapping)} files would be renamed.")
        lines.append("Run with --apply to execute.")
        out_path.write_text('\n'.join(lines), encoding='utf-8')
        print(f"Audit written to {out_path.name}")
        return

    # --- Apply ---
    import subprocess

    def git_mv(old_path, new_path):
        result = subprocess.run(
            ['git', 'mv', str(old_path), str(new_path)],
            cwd=DATA_DIR, capture_output=True, text=True
        )
        if result.returncode != 0:
            raise RuntimeError(f"git mv failed: {result.stderr.strip()}")

    all_dirs = CONTENT_DIRS + [METADATA_DIR]
    for d in all_dirs:
        renamed = 0
        missing = 0
        for old, new in mapping.items():
            old_path = d / old
            new_path = d / new
            if old_path.exists():
                git_mv(old_path, new_path)
                renamed += 1
            else:
                missing += 1
        print(f"{d.relative_to(DATA_DIR)}: renamed={renamed}, missing={missing}")

    # Update metadata.json filename fields via string replacement
    raw = METADATA_JSON.read_text(encoding='utf-8')
    for old, new in mapping.items():
        raw = raw.replace(f'"filename": "{old}"', f'"filename": "{new}"')
    METADATA_JSON.write_text(raw, encoding='utf-8')

    # Verify
    with open(METADATA_JSON) as f:
        data2 = json.load(f)
    still_iast = sum(1 for v in data2.values()
                     if any(c in v.get('filename', '') for c in IAST_CHARS))
    print(f"\nmetadata.json updated. Remaining IAST filenames: {still_iast}")


if __name__ == '__main__':
    main()
