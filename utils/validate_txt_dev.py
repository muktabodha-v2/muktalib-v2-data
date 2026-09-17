#!/usr/bin/env python3
"""
validate_txt_dev.py

Character-level validation for the canonical text sources:
content/txt_DEV/*.txt (Devanagari) and content/txt_IAST/*.txt (IAST).

Modelled on hansel-data/utils/validation/txt/validate.py, but with the
structural component reduced to near-nothing: this repo's sigil markup carries
no nesting rules worth enforcing here. Sigil-delimited English is simply
*removed* (`<<...>>`, `<<<...>>>`, and standalone `<Title>` section lines),
along with a file-initial piḷḷaiyār cuḻi, and everything that survives is
checked as Sanskrit.

The whitelist check is the irreducible default and always runs. Adding
--ngram additionally checks unigrams/bigrams against a statistical baseline,
catching *legal characters in illegal combinations* — e.g. a colon standing in
for visarga — which the whitelist alone cannot see. N-gram findings are
advisory and never fail the run.

Reporting is always in IAST, whatever the source scheme: a Devanagari
source has its offending character and context transliterated via skrutable
so a reviewer can read them at a glance, while for an IAST source the step is
the identity and the text is simply shown as written.

Each scheme carries its own accepted inventory -- `whitelist_txt_dev.json`
and `whitelist_txt_iast.json` -- because what is legal in one is meaningless
in the other. A stem present in BOTH source directories is rejected outright
before any validation (see utils/sources.py).

Tamil handling
--------------
There is no --tamil flag. Instead, two optional fields per entry in
metadata.json govern it:

  "Tamil Percent"                 float — the share of validatable characters
                                  that are Tamil. Recalculated and rewritten on
                                  every run; a human-readable measure to inform
                                  the bool. Normally 1 decimal place, gaining
                                  precision as needed so a nonzero measurement
                                  never displays as 0.0.
  "Tamil Allowed for Validation"  bool — set by a human after reviewing the
                                  percentage.

The validator stays strict: a text containing Tamil fails loudly unless BOTH
fields are present and the bool is True. When a text contains no Tamil at all,
both fields are deleted automatically rather than left as a 0.0 and a stale
approval.

The n-gram baseline is not self-approving: --update-ngram folds current counts
into reference_ngrams_txt_dev.json only when explicitly asked, and learns only
from texts that pass, so a failing text's defects never become "familiar".

Usage:
  python utils/validate_txt_dev.py                       # validate all files
  python utils/validate_txt_dev.py --scheme IAST         # only IAST sources
  python utils/validate_txt_dev.py -i "content/txt_DEV/M00673 - ....txt"
  python utils/validate_txt_dev.py --first-error         # one error, then stop
  python utils/validate_txt_dev.py --first-file-with-errors
  python utils/validate_txt_dev.py --ngram               # + n-gram check
  python utils/validate_txt_dev.py --ngram --update-ngram
"""

import argparse
import json
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from skrutable.transliteration import Transliterator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sources import (
    SOURCE_DIRS,
    SOURCE_SCHEMES,
    assert_no_stem_collisions,
    scheme_of,
    source_dir,
)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

CONFIG = {
    'max_ngram_size': 2,          # unigrams and bigrams
    'reference_ngrams_filename': 'reference_ngrams_txt_dev.json',
    'whitelist_filename': 'whitelist_txt_dev.json',
    # Per-scheme overrides; the keys above remain the DEV defaults so existing
    # filenames and their git history are untouched.
    'per_scheme': {
        'DEV': {
            'whitelist_filename': 'whitelist_txt_dev.json',
            'reference_ngrams_filename': 'reference_ngrams_txt_dev.json',
            'script_group': 'devanagari',
            'script_range': (0x0900, 0x097F),
        },
        'IAST': {
            'whitelist_filename': 'whitelist_txt_iast.json',
            'reference_ngrams_filename': 'reference_ngrams_txt_iast.json',
            'script_group': 'iast',
            'script_range': (0x0000, 0x024F),  # ASCII + Latin-1/Ext-A/B diacritics
        },
    },
    'residuals_ranking_k': 10,
    'residual_threshold': 100,
    'context_chars': 30,          # context shown either side of a violation
    'max_reports_per_char': 3,    # distinct contexts shown per offending char
    'max_tamil_precision': 6,     # decimal places "Tamil Percent" may grow to
}

TAMIL_PERCENT_FIELD = 'Tamil Percent'
TAMIL_ALLOWED_FIELD = 'Tamil Allowed for Validation'

# skrutable does not transliterate the OM sign (U+0950); route it through the
# pedestrian ओं first, exactly as render_xml_to_html.py does.
_OM_SIGN = 'ॐ'
_OM_PEDESTRIAN = 'ओं'


