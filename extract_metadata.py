import os
import csv
import re

# Define the folder containing the metadata files
metadata_folder = "metadata"

# Define the output CSV file
output_csv = "metadata_extracted.csv"

# Initialize a list to store the extracted data
extracted_data = []

# Loop through all files in the metadata folder
for filename in os.listdir(metadata_folder):
    filepath = os.path.join(metadata_folder, filename)
    if not os.path.isfile(filepath):
        continue

    # Read the file content
    with open(filepath, 'r', encoding='utf-8') as file:
        content = file.read()

    # Extract uniform title
    title_match = re.search(r"Uniform title:\s*(.+)", content, re.IGNORECASE)
    title = title_match.group(1).strip() if title_match else "Unknown"

    # Extract author (check multiple possible keys)
    author_match = re.search(r"(Author|Commentator) :\s*(.+)", content, re.IGNORECASE)
    author = author_match.group(2).strip() if author_match else "Anonymous"

    # Extract catalog number
    catalog_number_match = re.search(r"Catalog number :\s*(.+)", content, re.IGNORECASE)
    catalog_number = catalog_number_match.group(1).strip() if catalog_number_match else "Unknown"

    # Append extracted data to the list
    extracted_data.append({
        "filename": filename,
        "title": title,
        "author": author,
        "catalog_number": catalog_number
    })

# Write the extracted data to a CSV file
with open(output_csv, 'w', newline='', encoding='utf-8') as csvfile:
    fieldnames = ["filename", "title", "author", "catalog_number"]
    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
    
    writer.writeheader()
    writer.writerows(extracted_data)

print(f"Metadata extracted and saved to {output_csv}")
