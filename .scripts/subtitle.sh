#!/usr/bin/env bash

set -euo pipefail

# Find the first movie file
movie=$(find . -maxdepth 1 -type f \
    \( -iname "*.mkv" -o \
       -iname "*.mp4" -o \
       -iname "*.avi" -o \
       -iname "*.mov" -o \
       -iname "*.wmv" \) \
    | head -n1)

if [[ -z "$movie" ]]; then
    echo "❌ No movie found in the current directory."
    exit 1
fi

echo "Movie: $(basename "$movie")"

# Download the best English subtitle
subliminal download \
    -l en \
    -s \
    --force \
    "$movie"

echo "✅ Subtitle downloaded."