# ---------------------------------------------------------------------------
# Allowed character inventory
# ---------------------------------------------------------------------------

# The accepted inventory lives in whitelist_txt_dev.json, NOT in this file:
# it is reviewable data, and changing what the corpus accepts should be a data
# edit with a readable diff, never a code edit.
#
# Two hand-editable groups:
#   "devanagari"  Devanagari proper. The block runs U+0900-U+097F, but not all
#                 of it belongs here - the nukta-composed letters
#                 (U+0958-U+095F) are Perso-Arabic borrowings with no place in
#                 this corpus, and the bare nukta U+093C likewise, so they are
#                 omitted and get flagged.
#   "common"      Punctuation, digits and whitespace attested in the sources
#                 (editorial parentheses, asterisked variants, verse numbering,
#                 ranges, ellipses, and the pipe used as an ASCII danda).
#
# The Tamil block is not part of the whitelist; it is approved per text in
# metadata.json. The whitelist is only ever rewritten by --update-whitelist,
# never as a side effect of validating.

TAMIL_RANGE = (0x0B80, 0x0BFF)
TAMIL_ALLOWED = {chr(cp) for cp in range(TAMIL_RANGE[0], TAMIL_RANGE[1] + 1)}

# A whitelist file has a script group (scheme-specific) and a 'common' group
# (punctuation/digits/whitespace). Both script group names are accepted on read
# so either file loads through the same code path.
WHITELIST_GROUPS = ('devanagari', 'iast', 'common')
WHITESPACE_NAMES = {' ': 'SPACE', '\t': 'TAB', '\n': 'LINE FEED'}

WHITELIST_DESCRIPTION = (
    'Character inventory accepted by utils/validate_txt_dev.py. Anything '
    'outside this set is reported as an illegal character; the Tamil block is '
    'handled separately, per text, via metadata.json. Hand-edit to accept or '
    'reject a character, or regenerate with `make validate-update-whitelist` '
    'to record the characters used by texts that currently pass.'
)


def scheme_config(scheme: str) -> dict:
    """Per-scheme validation settings (whitelist file, n-gram baseline, script
    range). Unknown schemes are a caller bug, not a data problem."""
    try:
        return CONFIG['per_scheme'][scheme]
    except KeyError:
        raise ValueError(
            f"unknown source scheme {scheme!r}; expected one of "
            + ', '.join(CONFIG['per_scheme'])
        ) from None


def is_tamil(ch: str) -> bool:
    return TAMIL_RANGE[0] <= ord(ch) <= TAMIL_RANGE[1]


def load_whitelist(path: Path) -> set:
    """
    Load the accepted character inventory.

    A missing or empty whitelist is fatal: validating against an empty set
    would flag every character in every text, which is worse than not running.
    """
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        print(f"ERROR: whitelist not found: {path}\n"
              f"       Restore it from git, or regenerate it with "
              f"`make validate-update-whitelist`.")
        sys.exit(2)
    allowed = set()
    for group in WHITELIST_GROUPS:
        for item in data.get(group, []):
            allowed.add(item['char'] if isinstance(item, dict) else item)
    if not allowed:
        print(f"ERROR: whitelist {path.name} lists no characters.")
        sys.exit(2)
    return allowed


def whitelist_entry(ch: str) -> dict:
    """One whitelist record: the character, its codepoint, and its name. The
    codepoint and name are for human review; only 'char' is read back."""
    try:
        name = unicodedata.name(ch)
    except ValueError:
        name = WHITESPACE_NAMES.get(ch, '<unnamed>')
    return {'char': ch, 'cp': f'U+{ord(ch):04X}', 'name': name}


def save_whitelist(path: Path, allowed: set, scheme: str = 'DEV') -> None:
    """Rewrite the whitelist, split into its two groups and sorted by codepoint
    so the diff stays stable across runs.

    The script group holds the scheme's own letters; everything else (shared
    punctuation, digits, whitespace) goes to 'common'.
    """
    cfg = scheme_config(scheme)
    lo, hi = cfg['script_range']
    group = cfg['script_group']

    def in_script(c):
        return lo <= ord(c) <= hi

    script = sorted((c for c in allowed if in_script(c)), key=ord)
    common = sorted((c for c in allowed if not in_script(c)), key=ord)
    payload = {
        'description': WHITELIST_DESCRIPTION,
        group: [whitelist_entry(c) for c in script],
        'common': [whitelist_entry(c) for c in common],
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=4) + '\n', encoding='utf-8'
    )


# ---------------------------------------------------------------------------
# Structural stripping (deliberately minimal)
# ---------------------------------------------------------------------------

