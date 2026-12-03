
#!/usr/bin/env bash

set -u

FOLDER="${1:-.}"
MIN_BITRATE="${2:-2500000}"
REPORT="low_quality_videos.txt"

if ! command -v ffprobe >/dev/null 2>&1; then
    echo "Error: ffprobe is not installed."
    exit 1
fi

if [[ ! -d "$FOLDER" ]]; then
    echo "Error: Folder does not exist: $FOLDER"
    exit 1
fi

# Check for jq, which is used to parse ffprobe metadata.
if ! command -v jq >/dev/null 2>&1; then
    echo "Error: jq is not installed."
    echo "Install it using: sudo pacman -S jq"
    exit 1
fi

# Convert folder path to absolute path.
FOLDER="$(realpath "$FOLDER")"

printf "Video files flagged for review\n" > "$REPORT"
printf "========================================\n\n" >> "$REPORT"
printf "Scan folder: %s\n\n" "$FOLDER" >> "$REPORT"

scanned=0
count=0
errors=0

echo "Scanning: $FOLDER"
echo

while IFS= read -r -d '' file; do

    # Check the extension without relying on find's pattern expansion.
    extension="${file##*.}"
    extension="${extension,,}"

    case "$extension" in
        mp4|mkv|avi|mov|wmv|flv|webm|m4v|mpg|mpeg|ts|m2ts|mts|vob|3gp|ogv)
            ;;
        *)
            continue
            ;;
    esac

    scanned=$((scanned + 1))

    # Get video stream information.
    metadata=$(ffprobe -v error \
        -select_streams v:0 \
        -show_entries stream=width,height,bit_rate \
        -show_entries format=bit_rate \
        -of json "$file" 2>/dev/null)

    if [[ -z "$metadata" ]]; then
        errors=$((errors + 1))
        echo "Could not read: $file"
        continue
    fi

    width=$(jq -r '.streams[0].width // 0' <<< "$metadata")
    height=$(jq -r '.streams[0].height // 0' <<< "$metadata")

    # Prefer video stream bitrate; fall back to overall file bitrate.
    bitrate=$(jq -r '
        (.streams[0].bit_rate // .format.bit_rate // 0)
    ' <<< "$metadata")

    if (( width == 0 || height == 0 )); then
        errors=$((errors + 1))
        continue
    fi

    reason=""

    if (( height < 1080 )); then
        reason="Below 1080p"
    elif (( bitrate > 0 && bitrate < MIN_BITRATE )); then
        reason="1080p+ with low bitrate"
    fi

    if [[ -n "$reason" ]]; then
        count=$((count + 1))

        bitrate_mbps=$(awk -v b="$bitrate" \
            'BEGIN {printf "%.2f", b/1000000}')

        {
            printf "%d. %s\n" "$count" "$file"
            printf "   Resolution: %sx%s\n" "$width" "$height"
            printf "   Bitrate: %s Mbps\n" "$bitrate_mbps"
            printf "   Reason: %s\n\n" "$reason"
        } >> "$REPORT"
    fi

    # Progress indicator.
    if (( scanned % 100 == 0 )); then
        echo "Scanned $scanned videos..."
    fi

done < <(find "$FOLDER" -type f -print0)

echo
echo "Scan complete."
echo "Video files scanned: $scanned"
echo "Videos flagged: $count"
echo "Files with errors: $errors"
echo "Report saved to: $REPORT"

