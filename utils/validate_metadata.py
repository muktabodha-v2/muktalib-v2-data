#!/usr/bin/env python3
"""
Validation functions for the metadata pipeline.

- validate_catalog_number(md_file, record): called per-file in render_md_to_json.py
- validate_curator_catalog_number(md_file, cat_num, metadata): called per-file in render_curators_overviews.py
- validate(root): called after render_md_to_json.py writes metadata.json
"""
import json
import sys
from pathlib import Path


def validate_catalog_number(md_file: Path, record: dict) -> None:
    """Exit loudly if a metadata markdown file has no Catalog number field."""
    if not record.get("Catalog number"):
        print(f"ERROR: {md_file.name}: No Catalog number found.")
        sys.exit(1)


def parse_hidden(md_file: Path, raw: str) -> bool:
    """Parse the optional Hidden field; exit loudly on anything but true/false."""
    value = raw.strip().lower()
    if value not in ("true", "false"):
        print(f"ERROR: {md_file.name}: Hidden must be 'true' or 'false', got {raw!r}.")
        sys.exit(1)
    return value == "true"


def validate_curator_catalog_number(md_file: Path, cat_num: str, metadata: dict) -> None:
    """Exit loudly if a curator overview file references a catalog number not in metadata.json."""
    if cat_num not in metadata:
        print(f"ERROR: {md_file.name} — catalog number '{cat_num}' not found in metadata.json.")
        sys.exit(1)


def validate(root: Path) -> bool:
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    tradition_keys = set(json.loads((root / "descriptions" / "tradition_descriptions.json").read_text(encoding="utf-8")).keys())
    genre_keys = set(json.loads((root / "descriptions" / "genre_descriptions.json").read_text(encoding="utf-8")).keys())

    errors = []

    for cat, record in metadata.items():
        for t in record.get("Traditions", []):
            if t not in tradition_keys:
                errors.append(f"  {cat}: Traditions entry {repr(t)} not in tradition_descriptions.json")
        genre = record.get("Genre")
        if genre and genre not in genre_keys:
            errors.append(f"  {cat}: Genre {repr(genre)} not in genre_descriptions.json")

    if errors:
        print(f"ERROR: {len(errors)} metadata validation failure(s):")
        for e in errors:
            print(e)
        return False

    print(f"Metadata valid: all Traditions and Genre values match description keys.")
    return True


if __name__ == "__main__":
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    if not validate(root.resolve()):
        sys.exit(1)
