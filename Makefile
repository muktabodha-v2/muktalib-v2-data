.PHONY: metadata text_data seed-txt seed-txt-add-markup seed-metadata \
        validate validate-scheme validate-next-error \
        validate-next-file-with-errors validate-ngram \
        validate-update-whitelist validate-update-ngram

# Add REDO_FILESIZES=1 to first rewrite file_size in every metadata .md file
# (hide/ included) to match its source txt on disk:
#   make metadata REDO_FILESIZES=1
# Without it, a file_size that doesn't match the txt fails validation.
metadata:
ifeq ($(REDO_FILESIZES),1)
	python3 utils/redo_file_sizes.py
endif
	python3 utils/render_md_to_json.py
	python3 utils/render_md_to_html.py
	python3 utils/render_curators_overviews.py
	python3 utils/validate_metadata.py

# content/txt_DEV/*.txt  → content/xml_DEV/  ┐
# content/txt_IAST/*.txt → content/xml_IAST/ ┴→ content/DEV/ IAST/ HK/ VH/
#
# A text is authored in exactly ONE source scheme; that scheme's output is a
# verbatim passthrough and the other three are transliterated from it. Both
# sources render to the same content/<scheme>/<stem>.htm, so a stem appearing
# in both directories aborts the run (see utils/sources.py).
text_data:
	python3 utils/render_txt_to_xml.py
	python3 utils/render_xml_to_html.py

# Seed content/txt_DEV/*.txt from legacy content/DEV/*.htm for the named catalog
# numbers — a promotion decision, so they must be listed explicitly:
#   make seed-txt CATALOG="I00036 I00037 M00618"
# Then, after reviewing and committing, wrap parenthetical English annotations:
#   make seed-txt-add-markup CATALOG="I00036 I00037"
# Existing txt_DEV files are never overwritten. See CLAUDE.md for what remains
# manual afterwards (sigil markup, metadata review, make text_data).
seed-txt:
	@test -n "$(CATALOG)" || { echo 'Usage: make seed-txt CATALOG="I00036 I00037"'; exit 1; }
	python3 utils/seed_txt_dev_from_legacy_dev.py $(CATALOG)

seed-txt-add-markup:
	@test -n "$(CATALOG)" || { echo 'Usage: make seed-txt-add-markup CATALOG="I00036 I00037"'; exit 1; }
	python3 utils/seed_txt_dev_from_legacy_dev.py --add-markup $(CATALOG)

# Seed metadata/markdown/*.md for any newly promoted text (safe to run anytime).
seed-metadata:
	python3 utils/seed_markdown_from_metadata.py

# Character-level validation of the canonical sources. Each scheme has its own
# whitelist, so DEV and IAST are validated in separate passes.
# Also refreshes "Tamil Percent" in metadata.json on every run.
validate:
	python3 utils/validate_txt.py --scheme DEV
	python3 utils/validate_txt.py --scheme IAST

# Validate one scheme only: make validate-scheme SCHEME=IAST
validate-scheme:
	@test -n "$(SCHEME)" || { echo 'Usage: make validate-scheme SCHEME=DEV|IAST'; exit 1; }
	python3 utils/validate_txt.py --scheme $(SCHEME)

# The targets below work on ONE scheme at a time, since each has its own
# whitelist and n-gram baseline. They default to DEV; add SCHEME=IAST to
# work through the IAST sources instead, e.g.
#   make validate-next-error SCHEME=IAST

# Stop at the very first error, reporting only that one.
validate-next-error:
	python3 utils/validate_txt.py --first-error --scheme $(or $(SCHEME),DEV)

# Stop at the first failing text, reporting all of its errors.
validate-next-file-with-errors:
	python3 utils/validate_txt.py --first-file-with-errors --scheme $(or $(SCHEME),DEV)

# Additionally check n-grams against the scheme's baseline (advisory).
validate-ngram:
	python3 utils/validate_txt.py --ngram --scheme $(or $(SCHEME),DEV)

# Rewrite a scheme's whitelist from the characters used by passing texts.
# Optional: the whitelist is normally hand-edited. Review the diff afterwards.
#   make validate-update-whitelist            # DEV (default)
#   make validate-update-whitelist SCHEME=IAST
validate-update-whitelist:
	python3 utils/validate_txt.py --update-whitelist --scheme $(or $(SCHEME),DEV)

# Fold current counts into the n-gram baseline (passing texts only).
# Run only after addressing outstanding findings.
validate-update-ngram:
	python3 utils/validate_txt.py --update-ngram --scheme $(or $(SCHEME),DEV)

# content/IAST/*.htm → content/DEV/ HK/ VH/
# DO NOT USE: old data has inherent transliteration problems
# text_data_v1:
#	python3 utils/render_txt_to_audit_html.py
