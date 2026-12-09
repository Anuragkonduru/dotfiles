#!/usr/bin/env bash
set -Eeuo pipefail

# Usage: compress-videos [SOURCE_DIR] [JOBS]
# Output: ./Processed (relative to launch directory)
# Example: compress-videos . 3
# Environment: CRF=25 PRESET=medium

SOURCE_DIR="${1:-.}"
JOBS="${2:-3}"
OUTPUT_DIR="$PWD/Processed"
CRF="${CRF:-25}"
PRESET="${PRESET:-medium}"

for tool in ffmpeg ffprobe; do
    command -v "$tool" >/dev/null 2>&1 || {
        echo "ERROR: $tool is missing. Install: sudo pacman -S ffmpeg" >&2
        exit 1
    }
done

[[ -d "$SOURCE_DIR" ]] || { echo "ERROR: Source folder not found: $SOURCE_DIR" >&2; exit 1; }
[[ "$JOBS" =~ ^[1-9][0-9]*$ ]] || { echo "ERROR: JOBS must be a positive integer." >&2; exit 1; }
(( JOBS >= 3 )) || { echo "ERROR: Use at least 3 parallel jobs (JOBS >= 3)." >&2; exit 1; }

mkdir -p "$OUTPUT_DIR"
SOURCE_DIR="$(realpath "$SOURCE_DIR")"
OUTPUT_DIR="$(realpath "$OUTPUT_DIR")"

# Gather and sort top-level video paths safely (NUL-delimited).
mapfile -d '' -t FILES < <(
    find "$SOURCE_DIR" -maxdepth 1 -type f \
      \( -iname '*.mkv' -o -iname '*.mp4' -o -iname '*.avi' \
         -o -iname '*.mov' -o -iname '*.wmv' -o -iname '*.flv' \
         -o -iname '*.webm' -o -iname '*.m4v' -o -iname '*.mpeg' \
         -o -iname '*.mpg' -o -iname '*.ts' -o -iname '*.mts' \
         -o -iname '*.m2ts' \) -print0 |
    sort -z -f
)

TOTAL="${#FILES[@]}"
echo "Found $TOTAL video file(s) in: $SOURCE_DIR"
echo "Parallel jobs: $JOBS | CRF: $CRF | preset: $PRESET"
echo "Output: $OUTPUT_DIR"
(( TOTAL > 0 )) || { echo "Nothing to process."; exit 0; }

process_one() {
    local input="$1" index="$2" total="$3"
    local filename stem output tmp log subtitle_count has_default_sub
    filename="$(basename "$input")"
    stem="${filename%.*}"
    output="$OUTPUT_DIR/${stem}_HEVC.mkv"
    tmp="$OUTPUT_DIR/.${stem}_HEVC.tmp.mkv"
    log="$OUTPUT_DIR/.${stem}.ffmpeg.log"

    if [[ -e "$output" ]]; then
        echo "[$index/$total] SKIP: $filename (output exists)"
        return 0
    fi

    echo "[$index/$total] START: $filename"

    subtitle_count="$(ffprobe -v error -select_streams s \
        -show_entries stream=index -of csv=p=0 "$input" 2>/dev/null | wc -l)"
    has_default_sub="$(ffprobe -v error -select_streams s \
        -show_entries stream_disposition=default -of csv=p=0 "$input" 2>/dev/null |
        awk '$1 == 1 { found=1 } END { print found ? 1 : 0 }')"

    local -a cmd=(
        ffmpeg -hide_banner -loglevel error -nostdin -y
        -i "$input"
        -map 0:v:0 -map '0:a?' -map '0:s?' -map '0:t?'
        -map_metadata 0 -map_chapters 0
        -c:v libx265 -preset "$PRESET" -crf "$CRF"
        -c:a aac -b:a 192k
        -c:s copy -c:t copy
        -max_muxing_queue_size 2048
    )

    if (( subtitle_count > 0 )) && [[ "$has_default_sub" == "0" ]]; then
        cmd+=( -disposition:s:0 default )
    fi
    cmd+=( "$tmp" )

    if "${cmd[@]}" 2>"$log"; then
        mv -- "$tmp" "$output"
        rm -f -- "$log"
        echo "[$index/$total] DONE: $filename"
    else
        echo "[$index/$total] ERROR: $filename — details: $log" >&2
        rm -f -- "$tmp"
        return 1
    fi
}

# Bash background workers with a controlled pool. Direct positional parameters
# prevent xargs splitting/reordering or accidentally treating index as input.
running=0
failed=0
for i in "${!FILES[@]}"; do
    index=$((i + 1))
    input="${FILES[$i]}"

    process_one "$input" "$index" "$TOTAL" &
    ((running += 1))

    if (( running >= JOBS )); then
        if wait -n; then
            :
        else
            ((failed += 1))
        fi
        ((running -= 1))
    fi
done

while (( running > 0 )); do
    if wait -n; then
        :
    else
        ((failed += 1))
    fi
    ((running -= 1))
done

if (( failed > 0 )); then
    echo "Finished with $failed failed job(s). Check hidden .ffmpeg.log files in: $OUTPUT_DIR" >&2
    exit 1
fi

echo "Finished batch. Outputs are in: $OUTPUT_DIR"
