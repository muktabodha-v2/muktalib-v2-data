#!/usr/bin/env python3
"""
Seed metadata/markdown/*.md files from metadata/markdown/source/info.tsv.

One-off bulk seeding for the Yoga (Y000xx) texts, driven by a hand-maintained
TSV export. Rerunnable: each run rewrites every .md it is responsible for, so
fixing the TSV and re-running is the intended workflow.

TSV -> markdown field mapping:
  #                   -> Catalog number   ("01" -> "Y00001")
  uniform_title_iast  -> Uniform title    (verbatim IAST, <...> brackets kept)
  author              -> Author           (verbatim IAST; often empty)
  source_type         -> type             ("Printed Edition" -> "printed edition")
  txt_kb              -> file_size        (one decimal place)
  source_info         -> Manuscript or Edition, whichever matches source_type
  input_by,
  input_date,
  proofreading_status,
  misc_notes          -> Notes            (free text, wording kept as in the TSV)

Blank fields are omitted from the output entirely, so Publisher/Publication */
Genre/Description simply do not appear and are added by hand during review.
Traditions is always "- Yoga"; What's New Timeframe is fixed (see TIMEFRAME).

Filename: "{catalog} - {author}{ - }{title}.md", transliterated to HK via
skrutable, with <...> English spans dropped entirely (not merely unbracketed) and
the author segment omitted when the TSV has no author.

Usage:
    python utils/seed_markdown_from_tsv.py [--dry-run] [--only Y00013 Y00044 ...]
"""
import argparse
import csv
import re
import sys
import unicodedata
from pathlib import Path

from skrutable.transliteration import Transliterator

TIMEFRAME = "2026-09-21 - 2027-03-21"
TRADITIONS = ["Yoga"]

# Section order of the emitted markdown. "Manuscript"/"Edition" are mutually
# exclusive but both are listed so the order stays stable whichever one is used.
SECTION_ORDER = [
    "Catalog number",
    "Uniform title",
    "Author",
    "Manuscript",
    "Edition",
    "type",
    "file_size",
    "Notes",
    "Publisher",
    "Publication city",
    "Publication country",
    "Publication year",
    "Traditions",
    "Genre",
    "What's New Timeframe",
]

# An input_by value that already reads as a sentence (i.e. it starts with a verb
# phrase rather than a name) is used as-is, without the "input by" prefix.
SELF_DESCRIBING_INPUT_BY = re.compile(r"^(extracted|transcribed|typed|entered|input|copied|digitis|digitiz)", re.I)

# <...> marks a span as non-Sanskrit: it is not transliterated, and it is dropped
# from the filename. Kept verbatim (brackets included) in the markdown body.
ENGLISH_SPAN = re.compile(r"<[^<>]*>")

_translit = Transliterator(from_scheme="IAST", to_scheme="HK")


def field(row: dict, key: str) -> str:
    """Read a TSV cell as a stripped string.

    csv.DictReader yields None for columns a short row omits entirely, which is
    common here since most rows end in several empty fields.
    """
    return (row.get(key) or "").strip()


def to_hk(iast: str) -> str:
    """Transliterate IAST to HK, leaving <...> spans alone."""
    out = []
    pos = 0
    for m in ENGLISH_SPAN.finditer(iast):
        out.append(_translit.transliterate(iast[pos:m.start()]))
        out.append(m.group(0))
        pos = m.end()
    out.append(_translit.transliterate(iast[pos:]))
    return "".join(out)


def strip_english(s: str) -> str:
    """Drop <...> spans, for filename construction."""
    s = ENGLISH_SPAN.sub("", s)
    return re.sub(r"\s{2,}", " ", s).strip(" ,-")


def sanitize_filename(s: str) -> str:
    """Remove characters that do not belong in a filename."""
    s = s.replace("/", "-").replace(":", "-")
    # En/em dashes survive in existing stems, so only strip true path hazards.
    return re.sub(r"\s{2,}", " ", s).strip()


def build_notes(row: dict) -> str:
    """Assemble the free-text Notes block from the TSV's loose fields.

    Wording is preserved as-is from the input; this only decides ordering and
    which fields are present.
    """
    lines = []

    input_by = field(row, "input_by").rstrip(".")
    input_date = field(row, "input_date")

    # Most input_by values are bare names ("Ramya Rajagopal"), which slot into
    # "input by X". A few are already a full phrase describing how the text was
    # input ("Extracted from publication input file by James Mallinson"), where
    # that prefix would read as "input by Extracted from...".
    phrase = bool(SELF_DESCRIBING_INPUT_BY.search(input_by))

    if input_by and phrase:
        credit = input_by
    elif input_by:
        credit = f"input by {input_by}"
    else:
        credit = ""

    parts = ["From the Haṭha Yoga Project"]
    if credit:
        parts.append(credit)
    if input_date:
        parts.append(input_date)
    lines.append(", ".join(parts) + ".")

    status = field(row, "proofreading_status")
    if status == "not_proofread":
        lines.append("Text not proofread.")
    elif status == "proofread":
        lines.append("Text proofread.")
    elif status:
        lines.append(f"{status}.")

    misc = field(row, "misc_notes")
    if misc:
        lines.append(misc)

    return "\n".join(lines)


