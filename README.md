# v2 Muktabodha E-Text Library: Data Repository

This repository contains the core text corpus, metadata, and configuration files for the **v2 Muktabodha E-Text Library**. It serves as the data source for the web app (see separate repo).

## Relation to v1

This repository's files were initially scraped from the v1 site, but are becoming the canonical source of truth. Whereas v1 uses a MySQL database for metadata, v2 stores it as a human-readable JSON file.

## Directory Structure

```text
muktalib-v2-data/
├── content/
│   ├── txt_DEV/    # Canonical source (Devanagari), plain text with markup sigils
│   ├── txt_IAST/   # Canonical source (IAST), same sigils — alternative to txt_DEV
│   ├── xml_DEV/    # Intermediate XML from txt_DEV/  (ephemeral output of
│   ├── xml_IAST/   # Intermediate XML from txt_IAST/   utils/render_txt_to_xml.py)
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
txt_DEV/*.txt   →  utils/render_txt_to_xml.py  →  xml_DEV/*.xml   ┐
txt_IAST/*.txt  →  utils/render_txt_to_xml.py  →  xml_IAST/*.xml  ┤
                                                                  ↓
                     DEV/ HK/ IAST/ VH/  ←  utils/render_xml_to_html.py
```

Run both stages with:

```bash
make text_data
```

The XML stage tokenizes source text into Sanskrit runs, English spans (`<<...>>` and `<<<...>>>`), and section markers (`<Title>`). The HTML stage transliterates only the Sanskrit runs and section markers, leaving English spans untouched.

### Choosing a source scheme

A text is authored in **exactly one** scheme — Devanagari in `txt_DEV/` or IAST
in `txt_IAST/` — and that file is its canonical source. Sigil markup is
identical in both, and the tokenizer is scheme-agnostic, so the two share one
code path. Each source keeps its own intermediate directory — `txt_DEV/` →
`xml_DEV/`, `txt_IAST/` → `xml_IAST/` — and stage 1 additionally records the
scheme on the XML root (`<text scheme="IAST">`), so a file is self-describing
even read on its own. Stage 2 reads both directories, passes each text's own
scheme through **verbatim**, and transliterates the other three from it. The
canonical text is therefore never round-tripped through another scheme and back.

Because both sources render to the same `content/<scheme>/<stem>.htm`, a stem
present in *both* source directories would mean one silently overwriting the
other. This is rejected outright: `make text_data` and `make validate` abort
before writing anything, naming the offending stems. Delete whichever copy is
not canonical. See `utils/sources.py`.

### Validating sources

`utils/validate_txt.py` checks the canonical sources for illegal characters
and character combinations. Each scheme validates against its own whitelist —
`whitelist_txt_dev.json` and `whitelist_txt_iast.json` — since what is legal in
one is meaningless in the other, so the two run as separate passes. A scheme
with no texts yet is not an error.

```bash
make validate                          # both schemes (errors, exits non-zero)
make validate-scheme SCHEME=IAST       # one scheme only
make validate-next-error               # ... stopping at the very first error
make validate-next-file-with-errors    # ... stopping after the first failing text
make validate-ngram                    # ... plus n-gram check (advisory)
make validate-update-whitelist         # rewrite a whitelist from passing texts
                                       #   (add SCHEME=IAST for the IAST one)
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

### Precomposed diacritics in metadata

`make metadata` fails if metadata or curator's-overview files contain decomposed
Latin diacritics (e.g. `m` + U+0323 instead of `ṃ` U+1E43). To fix:

```bash
python3 utils/validate_metadata.py --fix-diacritic-composition
# then review the diff, re-run make metadata
```

It also fails on non-ASCII filenames (e.g. an en dash) under `metadata/`,
`curators_overviews/` and `content/`; rename those by hand.

### File sizes in metadata

`make metadata` also fails if a metadata `.md` file's `file_size` doesn't match
its source txt on disk (`content/txt_DEV/` or `content/txt_IAST/`): bytes / 1000,
rounded half up to one decimal place. Held-back texts in `metadata/markdown/hide/`
are checked too (against a txt in either source directory or its `hide/`); one
with no txt yet is skipped. To rewrite every value from the txt on disk, adding
the field where it's missing, then carry on with the usual regeneration:

```bash
make metadata REDO_FILESIZES=1
```

`python3 utils/redo_file_sizes.py --dry-run` lists what that would change.

### Future direction

Because the pipeline can now distinguish Sanskrit from non-Sanskrit content, it is in principle no longer necessary to pre-render four static copies of each text. The long-term goal is to store texts in a single scheme and generate per-scheme ZIP bundles at server startup (then serve from cache), eliminating the four-directory layout entirely. V1 texts will gradually be updated to participate in this flow, as well.

Note that this concerns *output* storage and is a separate axis from the two
*input* schemes above: accepting both `txt_DEV` and `txt_IAST` as authoring
sources does not multiply the rendered output, since each text still has exactly
one canonical source and stage 2 already emits the authoring scheme verbatim.

## Data Components

### Master Index (`metadata.json`)

Central metadata for all texts. Keys are catalog numbers (e.g. `M00001`); values contain:

- `Catalog number`, `Uniform title`, `filename`
- `Author`, `Commentator`
- `Traditions` (list), `Genre`
- `KSTS vols` — Kashmir Series of Texts and Studies volume numbers, if applicable

### Content (`content/`)

Two strata:

**V2 (structured, pipeline):** Canonical source in `txt_DEV/` (Devanagari) or `txt_IAST/` (IAST) — one or the other, never both. Run `make text_data` to regenerate all four HTML scheme directories. All new texts should be added here, and they must be prepared according to the transcription policy assumed by pipeline.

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
1. Add a `.txt` file to `content/txt_DEV/` (content in Devanagari) **or**
   `content/txt_IAST/` (content in IAST), with sigil markup either way. The
   filename is always in IAST. Pick one directory — a stem in both is rejected.
2. Run `make text_data` to regenerate XML and all four scheme HTML directories.
3. Add the entry to `metadata.json` and add the corresponding header to `metadata/`.
4. Bump `VERSION`.

**Old-stratum edit:** Edit the `.htm` directly in each of the four scheme directories.

**Holding a text back:** Keep its metadata in `metadata/markdown/hide/` instead of
`metadata/markdown/`. `make metadata` only reads the top-level `*.md` files, so a
text in `hide/` gets no `metadata.json` record and no `metadata/*.htm` header, and
the app does not know it exists. To release it, move the `.md` up into
`metadata/markdown/` and run `make metadata`.

`curators_overviews/markdown/hide/` duplicates this structure for curator's
overviews: a held-back text's overview lives there, and is likewise skipped by
`make metadata` until moved up into `curators_overviews/markdown/`. Hide and
release the two files together — `make metadata` fails on an overview whose
metadata is still hidden.

`content/txt_DEV/hide/` and `content/txt_IAST/hide/` do the same for a text's
source: `make text_data` and `make validate` only read the top-level `*.txt`
files. Intermediate XML left over from before a source was hidden is skipped
too, so no `content/<scheme>/*.htm` is rendered for it.
