#!/usr/bin/env bash

set -euo pipefail

# Find and process all movie files in the current directory
found=false

while IFS= read -r -d '' movie; do
    found=true

    echo ""
    echo "🎬 Movie: $(basename "$movie")"

    # Download the best English subtitle
    subliminal download \
        -l en \
        -s \
        --force \
        "$movie"

    echo "✅ Subtitle downloaded for: $(basename "$movie")"

done < <(find . -maxdepth 1 -type f \
    \( -iname "*.mkv" -o \
       -iname "*.mp4" -o \
       -iname "*.avi" -o \
       -iname "*.mov" -o \
       -iname "*.wmv" \) \
    -print0)

if [[ "$found" == false ]]; then
    echo "❌ No movie files found in the current directory."
    exit 1
fi

echo ""
echo "✅ Finished processing all movies."

