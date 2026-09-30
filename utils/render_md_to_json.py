#!/usr/bin/env python3
import json
import sys
from pathlib import Path
from utils import parse_markdown_fields_as_dict, transliterate_stem
from validate_metadata import validate, validate_catalog_number, parse_hidden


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
        record = parse_markdown_fields_as_dict(content)

        validate_catalog_number(md_file, record)
        catalog_number = record.get('Catalog number')

        full_filename_html = transliterate_stem(md_file.stem) + ".htm"
        short_filename_html = f"{catalog_number}.htm"

        if catalog_number not in data:
            data[catalog_number] = {}

        if 'file_size' in record:
            record['file_size'] = float(record['file_size'])

        # Stored as JSON true; "false" or a removed field unhides the text.
        if 'Hidden' in record:
            record['Hidden'] = parse_hidden(md_file, record['Hidden'])
        else:
            data[catalog_number].pop('Hidden', None)

        # Never store empty values (e.g. a blank .md field, or "[]"/""
        # inherited from a v1 scrape) — omit the key entirely instead.
        for key, value in record.items():
            if value:
                data[catalog_number][key] = value
            else:
                data[catalog_number].pop(key, None)

        data[catalog_number]['filename'] = full_filename_html
        txt_dev_dir = root / 'content' / 'txt_DEV'
        if not any(txt_dev_dir.glob(f'{md_file.stem}.txt')):
            data[catalog_number]['legacy_catalog_scrape_filename'] = short_filename_html
        else:
            data[catalog_number].pop('legacy_catalog_scrape_filename', None)

        # Remove old field names if they exist (to keep schema clean)
        data[catalog_number].pop('content_filename', None)
        data[catalog_number].pop('metadata_filename', None)

        count += 1

    sorted_data = dict(sorted(data.items()))

    metadata_json_path.write_text(json.dumps(sorted_data, ensure_ascii=False, indent=4), encoding='utf-8')
    print(f'Wrote {metadata_json_path} (Processed {count} markdown files, Total {len(sorted_data)} records).')

    if not validate(root):
        sys.exit(1)

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
