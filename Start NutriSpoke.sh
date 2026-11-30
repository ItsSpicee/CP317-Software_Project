#!/bin/bash
# Mac equivalent of Start NutriSpoke.bat. Run with: bash "Start NutriSpoke.sh"
# Do not double-click this file. A downloaded double-click script makes macOS
# warn that the file is from an unidentified developer.
set -euo pipefail
cd "$(dirname "$0")/Application"

fail() {
    echo "$1" >&2
    echo
    echo "NutriSpoke could not start. See the message above."
    exit 1
}

ensure_node() {
    if command -v node >/dev/null 2>&1; then
        return
    fi

    local machine node_arch node_version package tools_dir node_dir
    machine="$(uname -m)"
    case "$machine" in
        arm64) node_arch="arm64" ;;
        x86_64) node_arch="x64" ;;
        *) fail "Portable Node.js requires a 64-bit Mac (detected: $machine)." ;;
    esac

    node_version="v26.13.1"
    package="node-${node_version}-darwin-${node_arch}"
    tools_dir=".tools"
    node_dir="${tools_dir}/${package}"

    if [[ ! -x "${node_dir}/bin/node" || ! -f "${node_dir}/.install-complete" ]]; then
        mkdir -p "$tools_dir"
        local archive checksum_file download_root expected actual
        archive="$(mktemp "${tools_dir}/node-download.XXXXXX.tar.gz")"
        checksum_file="${archive}.sha256"
        download_root="https://nodejs.org/dist/${node_version}"
        echo "Downloading portable Node.js ${node_version} (${node_arch})..."
        if ! curl --fail --location --silent --show-error --connect-timeout 20 --max-time 300 \
            "${download_root}/SHASUMS256.txt" --output "$checksum_file"; then
            rm -f "$archive" "$checksum_file"
            fail "Could not prepare portable Node.js. Check your internet connection and retry."
        fi
        expected="$(awk -v name="${package}.tar.gz" '$2 == name { print $1 }' "$checksum_file")"
        if [[ -z "$expected" ]]; then
            rm -f "$archive" "$checksum_file"
            fail "The official Node.js checksum could not be found."
        fi
        if ! curl --fail --location --silent --show-error --connect-timeout 20 --max-time 300 \
            "${download_root}/${package}.tar.gz" --output "$archive"; then
            rm -f "$archive" "$checksum_file"
            fail "Could not prepare portable Node.js. Check your internet connection and retry."
        fi
        actual="$(shasum -a 256 "$archive" | awk '{ print $1 }')"
        if [[ "$actual" != "$expected" ]]; then
            rm -f "$archive" "$checksum_file"
            fail "The Node.js download failed its SHA-256 checksum verification."
        fi
        tar -xzf "$archive" -C "$tools_dir"
        rm -f "$archive" "$checksum_file"
        if [[ ! -x "${node_dir}/bin/node" ]]; then
            fail "The Node.js archive did not contain the expected node binary."
        fi
        touch "${node_dir}/.install-complete"
    fi

    export PATH="${PWD}/${node_dir}/bin:${PATH}"
    echo "Using portable Node.js from ${node_dir}"
}

ensure_node
node --version >/dev/null || fail "Node.js could not run."

if [[ ! -x ".venv/bin/python" ]]; then
    python_command=""
    for candidate in python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 \
            && "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
            python_command="$candidate"
            break
        fi
    done
    [[ -n "$python_command" ]] || fail "Python 3.10 or newer is required."
    echo "Creating the local Python environment..."
    "$python_command" -m venv .venv || fail "Could not create the virtual environment."
fi

echo "Checking and installing required packages..."
.venv/bin/python -m pip install -r requirements.txt \
    || fail "Package installation failed. Check your internet connection and the error above, then retry."

if [[ ! -f ".env/variables.env" ]]; then
    mkdir -p .env
    cp .env.example .env/variables.env
    echo "Created Application/.env/variables.env from Application/.env.example."
fi
if ! grep -Eq '^[[:space:]]*GEMINI_API_KEY[[:space:]]*=[[:space:]]*[^[:space:]]+' .env/variables.env; then
    echo "AI generation needs an API key. Paste it after GEMINI_API_KEY= in Application/.env/variables.env."
    echo "You can still open the app without a key."
fi

echo "Starting NutriSpoke. The first frontend build may take several minutes."
echo "Keep this window open while using the app. Press Ctrl+C to stop."
echo "Startup output is also saved to Application/reflex.log."
opened=0
port=3000
.venv/bin/python -m reflex run --env prod --single-port 2>&1 | tee reflex.log | while IFS= read -r line; do
    if [[ "$line" =~ run\ on\ port\ ([0-9]+) ]]; then
        port="${BASH_REMATCH[1]}"
    fi
    if [[ "$line" =~ http://0\.0\.0\.0:([0-9]+) ]]; then
        port="${BASH_REMATCH[1]}"
    fi
    printf '%s\n' "${line//http:\/\/0.0.0.0:${port}/http://127.0.0.1:${port}}"
    if [[ "$opened" -eq 0 && "$line" == *"App running at:"* ]]; then
        opened=1
        echo
        echo "Working link: http://127.0.0.1:${port}"
        open "http://127.0.0.1:${port}"
    fi
done
