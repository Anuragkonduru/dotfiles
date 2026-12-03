#!/usr/bin/env python

import sys
from pathlib import Path

from subliminal import (
    Video,
    list_subtitles,
    download_subtitles,
    save_subtitles,
)
from subliminal.core import ProviderPool
from babelfish import Language


VIDEO_EXTENSIONS = {".mkv", ".mp4", ".avi", ".mov", ".wmv"}


def find_movie():
    for path in Path(".").iterdir():
        if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
            return path
    return None


def main():
    movie = find_movie()

    if movie is None:
        print("❌ No movie found in the current directory.")
        sys.exit(1)

    print(f"Movie: {movie.name}")
    print()
    print("🔎 Searching for English subtitles...")
    print()

    video = Video.fromname(movie.name)

    language = Language("eng")

    with ProviderPool() as pool:
        subtitles = list_subtitles(
            pool,
            video,
            {language},
        )

    if not subtitles:
        print("❌ No subtitles found.")
        sys.exit(1)

    # Sort by score, highest first
    subtitles.sort(
        key=lambda subtitle: subtitle.score if subtitle.score is not None else 0,
        reverse=True,
    )

    print("Available subtitles:")
    print()

    for i, subtitle in enumerate(subtitles, 1):
        provider = subtitle.provider_name

        score = getattr(subtitle, "score", 0)

        hearing_impaired = (
            "HI" if getattr(subtitle, "hearing_impaired", False) else ""
        )

        release = getattr(subtitle, "release_info", "") or ""

        print(
            f"{i:2}) "
            f"{provider:<20} "
            f"score={score:<3} "
            f"{hearing_impaired:<3} "
            f"{release}"
        )

    print()

    while True:
        choice = input(
            f"Select subtitle [1-{len(subtitles)}] (q to quit): "
        ).strip()

        if choice.lower() == "q":
            print("Cancelled.")
            return

        if choice.isdigit() and 1 <= int(choice) <= len(subtitles):
            selected = subtitles[int(choice) - 1]
            break

        print("❌ Invalid selection.")

    print()
    print("Selected:")
    print(f"  Provider : {selected.provider_name}")
    print(f"  Score    : {selected.score}")
    print(f"  Release  : {getattr(selected, 'release_info', '')}")
    print()

    print("⬇️ Downloading...")

    with ProviderPool() as pool:
        download_subtitles(
            pool,
            [selected],
        )

    save_subtitles(
        movie,
        [selected],
    )

    print("✅ Subtitle downloaded.")


if __name__ == "__main__":
    main()
