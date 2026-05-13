.PHONY: metadata text_data

metadata:
	python3 render_md_to_json.py
	python3 render_md_to_html.py
	python3 render_curators_overviews.py
	python3 validate_metadata.py

# content/txt_DEV/*.txt → content/xml_DEV/ → content/DEV/ IAST/ HK/ VH/
text_data:
	python3 render_txt_to_xml.py
	python3 render_xml_to_html.py

# content/IAST/*.htm → content/DEV/ HK/ VH/
# DO NOT USE: old data has inherent transliteration problems
# text_data_v1:
#	python3 render_txt_to_audit_html.py
