#!/usr/bin/env python3
"""
Validation functions for the metadata pipeline.

- validate_catalog_number(md_file, record): called per-file in render_md_to_json.py
- validate_curator_catalog_number(md_file, cat_num, metadata): called per-file in render_curators_overviews.py
- validate(root): called after render_md_to_json.py writes metadata.json
- validate_precomposed(root): called by validate(); rejects decomposed Latin diacritics
- fix_precomposed(root): run via --fix-diacritic-composition; rewrites those diacritics as precomposed
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

# Files whose Latin text must use precomposed diacritics (ṃ as U+1E43, not
# m + U+0323): the metadata pipeline's sources and everything it generates.
PRECOMPOSED_GLOBS = (
    "metadata.json",
    "metadata/*.htm",
    "metadata/markdown/**/*.md",
    "metadata/markdown/source/*.tsv",
    "curators_overviews/*.htm",
    "curators_overviews/markdown/*.md",
    "descriptions/*.json",
)

# A Latin letter followed by combining diacritics. Deliberately narrower than a
# whole-file NFC check: NFC would also DEcompose Devanagari nukta letters.
_LATIN_COMBINING_RE = re.compile(r"[A-Za-zÀ-ɏḀ-ỿ][̀-ͯ]+")


def find_decomposed_diacritics(text: str) -> list:
    """
    Return (line, column, sequence, composed) for each decomposed Latin
    diacritic sequence that has a precomposed equivalent.

    Sequences with no precomposed form (e.g. m̐, l̥) are left alone.
    """
    hits = []
    for m in _LATIN_COMBINING_RE.finditer(text):
        seq = m.group(0)
        composed = unicodedata.normalize("NFC", seq)
        if composed != seq:
            line = text.count("\n", 0, m.start()) + 1
            col = m.start() - (text.rfind("\n", 0, m.start()) + 1) + 1
            hits.append((line, col, seq, composed))
    return hits


def validate_precomposed(root: Path) -> list:
    """Errors for every decomposed Latin diacritic in the PRECOMPOSED_GLOBS files."""
    errors = []
    for path, text in _precomposed_files(root):
        for line, col, seq, composed in find_decomposed_diacritics(text):
            codepoints = " ".join(f"U+{ord(c):04X}" for c in seq)
            errors.append(
                f"  {path.relative_to(root)}:{line}:{col}: decomposed {composed!r} "
                f"({codepoints}); use precomposed U+{ord(composed[0]):04X}"
            )
    return errors


def _precomposed_files(root: Path):
    """Yield (path, text) for each file matched by PRECOMPOSED_GLOBS."""
    for pattern in PRECOMPOSED_GLOBS:
        for path in sorted(root.glob(pattern)):
            # newline="" keeps \r\n intact so line numbers match the file.
            with path.open(encoding="utf-8", newline="") as f:
                yield path, f.read()


def fix_precomposed(root: Path) -> int:
    """
    Rewrite every decomposed Latin diacritic in the PRECOMPOSED_GLOBS files as
    its precomposed equivalent, in place. Nothing else in a file is touched.
    Returns the number of sequences replaced.
    """
    total = 0
    for path, text in _precomposed_files(root):
        hits = find_decomposed_diacritics(text)
        if not hits:
            continue
        fixed = _LATIN_COMBINING_RE.sub(
            lambda m: unicodedata.normalize("NFC", m.group(0)), text
        )
        with path.open("w", encoding="utf-8", newline="") as f:
            f.write(fixed)
        total += len(hits)
        print(f"  fixed {len(hits):4d} in {path.relative_to(root)}")
    return total


def validate_catalog_number(md_file: Path, record: dict) -> None:
    """Exit loudly if a metadata markdown file has no Catalog number field."""
    if not record.get("Catalog number"):
        print(f"ERROR: {md_file.name}: No Catalog number found.")
        sys.exit(1)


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

    decomposed = validate_precomposed(root)
    errors.extend(decomposed)

    if errors:
        print(f"ERROR: {len(errors)} metadata validation failure(s):")
        for e in errors:
            print(e)
        if decomposed:
            print(f"\nTo fix the {len(decomposed)} decomposed diacritic(s), run:\n"
                  f"  python3 utils/validate_metadata.py --fix-diacritic-composition\n"
                  f"then review the diff and re-run `make metadata`.")
        return False

    print(f"Metadata valid: all Traditions and Genre values match description keys; "
          f"all diacritics are precomposed.")
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Validate metadata.json and its sources.",
                                     allow_abbrev=False)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."),
                        help="data repo root (default: current directory)")
    parser.add_argument("--fix-diacritic-composition", action="store_true",
                        help="rewrite decomposed Latin diacritics as precomposed, then validate")
    args = parser.parse_args()

    root = args.root.resolve()
    if args.fix_diacritic_composition:
        fixed = fix_precomposed(root)
        print(f"Precomposed {fixed} diacritic(s)." if fixed
              else "No decomposed diacritics to fix.")
    if not validate(root):
        sys.exit(1)
