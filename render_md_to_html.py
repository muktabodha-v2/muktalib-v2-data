import re
import markdown
from pathlib import Path
import sys
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme='HK', to_scheme='IAST')

def parse_custom_markdown(content):
    lines = content.splitlines()
    fields = []
    current_key = None
    current_value_lines = []
    
    # Regex to identify a key. 
    # Matches "Key :" or "Key:" at the start of a line.
    # Must start with a non-space character to avoid matching indented lines.
    key_pattern = re.compile(r"^([a-zA-Z0-9][a-zA-Z0-9 ]*?)\s?:\s*(.*)$")

    for line in lines:
        match = key_pattern.match(line)
        if match:
            # Start of new key
            new_key = match.group(1).strip()
            rest = match.group(2).strip()
            
            # Save previous field if it exists
            if current_key:
                fields.append((current_key, "\n".join(current_value_lines).strip()))
            
            current_key = new_key
            current_value_lines = []
            if rest:
                current_value_lines.append(rest)
        else:
            # Continuation of previous value
            if current_key:
                # We strip the line to remove indentation (like for Revision 0)
                current_value_lines.append(line.strip())

    # Append the last field
    if current_key:
        fields.append((current_key, "\n".join(current_value_lines).strip()))
        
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

def main(root_folder='.'):
    project_root = Path(root_folder).resolve()
    markdown_in_dir = project_root / 'metadata' / 'markdown'
    html_out_dir = project_root / 'metadata' / 'html'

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
        output_lines.append('<br /><span><br /><br /></span>MUKTABODHA INDOLOGICAL RESEARCH INSTITUTE and INSTITUT FRANCAIS DE PONDICHERY<br /><span><br /><br /></span>')
        
        for key, raw_val in fields:
            html_val = render_markdown_value(raw_val)
            
            # Formatting logic to match target HTML quirks
            if key in ["Description", "Notes"]:
                 label_html = f'{key}: <br />'
            elif key == "Uniform title":
                 label_html = f'{key}: ' # No space before colon
            else:
                label_html = f'{key} : ' # Space before colon
            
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
