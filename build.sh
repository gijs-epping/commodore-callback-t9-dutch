#!/usr/bin/env bash
# build.sh — Reproducible build script for t9-lang-nl_NL RPM
#
# Usage:
#   ./build.sh              # Build RPM using rpmbuild
#   ./build.sh --docker     # Build inside a Docker container (Fedora)
#   ./build.sh --clean      # Clean build artifacts
#   ./build.sh --test       # Generate data files only (no RPM)
#
# Requirements (host):
#   - rpmbuild (rpm-build package)
#   - python3
#   - curl
#   - rsync
#
# Or use --docker to build inside a container without installing anything.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PKG_NAME="t9-lang-nl_NL"
PKG_VERSION="0.1.0"
PKG_RELEASE="1"
BUILD_DIR="${SCRIPT_DIR}/rpm"
RPMBUILD_ROOT="${BUILD_DIR}/rpmbuild"

cd "${SCRIPT_DIR}"

# ---------------------------------------------------------------------------
# Parse arguments
# ---------------------------------------------------------------------------
USE_DOCKER=false
CLEAN=false
TEST_ONLY=false

for arg in "$@"; do
    case "${arg}" in
        --docker)  USE_DOCKER=true ;;
        --clean)   CLEAN=true ;;
        --test)    TEST_ONLY=true ;;
        -h|--help)
            head -20 "${BASH_SOURCE[0]}" | tail -15
            exit 0
            ;;
        *)
            echo "Unknown argument: ${arg}" >&2
            exit 1
            ;;
    esac
done

# ---------------------------------------------------------------------------
# Clean
# ---------------------------------------------------------------------------
if [[ "${CLEAN}" == "true" ]]; then
    echo "Cleaning build artifacts..."
    rm -rf "${BUILD_DIR}"
    rm -rf "${SCRIPT_DIR}/data/nl_NL.t9"
    rm -rf "${SCRIPT_DIR}/data/presage_nl_NL.db"
    echo "Done."
    exit 0
fi

# ---------------------------------------------------------------------------
# Test mode: generate data files only
# ---------------------------------------------------------------------------
if [[ "${TEST_ONLY}" == "true" ]]; then
    echo "=== Test mode: generating data files only ==="
    bash scripts/fetch_sources.sh
    python3 scripts/generate_t9.py \
        --freq data/nl_frequency.txt \
        --wordlist data/opentaal_wordlist.txt \
        --output data/nl_NL.t9
    python3 scripts/generate_presage.py \
        --freq data/nl_frequency.txt \
        --output data/presage_nl_NL.db \
        --bigrams --trigrams
    echo ""
    echo "=== Output files ==="
    ls -lh data/nl_NL.t9 data/presage_nl_NL.db
    echo ""
    echo "=== T9 sample (top 20 lines) ==="
    head -20 data/nl_NL.t9
    exit 0
fi

# ---------------------------------------------------------------------------
# Docker build
# ---------------------------------------------------------------------------
if [[ "${USE_DOCKER}" == "true" ]]; then
    echo "=== Building inside Docker container (Fedora) ==="
    docker run --rm -v "${SCRIPT_DIR}:/build" -w /build fedora:latest bash -c '
        dnf install -y rpm-build python3 curl rsync &&
        ./build.sh
    '
    echo "=== Docker build complete ==="
    ls -lh "${BUILD_DIR}/RPMS/noarch/" 2>/dev/null || true
    exit 0
fi

# ---------------------------------------------------------------------------
# Native build
# ---------------------------------------------------------------------------

# Check dependencies
for cmd in rpmbuild python3 curl rsync; do
    if ! command -v "${cmd}" &>/dev/null; then
        echo "ERROR: Required command not found: ${cmd}" >&2
        echo "Install with: dnf install rpm-build python3 curl rsync" >&2
        echo "Or use: ./build.sh --docker" >&2
        exit 1
    fi
done

echo "=== Setting up rpmbuild tree ==="
mkdir -p "${RPMBUILD_ROOT}"/{BUILD,RPMS,SOURCES,SPECS,SRPMS}

echo "=== Fetching source data ==="
bash scripts/fetch_sources.sh

echo "=== Generating dictionary data ==="
python3 scripts/generate_t9.py \
    --freq data/nl_frequency.txt \
    --wordlist data/opentaal_wordlist.txt \
    --output data/nl_NL.t9 \
    --min-length 2 \
    --max-length 20

python3 scripts/generate_presage.py \
    --freq data/nl_frequency.txt \
    --output data/presage_nl_NL.db \
    --bigrams \
    --trigrams

echo "=== Creating source tarball ==="
TARBALL="${PKG_NAME}-${PKG_VERSION}.tar.gz"
rm -f "${RPMBUILD_ROOT}/SOURCES/${TARBALL}"

# Create a staging directory for the tarball
STAGING="${BUILD_DIR}/staging/${PKG_NAME}-${PKG_VERSION}"
rm -rf "${BUILD_DIR}/staging"
mkdir -p "${STAGING}"

cp -r scripts "${STAGING}/"
cp -r data "${STAGING}/"
cp README.md "${STAGING}/"
cp t9-lang-nl_NL.spec "${STAGING}/"

tar -czf "${RPMBUILD_ROOT}/SOURCES/${TARBALL}" \
    -C "${BUILD_DIR}/staging" \
    "${PKG_NAME}-${PKG_VERSION}"

echo "=== Copying spec file ==="
cp t9-lang-nl_NL.spec "${RPMBUILD_ROOT}/SPECS/"

echo "=== Building RPM ==="
rpmbuild -bb \
    --define "_topdir ${RPMBUILD_ROOT}" \
    --define "_tmppath ${RPMBUILD_ROOT}/tmp" \
    "${RPMBUILD_ROOT}/SPECS/t9-lang-nl_NL.spec"

echo ""
echo "=== Build complete ==="
echo ""
find "${RPMBUILD_ROOT}/RPMS" -name "*.rpm" -exec ls -lh {} \;

echo ""
echo "=== Verify the RPM ==="
RPM_FILE=$(find "${RPMBUILD_ROOT}/RPMS" -name "*.rpm" | head -1)
if [[ -n "${RPM_FILE}" ]]; then
    echo ""
    echo "--- rpm -qip (package info) ---"
    rpm -qip "${RPM_FILE}" 2>/dev/null || echo "(rpm not available for inspection)"
    echo ""
    echo "--- rpm -qlp (file list) ---"
    rpm -qlp "${RPM_FILE}" 2>/dev/null || echo "(rpm not available for inspection)"
    echo ""
    echo "To copy to device:"
    echo "  scp ${RPM_FILE} nemo@<device-ip>:~/"
    echo "To install on device:"
    echo "  pkcon install-local /home/nemo/${PKG_NAME}-${PKG_VERSION}-${PKG_RELEASE}.noarch.rpm"
fi
