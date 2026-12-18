#!/usr/bin/env python3
"""
generate_presage.py — Generate a Presage-compatible SQLite n-gram database
from Dutch frequency data, using only Python's stdlib (no text2ngram needed).

Presage SQLite schema (from presage source: databaseConnector.cpp):
    CREATE TABLE IF NOT EXISTS _1_gram (word TEXT, count INTEGER, UNIQUE(word));
    CREATE TABLE IF NOT EXISTS _2_gram (word_1 TEXT, word TEXT, count INTEGER,
                                        UNIQUE(word_1, word));
    CREATE TABLE IF NOT EXISTS _3_gram (word_2 TEXT, word_1 TEXT, word TEXT,
                                        count INTEGER,
                                        UNIQUE(word_2, word_1, word));

Since we only have unigram frequency data (word + count), this script:
  1. Populates _1_gram with the frequency data (real counts)
  2. Optionally generates synthetic bigrams/trigrams from common Dutch
     word pairs for basic next-word prediction

Usage:
    python3 generate_presage.py --freq data/nl_frequency.txt \
                                --output data/presage_nl_NL.db \
                                [--bigrams] [--trigrams]
"""

import argparse
import sqlite3
import sys

# Common Dutch word bigrams for basic next-word prediction.
# Format: (first_word, second_word, weight)
# These are the most common Dutch word pairs from corpus linguistics.
COMMON_BIGRAMS = [
    ("de", "het", 50000), ("het", "de", 30000),
    ("een", "beetje", 15000), ("van", "de", 80000),
    ("in", "de", 60000), ("op", "de", 40000),
    ("aan", "de", 35000), ("met", "de", 30000),
    ("voor", "de", 25000), ("dat", "is", 50000),
    ("dit", "is", 40000), ("er", "is", 30000),
    ("er", "zijn", 25000), ("ik", "heb", 45000),
    ("ik", "ben", 40000), ("ik", "wil", 30000),
    ("ik", "ga", 35000), ("je", "kan", 25000),
    ("je", "moet", 20000), ("we", "gaan", 20000),
    ("we", "hebben", 18000), ("ze", "is", 15000),
    ("hij", "is", 20000), ("hij", "heeft", 15000),
    ("nie", "te", 10000), ("niet", "te", 30000),
    ("niet", "een", 25000), ("een", "paar", 20000),
    ("een", "beetje", 18000), ("het", "is", 35000),
    ("het", "was", 20000), ("de", "man", 15000),
    ("de", "vrouw", 12000), ("de", "kinderen", 10000),
    ("van", "het", 40000), ("in", "het", 35000),
    ("op", "het", 25000), ("aan", "het", 20000),
    ("tot", "de", 15000), ("door", "de", 18000),
    ("over", "de", 12000), ("under", "de", 8000),
    ("-goede", "morgen", 5000), ("goede", "morgen", 8000),
    ("goede", "avond", 6000), ("goede", "middag", 4000),
    ("dank", "je", 15000), ("dank", "u", 10000),
    ("alsjeblieft", "", 0),  # placeholder, skipped
    ("alsjeblieft", "dank", 3000),
    ("tot", "ziens", 8000), ("tot", "later", 5000),
    ("ja", "nee", 5000), ("nee", "ja", 3000),
    ("wel", "niet", 8000), ("misschien", "wel", 3000),
    ("heel", "goed", 5000), ("heel", "leuk", 4000),
    ("heel", "even", 6000), ("even", "kijken", 3000),
    ("kan", "ik", 10000), ("zal", "ik", 8000),
    ("moet", "ik", 7000), ("wil", "je", 9000),
    ("heb", "je", 12000), ("ben", "je", 8000),
    ("ga", "je", 6000), ("kom", "je", 5000),
]

# Common Dutch trigrams
COMMON_TRIGRAMS = [
    ("ik", "heb", "een", 8000),
    ("ik", "ben", "een", 6000),
    ("dat", "is", "een", 5000),
    ("dit", "is", "een", 4000),
    ("een", "beetje", "meer", 3000),
    ("van", "de", "man", 2500),
    ("in", "de", "morgen", 2000),
    ("op", "de", "tafel", 1800),
    ("niet", "te", "geloven", 1500),
    ("het", "is", "een", 4000),
    ("er", "is", "een", 3500),
    ("ik", "wil", "een", 3000),
    ("je", "kan", "niet", 2500),
    ("we", "gaan", "naar", 2000),
    ("de", "man", "is", 1800),
]


