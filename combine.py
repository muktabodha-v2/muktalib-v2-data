import os

# Define the directories
metadata_dir = "metadata"
content_dir = "content"
output_dir = "combined"

# Ensure the output directory exists
os.makedirs(output_dir, exist_ok=True)

# Get a list of filenames in both metadata and content directories
metadata_files = set(os.listdir(metadata_dir))
content_files = set(os.listdir(content_dir))

# Find common filenames in both directories
common_files = metadata_files.intersection(content_files)

# Process each common file
for filename in common_files:
    # Read metadata
    metadata_path = os.path.join(metadata_dir, filename)
    with open(metadata_path, 'r', encoding='utf-8') as meta_file:
        metadata = meta_file.read().strip()

    # Read content
    content_path = os.path.join(content_dir, filename)
    with open(content_path, 'r', encoding='utf-8') as content_file:
        content = content_file.read().strip()

    # Combine with a few newlines in between
    combined_data = f"{metadata}\n\n\n{content}"

    # Write the combined data to the new_combined directory
    output_path = os.path.join(output_dir, filename)
    with open(output_path, 'w', encoding='utf-8') as output_file:
        output_file.write(combined_data)

print(f"Combining complete! Files are saved in the `{output_dir}` directory.")