# Order matters: <<<...>>> must be tried before <<...>>.
_EN_RE = re.compile(r'<<<.*?>>>|<<.*?>>', re.DOTALL)
_SECTION_LINE_RE = re.compile(r'^[ \t]*<[^<>\n]+>[ \t]*$', re.MULTILINE)

# Piḷḷaiyār cuḻi (பிள்ளையார் சுழி): the invocation-to-Gaṇeśa mark a scribe
# writes before beginning a manuscript. It is a scribal glyph rather than a
# word, and has no codepoint of its own, so it is transcribed as the letter உ.
# At the head of a file it is markup, not Tamil-language content — strip it
# like any other sigil, so a text carrying only this mark is not misreported
# as containing Tamil. Mid-file occurrences (section openings) are left alone.
# \A anchors this to the head of the file, so Tamil words beginning in உ are
# untouched anywhere else. The trailing lookahead only requires the mark to
# stand alone, covering the remaining corner case of a text whose very first
# word happens to be Tamil.
_PILLAIYAR_CULI = 'உ'
_INITIAL_PILLAIYAR_CULI_RE = re.compile(rf'\A[\s﻿]*{_PILLAIYAR_CULI}(?=\s|\Z)')


def strip_structure(content: str) -> str:
    """
    Remove sigil-delimited English, standalone <Title> section lines, and a
    file-initial piḷḷaiyār cuḻi, leaving only material that should be Sanskrit.

    Replaced with a single space rather than deleted outright, so that the
    n-gram check does not fuse characters that were never adjacent.
    """
    content = _INITIAL_PILLAIYAR_CULI_RE.sub(' ', content)
    content = _EN_RE.sub(' ', content)
    content = _SECTION_LINE_RE.sub(' ', content)
    return content


def strip_structure_aligned(content: str) -> str:
    """
    Same removals as strip_structure, but each removed character is replaced by
    a space instead of the whole span collapsing to one.

    This keeps every surviving character at its original index, so a violation
    found here can be reported as a line:column the user can actually navigate
    to. Newlines inside removed spans are preserved for the same reason.
    """
    def blank(m: re.Match) -> str:
        return ''.join('\n' if c == '\n' else ' ' for c in m.group(0))

    content = _INITIAL_PILLAIYAR_CULI_RE.sub(blank, content)
    content = _EN_RE.sub(blank, content)
    content = _SECTION_LINE_RE.sub(blank, content)
    return content


def line_col(content: str, idx: int) -> tuple:
    """1-indexed (line, column) of idx within content."""
    line = content.count('\n', 0, idx) + 1
    col = idx - (content.rfind('\n', 0, idx) + 1) + 1
    return line, col


def prepare(content: str) -> str:
    """Strip structure and NFC-compose, the common front end for every check."""
    return unicodedata.normalize('NFC', strip_structure(content))


def check_unbalanced_sigils(content: str, T=None) -> list:
    """
    The one structural check worth keeping: unbalanced English sigils, which
    would silently swallow (or fail to strip) large spans of text and so
    invalidate the character check that follows.

    Matched pairs are blanked rather than deleted, so whatever is left keeps its
    original index and each stray sigil can be reported as a line:column.
    """
    errors = []
    # Blank out well-formed pairs, preserving length and newlines.
    remaining = _EN_RE.sub(
        lambda m: ''.join('\n' if c == '\n' else ' ' for c in m.group(0)), content
    )

    # Longest first: a stray '<<<' must not be counted as a '<<' as well. Each
    # hit is blanked once found, so it is reported under one label only.
    for stray, label in (('>>>', 'block English'), ('<<<', 'block English'),
                         ('>>', 'inline English'), ('<<', 'inline English')):
        hits = []
        start = 0
        while True:
            i = remaining.find(stray, start)
            if i == -1:
                break
            hits.append(i)
            remaining = remaining[:i] + ' ' * len(stray) + remaining[i + len(stray):]
            start = i + len(stray)
        for i in hits:
            line_no, col_no = line_col(content, i)
            detail = f"      {line_no}:{col_no}"
            if T is not None:
                detail += f"\n        {make_context(content, i, T)}"
            errors.append(
                f"Unbalanced {label} sigil {stray!r} — English may not be "
                f"stripped correctly\n{detail}"
            )
    return errors


def check_normalization(content: str, allowed: set) -> list:
    """
    Report NFC-normalization drift.

    Parts of the corpus store combining sequences decomposed (e.g. ग + U+093C
    NUKTA rather than the composed ग़). The character check runs on NFC-composed
    text so that such a sequence is judged as the single character it renders
    as; this reports the drift separately as a warning, since inconsistent
    normalization across files is itself worth knowing about.
    """
    warnings = []
    if content != unicodedata.normalize('NFC', content):
        decomposed = sorted({
            ch for ch in content
            if unicodedata.combining(ch) and ch not in allowed
        })
        detail = ', '.join(describe_char(c) for c in decomposed)
        warnings.append(
            'File is not NFC-normalized'
            + (f'; stray combining marks: {detail}' if detail else '')
        )
    return warnings