def create_schema(conn: sqlite3.Connection, max_n: int):
    """Create Presage-compatible n-gram tables."""
    for n in range(1, max_n + 1):
        cols = []
        unique_cols = []
        for i in range(n - 1, 0, -1):
            cols.append(f"word_{i} TEXT")
            unique_cols.append(f"word_{i}")
        cols.append("word TEXT")
        cols.append("count INTEGER")
        unique_cols.append("word")
        col_str = ", ".join(cols)
        unique_str = ", ".join(unique_cols)
        conn.execute(
            f"CREATE TABLE IF NOT EXISTS _{n}_gram "
            f"({col_str}, UNIQUE({unique_str}))"
        )
    conn.commit()


def populate_unigrams(conn: sqlite3.Connection, freq_file: str,
                      min_len: int, max_len: int):
    """Populate _1_gram table from frequency data."""
    inserted = 0
    with open(freq_file, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.rsplit(' ', 1)
            if len(parts) != 2:
                continue
            word, count_str = parts
            try:
                count = int(count_str)
            except ValueError:
                continue
            # Basic filtering
            if len(word) < min_len or len(word) > max_len:
                continue
            if not any(c.isalpha() for c in word):
                continue
            # Skip words with characters presage tokenizer wouldn't handle
            if any(not (c.isalpha() or c in "'-") for c in word):
                continue
            try:
                conn.execute(
                    "INSERT OR REPLACE INTO _1_gram (word, count) VALUES (?, ?)",
                    (word, count)
                )
                inserted += 1
            except sqlite3.Error:
                continue
    conn.commit()
    return inserted


def populate_bigrams(conn: sqlite3.Connection):
    """Populate _2_gram table with common Dutch word pairs."""
    inserted = 0
    for w1, w2, count in COMMON_BIGRAMS:
        if not w2:
            continue
        try:
            conn.execute(
                "INSERT OR REPLACE INTO _2_gram (word_1, word, count) "
                "VALUES (?, ?, ?)",
                (w1, w2, count)
            )
            inserted += 1
        except sqlite3.Error:
            continue
    conn.commit()
    return inserted


def populate_trigrams(conn: sqlite3.Connection):
    """Populate _3_gram table with common Dutch word triples."""
    inserted = 0
    for w1, w2, w3, count in COMMON_TRIGRAMS:
        try:
            conn.execute(
                "INSERT OR REPLACE INTO _3_gram (word_2, word_1, word, count) "
                "VALUES (?, ?, ?, ?)",
                (w1, w2, w3, count)
            )
            inserted += 1
        except sqlite3.Error:
            continue
    conn.commit()
    return inserted


def main():
    parser = argparse.ArgumentParser(
        description='Generate Presage SQLite database for Dutch (nl_NL)'
    )
    parser.add_argument('--freq', required=True,
                        help='Frequency list (word count per line)')
    parser.add_argument('--output', required=True,
                        help='Output SQLite database file')
    parser.add_argument('--min-length', type=int, default=1)
    parser.add_argument('--max-length', type=int, default=30)
    parser.add_argument('--bigrams', action='store_true',
                        help='Include common bigrams')
    parser.add_argument('--trigrams', action='store_true',
                        help='Include common trigrams')
    args = parser.parse_args()

    max_n = 1
    if args.bigrams:
        max_n = 2
    if args.trigrams:
        max_n = 3

    print(f"Creating Presage database: {args.output}", file=sys.stderr)
    conn = sqlite3.connect(args.output)

    print(f"Creating schema (up to {max_n}-gram)...", file=sys.stderr)
    create_schema(conn, max_n)

    print(f"Populating unigrams from {args.freq}...", file=sys.stderr)
    n_uni = populate_unigrams(conn, args.freq, args.min_length, args.max_length)
    print(f"  {n_uni} unigrams inserted", file=sys.stderr)

    if args.bigrams:
        n_bi = populate_bigrams(conn)
        print(f"  {n_bi} bigrams inserted", file=sys.stderr)

    if args.trigrams:
        n_tri = populate_trigrams(conn)
        print(f"  {n_tri} trigrams inserted", file=sys.stderr)

    conn.close()
    print(f"Done: {args.output}", file=sys.stderr)


if __name__ == '__main__':
    main()
