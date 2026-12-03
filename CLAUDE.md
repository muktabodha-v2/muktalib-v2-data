# CLAUDE.md

Guidance for Claude Code when working in this repository. See `README.md` for the
full pipeline and directory layout, and `../CLAUDE.md` (parent, not version-controlled)
for how this repo relates to `muktalib-v2-app`.

## Transliteration schemes

Four schemes, used as `content/` subdirectory names, app URL path segments, and ZIP
directory names in the app:
- `IAST` — International Alphabet of Sanskrit Transliteration (source/canonical)
- `DEV` — Devanagari
- `HK` — Harvard-Kyoto
- `VH` — Velthuis

All four are pre-transliterated and stored as static HTML fragments under
`content/DEV|HK|IAST|VH/` — the app serves these as-is for individual text views and
ZIP downloads, with no on-the-fly conversion. (The app's main index page additionally
does *live* client-side transliteration for search/display purposes only, via a
separate JS library — see `muktalib-v2-app/CLAUDE.md`. That does not affect or involve
this repo's content files.)

Two of the four also serve as **authoring** schemes: a v2 text's canonical source
lives in either `content/txt_DEV/` (Devanagari) or `content/txt_IAST/` (IAST),
never both. Sigil markup is identical in either, stage 1 keeps the two apart
through their own intermediate directories (`xml_DEV/`, `xml_IAST/`) and records
the choice on the XML root (`<text scheme="...">`), and stage 2 emits that scheme verbatim
while transliterating the other three from it — so a canonical source is never
round-tripped through another scheme and back. A stem appearing in both source
directories is rejected before anything is written (`utils/sources.py`), because
both would render to the same `content/<scheme>/<stem>.htm`.

## Promoting a v1 text to the v2 pipeline

Some catalog numbers (e.g. `I00036`–`I00043`, `M00618`) exist only in the legacy,
per-scheme `content/DEV|HK|IAST|VH/*.htm` strata (independently scraped from v1, not
derived from one another — see README "V1 (legacy, static)"). Promoting one of these
into the v2 pipeline (`txt_DEV` → `utils/render_txt_to_xml.py` → `utils/render_xml_to_html.py`,
see README "Pipeline") happens in stages. Promotion seeds `txt_DEV`
specifically: the legacy stratum's Devanagari is the input, so `txt_IAST` is a
choice for *new* texts rather than a promotion target. This section covers only the **first,
mechanical stage**: seeding the two files the pipeline needs as inputs. It does NOT
by itself produce sigil-marked source or filled-in metadata — see "Full promotion"
below for what comes after.

### Mechanical seeding step

For each catalog number being promoted:

1. **Seed `content/txt_DEV/<filename>.txt`** from the existing `content/DEV/<filename>.htm`
   by running:

   ```bash
   python utils/seed_txt_dev_from_legacy_dev.py I00036 I00037 ... M00618
   ```

   passing the exact catalog number(s) being promoted, explicitly, as arguments.
   This is deliberately **not** an auto-discovery script — most of
   `content/DEV/*.htm` is permanently-legacy (see README "V1 (legacy, static)":
   inherent transliteration inconsistencies) and must never be bulk-promoted, so
   the caller must name exactly which catalog numbers to seed. For each one, the
   script strips the minimal HTML wrapper only (the leading
   `<br />  \n          <pre>\n` and the trailing footer — `</pre>` plus the closing
   `</div></body></html>` tags, and any `<span><br /><br /></span>` immediately
   preceding `</pre>`) and writes the remaining Sanskrit content through verbatim —
   no sigil markup added, no cleanup of known content warts (e.g. inconsistent
   line-break conventions; those are left for the audit stage below to catch).
   The one exception is a leading UTF-8 BOM, which is stripped: it is an encoding
   artifact rather than content, and passing it through would make every promoted
   text fail `make validate` on an invisible character at 1:1. It skips catalog
   numbers that already have a `content/txt_DEV/*.txt` file, so it's safe to
   re-run.

2. **Seed `metadata/markdown/<filename>.md`** by running:

   ```bash
   python utils/seed_markdown_from_metadata.py
   ```

   This script scans `content/txt_DEV/*.txt` for any file with no corresponding
   `metadata/markdown/*.md` yet (i.e. newly promoted) and, for each one, drafts a
   `.md` directly from the text's existing `metadata.json` entry (populated from the
   v1 scrape): one `# Header` block per key present in that record, in the record's
   own key order, excluding `Subjects`, any `E-text ...` field (v1 download-page
   URLs), `legacy_catalog_scrape_filename`, and `filename`. Everything else present
   is included as-is (e.g. `file_size`, `KSTS vols`, `Publisher`) — there is no fixed
   template field list to fill in or warn about; whatever the v1 scrape happened to
   capture for that catalog number is what gets seeded.

Both files should use the exact same `<filename>` stem as the source `.htm` file.

### Full promotion (not automated by the above)

The seeding step above only creates draft inputs from what the v1 scrape already
recorded — it does not add sigil markup, and the metadata it seeds may be incomplete
or need review before being treated as ground truth. Turning them into a real v2
entry additionally requires, per the README's "Adding or Updating Texts" /
"V1 (legacy, static)" sections:

1. Add sigil markup (`<<...>>` inline English, `<<<...>>>` block English, `<Title>`
   section markers) to the seeded `txt_DEV` file — it starts as plain Devanagari with
   none of this markup.
2. Optionally run `utils/render_txt_to_audit_html.py` first and diff its output against
   the original `content/DEV|HK|IAST|VH/` files to surface transliteration
   disagreements and old-system quirks (asterisk-prefixed lines, etc.) before
   finalizing the sigil markup.
3. Review/complete the seeded `metadata/markdown/<filename>.md` (fill in anything
   missing, e.g. `Genre`, `Author`, `Traditions` if absent from the v1 record) and
   run `utils/render_md_to_html.py` to regenerate the `metadata/<filename>.htm` header
   fragment.
4. Run `make text_data` (or `utils/render_txt_to_xml.py` + `utils/render_xml_to_html.py`) to
   regenerate `content/xml_DEV/` and all four `content/<scheme>/` HTML outputs from the
   sigil-marked source, replacing the old legacy `.htm` files with pipeline output.
5. Run `make metadata` (or `utils/render_md_to_json.py`) to sync the reviewed markdown back
   into `metadata.json` and validate it.
6. Bump `VERSION`.

Do not treat the mechanical seeding step as a complete promotion — a promoted text
is only "done" once sigil markup and metadata are in place and step 4 has run.
