#!/usr/bin/env python3
"""
Validation functions for the metadata pipeline.

- validate_catalog_number(md_file, record): called per-file in render_md_to_json.py
- validate_curator_catalog_number(md_file, cat_num, metadata): called per-file in render_curators_overviews.py
- validate(root): called after render_md_to_json.py writes metadata.json
- validate_ascii_filenames(root, metadata): called by validate(); rejects non-ASCII filenames
- validate_precomposed(root): called by validate(); rejects decomposed Latin diacritics
- validate_file_sizes(root): called by validate(); rejects a file_size that doesn't match the txt on disk
- fix_precomposed(root): run via --fix-diacritic-composition; rewrites those diacritics as precomposed
"""
import argparse
import json
import re
import sys
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from sources import SOURCE_DIRS
from utils import parse_markdown_fields_as_dict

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

# Directories whose filenames (at any depth) must be ASCII-only: stems are HK,
# so anything else (e.g. an en dash) is a typo that breaks URLs and tooling.
ASCII_FILENAME_DIRS = ("metadata", "curators_overviews", "content")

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


def validate_ascii_filenames(root: Path, metadata: dict) -> list:
    """Errors for every non-ASCII filename under ASCII_FILENAME_DIRS or named in metadata.json."""
    def describe(name: str) -> str:
        return ", ".join(sorted({f"{c!r} U+{ord(c):04X}" for c in name if not c.isascii()}))

    errors = []
    for dirname in ASCII_FILENAME_DIRS:
        for path in sorted((root / dirname).rglob("*")):
            if not path.name.isascii():
                errors.append(f"  {path.relative_to(root)}: non-ASCII filename ({describe(path.name)})")
    for cat, record in metadata.items():
        filename = record.get("filename", "")
        if not filename.isascii():
            errors.append(f"  {cat}: non-ASCII filename {filename!r} in metadata.json ({describe(filename)})")
    return errors


# --- file_size ------------------------------------------------------------
#
# "file_size" in a metadata .md is the size of the text's canonical source txt
# (content/txt_DEV/<stem>.txt or content/txt_IAST/<stem>.txt), in decimal KB
# (1000 bytes, as macOS Finder reports it), with one decimal place, as the
# existing values and seed_markdown_from_tsv.py already write it.
#
# validate_file_sizes() checks every .md against its txt, and
# redo_file_sizes.py rewrites the values; both use expected_file_size() so the
# check and the fix always agree. Held-back texts (metadata/markdown/hide/)
# are checked too, so their values are already right when they are released.

FILE_SIZE_FIELD = "file_size"
REDO_HINT = "make metadata REDO_FILESIZES=1"


def metadata_md_files(root: Path) -> list:
    """
    Every metadata .md file whose file_size is checked: the top-level ones
    that make metadata reads, then the held-back ones in hide/.
    Returns (path, hidden) pairs.
    """
    md_dir = root / "metadata" / "markdown"
    return ([(p, False) for p in sorted(md_dir.glob("*.md"))]
            + [(p, True) for p in sorted((md_dir / "hide").glob("*.md"))])


def source_txts_for(root: Path, stem: str) -> list:
    """
    The canonical source txt(s) for a text: <stem>.txt in content/txt_DEV/ or
    content/txt_IAST/, or in the hide/ subfolder of either. Normally exactly
    one exists; none means the text has no source yet, and more than one is
    an error (the caller reports it).
    """
    found = []
    for dirname in SOURCE_DIRS.values():
        base = root / "content" / dirname
        for folder in (base, base / "hide"):
            path = folder / f"{stem}.txt"
            if path.is_file():
                found.append(path)
    return found


def format_tenths(tenths: int) -> str:
    """Write a whole number of tenths of a KB as e.g. "92.4" (no float rounding)."""
    return f"{tenths // 10}.{tenths % 10}"


def expected_file_size(txt: Path):
    """
    What file_size should say for this source txt.

    Its size in bytes divided by 1000 (decimal KB), rounded half up to one
    decimal place. Returns (value_string, tenths_of_kb, size_in_bytes).
    Also used by redo_file_sizes.py, so the check and the fix always agree.
    """
    size = txt.stat().st_size
    tenths = int(size / 100 + 0.5)
    return format_tenths(tenths), tenths, size


def validate_file_sizes(root: Path) -> list:
    """
    Errors for every metadata .md whose file_size doesn't match its source txt
    on disk, including held-back texts in hide/. A held-back text with no txt
    yet is skipped (there is nothing to measure); a released one is an error.
    Each error gives the expected value; `make metadata REDO_FILESIZES=1`
    writes it into the .md files.
    """
    errors = []
    for md, hidden in metadata_md_files(root):
        rel_md = md.relative_to(root)
        txts = source_txts_for(root, md.stem)
        if len(txts) > 1:
            listed = ", ".join(str(t.relative_to(root)) for t in txts)
            errors.append(f"  {rel_md}: more than one source txt ({listed}), "
                          f"so file_size can't be checked")
            continue
        if not txts:
            if not hidden:
                errors.append(f"  {rel_md}: no source txt in content/txt_DEV/ or "
                              f"content/txt_IAST/, so file_size can't be checked")
            continue

        txt = txts[0]
        expected, tenths, size = expected_file_size(txt)
        where = f"the txt on disk ({txt.relative_to(root)}) is {expected} KB ({size:,} bytes)"
        record = parse_markdown_fields_as_dict(md.read_text(encoding="utf-8"))
        if FILE_SIZE_FIELD not in record:
            errors.append(f"  {rel_md}: no {FILE_SIZE_FIELD} but {where}; "
                          f"add it (or run {REDO_HINT})")
            continue

        raw = record[FILE_SIZE_FIELD]
        try:
            actual_tenths = Decimal(str(raw).strip()) * 10
        except InvalidOperation:
            errors.append(f"  {rel_md}: {FILE_SIZE_FIELD} is {raw!r}, not a number, "
                          f"but {where}; update it to {expected} (or run {REDO_HINT})")
            continue
        if actual_tenths != tenths:
            errors.append(f"  {rel_md}: {FILE_SIZE_FIELD} says {raw} but {where}; "
                          f"update it to {expected} (or run {REDO_HINT})")
    return errors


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

    errors.extend(validate_ascii_filenames(root, metadata))

    decomposed = validate_precomposed(root)
    errors.extend(decomposed)

    file_sizes = validate_file_sizes(root)
    errors.extend(file_sizes)

    if errors:
        print(f"ERROR: {len(errors)} metadata validation failure(s):")
        for e in errors:
            print(e)
        if decomposed:
            print(f"\nTo fix the {len(decomposed)} decomposed diacritic(s), run:\n"
                  f"  python3 utils/validate_metadata.py --fix-diacritic-composition\n"
                  f"then review the diff and re-run `make metadata`.")
        if file_sizes:
            print(f"\nTo rewrite the {len(file_sizes)} file_size value(s) from the txt on disk, run:\n"
                  f"  {REDO_HINT}")
        return False

    print(f"Metadata valid: all Traditions and Genre values match description keys; "
          f"all filenames are ASCII; all diacritics are precomposed; "
          f"all file_size values match the txt on disk.")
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