def build_record(row: dict) -> dict:
    """Turn one TSV row into an ordered {section: body} mapping."""
    catalog = "Y" + field(row, "#").zfill(5)

    title = field(row, "uniform_title_iast")
    author = field(row, "author")

    source_type = field(row, "source_type")
    is_manuscript = source_type.lower() == "manuscript"
    source_info = field(row, "source_info")

    kb = field(row, "txt_kb")
    file_size = f"{float(kb):.1f}" if kb else ""

    record = {
        "Catalog number": catalog,
        "Uniform title": title,
        "Author": author,
        # Mutually exclusive: only the header matching source_type is emitted.
        "Manuscript" if is_manuscript else "Edition": source_info,
        "type": source_type.lower(),
        "file_size": file_size,
        "Notes": build_notes(row),
        "Publisher": "",
        "Publication city": "",
        "Publication country": "",
        "Publication year": "",
        "Traditions": "\n".join(f"- {t}" for t in TRADITIONS),
        "Genre": "",
        "What's New Timeframe": TIMEFRAME,
    }
    return record


def build_stem(record: dict) -> str:
    """Filename stem: '{catalog} - [{author} - ]{title}', in HK.

    The body keeps the TSV's IAST verbatim; only the filename is transliterated,
    matching the HK stems used throughout the repo. <...> English spans are
    dropped entirely rather than transliterated. No capitalization is applied:
    existing stems (e.g. "zaktimaNTapapUjA") are uncapitalized, and HK is
    case-significant, so an added capital would change the letter.
    """
    parts = [record["Catalog number"]]
    author = to_hk(strip_english(record["Author"]))
    if author:
        parts.append(author)
    parts.append(to_hk(strip_english(record["Uniform title"])))
    return sanitize_filename(" - ".join(parts))


def render(record: dict) -> str:
    """Render the ordered record as markdown, mirroring the template's shape."""
    blocks = []
    for key in SECTION_ORDER:
        body = record.get(key, "")
        # A blank field is omitted outright rather than emitted as an empty
        # header; render_md_to_json.py drops empty values anyway.
        if not body:
            continue
        blocks.append(f"# {key}\n\n{body}")
    return "\n\n".join(blocks) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=Path(__file__).resolve().parent.parent,
                        type=Path, help="repo root (default: parent of utils/)")
    parser.add_argument("--dry-run", action="store_true",
                        help="report what would be written without writing")
    parser.add_argument("--only", nargs="*", metavar="Y000NN",
                        help="limit to these catalog numbers")
    args = parser.parse_args()

    root = args.root.resolve()
    md_dir = root / "metadata" / "markdown"
    tsv_path = md_dir / "source" / "info.tsv"

    if not tsv_path.exists():
        print(f"ERROR: {tsv_path} not found.")
        return 1

    with tsv_path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))

    only = set(args.only) if args.only else None

    # A duplicate catalog number or stem would silently clobber a sibling, so
    # bail out before writing anything.
    seen_catalog, seen_stem, errors = {}, {}, []
    planned = []

    for i, row in enumerate(rows, start=2):
        if not field(row, "#"):
            continue
        record = build_record(row)
        catalog = record["Catalog number"]
        stem = build_stem(record)

        if catalog in seen_catalog:
            errors.append(f"  line {i}: duplicate catalog number {catalog} "
                          f"(also line {seen_catalog[catalog]})")
        else:
            seen_catalog[catalog] = i

        if stem in seen_stem:
            errors.append(f"  line {i}: duplicate filename stem {stem!r} "
                          f"(also line {seen_stem[stem]})")
        else:
            seen_stem[stem] = i

        if only is None or catalog in only:
            planned.append((stem, record))

    if errors:
        print(f"ERROR: {len(errors)} problem(s) in {tsv_path.name}:")
        for e in errors:
            print(e)
        return 1

    # Filenames are NFC-normalized to match the rest of the repo; macOS readdir
    # can hand back NFD, which would make a rerun create a second file.
    existing = {unicodedata.normalize("NFC", p.name) for p in md_dir.glob("*.md")}

    written = updated = created = 0
    for stem, record in planned:
        name = unicodedata.normalize("NFC", f"{stem}.md")
        path = md_dir / name
        text = render(record)

        if name in existing:
            if path.read_text(encoding="utf-8") == text:
                continue
            updated += 1
            verb = "update"
        else:
            created += 1
            verb = "create"

        if args.dry_run:
            print(f"  would {verb}: {name}")
        else:
            path.write_text(text, encoding="utf-8")
        written += 1

    action = "Would write" if args.dry_run else "Wrote"
    print(f"{action} {written} file(s) in {md_dir} "
          f"({created} new, {updated} changed, {len(planned) - written} unchanged).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
