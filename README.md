# Dutch (nl_NL) T9 Predictive Typing for Sailfish OS

A noarch RPM package that adds Dutch predictive typing data for Sailfish OS
devices with a physical 12-key T9 keypad, specifically the **Commodore
Callback 8020** (aarch64, Sailfish OS 5.3).

## Background

The Commodore Callback 8020 is a flip phone with a physical T9 keypad running
a customized Sailfish OS. Sailfish OS uses the Maliit input framework with
Nuance XT9 for prediction — but XT9 dictionaries are proprietary and not
user-extensible. This package provides Dutch language data in two formats:

1. **T9 dictionary** (TSV) — digit sequences mapped to frequency-ranked Dutch
   words, for T9 input handlers that read external dictionary files.
2. **Presage database** (SQLite) — n-gram database compatible with the
   open-source [Presage](https://github.com/sailfish-keyboard/sailfishos-presage-predictor)
   predictive engine available via Sailfish Chum / OpenRepos.

## Package contents

| File | Destination | Description |
|------|------------|-------------|
| `nl_NL.t9` | `/usr/share/t9/lang/nl_NL.t9` | T9 dictionary (TSV: digits, word, frequency) |
| `nl_NL.conf` | `/usr/share/t9/lang/nl_NL.conf` | Language metadata |
| `presage_nl_NL.db` | `/usr/share/presage/nl_NL.db` | Presage SQLite n-gram database |
| `README.md` | `/usr/share/doc/t9-lang-nl_NL/` | This file |
| `scripts/` | `/usr/share/doc/t9-lang-nl_NL/scripts/` | Generator scripts |

## T9 dictionary format

The T9 dictionary is a tab-separated file with three columns:

```
<digits>\t<display_word>\t<frequency>
```

- **digits**: T9 key sequence (2-9) using the standard ITU E.161 mapping
- **display_word**: Original Dutch spelling (diacritics preserved for display)
- **frequency**: Corpus occurrence count (higher = shown first)

Entries are grouped by digit sequence and sorted by frequency descending,
so the most common word appears first when multiple words share the same
key sequence. For example, `33` maps to both `de` and `ef`, but `de` appears
first because it is far more frequent.

### Diacritics normalization

Dutch diacritics and ligatures are normalized for keypad lookup while the
original spelling is kept for display:

| Input | Normalized | T9 key |
|-------|-----------|--------|
| é, è, ê, ë | e | 3 |
| á, à | a | 2 |
| ï, î | i | 4 |
| ó, ö | o | 6 |
| ú, ü | u | 8 |
| ç | c | 2 |
| ñ | n | 6 |
| ĳ | ij | 45 |

### Data sources

- **OpenTaal Dutch wordlist** — 413,937 Dutch words
  ([BSD-3-Clause / CC-BY-3.0](https://github.com/OpenTaal/opentaal-wordlist))
- **OpenSubtitles2018 Dutch frequency list** — 50,000 words with corpus
  counts ([MIT](https://github.com/hermitdave/FrequencyWords))

## Building

### Prerequisites

- Linux with `rpmbuild`, `python3`, `curl`, `rsync`
- Or Docker for a containerized build

### Quick start

```bash
# Generate data files only (no RPM) — useful for testing
./build.sh --test

# Build the RPM natively
./build.sh

# Build inside a Fedora Docker container (no host dependencies needed)
./build.sh --docker

# Clean build artifacts
./build.sh --clean
```

The resulting RPM is at `rpm/rpmbuild/RPMS/noarch/t9-lang-nl_NL-0.1.0-1.noarch.rpm`.

### Manual build

```bash
# 1. Fetch source data
bash scripts/fetch_sources.sh

# 2. Generate T9 dictionary
python3 scripts/generate_t9.py \
    --freq data/nl_frequency.txt \
    --wordlist data/opentaal_wordlist.txt \
    --output data/nl_NL.t9

# 3. Generate Presage database
python3 scripts/generate_presage.py \
    --freq data/nl_frequency.txt \
    --output data/presage_nl_NL.db \
    --bigrams --trigrams

# 4. Build RPM
rpmbuild -bb t9-lang-nl_NL.spec
```

## Verification (on build machine)

```bash
RPM=rpm/rpmbuild/RPMS/noarch/t9-lang-nl_NL-0.1.0-1.noarch.rpm

# Check package metadata and dependencies
rpm -qip ${RPM}

# List all files in the package
rpm -qlp ${RPM}

# Verify package integrity
rpm -K ${RPM}
```

## Installation (on device)

### Prerequisites on the Callback 8020

1. **Enable Developer Mode**: Settings → System → Developer mode
2. **Allow untrusted software**: Settings → System → Untrusted software
   (required for sideloading RPMs not from the Jolla Store)
3. **Enable SSH** (optional, for `scp`): Settings → System → Developer mode → SSH

> **Note**: Sideloading does **not** bypass the Callback 8020's system-level
> restrictions (social media / browser blocking). This package only adds
> dictionary data files; it does not modify system security policies.

### Copy and install

```bash
# From your computer — copy the RPM to the phone
scp rpm/rpmbuild/RPMS/noarch/t9-lang-nl_NL-0.1.0-1.noarch.rpm nemo@<device-ip>:~/

# On the phone (via SSH or Terminal app)
pkcon install-local /home/nemo/t9-lang-nl_NL-0.1.0-1.noarch.rpm

# Restart the keyboard to pick up the new dictionary
systemctl --user restart maliit-server
```

### Verify installation on device

```bash
# Check the package is installed
rpm -q t9-lang-nl_NL

# List installed files
rpm -ql t9-lang-nl_NL

# Check dictionary content
head -20 /usr/share/t9/lang/nl_NL.t9
```

## Uninstallation

```bash
# Remove the package cleanly
pkcon remove t9-lang-nl_NL

# Or using rpm directly
rpm -e t9-lang-nl_NL

# Restart keyboard
systemctl --user restart maliit-server
```

## Using the dictionary

### With a T9 input handler

If the device's T9 input method reads external dictionary files, point it to:
```
/usr/share/t9/lang/nl_NL.t9
```

The exact mechanism depends on the input engine. Check which engine is installed:
```bash
rpm -qa | grep -iE 't9|xt9|maliit|presage|keyboard|input'
```

### With Presage

If using the Presage predictor (from Chum/OpenRepos), the database at
`/usr/share/presage/nl_NL.db` can be selected in the Presage keyboard
settings, or symlinked into the Presage data directory:
```bash
ln -s /usr/share/presage/nl_NL.db ~/.local/share/presage/nl_NL.db
```

## Inspecting the target device

To determine the exact dictionary format expected by the input engine on
your Callback 8020, run these commands on the device and share the output:

```bash
# Identify the input engine
rpm -qa | grep -iE 't9|input|keyboard|maliit|presage|xt9'

# Find dictionary/data files
find /usr/share -name "*.t9" -o -name "*.dic" -o -name "*.db" 2>/dev/null | grep -iE 't9|xt9|presage|maliit|dict' | head -20

# Check Maliit plugin directory
ls -la /usr/share/maliit/plugins/com/jolla/ 2>/dev/null

# Check for existing language data
ls -la /usr/share/presage/ 2>/dev/null
ls -la /usr/share/t9/ 2>/dev/null
```

## Project structure

```
commodore-callback-t9-dutch/
├── build.sh                      # Reproducible build script
├── t9-lang-nl_NL.spec            # RPM spec file
├── README.md                     # This file
├── scripts/
│   ├── fetch_sources.sh          # Download Dutch word data
│   ├── generate_t9.py            # T9 dictionary generator
│   └── generate_presage.py       # Presage SQLite DB generator
├── data/                         # Downloaded + generated data (gitignored)
│   ├── nl_frequency.txt          # OpenSubtitles2018 frequency list
│   ├── opentaal_wordlist.txt     # OpenTaal wordlist
│   ├── nl_NL.t9                  # Generated T9 dictionary
│   └── presage_nl_NL.db          # Generated Presage database
└── rpm/                          # Build output (gitignored)
```

## License

- **Packaging and scripts**: MIT
- **OpenTaal wordlist**: BSD-3-Clause AND CC-BY-3.0
- **OpenSubtitles2018 frequency data**: MIT

## Acknowledgments

- [OpenTaal](https://opentaal.org/) for the Dutch wordlist
- [hermitdave/FrequencyWords](https://github.com/hermitdave/FrequencyWords) for frequency data
- [sailfish-keyboard](https://github.com/sailfish-keyboard) for Presage on Sailfish OS
