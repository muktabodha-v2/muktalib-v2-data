#!/usr/bin/env python3
import json
import re
import sys
from pathlib import Path
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme="HK", to_scheme="IAST")

def parse_custom_markdown(content):
    lines = content.splitlines()
    fields = {}
    current_key = None
    current_value_lines = []
    
    # Regex to identify a key. 
    key_pattern = re.compile(r"^([a-zA-Z0-9][a-zA-Z0-9 ]*?)\s?:\s*(.*)$")

    def flush():
        if current_key:
            fields[current_key] = "\n".join(current_value_lines).strip()

    for line in lines:
        match = key_pattern.match(line)
        if match:
            flush()
            current_key = match.group(1).strip()
            rest = match.group(2).strip()
            current_value_lines = []
            if rest:
                current_value_lines.append(rest)
        else:
            if current_key:
                stripped = line.strip()
                if not line.strip() and not line: 
                     current_value_lines.append("")
                else:
                     current_value_lines.append(stripped)
    
    flush()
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
        
        catalog_number = record.get('Catalog number')
        if not catalog_number:
            print(f"Skipping {md_file.name}: No Catalog number found.")
            continue
        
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

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')