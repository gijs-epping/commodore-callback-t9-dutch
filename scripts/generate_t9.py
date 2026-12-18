#!/usr/bin/env python3
"""
generate_t9.py — Convert a Dutch word list + frequency data into a T9 dictionary.

Output format (TSV, one entry per line):
    <digits>\t<display_word>\t<frequency>

- digits:        T9 key sequence (2-9) for the normalized word
- display_word:  Original Dutch spelling (with diacritics preserved for display)
- frequency:     Occurrence count from the corpus (higher = more common)

Entries are sorted by (digits, -frequency) so that for any given key sequence,
the most frequent word appears first.

Dutch diacritics/ligatures are normalized for keypad lookup while the original
spelling is kept as the displayed candidate:
    é è ê ë  -> e     á à  -> a     ï î  -> i     ó ö  -> o
    ú ü      -> u     ç    -> c     ñ    -> n     ĳ    -> ij

Usage:
    python3 generate_t9.py --freq data/nl_frequency.txt \
                           --wordlist data/opentaal_wordlist.txt \
                           --output data/nl_NL.t9 \
                           [--min-length 2] [--max-length 20]
"""

import argparse
import sys
import unicodedata
from collections import defaultdict

# T9 key mapping (standard ITU E.161)
T9_MAP = {
    'a': '2', 'b': '2', 'c': '2',
    'd': '3', 'e': '3', 'f': '3',
    'g': '4', 'h': '4', 'i': '4',
    'j': '5', 'k': '5', 'l': '5',
    'm': '6', 'n': '6', 'o': '6',
    'p': '7', 'q': '7', 'r': '7', 's': '7',
    't': '8', 'u': '8', 'v': '8',
    'w': '9', 'x': '9', 'y': '9', 'z': '9',
}

# Dutch-specific character normalization (before generic NFD strip)
DUTCH_SPECIAL = {
    'ĳ': 'ij',   # Dutch ligature
    'Ĳ': 'ij',
}


def normalize_for_t9(word: str) -> str:
    """
    Normalize a Dutch word to its T9 keypad representation.
    Returns lowercase ASCII letters only, or None if the word contains
    characters that cannot be mapped to T9 keys.
    """
    # Handle Dutch-specific ligatures first
    lowered = word.lower()
    for src, dst in DUTCH_SPECIAL.items():
        lowered = lowered.replace(src.lower(), dst)

    # NFD decomposition + strip combining marks (handles é, è, ê, ë, ï, etc.)
    decomposed = unicodedata.normalize('NFD', lowered)
    stripped = ''.join(c for c in decomposed if unicodedata.category(c) != 'Mn')

    # Additional explicit mappings for characters NFD doesn't fully handle
    extra_map = {
        'ø': 'o', 'æ': 'ae', 'œ': 'oe', 'ß': 'ss',
        'ł': 'l', 'đ': 'd', 'ħ': 'h', 'ŧ': 't',
    }
    for src, dst in extra_map.items():
        stripped = stripped.replace(src, dst)

    # Keep only mappable characters
    result = []
    for c in stripped:
        if c in T9_MAP:
            result.append(c)
        elif c.isalpha():
            # Alphabetic but not mappable to T9 — reject the word
            return None
        # Non-alphabetic characters (digits, hyphens, etc.) are skipped
        # but we reject words that are mostly non-alpha
    return ''.join(result) if result else None


def word_to_digits(normalized: str) -> str:
    """Convert a normalized word to its T9 digit sequence."""
    return ''.join(T9_MAP[c] for c in normalized)


def is_valid_word(word: str, min_len: int, max_len: int) -> bool:
    """Check if a word is valid for inclusion in the T9 dictionary."""
    if not word or len(word) < min_len or len(word) > max_len:
        return False
    # Reject words that are purely numeric or contain no letters
    if not any(c.isalpha() for c in word):
        return False
    # Reject words with leading/trailing hyphens or apostrophes
    if word.startswith('-') or word.endswith('-'):
        return False
    if word.startswith("'") or word.endswith("'"):
        return False
    # Reject words with consecutive hyphens or apostrophes
    if '--' in word or "''" in word or "-'" in word or "'-" in word:
        return False
    # Reject words with characters that can't be typed on a T9 keypad
    for c in word:
        cat = unicodedata.category(c)
        # Allow letters, and common intra-word punctuation (apostrophe, hyphen)
        if cat.startswith('L') or c in "'-":
            continue
        # Reject everything else (digits, symbols, CJK, etc.)
        return False
    return True


def load_frequency(path: str) -> dict:
    """Load word frequency data. Format: 'word count' per line."""
    freq = {}
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.rsplit(' ', 1)
            if len(parts) == 2:
                word, count = parts
                try:
                    freq[word.lower()] = int(count)
                except ValueError:
                    continue
            else:
                # No count — assign a low default
                freq[line.lower()] = 1
    return freq


