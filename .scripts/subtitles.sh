
#!/usr/bin/env bash

set -euo pipefail

# Supported video extensions
extensions=("mkv" "mp4" "avi" "mov" "wmv" "webm")

find_expr=()
for ext in "${extensions[@]}"; do
    find_expr+=(-iname "*.${ext}" -o)
done
unset 'find_expr[${#find_expr[@]}-1]'

search_dir="${1:-.}"

# STEP 1: Collect ALL movie files recursively before processing
echo "🔍 Scanning all folders and subfolders..."

mapfile -d '' -t movies < <(
    find "$search_dir" -type f \
        \( "${find_expr[@]}" \) \
        -print0
)

total=${#movies[@]}

if (( total == 0 )); then
    echo "❌ No movie files found."
    exit 1
fi

echo "📂 Total movies found: $total"
echo "========================================"

# STEP 2: Process all collected movies
count=0

for movie in "${movies[@]}"; do
    ((count+=1))

    echo ""
    echo "[$count/$total] 📼 Movie: $(basename "$movie")"
    echo "📁 Folder: $(dirname "$movie")"

    # Download the best English subtitle
    if subliminal download \
        -l en \
        -s \
        --force \
        "$movie"; then

        echo "✅ Subtitle downloaded / processed."
    else
        echo "❌ Subtitle download failed: $movie"
    fi

    echo "----------------------------------------"
done

echo ""
echo "========================================"
echo "🏁 Completed!"
echo "📊 Total movies scanned: $total"
echo "========================================"

