"""
sources.py

Shared knowledge of the repository's canonical text sources.

A text is authored in exactly ONE scheme. `content/txt_DEV/` (Devanagari) and
`content/txt_IAST/` (IAST) are alternative, mutually exclusive starting points
for the same pipeline: whichever directory a text lives in, that file is its
canonical source and the other three schemes are generated from it.

Because both sources render into the SAME four output directories under the
same `<stem>.htm` filename, a stem appearing in both would mean the two runs
silently overwrite each other's output, with the winner decided by execution
order. That is never a legitimate state, so `assert_no_stem_collisions()` fails
loudly rather than letting either source quietly win.
"""

import sys
from pathlib import Path

# Source scheme -> source directory name under content/.
SOURCE_DIRS = {
    'DEV': 'txt_DEV',
    'IAST': 'txt_IAST',
}

# Source scheme -> intermediate XML directory under content/. The distinction is
# carried through the whole pipeline rather than pooled, so every directory name
# states what is actually in it.
XML_DIRS = {
    'DEV': 'xml_DEV',
    'IAST': 'xml_IAST',
}

SOURCE_SCHEMES = tuple(SOURCE_DIRS)


def source_dir(root: Path, scheme: str) -> Path:
    """Path to the source directory for one authoring scheme."""
    if scheme not in SOURCE_DIRS:
        raise ValueError(
            f"unknown source scheme {scheme!r}; expected one of {', '.join(SOURCE_SCHEMES)}"
        )
    return root / 'content' / SOURCE_DIRS[scheme]


def xml_dir(root: Path, scheme: str) -> Path:
    """Path to the intermediate XML directory for one authoring scheme."""
    if scheme not in XML_DIRS:
        raise ValueError(
            f"unknown source scheme {scheme!r}; expected one of {', '.join(SOURCE_SCHEMES)}"
        )
    return root / 'content' / XML_DIRS[scheme]


def iter_xml(root: Path):
    """Yield (scheme, xml_path) across both intermediate directories.

    Stale intermediates are build output and invisible in git, so a stem present
    in both would silently render twice, with the last writer winning. Reject it
    the same way a source collision is rejected.

    An intermediate whose source is gone (deleted, renamed, or moved into
    hide/) is skipped rather than rendered.
    """
    sources = stems_by_scheme(root)
    seen = {}
    found = []
    for scheme in SOURCE_SCHEMES:
        for path in sorted(xml_dir(root, scheme).glob('*.xml')):
            if path.stem not in sources[scheme]:
                print(
                    f"Skipping stale content/{XML_DIRS[scheme]}/{path.name}: "
                    f"no source in content/{SOURCE_DIRS[scheme]}/",
                    file=sys.stderr,
                )
                continue
            if path.stem in seen:
                _fail_xml_collision(path.stem, seen[path.stem], scheme)
            seen[path.stem] = scheme
            found.append((scheme, path))
    return found


def _fail_xml_collision(stem: str, first: str, second: str) -> None:
    print(
        f"ERROR: intermediate XML for {stem!r} exists in both "
        f"content/{XML_DIRS[first]}/ and content/{XML_DIRS[second]}/.\n"
        "This usually means the text's authoring scheme changed and the old\n"
        "intermediate was left behind. These directories are regenerable build\n"
        "output: delete the stale one, or remove both and re-run the txt→xml stage.",
        file=sys.stderr,
    )
    sys.exit(1)


def stems_by_scheme(root: Path) -> dict:
    """Map each source scheme to the set of .txt stems it currently holds."""
    return {
        scheme: {p.stem for p in source_dir(root, scheme).glob('*.txt')}
        for scheme in SOURCE_SCHEMES
    }


def find_stem_collisions(root: Path) -> list:
    """Return sorted stems present in more than one source directory."""
    by_scheme = stems_by_scheme(root)
    shared = set.intersection(*by_scheme.values()) if by_scheme else set()
    return sorted(shared)


def assert_no_stem_collisions(root: Path) -> None:
    """Exit non-zero if any stem is authored in more than one source scheme."""
    collisions = find_stem_collisions(root)
    if not collisions:
        return
    print(
        'ERROR: the following text(s) exist in more than one source scheme.\n'
        'A text must be authored in exactly one scheme — both sources render to\n'
        'the same content/<scheme>/<stem>.htm, so keeping both means one silently\n'
        'overwrites the other. Delete whichever copy is not canonical.\n',
        file=sys.stderr,
    )
    for stem in collisions:
        locations = ', '.join(
            f'content/{SOURCE_DIRS[s]}/{stem}.txt' for s in SOURCE_SCHEMES
        )
        print(f'  {stem}\n      {locations}', file=sys.stderr)
    print(f'\n{len(collisions)} colliding stem(s).', file=sys.stderr)
    sys.exit(1)


def iter_sources(root: Path):
    """Yield (scheme, path) for every source file, collisions already rejected.

    Ordered by scheme then filename so batch runs are deterministic.
    """
    assert_no_stem_collisions(root)
    for scheme in SOURCE_SCHEMES:
        for path in sorted(source_dir(root, scheme).glob('*.txt')):
            yield scheme, path


def scheme_of(path: Path) -> str:
    """Infer the authoring scheme from a source file's parent directory name."""
    parent = path.resolve().parent.name
    for scheme, dirname in SOURCE_DIRS.items():
        if parent == dirname:
            return scheme
    raise ValueError(
        f"cannot infer source scheme: {path} is not under "
        + ' or '.join(f'content/{d}/' for d in SOURCE_DIRS.values())
    )
