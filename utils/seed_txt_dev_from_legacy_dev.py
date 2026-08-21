#!/usr/bin/env python3
"""
seed_txt_dev_from_legacy_dev.py

Seeds content/txt_DEV/<filename>.txt for the given catalog number(s) by
stripping the minimal HTML wrapper from the corresponding legacy
content/DEV/<filename>.htm — the leading '<br />  \\n          <pre>\\n' and
the trailing footer ('</pre></div></body></html>', with an optional
'<span><br /><br /></span>' immediately before '</pre>').

Catalog numbers must be given explicitly. This is a promotion decision, not
something to run over the whole corpus: most legacy content/DEV files are
NOT meant to be promoted to the v2 pipeline (see README "V1 (legacy,
static)" — inherent transliteration inconsistencies), so there is no
"seed everything missing" auto-discovery mode here (contrast with
seed_markdown_from_metadata.py, which is safe to run unconditionally).

The Devanagari content itself is copied through verbatim: no sigil markup
is added, and no cleanup of content-level warts (e.g. inconsistent line
breaks) is attempted. The single exception is a leading UTF-8 BOM, which is
an encoding artifact rather than content and is stripped here — otherwise
every promoted text would arrive failing validation on an invisible
character at 1:1. Adding sigil markup and running the seeded file through
the rest of the pipeline (make text_data) is a separate, manual step — see
CLAUDE.md.

With --add-markup, instead of seeding from content/DEV, the script
edits the given catalog numbers' already-seeded content/txt_DEV/*.txt
files in place, wrapping parenthetical English-annotation spans (e.g.
"(blank)", "(remaining place blank, p.109a...)") in "<<...>>" inline
English sigil markup. Intended workflow: run once without
--add-markup, review, commit; then run again with --add-markup on the
same catalog numbers, review the diff in your editor, adjust as
needed, and commit again.

Usage:
  python utils/seed_txt_dev_from_legacy_dev.py I00036 I00037 ... M00618
  python utils/seed_txt_dev_from_legacy_dev.py --add-markup I00036 I00037 ... M00618
"""

import argparse
import re
import sys
from pathlib import Path

_PREFIX = '<br />  \n          <pre>\n'
_FOOTER_RE = re.compile(
    r'(<span><br /><br /></span>\s*)?</pre>\s*</div>\s*</body>\s*</html>\s*$'
)

_ENGLISH_ANNOTATION_RE = re.compile(r'(?<!<)(\([a-z][^\n]+?\))(?!>)')


def strip_wrapper(raw: str, stem: str) -> str:
    # A leading UTF-8 BOM is an encoding artifact, not content, so it is removed
    # here rather than left for the audit stage: passing it through would make a
    # newly seeded text fail validation on an invisible character at 1:1. The
    # M-series texts promoted in a05b931 all arrived carrying one.
    raw = raw.lstrip('﻿')
    if not raw.startswith(_PREFIX):
        raise ValueError(f"{stem}: does not start with expected <pre> wrapper")
    body = raw[len(_PREFIX):]
    m = _FOOTER_RE.search(body)
    if not m:
        raise ValueError(f"{stem}: does not end with expected </pre> footer")
    return body[:m.start()]


def add_markup(text: str) -> str:
    return _ENGLISH_ANNOTATION_RE.sub(r'<<\1>>', text)


def seed(catalog_numbers: list, root: Path) -> None:
    dev_dir = root / "content" / "DEV"
    txt_dev_dir = root / "content" / "txt_DEV"

    seeded = 0
    for catalog_number in catalog_numbers:
        matches = sorted(dev_dir.glob(f"{catalog_number} *.htm"))
        if not matches:
            print(f"ERROR: no content/DEV/*.htm file found for '{catalog_number}', skipping.")
            continue
        if len(matches) > 1:
            print(f"ERROR: multiple content/DEV/*.htm files match '{catalog_number}': {matches}, skipping.")
            continue
        dev_path = matches[0]

        out_path = txt_dev_dir / f"{dev_path.stem}.txt"
        if out_path.exists():
            print(f"SKIP: {out_path.relative_to(root)} already exists.")
            continue

        raw = dev_path.read_text(encoding="utf-8")
        try:
            body = strip_wrapper(raw, dev_path.stem)
        except ValueError as e:
            print(f"ERROR: {e}, skipping.")
            continue

        out_path.write_text(body, encoding="utf-8")
        print(f"Seeded {out_path.relative_to(root)}")
        seeded += 1

    print(f"\nSeeded {seeded} of {len(catalog_numbers)} requested catalog number(s).")


def run_add_markup(catalog_numbers: list, root: Path) -> None:
    txt_dev_dir = root / "content" / "txt_DEV"

    updated = 0
    for catalog_number in catalog_numbers:
        matches = sorted(txt_dev_dir.glob(f"{catalog_number} *.txt"))
        if not matches:
            print(f"ERROR: no content/txt_DEV/*.txt file found for '{catalog_number}', skipping.")
            continue
        if len(matches) > 1:
            print(f"ERROR: multiple content/txt_DEV/*.txt files match '{catalog_number}': {matches}, skipping.")
            continue
        txt_path = matches[0]

        text = txt_path.read_text(encoding="utf-8")
        marked = add_markup(text)
        txt_path.write_text(marked, encoding="utf-8")
        print(f"Updated {txt_path.relative_to(root)}")
        updated += 1

    print(f"\nUpdated {updated} of {len(catalog_numbers)} requested catalog number(s).")


def main(argv: list, root_folder: str = ".") -> None:
    root = Path(root_folder).resolve()

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--add-markup", action="store_true",
                         help="Edit existing txt_DEV files in place instead of seeding from content/DEV.")
    parser.add_argument("catalog_numbers", nargs="+")
    args = parser.parse_args(argv)

    if args.add_markup:
        run_add_markup(args.catalog_numbers, root)
    else:
        seed(args.catalog_numbers, root)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1:])