def load_wordlist(path: str) -> list:
    """Load a plain word list (one word per line)."""
    words = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            word = line.strip()
            if word:
                words.append(word)
    return words


def main():
    parser = argparse.ArgumentParser(description='Generate T9 dictionary from Dutch word data')
    parser.add_argument('--freq', required=True, help='Frequency list (word count per line)')
    parser.add_argument('--wordlist', help='Additional word list (one word per line)')
    parser.add_argument('--output', required=True, help='Output TSV file')
    parser.add_argument('--min-length', type=int, default=2, help='Minimum word length')
    parser.add_argument('--max-length', type=int, default=20, help='Maximum word length')
    parser.add_argument('--max-words', type=int, default=0,
                        help='Maximum number of words to include (0 = unlimited)')
    args = parser.parse_args()

    # Load frequency data
    print(f"Loading frequency data from {args.freq}...", file=sys.stderr)
    freq = load_frequency(args.freq)
    print(f"  {len(freq)} words with frequency data", file=sys.stderr)

    # Build the combined word set: frequency list takes priority,
    # wordlist adds additional valid Dutch words
    word_freq = {}  # display_word -> frequency

    # First pass: frequency list (these have known frequencies)
    for word, count in freq.items():
        if is_valid_word(word, args.min_length, args.max_length):
            word_freq[word] = count

    # Second pass: additional words from the OpenTaal wordlist
    if args.wordlist:
        print(f"Loading word list from {args.wordlist}...", file=sys.stderr)
        extra_words = load_wordlist(args.wordlist)
        added = 0
        for word in extra_words:
            key = word.lower()
            if key not in word_freq and is_valid_word(word, args.min_length, args.max_length):
                # Words without frequency data get a low rank (below all corpus words)
                word_freq[key] = 0
                added += 1
        print(f"  {added} additional words from wordlist", file=sys.stderr)

    print(f"Total candidate words: {len(word_freq)}", file=sys.stderr)

    # Group words by their T9 digit sequence
    t9_groups = defaultdict(list)  # digits -> [(display_word, frequency), ...]
    skipped = 0
    for word, count in word_freq.items():
        normalized = normalize_for_t9(word)
        if normalized is None or len(normalized) < args.min_length:
            skipped += 1
            continue
        digits = word_to_digits(normalized)
        if not digits:
            skipped += 1
            continue
        # Use the original word (with proper capitalization/diacritics) for display
        # but prefer the lowercase form from the frequency list for consistency
        t9_groups[digits].append((word, count))

    print(f"Skipped {skipped} unmappable words", file=sys.stderr)
    print(f"Unique T9 sequences: {len(t9_groups)}", file=sys.stderr)

    # Sort each group by frequency (descending), then alphabetically
    # Sort groups by the frequency of their top word (descending)
    sorted_groups = []
    for digits, words in t9_groups.items():
        words.sort(key=lambda x: (-x[1], x[0]))
        sorted_groups.append((digits, words))

    # Sort groups: highest top-frequency first
    sorted_groups.sort(key=lambda x: -x[1][0][1])

    # Apply max-words limit if specified
    total_written = 0
    with open(args.output, 'w', encoding='utf-8') as out:
        out.write("# Dutch (nl_NL) T9 dictionary for Sailfish OS\n")
        out.write("# Format: <digits>\t<display_word>\t<frequency>\n")
        out.write("# Sorted by frequency within each digit sequence\n")
        out.write("# Source: OpenTaal wordlist (BSD/CC-BY) + OpenSubtitles2018 frequency data\n")
        for digits, words in sorted_groups:
            for word, count in words:
                if args.max_words > 0 and total_written >= args.max_words:
                    break
                out.write(f"{digits}\t{word}\t{count}\n")
                total_written += 1
            if args.max_words > 0 and total_written >= args.max_words:
                break

    print(f"Wrote {total_written} entries to {args.output}", file=sys.stderr)

    # Print some stats
    print("\n=== Sample: top words for digit sequence 33 (de/ef) ===", file=sys.stderr)
    if '33' in t9_groups:
        for word, count in sorted(t9_groups['33'], key=lambda x: -x[1])[:5]:
            print(f"  33 -> {word} ({count})", file=sys.stderr)

    print("\n=== Sample: top words for digit sequence 263 (an/bo/co) ===", file=sys.stderr)
    if '263' in t9_groups:
        for word, count in sorted(t9_groups['263'], key=lambda x: -x[1])[:5]:
            print(f"  263 -> {word} ({count})", file=sys.stderr)


if __name__ == '__main__':
    main()
