# v2 Muktabodha E-Text Library: Data Repository

This repository contains the core text corpus, metadata, and configuration files for the **v2 Muktabodha E-Text Library**. It serves as the data source for the web app (see separate repo).

## Relation to v1 E-Text Library Collection

This repository's files were initially scraped from the [v1 site](https://muktalib7.com/DL_CATALOG_ROOT/DL_CATALOG/DL_CATALOG_USER_INTERFACE/dl_user_interface_frameset.htm), but over time they will become the ground truth for both versions of the site. Whereas the v1 site relies on a MySQL database for the approximately 1 MB of metadata, this has been parsed into a simpler, human-readable JSON file in the v2 data repo.

## Directory Structure

```text
muktalib-v2-data/
├── content/              # The text content in various transliteration schemes (HTML fragments)
│   ├── DEV/              # Devanagari
│   ├── HK/               # Harvard-Kyoto
│   ├── IAST/             # International Alphabet of Sanskrit Transliteration
│   └── VH/               # Velthuis
├── metadata/             # Metadata headers for each text (HTML fragments)
├── metadata.json         # Master index of all texts
├── genre_descriptions.json       # Descriptions of Genres used for filtering
├── tradition_descriptions.json   # Descriptions for Traditions used for filtering
└── VERSION               # Current version of the data release
```

## Data Components

### 1. Master Index (`metadata.json`)
The `metadata.json` file is the central database for the library. It is a JSON object where keys are **Catalog Numbers** (e.g., "M00001") and values are objects containing text details.

**Key Fields:**
- `Catalog number`: Unique identifier.
- `Uniform title`: The display title of the text.
- `content_filename`: The filename used to locate the text in `content/` and `metadata/` directories.
- `Author` / `Commentator`: Attribution details.
- `Traditions`: List of associated traditions.
- `Genre`: The genre of the text.
- `KSTS vols`: Associated volume numbers for Kashmir Series of Texts and Studies (if applicable).

### 2. Content (`content/`)
Contains the actual text data. To support fast switching between transliteration schemes without on-the-fly computation, texts are pre-transliterated into four subdirectories:
- **DEV:** Devanagari
- **HK:** Harvard-Kyoto
- **IAST:** International Alphabet of Sanskrit Transliteration
- **VH:** Velthuis

Files inside these directories are HTML fragments that are minimally modified by the application during serving:
- **Web Viewing:** Default `<pre>` tags (which preserve whitespace) are replaced by `<p>` and `<br>` tags for better responsiveness and reading flow.
- **Downloads:** The original `<pre>` tags are preserved in the generated ZIP bundles.

### 3. Metadata Headers (`metadata/`)
Contains HTML fragments representing the header information (Title, Author, Catalog Number, etc.) for each text. These are combined with the content files by the application to form the full viewable text.

### 4. Auxiliary Files
- `genre_descriptions.json` & `tradition_descriptions.json`: Provide human-readable descriptions for the two classifications used in the application's UI filters.
- `VERSION`: Contains a datestamp string (e.g., `2025-12-09`) used by the app to cache download bundles and also inform the user of when data was last updated.

## Integration with Application

This repository is designed to be decoupled from the code. It should be mounted into the `muktalib-v2-app` container at runtime.

**Expected Path in App:** `/app/static/data/text_data`

### Docker Usage
When running the `muktalib-v2-app`, this folder is typically mounted as a volume:

```bash
docker run -v /path/to/muktalib-v2-data:/app/static/data/text_data ...
```

### Local Development
For local development, you can also symlink this directory into the app's static folder:

```bash
ln -s /path/to/muktalib-v2-data /path/to/muktalib-v2-app/static/data/text_data
```

## Updating Data

1. **Add/Edit Text:** Update files in `content/` (ensure all 4 schemes are updated) and `metadata/`.
2. **Update Index:** Add or modify the entry in `metadata.json` ensuring `content_filename` matches the new files.
3. **Bump Version:** Increment the datestamp in the `VERSION` file to invalidate application caches.