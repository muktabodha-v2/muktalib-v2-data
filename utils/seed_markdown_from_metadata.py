#!/usr/bin/env python3
"""
seed_markdown_from_metadata.py

Finds every content/txt_DEV/*.txt file that has no corresponding
metadata/markdown/*.md file yet (i.e. a text newly promoted into the v2
pipeline) and seeds a draft .md for it: one "# Header" block per key present
in that text's metadata.json record (in the record's own key order),
excluding fields that don't belong in the human-edited markdown source:

  - Subjects
  - any "E-text ..." field (v1 download-page URLs)
  - legacy_catalog_scrape_filename
  - filename

Everything else present in the record is included as-is, e.g. file_size,
KSTS vols, Pandit Work ID.

Usage:
  python utils/seed_markdown_from_metadata.py [root_folder]
"""

import json
import sys
from pathlib import Path

_EXCLUDED_KEYS = {"Subjects", "legacy_catalog_scrape_filename", "filename"}


def _excluded(key: str) -> bool:
    return key in _EXCLUDED_KEYS or key.startswith("E-text ")


def _render_field(key: str, value) -> str:
    if isinstance(value, list):
        body = "\n".join(f"- {v}" for v in value)
    else:
        body = str(value)
    return f"# {key}\n\n{body}\n"


def seed_one(record: dict, out_path: Path) -> None:
    lines = [_render_field(k, v) for k, v in record.items() if not _excluded(k)]
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main(root_folder: str = ".") -> None:
    root = Path(root_folder).resolve()
    txt_dev_dir = root / "content" / "txt_DEV"
    markdown_dir = root / "metadata" / "markdown"
    metadata_json_path = root / "metadata.json"

    metadata = json.loads(metadata_json_path.read_text(encoding="utf-8"))

    existing_md_stems = {p.stem for p in markdown_dir.glob("*.md")}
    txt_files = sorted(txt_dev_dir.glob("*.txt"))

    new_stems = [p.stem for p in txt_files if p.stem not in existing_md_stems]

    if not new_stems:
        print("No new txt_DEV files without a metadata/markdown representative.")
        return

    seeded = 0
    for stem in new_stems:
        catalog_number = stem.split(" ", 1)[0]
        record = metadata.get(catalog_number)
        if record is None:
            print(f"ERROR: {stem}: no metadata.json entry for catalog number '{catalog_number}', skipping.")
            continue
        out_path = markdown_dir / f"{stem}.md"
        seed_one(record, out_path)
        print(f"Seeded {out_path.relative_to(root)}")
        seeded += 1

    print(f"\nSeeded {seeded} of {len(new_stems)} new markdown file(s).")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