# ---------------------------------------------------------------------------
# IAST reporting helpers
# ---------------------------------------------------------------------------

def make_transliterator(scheme: str = 'DEV'):
    """Transliterator into IAST for reporting.

    An IAST source is already IAST, so there is nothing to convert: None means
    "report the text as written".
    """
    if scheme == 'IAST':
        return None
    return Transliterator(from_scheme=scheme, to_scheme='IAST')


def to_iast(text: str, T) -> str:
    if T is None:
        return text
    text = text.replace(_OM_SIGN, _OM_PEDESTRIAN)
    return T.transliterate(text, preserve_anunasika=True)


def describe_char(ch: str, T=None) -> str:
    """Describe an offending character by codepoint, name, and IAST value.

    T is None both when no transliterator was supplied and when the source is
    already IAST; either way to_iast is the identity, so the annotation is
    dropped by the equality check below rather than by a separate guard.
    """
    try:
        name = unicodedata.name(ch)
    except ValueError:
        name = '<unnamed control or unassigned>'
    out = f"U+{ord(ch):04X} {ch!r} ({name})"
    iast = to_iast(ch, T)
    if iast != ch:
        out += f" IAST {iast!r}"
    return out


def ch_display(ch: str) -> str:
    """Render the offending character inline, keeping invisibles visible."""
    if ch.isspace() or unicodedata.category(ch) in ('Cc', 'Cf', 'Cn', 'Co'):
        return f"U+{ord(ch):04X}"
    return ch


def make_context(content: str, idx: int, T) -> str:
    """
    Return an IAST-transliterated context snippet with the offender marked.

    The snippet is clipped to the offender's own line: spilling across newlines
    turned every report into a wall of "\\n"-escaped neighbouring lines, which
    made the actual location harder to see rather than easier.
    """
    k = CONFIG['context_chars']
    line_start = content.rfind('\n', 0, idx) + 1
    line_end = content.find('\n', idx)
    line_end = line_end if line_end != -1 else len(content)

    start = max(line_start, idx - k)
    end = min(line_end, idx + k + 1)
    before, after = content[start:idx], content[idx + 1:end]
    before, after = to_iast(before, T), to_iast(after, T)

    # ►◄ rather than an ASCII marker: the flagged text may itself contain
    # angle brackets, and the marker must stay visually distinct from them.
    snippet = f"{before}►{ch_display(content[idx])}◄{after}"
    if start > line_start:
        snippet = '…' + snippet
    if end < line_end:
        snippet = snippet + '…'
    return snippet.replace('\t', '\\t')


# ---------------------------------------------------------------------------
# Tamil measurement
# ---------------------------------------------------------------------------

def tamil_stats(prepared: str) -> tuple:
    """
    Return (count, percent) of Tamil characters.

    Whitespace is excluded from the denominator so the figure reflects script
    mix rather than line-break density.

    The percentage carries one decimal place normally, but gains precision (up
    to `max_tamil_precision`) as needed so that a nonzero measurement never
    displays as 0.0 — a single stray Tamil character in a long text is exactly
    the case worth seeing. Only a true absence of Tamil yields 0.0, so the
    percentage alone is a reliable presence test once computed this way.
    """
    considered = [c for c in prepared if not c.isspace()]
    n_tamil = sum(1 for c in considered if is_tamil(c))
    if not considered or not n_tamil:
        return n_tamil, 0.0

    raw = 100.0 * n_tamil / len(considered)
    for places in range(1, CONFIG['max_tamil_precision'] + 1):
        pct = round(raw, places)
        if pct > 0.0:
            return n_tamil, pct
    # Vanishingly small but genuinely nonzero: report the smallest value
    # representable at max precision rather than rounding it away to 0.0.
    return n_tamil, round(10.0 ** -CONFIG['max_tamil_precision'], CONFIG['max_tamil_precision'])


# ---------------------------------------------------------------------------
# Content validation (whitelist)
# ---------------------------------------------------------------------------

