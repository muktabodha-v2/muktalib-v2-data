#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path
from skrutable.transliteration import Transliterator
from validate_metadata import validate, validate_catalog_number

T = Transliterator(from_scheme="HK", to_scheme="IAST")

def parse_custom_markdown(content):
    """Parse # Header\n\nValue format, returning a dict."""
    parts = re.split(r'^# (.+)$', content, flags=re.MULTILINE)
    fields = {}
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        value = parts[i + 1].strip()
        fields[key] = value
    return fields

def main(folder='.'):
    root = Path(folder).resolve()
    metadata_markdown_dir = root / 'metadata' / 'markdown'
    metadata_json_path = root / 'metadata.json'

    if metadata_json_path.exists():
        with metadata_json_path.open(encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = {}

    md_files = list(metadata_markdown_dir.glob('*.md'))
    if not md_files:
        print(f"No .md files found in {metadata_markdown_dir}")
        return

    count = 0
    for md_file in md_files:
        content = md_file.read_text(encoding='utf-8')
        record = parse_custom_markdown(content)
        
        validate_catalog_number(md_file, record)
        catalog_number = record.get('Catalog number')
        
        # Calculate full descriptive filename (for 'filename' field)
        if " - " in md_file.stem:
            parts = md_file.stem.split(" - ", 1)
            translit_stem = f"{parts[0]} - {T.transliterate(parts[1])}"
        else:
            translit_stem = T.transliterate(md_file.stem)
        full_filename_html = translit_stem + ".htm"
        
        # Calculate short catalog-only filename (for 'legacy_catalog_scrape_filename' field)
        # Matches the legacy pattern: "CATNUM.htm"
        short_filename_html = f"{catalog_number}.htm"
        
        # Upsert into data
        if catalog_number not in data:
            data[catalog_number] = {}
        
        # Update record
        if 'file_size' in record:
            record['file_size'] = float(record['file_size'])
        data[catalog_number].update(record)
        
        # Set new field names
        data[catalog_number]['filename'] = full_filename_html
        data[catalog_number]['legacy_catalog_scrape_filename'] = short_filename_html
        
        # Remove old field names if they exist (to keep schema clean)
        data[catalog_number].pop('content_filename', None)
        data[catalog_number].pop('metadata_filename', None)
             
        count += 1

    # Sort by Key (Catalog Number)
    sorted_data = dict(sorted(data.items()))

    # Write
    metadata_json_path.write_text(json.dumps(sorted_data, ensure_ascii=False, indent=4), encoding='utf-8')
    print(f'Wrote {metadata_json_path} (Processed {count} markdown files, Total {len(sorted_data)} records).')

    if not validate(root):
        sys.exit(1)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')