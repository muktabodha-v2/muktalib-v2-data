import re
from skrutable.transliteration import Transliterator

T = Transliterator(from_scheme='HK', to_scheme='IAST')

_HEADER_RE = re.compile(r'^# (.+)$', re.MULTILINE)


def transliterate_stem(stem):
    """Transliterate the title portion of a markdown stem (after 'CATNUM - ')."""
    if ' - ' in stem:
        parts = stem.split(' - ', 1)
        return f"{parts[0]} - {T.transliterate(parts[1])}"
    return T.transliterate(stem)
