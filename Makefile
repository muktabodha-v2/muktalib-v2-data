.PHONY: metadata text_data

metadata:
	python3 render_md_to_json.py
	python3 render_md_to_html.py
	python3 render_curators_overviews.py

text_data:
	python3 render_txt_to_html.py
