# v2 Muktabodha E-Text Library: Data Repository

This repository contains the core text corpus, metadata, and configuration files for the **v2 Muktabodha E-Text Library**. It serves as the data source for the web app (see separate repo).

## Relation to v1

This repository's files were initially scraped from the v1 site, but are becoming the canonical source of truth. Whereas v1 uses a MySQL database for metadata, v2 stores it as a human-readable JSON file.

## Directory Structure

```text
muktalib-v2-data/
├── content/
│   ├── txt_DEV/    # Canonical source: Devanagari plain text with markup sigils
│   ├── xml_DEV/    # Intermediate: structured XML (ephemeral output of utils/render_txt_to_xml.py)
│   ├── DEV/        # Devanagari HTML fragments   ↑
│   ├── HK/         # Harvard-Kyoto HTML fragments  | output of utils/render_xml_to_html.py
│   ├── IAST/       # IAST HTML fragments            |
│   └── VH/         # Velthuis HTML fragments      ↓
├── descriptions/   # JSON descriptions of genres, traditions, and the library
├── metadata/       # Per-text HTML header fragments
├── utils/          # All pipeline, seeding, and validation scripts
├── metadata.json   # Master index of all texts
└── VERSION         # Datestamp; bump this to invalidate the app's ZIP cache
```

## Pipeline

V2 texts flow through a two-stage pipeline:

```
txt_DEV/*.txt  →  utils/render_txt_to_xml.py  →  xml_DEV/*.xml
                                                       ↓
               DEV/ HK/ IAST/ VH/  ←  utils/render_xml_to_html.py
```

Run both stages with:

```bash
make text_data
```

The XML stage tokenizes source text into Sanskrit runs, English spans (`<<...>>` and `<<<...>>>`), and section markers (`<Title>`). The HTML stage transliterates only the Sanskrit runs and section markers, leaving English spans untouched.

### Validating `txt_DEV` sources

`utils/validate_txt_dev.py` checks `content/txt_DEV/*.txt` for illegal characters
and character combinations.

```bash
make validate                          # character whitelist check (errors, exits non-zero)
make validate-next-error               # ... stopping at the very first error
make validate-next-file-with-errors    # ... stopping after the first failing text
make validate-ngram                    # ... plus n-gram check (advisory)
make validate-update-whitelist         # rewrite the whitelist from passing texts
make validate-update-ngram             # record n-gram counts from passing texts
```

All angle-bracket spans and lines are removed first, as is a file-initial
piḷḷaiyār cuḻi (உ, the scribal invocation mark to Gaṇeśa). Every character that
survives must be in the allowed inventory, which lives in
`whitelist_txt_dev.json` — Devanagari proper in one group, attested punctuation
and digits in another. Edit that file to accept or reject a character; the
script is never the place to change what the corpus allows. This catches mojibake, stray Latin, BOMs, zero-width
joiners, and non-breaking spaces. The `--ngram` check adds unigram/bigram
comparison against a baseline, catching legal characters in illegal
combinations, e.g., a colon standing in for visarga (`ा:`). Findings are
reported in IAST, with a line and column that match the source file so the
offending character can be found directly in an editor.

The two `validate-next-*` targets are for working through the corpus one fix at
a time: `-error` reports a single error and stops, `-file-with-errors` reports
everything wrong with the first failing text. Both omit the corpus-wide Tamil
summary. Neither writes to `metadata.json` — nor does `-i` on a single file:
only a full `make validate` has seen every text, and so only it may update the
Tamil fields.

Texts intermixing Devanāgarī Sanskrit and Tamil — the latter using 
Grantha-supplement letters in the Tamil block, NOT true Grantha Unicode —
receive special handling via dedicated fields in `metadata.json`.
The validator records `Tamil Percent` on every run,
and a human-controlled boolean `Tamil Allowed for Validation` permits texts to validate despite Tamil content.
Both metadata fields are removed automatically once a text has no Tamil at all.

Both `-update-` targets are optional and learn only from texts that pass, so a
failing text's defects are never accepted as normal. `validate-update-whitelist`
adds any characters passing texts use that the whitelist lacks; it never removes
entries, since the whitelist encodes what is permitted rather than what the
corpus happens to contain today. The n-gram baseline
(`reference_ngrams_txt_dev.json`) is not committed.

### Future direction

Because the pipeline can now distinguish Sanskrit from non-Sanskrit content, it is in principle no longer necessary to pre-render four static copies of each text. The long-term goal is to store texts in a single scheme and generate per-scheme ZIP bundles at server startup (then serve from cache), eliminating the four-directory layout entirely. V1 texts will gradually be updated to participate in this flow, as well.

## Data Components

### Master Index (`metadata.json`)

Central metadata for all texts. Keys are catalog numbers (e.g. `M00001`); values contain:

- `Catalog number`, `Uniform title`, `filename`
- `Author`, `Commentator`
- `Traditions` (list), `Genre`
- `KSTS vols` — Kashmir Series of Texts and Studies volume numbers, if applicable

### Content (`content/`)

Two strata:

**V2 (structured, pipeline):** Canonical source in `txt_DEV/`. Run `make text_data` to regenerate all four HTML scheme directories. All new texts should be added here, and they must be prepared according to the transcription policy assumed by pipeline.

**V1 (legacy, static):** `DEV/`, `HK/`, `IAST/`, `VH/` were each independently scraped from v1 and are not derived from one another. Not actively maintained due to inherent transliteration inconsistencies in the source data. Therefore, if needed, edit `.htm` files in each scheme directory directly; changes do not propagate between schemes.

To part of the audit process to understand a text on the way to promoting it to v2, prepare a `txt_DEV` source and run `utils/render_txt_to_audit_html.py` to overwrite the four scheme directories. The output will not be correct (English spans are mangled, no XML markup awareness), but diffing it against the original reveals transliteration disagreements between the old v1 system and skrutable, and inconsistencies in the old system's handling of asterisk-prefixed lines. After making use of these insights, add the sigil markup and run it through `make text_data` instead.

Content files are HTML fragments. The app makes two minor transformations at serve time:
- **Web viewing:** `<pre>` tags replaced by `<p>`/`<br>` for responsive layout.
- **Downloads:** Original `<pre>` tags preserved in ZIP bundles.

### Metadata Headers (`metadata/`)

HTML fragments with title, author, catalog number, etc. Combined with content files at serve time to produce a complete viewable text.

### Auxiliary Files

- `descriptions/` — JSON descriptions for genres, traditions, and the library; used in the UI sidebar.
- `VERSION` — Datestamp string (e.g. `2025-12-09`). Bump this when updating data so the app regenerates cached ZIP bundles.

## Integration with the App

Mount this repo into the app container at `/app/static/data/text_data`:

```bash
docker run -v /path/to/muktalib-v2-data:/app/static/data/text_data ...
```

For local development, symlink it instead:

```bash
ln -s /path/to/muktalib-v2-data /path/to/muktalib-v2-app/static/data/text_data
```

## Adding or Updating Texts

**New text (pipeline):**
1. Add a `.txt` file to `content/txt_DEV/` (filename in IAST, content in Devanagari with sigil markup).
2. Run `make text_data` to regenerate XML and all four scheme HTML directories.
3. Add the entry to `metadata.json` and add the corresponding header to `metadata/`.
4. Bump `VERSION`.

**Old-stratum edit:** Edit the `.htm` directly in each of the four scheme directories.
