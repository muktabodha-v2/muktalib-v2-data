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
    # Matches "Key :" or "Key:" at the start of a line.
    # Must start with a non-space character.
    key_pattern = re.compile(r"^([a-zA-Z0-9][a-zA-Z0-9 ]*?)\s?:\s*(.*)$")

    def flush():
        if current_key:
            # Join lines with newline to preserve paragraph structure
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
                # Remove indentation/whitespace
                stripped = line.strip()
                # If empty line, keep it as empty string to preserve paragraph breaks
                if not line.strip() and not line: 
                     # Actually if line is empty string, stripped is empty.
                     # But splitlines() removes \n. 
                     # If source had \n\n, splitlines gives ['', ''].
                     # We want to preserve empty lines in the value list.
                     current_value_lines.append("")
                else:
                     current_value_lines.append(stripped)
    
    flush()
    return fields

def main(folder='.'):
    root = Path(folder).resolve()
    metadata_markdown_dir = root / 'metadata' / 'markdown'
    metadata_json_path = root / 'metadata.json'

    # Read existing metadata
    if metadata_json_path.exists():
        with metadata_json_path.open(encoding='utf-8') as f:
            data = json.load(f)
    else:
        data = {}

    # Process Markdown files
    md_files = list(metadata_markdown_dir.glob('*.md'))
    if not md_files:
        print(f"No .md files found in {metadata_markdown_dir}")
        return

    count = 0
    for md_file in md_files:
        content = md_file.read_text(encoding='utf-8')
        record = parse_custom_markdown(content)
        
        # Determine Catalog Number
        catalog_number = record.get('Catalog number')
        if not catalog_number:
            print(f"Skipping {md_file.name}: No Catalog number found.")
            continue
        
        # Calculate filenames for metadata tracking
        if " - " in md_file.stem:
            parts = md_file.stem.split(" - ", 1)
            translit_stem = f"{parts[0]} - {T.transliterate(parts[1])}"
        else:
            translit_stem = T.transliterate(md_file.stem)
            
        filename_html = translit_stem + ".htm"
        
        # Upsert into data
        if catalog_number not in data:
            data[catalog_number] = {}
        
        data[catalog_number].update(record)
        
        # Update filename fields if not present (or update them to ensure consistency)
        data[catalog_number]['metadata_filename'] = filename_html
        # If content_filename is missing, we might default it, but better leave it if we don't know the content file path.
        # However, usually content_filename mirrors metadata_filename structure in this project.
        if 'content_filename' not in data[catalog_number]:
             data[catalog_number]['content_filename'] = filename_html
             
        count += 1

    # Sort by Key (Catalog Number)
    sorted_data = dict(sorted(data.items()))

    # Write
    metadata_json_path.write_text(json.dumps(sorted_data, ensure_ascii=False, indent=4), encoding='utf-8')
    print(f'Wrote {metadata_json_path} (Processed {count} markdown files, Total {len(sorted_data)} records).')

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')