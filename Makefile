.PHONY: metadata

metadata:
	python3 render_md_to_json.py
	python3 render_md_to_html.py
	rsync -a metadata/html/ metadata/
	rm -rf metadata/html
