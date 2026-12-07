#!/usr/bin/env python3
"""
Rewrite "file_size" in every metadata .md file to match the text's source txt
on disk (content/txt_DEV/ or content/txt_IAST/, or hide/ in either).

Uses the same calculation as the file_size check in validate_metadata.py
(decimal KB, one decimal place, rounded half up), so after this runs that
check passes. Covers the same files the check does: metadata/markdown/*.md
and the held-back ones in metadata/markdown/hide/. A held-back text with no
txt yet is left alone.

Only the value line under "# file_size" changes; the rest of each file is
left byte-for-byte as it was. A file with no "# file_size" heading gets one,
inserted before "# Traditions" (or "# Genre", or "# What's New Timeframe",
whichever comes first), or at the end if it has none of those.

Normally run through `make metadata REDO_FILESIZES=1`, which calls this
before metadata.json and the headers are rebuilt. Can also be run on its own:

    python3 utils/redo_file_sizes.py            # rewrite the .md files
    python3 utils/redo_file_sizes.py --dry-run  # only list what would change
"""

import argparse
import re
from pathlib import Path

from validate_metadata import (FILE_SIZE_FIELD, expected_file_size,
                               metadata_md_files, source_txts_for)

_SIZE_HEADING = re.compile(rf"^# {FILE_SIZE_FIELD}\s*$")
_ANY_HEADING = re.compile(r"^# ")

# Headings a missing "# file_size" block is inserted in front of, in order of
# preference: in the existing .md files file_size sits just before Traditions.
_INSERT_BEFORE = ("Traditions", "Genre", "What's New Timeframe")


def _newline(lines):
    """The line ending the file already uses ("\\n" if it can't tell)."""
    for line in lines:
        if line.endswith("\r\n"):
            return "\r\n"
        if line.endswith("\n"):
            return "\n"
    return "\n"


def set_file_size(lines, new):
    """
    Return the file's lines with the file_size value set to `new`, and the old
    value (None if there was no heading, "" if the heading had no value).
    Doesn't touch anything else in the file.
    """
    nl = _newline(lines)
    heading = next((i for i, l in enumerate(lines) if _SIZE_HEADING.match(l)), None)

    if heading is None:
        # no heading: add a whole block in front of the preferred heading
        for name in _INSERT_BEFORE:
            target = next((i for i, l in enumerate(lines)
                           if re.match(rf"^# {re.escape(name)}\s*$", l)), None)
            if target is not None:
                block = [f"# {FILE_SIZE_FIELD}{nl}", nl, f"{new}{nl}", nl]
                return lines[:target] + block + lines[target:], None
        # none of those headings: append at the end, after a blank line
        tail = list(lines)
        if tail and not tail[-1].endswith(("\n", "\r")):
            tail[-1] += nl
        if tail and tail[-1].strip():
            tail.append(nl)
        return tail + [f"# {FILE_SIZE_FIELD}{nl}", nl, f"{new}{nl}"], None

    # the value is the first non-empty line before the next heading
    end = len(lines)
    for i in range(heading + 1, len(lines)):
        if _ANY_HEADING.match(lines[i]):
            end = i
            break
        if lines[i].strip():
            ending = lines[i][len(lines[i].rstrip("\r\n")):] or nl
            out = list(lines)
            out[i] = new + ending
            return out, lines[i].strip()

    # heading with no value: put one right under it, with blank lines around it
    block = [nl, f"{new}{nl}"] + ([nl] if end < len(lines) else [])
    return lines[:heading + 1] + block + lines[end:], ""


def redo_one(root, md_path, hidden=False, dry_run=False):
    """
    Set file_size in one .md file. Returns (old, new) if the value changed
    (old is None when the heading was missing), or None if it was already
    right or the text has no single source txt to measure. A held-back text
    with no txt yet is skipped without a message (main() counts them).
    """
    txts = source_txts_for(root, md_path.stem)
    if hidden and not txts:
        return None
    if len(txts) != 1:
        why = "no source txt" if not txts else "more than one source txt"
        print(f"  skipped {md_path.relative_to(root)}: {why}")
        return None
    new = expected_file_size(txts[0])[0]

    with md_path.open(encoding="utf-8", newline="") as f:
        lines = f.read().splitlines(keepends=True)
    out, old = set_file_size(lines, new)
    if old == new:
        return None
    if not dry_run:
        with md_path.open("w", encoding="utf-8", newline="") as f:
            f.write("".join(out))
    return old, new


def main(root, dry_run=False):
    changed = 0
    no_txt_yet = 0
    for md_path, hidden in metadata_md_files(root):
        if hidden and not source_txts_for(root, md_path.stem):
            no_txt_yet += 1
        result = redo_one(root, md_path, hidden, dry_run)
        if result:
            changed += 1
            old = "(missing)" if result[0] is None else (result[0] or "(empty)")
            print(f"  {md_path.relative_to(root)}: {old} -> {result[1]}")
    verb = "would change" if dry_run else "updated"
    print(f"file_size {verb} in {changed} file(s).")
    if no_txt_yet:
        print(f"({no_txt_yet} held-back text(s) in hide/ have no txt yet and were left alone.)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Rewrite file_size in the metadata .md files from the txt on disk.",
        allow_abbrev=False)
    parser.add_argument("root", nargs="?", type=Path, default=Path("."),
                        help="data repo root (default: current directory)")
    parser.add_argument("--dry-run", action="store_true",
                        help="list what would change without writing anything")
    args = parser.parse_args()
    main(args.root.resolve(), args.dry_run)
