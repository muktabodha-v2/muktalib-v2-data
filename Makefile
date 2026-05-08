.PHONY: metadata text_data

metadata:
	python3 render_md_to_json.py
	python3 render_md_to_html.py
	python3 render_curators_overviews.py
	python3 validate_metadata.py

# content/txt_DEV/*.txt → content/DEV/ (raw), IAST/ HK/ VH/ (transliterated)
text_data:
	python3 render_txt_to_html.py --mode v2

# content/IAST/*.htm → content/DEV/ HK/ VH/
# DO NOT USE: old data has inherent transliteration problems
# text_data_v1:
#	python3 render_txt_to_html.py --mode v1
