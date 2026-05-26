import re

_HEADER_RE = re.compile(r'^# (.+)$', re.MULTILINE)


def transliterate_stem(stem):
    """Return the markdown stem unchanged (already HK)."""
    return stem


def parse_list_value(text):
    """If value is a hyphen-bullet list, return list of strings; otherwise return None."""
    lines = text.strip().splitlines()
    if lines and all(line.strip().startswith('- ') for line in lines if line.strip()):
        return [line.strip()[2:].strip() for line in lines if line.strip()]
    return None


def parse_markdown_fields_as_tuples(content):
    """Parse # Header\\n\\nValue format into list of (key, value) tuples.
    Hyphen-bullet list values are joined as comma-separated strings."""
    parts = _HEADER_RE.split(content)
    fields = []
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        raw = parts[i + 1].strip()
        as_list = parse_list_value(raw)
        value = ', '.join(as_list) if as_list is not None else raw
        fields.append((key, value))
    return fields


def parse_markdown_fields_as_dict(content):
    """Parse # Header\\n\\nValue format into a dict.
    Hyphen-bullet list values are returned as Python lists."""
    parts = _HEADER_RE.split(content)
    fields = {}
    for i in range(1, len(parts), 2):
        key = parts[i].strip()
        raw = parts[i + 1].strip()
        as_list = parse_list_value(raw)
        fields[key] = as_list if as_list is not None else raw
    return fields