def validate_content(aligned: str, base_allowed: set, allow_tamil: bool, T,
                     first_only: bool = False) -> tuple:
    """
    Returns (valid, errors). Every character outside the allowed inventory is
    an error, grouped by character so a systematic problem reports once with
    examples rather than thousands of times.

    `aligned` must be index-aligned with the original file (see
    strip_structure_aligned) so violations can be reported as line:column.
    Legality is judged on the NFC-composed form of each character, but indices
    stay in the file's own coordinates — composing the whole string would shift
    them, and the point of these positions is that they match the file on disk.
    """
    allowed = base_allowed | TAMIL_ALLOWED if allow_tamil else base_allowed

    positions = {}
    for i, ch in enumerate(aligned):
        if ch not in allowed and unicodedata.normalize('NFC', ch) not in allowed:
            positions.setdefault(ch, []).append(i)

    if not positions:
        return True, []

    # Normally the most frequent character first, so a systematic problem leads.
    # For a single error, the earliest position is what you want: it is the one
    # to go fix next.
    if first_only:
        ch = min(positions, key=lambda c: positions[c][0])
        idx = positions[ch][0]
        line_no, col_no = line_col(aligned, idx)
        return False, [
            f"Illegal character {describe_char(ch, T)}\n"
            f"      {line_no}:{col_no}\n"
            f"        {make_context(aligned, idx, T)}"
        ]

    errors = []
    for ch, idxs in sorted(positions.items(), key=lambda kv: -len(kv[1])):
        header = f"Illegal character {describe_char(ch, T)} — {len(idxs)}x"
        lines = [header]
        for idx in idxs[:CONFIG['max_reports_per_char']]:
            line_no, col_no = line_col(aligned, idx)
            # "12:2" is exactly what PyCharm's Navigate > Line/Column dialog
            # (⌘L on macOS) accepts, so the position can be pasted straight in.
            lines.append(f"      {line_no}:{col_no}")
            lines.append(f"        {make_context(aligned, idx, T)}")
        if len(idxs) > CONFIG['max_reports_per_char']:
            lines.append(f"      ... and {len(idxs) - CONFIG['max_reports_per_char']} more")
        errors.append('\n'.join(lines))

    return False, errors


# ---------------------------------------------------------------------------
# Statistical validation (n-grams)
# ---------------------------------------------------------------------------

def get_ngrams(content: str, n: int) -> list:
    return [content[i:i + n] for i in range(len(content) - n + 1)]


def calculate_new_ngram_counts(content: str, n: int) -> Counter:
    return Counter(get_ngrams(content, n))


def load_ngram_counts(path: Path, max_n: int) -> dict:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except FileNotFoundError:
        return {str(i): {} for i in range(1, max_n + 1)}


def save_ngram_counts(counts: dict, path: Path) -> None:
    path.write_text(json.dumps(counts, indent=4, ensure_ascii=False), encoding='utf-8')


def upsert_ngram_counts(ref_counts: dict, new_counts: Counter, n: int) -> dict:
    d = ref_counts.get(str(n), {})
    for ngram, count in new_counts.items():
        d[ngram] = d.get(ngram, 0) + count
    ref_counts[str(n)] = dict(sorted(d.items(), key=lambda x: x[1], reverse=True))
    return ref_counts


def calculate_standardized_residuals(ref_counts: dict, new_counts: Counter, n: int) -> dict:
    ref = ref_counts.get(str(n), {})
    total_ref = sum(ref.values())
    if not total_ref:
        return {}
    total_new = sum(new_counts.values())
    residuals = {}
    for ngram, count in ref.items():
        expected = (count / total_ref) * total_new
        if expected > 0:
            residuals[ngram] = (new_counts.get(ngram, 0) - expected) / math.sqrt(expected)
    return residuals


def validate_ngrams(prepared: str, ref_counts: dict, T) -> tuple:
    """
    Returns (unfamiliar_reports, residual_reports, per_n_counts). Neither report
    is fatal — these are signals for review, in keeping with the model's
    treatment of residuals.
    """
    unfamiliar_reports, residual_reports, per_n_counts = [], [], {}

    for n in range(1, CONFIG['max_ngram_size'] + 1):
        new_counts = calculate_new_ngram_counts(prepared, n)
        per_n_counts[n] = new_counts
        known = ref_counts.get(str(n), {})

        for ngram, count in sorted(new_counts.items(), key=lambda x: -x[1]):
            if ngram not in known:
                codes = ','.join(f"U+{ord(c):04X}" for c in ngram)
                iast = to_iast(ngram, T).replace('\n', '\\n').replace('\t', '\\t')
                unfamiliar_reports.append(
                    f"Unfamiliar {n}-gram {ngram!r} [{codes}] IAST {iast!r} (count {count})"
                )

        residuals = calculate_standardized_residuals(ref_counts, new_counts, n)
        ranked = sorted(residuals.items(), key=lambda kv: abs(kv[1]), reverse=True)
        for ngram, residual in ranked[:CONFIG['residuals_ranking_k']]:
            if abs(residual) > CONFIG['residual_threshold']:
                iast = to_iast(ngram, T).replace('\n', '\\n').replace('\t', '\\t')
                residual_reports.append(
                    f"{n}-gram {ngram!r} IAST {iast!r} residual {residual:+.1f} "
                    f"exceeds threshold ({CONFIG['residual_threshold']})"
                )

    return unfamiliar_reports, residual_reports, per_n_counts


