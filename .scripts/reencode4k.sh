#!/usr/bin/env bash
set -uo pipefail

# Usage: JOBS=2 ./reencode-4k.sh "/path/to/videos"
# JOBS defaults to 2; increase it if your machine can handle more encodes.
ROOT="${1:-.}"
JOBS="${JOBS:-2}"

if ! [[ "$JOBS" =~ ^[1-9][0-9]*$ ]]; then
    echo "Error: JOBS must be a positive integer." >&2
    exit 1
fi

if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    echo "Error: Install ffmpeg and ffprobe first." >&2
    exit 1
fi

encoders="$(ffmpeg -hide_banner -encoders 2>/dev/null)"
if [[ "$encoders" != *libx265* ]]; then
    echo "Error: FFmpeg does not have libx265 support." >&2
    exit 1
fi

ROOT="$(realpath "$ROOT")"
OUT_DIR="$ROOT/reencoded"
mkdir -p "$OUT_DIR"

STATE_DIR="$(mktemp -d "$OUT_DIR/.reencode-state.XXXXXX")"
trap 'rm -rf "$STATE_DIR"' EXIT

process_file() {
    local file="$1"
    local info codec width height relative base name hash output temp status_key

    # A stable key lets the parent count each worker's result.
    status_key="$(printf '%s' "$file" | cksum | awk '{print $1}')"

    if ! info="$(ffprobe -v error \
        -select_streams v:0 \
        -show_entries stream=codec_name,width,height \
        -of csv=p=0 "$file" 2>/dev/null)"; then
        echo "SKIP (unreadable): $file"
        printf 'skipped\n' > "$STATE_DIR/$status_key"
        return
    fi

    IFS=',' read -r codec width height <<< "$info"

    # Process only AV1 videos at least 3840x2160, in either orientation.
    if [[ "$codec" != "av1" ]] ||
       ! [[ "$width" =~ ^[0-9]+$ && "$height" =~ ^[0-9]+$ ]] ||
       ! { (( width >= 3840 && height >= 2160 )) ||
           (( width >= 2160 && height >= 3840 )); }; then
        printf 'ignored\n' > "$STATE_DIR/$status_key"
        return
    fi

    relative="${file#"$ROOT"/}"
    base="$(basename "$file")"
    name="${base%.*}"
    hash="$(printf '%s' "$relative" | cksum | awk '{print $1}')"
    output="$OUT_DIR/${name}__${hash}.mkv"
    temp="$OUT_DIR/.${name}__${hash}.partial.mkv"

    if [[ -f "$output" ]]; then
        echo "SKIP (already exists): $relative"
        printf 'skipped\n' > "$STATE_DIR/$status_key"
        return
    fi

    echo
    echo "CONVERTING: $relative (${width}x${height})"
    echo "Output: $output"

    if ffmpeg -nostdin -hide_banner -stats -y \
        -i "$file" \
        -map 0:v:0 \
        -map '0:a?' \
        -map '0:s?' \
        -map '0:t?' \
        -map_metadata 0 \
        -map_chapters 0 \
        -c:v libx265 \
        -preset medium \
        -crf 22 \
        -pix_fmt yuv420p \
        -c:a copy \
        -c:s copy \
        -c:t copy \
        "$temp" &&
        mv "$temp" "$output"; then
        echo "SUCCESS: $relative"
        printf 'converted\n' > "$STATE_DIR/$status_key"
    else
        echo "FAILED: $relative"
        rm -f "$temp"
        printf 'failed\n' > "$STATE_DIR/$status_key"
    fi
}

export ROOT OUT_DIR STATE_DIR
export -f process_file

# Complete discovery before starting any workers.
mapfile -d '' -t files < <(
    find "$ROOT" \
        -path "$OUT_DIR" -prune -o \
        -type f \( \
            -iname '*.mkv' -o \
            -iname '*.mp4' -o \
            -iname '*.avi' -o \
            -iname '*.mov' -o \
            -iname '*.webm' -o \
            -iname '*.m4v' \
        \) -print0
)

printf 'Found %d video files. Running up to %d encodes at a time.\n' \
    "${#files[@]}" "$JOBS"

if ((${#files[@]})); then
    printf '%s\0' "${files[@]}" |
        xargs -0 -r -n 1 -P "$JOBS" bash -c 'process_file "$1"' _
fi

converted="$(grep -l '^converted$' "$STATE_DIR"/* 2>/dev/null | wc -l)"
skipped="$(grep -l '^skipped$' "$STATE_DIR"/* 2>/dev/null | wc -l)"
failed="$(grep -l '^failed$' "$STATE_DIR"/* 2>/dev/null | wc -l)"

echo
echo "========== SUMMARY =========="
echo "Converted: $converted"
echo "Skipped:   $skipped"
echo "Failed:    $failed"
echo "Output:    $OUT_DIR"
