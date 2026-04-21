#!/usr/bin/env python3
"""
Render curator's overview .md files to .htm and sync curator_overview flags in metadata.json.

Filenames follow the pattern: "<catalog_number> - <rest>.md"
The catalog number is extracted from the filename prefix (up to the first " - " or end of stem).

On each run:
- .htm files are regenerated from .md sources
- metadata.json records with a matching .md file get curator_overview: true
- records whose .md file was removed have curator_overview removed
"""
import json
import re
import sys
from pathlib import Path

import markdown
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme="HK", to_scheme="IAST")


OVERVIEW_DIR_NAME = "curators_overviews"


def catalog_number_from_stem(stem: str) -> str:
    return stem.split(" - ")[0].strip()


def normalize_list_markers(md_text: str) -> str:
    # "7-8." at line start → "7."
    md_text = re.sub(r'^(\s*)(\d+)-\d+\.', r'\1\2.', md_text, flags=re.MULTILINE)
    # "N.\n\n\tcontent" → "N. content"
    # Collapses bare list markers separated from their tab-indented body by a blank line,
    # which markdown would otherwise misparse as a paragraph + code block.
    md_text = re.sub(r'^(\d+\.)\s*\n\n\t', r'\1 ', md_text, flags=re.MULTILINE)
    return md_text


def render_md_to_html_body(md_text: str) -> str:
    return markdown.markdown(normalize_list_markers(md_text), extensions=["extra"])


def wrap_in_html(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
</head>
<body>
{body_html}
</body>
</html>
"""


def main(folder="."):
    root = Path(folder).resolve()
    overview_dir = root / OVERVIEW_DIR_NAME
    metadata_json_path = root / "metadata.json"

    if not overview_dir.exists():
        print(f"No {OVERVIEW_DIR_NAME}/ directory found — nothing to do.")
        return

    with metadata_json_path.open(encoding="utf-8") as f:
        data = json.load(f)

    md_files = list((overview_dir / "markdown").glob("*.md"))
    rendered_catalog_numbers = set()

    for md_file in md_files:
        cat_num = catalog_number_from_stem(md_file.stem)
        if cat_num not in data:
            print(f"WARNING: {md_file.name} — catalog number '{cat_num}' not found in metadata.json, skipping.")
            continue

        md_text = md_file.read_text(encoding="utf-8")
        body_html = render_md_to_html_body(md_text)
        title = data[cat_num].get("Uniform title", cat_num)
        full_html = wrap_in_html(f"Curator's Overview: {title}", body_html)

        if " - " in md_file.stem:
            cat_part, title_part = md_file.stem.split(" - ", 1)
            iast_stem = f"{cat_part} - {T.transliterate(title_part)}"
        else:
            iast_stem = T.transliterate(md_file.stem)
        out_file = overview_dir / (iast_stem + ".htm")
        out_file.write_text(full_html, encoding="utf-8")
        print(f"Rendered {md_file.name} -> {out_file.name}")

        rendered_catalog_numbers.add(cat_num)

    # Sync curator_overview field in metadata.json
    changed = 0
    for cat_num, record in data.items():
        has_overview = cat_num in rendered_catalog_numbers
        currently_flagged = record.get("curator_overview", False)

        if has_overview and not currently_flagged:
            record["curator_overview"] = True
            changed += 1
        elif not has_overview and currently_flagged:
            del record["curator_overview"]
            changed += 1

    if changed:
        metadata_json_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=4), encoding="utf-8"
        )
        print(f"Updated metadata.json ({changed} record(s) changed).")
    else:
        print("metadata.json already up to date.")

    print(f"\nProcessed {len(md_files)} overview file(s).")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