# ---------------------------------------------------------------------------
# metadata.json access
# ---------------------------------------------------------------------------

def catalog_number(path: Path) -> str:
    """Catalog number is the leading token of the filename stem."""
    return path.stem.split(' - ')[0].split(' ')[0].strip()


def load_metadata(root: Path) -> dict:
    return json.loads((root / 'metadata.json').read_text(encoding='utf-8'))


def save_metadata(root: Path, metadata: dict) -> None:
    """
    Write metadata.json exactly as render_md_to_json.py does (indent=4,
    ensure_ascii=False, no trailing newline), so diffs stay minimal.
    """
    (root / 'metadata.json').write_text(
        json.dumps(metadata, ensure_ascii=False, indent=4), encoding='utf-8'
    )


def tamil_is_allowed(record: dict) -> bool:
    """
    Tamil passes only when BOTH fields are present and the bool is True.
    A percentage on its own is a measurement, not an approval.
    """
    return (
        TAMIL_PERCENT_FIELD in record
        and record.get(TAMIL_ALLOWED_FIELD) is True
    )


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def gather_files(root: Path, input_filepath: str, scheme: str = None) -> list:
    """Source files to validate.

    A single -i file is taken as given. Otherwise every source in `scheme`, or
    -- with no scheme named -- every source in each directory that has one,
    after rejecting any stem present in both.
    """
    if input_filepath:
        p = Path(input_filepath)
        if not p.is_file():
            print(f"ERROR: no such file: {p}")
            sys.exit(1)
        return [p]

    # Refuse to validate anything while a text is authored in two schemes at
    # once: the same stem would render to the same output file twice.
    assert_no_stem_collisions(root)

    schemes = [scheme] if scheme else list(SOURCE_SCHEMES)
    files = []
    for sc in schemes:
        files.extend(sorted(source_dir(root, sc).glob('*.txt')))
    if not files:
        # A scheme with no texts yet is a normal state, not a failure: until
        # the first text is authored in it, `make validate` must still succeed.
        # Only a total absence of sources means something is actually wrong.
        if scheme and any(
            any(source_dir(root, sc).glob('*.txt')) for sc in SOURCE_SCHEMES
        ):
            print(f"No .txt files in content/{SOURCE_DIRS[scheme]}/ — nothing to validate.")
            sys.exit(0)
        where = ' or '.join(str(source_dir(root, sc)) for sc in schemes)
        print(f"ERROR: no .txt files found in {where}")
        sys.exit(1)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument('root', nargs='?', default='.', help='Project root (default: .)')
    parser.add_argument('-i', '--input-filepath', help='Validate a single .txt file')
    parser.add_argument('--scheme', choices=list(SOURCE_SCHEMES),
                        help='Validate only sources authored in this scheme '
                             '(default: whichever directory has files)')
    parser.add_argument('--ngram', action='store_true',
                        help='Also check n-grams against the statistical baseline')
    parser.add_argument('--first-file-with-errors', action='store_true',
                        help='Stop after the first failing text, reporting all its errors')
    parser.add_argument('--first-error', action='store_true',
                        help='Stop at the very first error, reporting only that one')
    parser.add_argument('--update-whitelist', action='store_true',
                        help='Rewrite the character whitelist from texts that pass')
    parser.add_argument('--update-ngram', action='store_true',
                        help='Fold current counts into the n-gram baseline (implies --ngram)')
    parser.add_argument('-v', '--verbose', action='store_true',
                        help='Also list files that passed')
    args = parser.parse_args()

    do_ngram = args.ngram or args.update_ngram

    # Stopping at the first error necessarily stops at the first failing file.
    stop_early = args.first_file_with_errors or args.first_error

    # A partial scan has not seen every passing text, so recording a baseline
    # from it would silently under-count. Refuse rather than write a bad one.
    if args.update_ngram and stop_early:
        print("ERROR: --update-ngram cannot be combined with --first-error or "
              "--first-file-with-errors (the baseline would be built from a "
              "partial scan).")
        sys.exit(2)

    if args.update_whitelist and (stop_early or args.input_filepath):
        print("ERROR: --update-whitelist needs a full run; it cannot be combined "
              "with --first-error, --first-file-with-errors or -i (the whitelist "
              "would be rewritten from a partial scan, dropping characters the "
              "other texts use).")
        sys.exit(2)

    root = Path(args.root).resolve()

    files = gather_files(root, args.input_filepath, args.scheme)

    # Every file in one run must share a scheme: the whitelist, the n-gram
    # baseline and the reporting transliterator are all scheme-specific.
    schemes = {scheme_of(f) for f in files}
    if len(schemes) > 1:
        print(
            "ERROR: this run spans more than one source scheme "
            f"({', '.join(sorted(schemes))}).\n"
            "       Each scheme validates against its own whitelist and n-gram\n"
            "       baseline, so run them separately with --scheme."
        )
        sys.exit(2)
    scheme = schemes.pop() if schemes else 'DEV'
    cfg = scheme_config(scheme)

    ref_path = root / cfg['reference_ngrams_filename']
    whitelist_path = root / cfg['whitelist_filename']

    metadata = load_metadata(root)
    base_allowed = load_whitelist(whitelist_path)
    T = make_transliterator(scheme)

    ref_counts = load_ngram_counts(ref_path, CONFIG['max_ngram_size']) if do_ngram else {}

    # With no baseline yet, every n-gram is trivially "unfamiliar" — reporting
    # thousands of them would bury the signal. Say so once and stay quiet.
    baseline_empty = do_ngram and not any(ref_counts.get(str(n)) for n in
                                          range(1, CONFIG['max_ngram_size'] + 1))
    if baseline_empty:
        print(
            f"NOTE: no n-gram baseline yet ({ref_path.name}).\n"
            f"      Suppressing unfamiliar-n-gram output; run --update-ngram to\n"
            f"      record one from the texts that currently pass validation."
        )

    passing, failed, tamil_alerts = [], [], []
    tamil_removals = set()
    metadata_dirty = False

    for path in files:
        content = path.read_text(encoding='utf-8')
        # Two views of the same text: `aligned` keeps original indices for
        # line:column reporting; `prepared` is NFC-composed for the n-gram
        # check, where counts matter and positions do not.
        aligned = strip_structure_aligned(content)
        prepared = prepare(content)
        cat = catalog_number(path)
        record = metadata.get(cat)
        reports = []

        # --- Tamil accounting: always measure, then decide ---
        n_tamil, pct = tamil_stats(prepared)
        has_tamil = n_tamil > 0
        allow_tamil = False

        if record is None:
            reports.append(f"  ERROR: no metadata.json entry for catalog number {cat!r}")
        elif has_tamil:
            # The percentage is a measurement, refreshed on every run.
            if record.get(TAMIL_PERCENT_FIELD) != pct:
                record[TAMIL_PERCENT_FIELD] = pct
                metadata_dirty = True
            # Seed the approval field alongside it, defaulting to False, so
            # accepting a text is a one-word edit rather than typing out a new
            # field. Only ever seeded — an existing value is never overwritten.
            if TAMIL_ALLOWED_FIELD not in record:
                record[TAMIL_ALLOWED_FIELD] = False
                metadata_dirty = True
            allow_tamil = tamil_is_allowed(record)

            if not allow_tamil:
                tamil_alerts.append((path.name, cat, pct, n_tamil))
        else:
            # No Tamil at all: both fields are meaningless here, so remove them
            # rather than leaving a 0.0 and a stale approval behind. This also
            # cleans up after Tamil being edited out of a text.
            for field in (TAMIL_PERCENT_FIELD, TAMIL_ALLOWED_FIELD):
                if field in record:
                    del record[field]
                    metadata_dirty = True
                    tamil_removals.add(cat)

        sigil_errors = check_unbalanced_sigils(content, T)
        content_ok, errors = validate_content(
            aligned, base_allowed, allow_tamil, T, first_only=args.first_error
        )

        if args.first_error:
            # One finding only: a sigil error invalidates the stripping the
            # character check depends on, so it takes precedence.
            first = (f"  ERROR: {sigil_errors[0]}" if sigil_errors
                     else f"  ERROR: {errors[0]}" if errors else None)
            if first:
                reports.append(first)
        else:
            reports.extend(f"  ERROR: {e}" for e in sigil_errors)
            reports.extend(f"  WARNING: {w}"
                           for w in check_normalization(content, base_allowed))
            reports.extend(f"  ERROR: {e}" for e in errors)

        if do_ngram and not baseline_empty:
            unfamiliar, residuals, per_n = validate_ngrams(prepared, ref_counts, T)
            reports.extend(f"  UNFAMILIAR: {u}" for u in unfamiliar)
            reports.extend(f"  RESIDUAL: {r}" for r in residuals)

        ok = content_ok and not sigil_errors and record is not None
        (passing if ok else failed).append(path.name)

        if reports:
            print(f"\n{path.name}")
            print('\n'.join(reports))
        elif args.verbose:
            print(f"{path.name}: OK")

        # Stop at the first failing text, for working through them one by one.
        # Nothing is written to metadata.json in this mode — see below.
        if not ok and stop_early:
            remaining = len(files) - files.index(path) - 1
            print(f"\nStopping ({remaining} file(s) not yet checked).")
            break

    # --- Loud, separate alert for unaccounted-for Tamil ---
    # Suppressed in the stop-early modes: their whole point is a short, focused
    # report on one text, and the banner is a corpus-wide summary. The measured
    # percentages are still written to metadata.json below.
    if tamil_alerts and not stop_early:
        print()
        print('!' * 72)
        print('! TAMIL FOUND BUT NOT ACCOUNTED FOR IN metadata.json')
        print('!' * 72)
        for name, cat, pct, n_tamil in tamil_alerts:
            # Print the stored value as-is; a fixed .1f here would redisplay the
            # small-but-nonzero measurements as 0.0, which is what the adaptive
            # precision exists to avoid.
            print(f"!  {cat}  {pct:>8}% Tamil ({n_tamil} chars)  {name}")
        print('!')
        print(f'!  "{TAMIL_PERCENT_FIELD}" has been updated in metadata.json.')
        print(f'!  To accept a text, a human must additionally set')
        print(f'!    "{TAMIL_ALLOWED_FIELD}": true')
        print('!  on that entry. Until then these texts fail validation.')
        print('!' * 72)

    # --- Persist measurements ---
    #
    # Only a run that scanned the whole corpus may write metadata.json. A
    # partial run (--first-error, --first-file-with-errors, or -i) has measured
    # just the files it reached, so writing would record a lopsided snapshot —
    # and, worse, the no-Tamil branch would strip fields from entries whose
    # texts were never examined, silently discarding hand-set approvals.
    # These modes are for reading errors, not for updating state.
    partial_run = stop_early or bool(args.input_filepath)

    if metadata_dirty and not partial_run:
        save_metadata(root, metadata)
        print(f"\nUpdated \"{TAMIL_PERCENT_FIELD}\" in metadata.json.")
        if tamil_removals:
            print(
                f"Removed the Tamil fields from {len(tamil_removals)} entry(s) "
                f"containing no Tamil: {', '.join(sorted(tamil_removals))}"
            )

    # --- Baseline updates, only when explicitly requested ---
    if args.update_whitelist:
        # Record the characters actually used by texts that pass. Failing texts
        # are excluded for the same reason as the n-gram baseline: folding them
        # in would silently accept the mojibake and stray Latin being caught.
        # Tamil is left out — it is approved per text in metadata.json, not here.
        observed = set()
        for path in (p for p in files if p.name in set(passing)):
            for ch in strip_structure_aligned(path.read_text(encoding='utf-8')):
                if not is_tamil(ch):
                    observed.add(ch)

        added = sorted(observed - base_allowed, key=ord)
        dropped = sorted(base_allowed - observed, key=ord)
        save_whitelist(whitelist_path, base_allowed | observed, scheme)

        print(f"\nUpdated {whitelist_path.name} from {len(passing)} passing text(s).")
        if added:
            print(f"  Added {len(added)}: "
                  + ', '.join(f"U+{ord(c):04X}" for c in added))
        # Unused characters are reported but kept: the whitelist encodes what is
        # permitted, not merely what this corpus happens to contain today.
        if dropped:
            print(f"  Kept but unused in passing texts ({len(dropped)}): "
                  + ', '.join(f"U+{ord(c):04X}" for c in dropped))

    if args.update_ngram:
        # Only learn from texts that pass. Folding in a failing text would bake
        # its defects into the reference, so that the very mojibake and stray
        # characters the whitelist rejects would later read as "familiar".
        contributors = [p for p in files if p.name in set(passing)]
        for path in contributors:
            prepared = prepare(path.read_text(encoding='utf-8'))
            for n in range(1, CONFIG['max_ngram_size'] + 1):
                ref_counts = upsert_ngram_counts(
                    ref_counts, calculate_new_ngram_counts(prepared, n), n
                )
        save_ngram_counts(ref_counts, ref_path)
        skipped = len(files) - len(contributors)
        print(
            f"Updated n-gram baseline from {len(contributors)} passing text(s)"
            + (f"; skipped {skipped} failing text(s)." if skipped else ".")
        )

    print()
    if failed:
        print(f"{len(failed)} of {len(files)} file(s) failed validation:")
        for name in failed:
            print(f"  {name}")
        sys.exit(1)

    print(f"All {len(files)} file(s) validated successfully.")
    sys.exit(0)


if __name__ == '__main__':
    main()
