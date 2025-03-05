import os
import json

METADATA_JSON_PATH = 'metadata.json'

# Define the directories
METADATA_DIR = "metadata"
CONTENT_DIR = "content"
OUTPUT_DIR = "combined"

with open(METADATA_JSON_PATH, "r", encoding="utf-8") as json_file:
    records = json.load(json_file)

for scheme in ['HK', 'IAST', 'DEV', 'VH']:

    os.makedirs(os.path.join(OUTPUT_DIR, scheme), exist_ok=True)

    for record in records.values():
        filename = record['content_filename']

        metadata_path = os.path.join(METADATA_DIR, filename)
        with open(metadata_path, 'r', encoding='utf-8') as meta_file:
            metadata_str = meta_file.read().strip()

        content_path = os.path.join(CONTENT_DIR, scheme, filename)
        with open(content_path, 'r', encoding='utf-8') as content_file:
            content_str = content_file.read().strip()

        combined_str = f"{metadata_str}\n\n\n{content_str}"

        output_path = os.path.join(OUTPUT_DIR, scheme, filename)
        with open(output_path, 'w', encoding='utf-8') as output_file:
            output_file.write(combined_str)

