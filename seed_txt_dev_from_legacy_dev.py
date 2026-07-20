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
is added, and no cleanup (e.g. mojibake BOM artifacts, inconsistent line
breaks) is attempted. Adding sigil markup and running the seeded file
through the rest of the pipeline (make text_data) is a separate, manual
step — see CLAUDE.md.

Usage:
  python seed_txt_dev_from_legacy_dev.py I00036 I00037 ... M00618
"""

import re
import sys
from pathlib import Path

_PREFIX = '<br />  \n          <pre>\n'
_FOOTER_RE = re.compile(
    r'(<span><br /><br /></span>\s*)?</pre>\s*</div>\s*</body>\s*</html>\s*$'
)


def strip_wrapper(raw: str, stem: str) -> str:
    if not raw.startswith(_PREFIX):
        raise ValueError(f"{stem}: does not start with expected <pre> wrapper")
    body = raw[len(_PREFIX):]
    m = _FOOTER_RE.search(body)
    if not m:
        raise ValueError(f"{stem}: does not end with expected </pre> footer")
    return body[:m.start()]


def main(catalog_numbers: list, root_folder: str = ".") -> None:
    root = Path(root_folder).resolve()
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


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    main(sys.argv[1:])
