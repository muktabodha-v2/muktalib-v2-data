.PHONY: metadata text_data validate validate-next-error \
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
