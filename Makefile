.PHONY: metadata text_data seed-txt seed-txt-add-markup seed-metadata \
        validate validate-next-error \
        validate-next-file-with-errors validate-ngram \
        validate-update-whitelist validate-update-ngram

metadata:
	python3 utils/render_md_to_json.py
	python3 utils/render_md_to_html.py
	python3 utils/render_curators_overviews.py
	python3 utils/validate_metadata.py

# content/txt_DEV/*.txt → content/xml_DEV/ → content/DEV/ IAST/ HK/ VH/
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

# Character-level validation of content/txt_DEV/*.txt.
# Also refreshes "Tamil Percent" in metadata.json on every run.
validate:
	python3 utils/validate_txt_dev.py

# Stop at the very first error, reporting only that one.
validate-next-error:
	python3 utils/validate_txt_dev.py --first-error

# Stop at the first failing text, reporting all of its errors.
validate-next-file-with-errors:
	python3 utils/validate_txt_dev.py --first-file-with-errors

# Additionally check n-grams against reference_ngrams_txt_dev.json (advisory).
validate-ngram:
	python3 utils/validate_txt_dev.py --ngram

# Rewrite whitelist_txt_dev.json from the characters used by passing texts.
# Optional: the whitelist is normally hand-edited. Review the diff afterwards.
validate-update-whitelist:
	python3 utils/validate_txt_dev.py --update-whitelist

# Fold current counts into the n-gram baseline (passing texts only).
# Run only after addressing outstanding findings.
validate-update-ngram:
	python3 utils/validate_txt_dev.py --update-ngram

# content/IAST/*.htm → content/DEV/ HK/ VH/
# DO NOT USE: old data has inherent transliteration problems
# text_data_v1:
#	python3 utils/render_txt_to_audit_html.py
