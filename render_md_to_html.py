import re
import markdown
from pathlib import Path
import sys
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme='HK', to_scheme='IAST')

def parse_custom_markdown(content):
    """Parse # Header\n\nValue format, returning list of (key, value) tuples."""
    parts = re.split(r'^# (.+)$', content, flags=re.MULTILINE)
    fields = []
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        value = parts[i + 1].strip()
        fields.append((key, value))
    return fields

def render_markdown_value(value_text):
    if not value_text:
        return ""

    # Convert value text (markdown) to HTML
    # We avoid BeautifulSoup here because it decodes HTML entities like &rsquo;
    # markdown.markdown preserves them.
    raw_html = markdown.markdown(value_text)

    # Simple regex-based transformation to mimic the joining behavior
    # without decoding entities.
    # 1. Remove <p> tags at start
    # 2. Replace </p>\n<p> or </p><p> with <br /><br />
    # 3. Remove final </p>

    # Normalize newlines and tag spacing
    h = raw_html.replace('\n', ' ')
    h = re.sub(r'</p>\s*<p>', r'<br /><br />', h)
    h = re.sub(r'^\s*<p>', '', h)
    h = re.sub(r'</p>\s*$', '', h)

    return h.strip()

_EXCLUDED_FROM_HTM = {"What's New Timeframe"}

# (display_label, value_suffix)
_RENAMED_IN_HTM = {
    "file_size": ("File Size", " KB"),
}


def main(root_folder='.'):
    project_root = Path(root_folder).resolve()
    markdown_in_dir = project_root / 'metadata' / 'markdown'
    html_out_dir = project_root / 'metadata'

    html_out_dir.mkdir(parents=True, exist_ok=True)

    md_files = list(markdown_in_dir.glob("*.md"))
    if not md_files:
        print(f"No .md files found in {markdown_in_dir}")
        return

    for md_file in md_files:
        with md_file.open(encoding="utf-8") as f:
            content = f.read()

        fields = parse_custom_markdown(content)

        output_lines = []
        output_lines.append("###########################################################################")
        ifp_insert = "and INSTITUT FRANCAIS DE PONDICHERY" if fields[0][1].startswith('I') else ""
        header_line = f'<br /><span><br /><br /></span>MUKTABODHA INDOLOGICAL RESEARCH INSTITUTE{ifp_insert}<br />Use of this material (e-texts) is covered by Creative Commons license BY-NC 4.0.<br /><span><br /><br /></span>'
        output_lines.append(header_line)

        for key, raw_val in fields:
            if key in _EXCLUDED_FROM_HTM:
                continue
            display_key, suffix = _RENAMED_IN_HTM.get(key, (key, ""))
            html_val = render_markdown_value(raw_val) + suffix

            # Formatting logic to match target HTML quirks
            if display_key in ["Description", "Notes"]:
                label_html = f'{display_key}: <br />'
            elif display_key == "Uniform title":
                label_html = f'{display_key}: '
            else:
                label_html = f'{display_key} : '

            line = f'<span class = "listItemName">{label_html}</span><span class="listItem">{html_val}</span><br />'
            output_lines.append(line)

        output_lines.append("")
        output_lines.append("###########################################################################")

        final_html = "\n".join(output_lines)

        # Transliterate filename
        if " - " in md_file.stem:
            parts = md_file.stem.split(" - ", 1)
            new_stem = f"{parts[0]} - {T.transliterate(parts[1])}"
        else:
            new_stem = T.transliterate(md_file.stem)

        out_file = html_out_dir / (new_stem + ".htm")
        out_file.write_text(final_html, encoding="utf-8")
        print(f"Rendered {md_file.relative_to(project_root)} -> {out_file.relative_to(project_root)}")

    print(f"\nProcessed {len(md_files)} files.")

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '.')
