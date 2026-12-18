#!/usr/bin/env bash
# fetch_sources.sh — Download Dutch word list and frequency data
#
# Sources:
#   1. OpenTaal wordlist (BSD 3-Clause / CC BY 3.0)
#      https://github.com/OpenTaal/opentaal-wordlist
#   2. OpenSubtitles2018 Dutch frequency list (MIT)
#      https://github.com/hermitdave/FrequencyWords

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="${SCRIPT_DIR}/../data"

mkdir -p "${DATA_DIR}"

FREQUENCY_URL="https://raw.githubusercontent.com/hermitdave/FrequencyWords/master/content/2018/nl/nl_50k.txt"
WORDLIST_URL="https://raw.githubusercontent.com/OpenTaal/opentaal-wordlist/master/wordlist.txt"

echo "Fetching Dutch frequency data (OpenSubtitles2018)..."
curl -sL --fail -o "${DATA_DIR}/nl_frequency.txt" "${FREQUENCY_URL}"
echo "  -> ${DATA_DIR}/nl_frequency.txt ($(wc -l < "${DATA_DIR}/nl_frequency.txt") lines)"

echo "Fetching OpenTaal Dutch wordlist..."
curl -sL --fail -o "${DATA_DIR}/opentaal_wordlist.txt" "${WORDLIST_URL}"
echo "  -> ${DATA_DIR}/opentaal_wordlist.txt ($(wc -l < "${DATA_DIR}/opentaal_wordlist.txt") lines)"

echo "Done."
