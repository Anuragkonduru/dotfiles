
#!/usr/bin/env bash

set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage: ytdl <VIDEO_OR_PLAYLIST_URL>"
    exit 1
fi

URL="$1"

yt-dlp \
    --format "bestvideo*[height<=2160]+bestaudio/best[height<=2160]" \
    --merge-output-format mkv \
    --concurrent-fragments 4 \
    --yes-playlist \
    --output "%(title)s.%(ext)s" \
    --windows-filenames \
    --no-overwrites \
    "$URL"

