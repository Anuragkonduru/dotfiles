
#!/usr/bin/env python3

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from datetime import datetime

MEDIA_EXTENSIONS = {
    # Images
    ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif",
    ".tif", ".tiff", ".bmp", ".gif", ".avif",
    ".raw", ".cr2", ".cr3", ".nef", ".arw", ".dng",
    ".orf", ".rw2",

    # Videos
    ".mp4", ".mkv", ".avi", ".mov", ".wmv",
    ".flv", ".webm", ".m4v", ".3gp", ".mpeg",
    ".mpg", ".mts", ".m2ts", ".vob", ".ogv"
}

DATE_FIELDS = [
    "DateTimeOriginal",
    "CreateDate",
    "MediaCreateDate",
    "TrackCreateDate",
    "DateCreated",
    "QuickTime:CreateDate",
    "FileModifyDate"
]


def get_year(metadata):
    for field in DATE_FIELDS:
        value = metadata.get(field)

        if not value:
            continue

        match = re.match(r"^(\d{4})[:\-]", str(value))

        if match:
            year = int(match.group(1))

            if 1900 <= year <= datetime.now().year:
                return str(year)

    return "Unknown-Year"


def unique_destination(path):
    if not path.exists():
        return path

    counter = 1

    while True:
        candidate = path.with_name(
            f"{path.stem}_{counter}{path.suffix}"
        )

        if not candidate.exists():
            return candidate

        counter += 1


def main():
    parser = argparse.ArgumentParser(
        description="Organize images and videos into year-based folders."
    )

    parser.add_argument(
        "source",
        nargs="?",
        default=".",
        help="Source folder (default: current directory)"
    )

    parser.add_argument(
        "--move",
        action="store_true",
        help="Actually move files. Without this, only preview."
    )

    args = parser.parse_args()

    source = Path(args.source).expanduser().resolve()
    destination = source / "Sorted"

    if not source.is_dir():
        print(f"Invalid source directory: {source}")
        return

    print(f"Source: {source}")
    print(f"Output: {destination}")
    print(f"Mode: {'MOVE' if args.move else 'DRY RUN'}\n")

    result = subprocess.run(
        [
            "exiftool",
            "-json",
            "-r",
            "-DateTimeOriginal",
            "-CreateDate",
            "-MediaCreateDate",
            "-TrackCreateDate",
            "-DateCreated",
            "-QuickTime:CreateDate",
            "-FileModifyDate",
            "-i", str(destination),
            str(source)
        ],
        capture_output=True,
        text=True,
        check=True
    )
    if result.stderr:
        print("ExifTool warnings/errors:")
        print(result.stderr)

    if result.returncode not in (0, 1):
        print(f"ExifTool failed with exit code {result.returncode}")
        return

    media_files = json.loads(result.stdout)

    processed = 0
    unknown = 0
    skipped = 0

    for metadata in media_files:
        source_file = Path(metadata["SourceFile"])

        if source_file.suffix.lower() not in MEDIA_EXTENSIONS:
            continue

        year = get_year(metadata)

        target_folder = destination / year

        target_file = unique_destination(
            target_folder / source_file.name
        )

        print(f"{source_file.relative_to(source)}")
        print(f"  -> Sorted/{year}/{target_file.name}")

        if args.move:
            target_folder.mkdir(
                parents=True,
                exist_ok=True
            )

            shutil.move(
                str(source_file),
                str(target_file)
            )

        processed += 1

        if year == "Unknown-Year":
            unknown += 1

    print("\n========== SUMMARY ==========")
    print(f"Media processed: {processed}")
    print(f"Without year metadata: {unknown}")
    print(f"Mode: {'MOVE' if args.move else 'DRY RUN'}")


if __name__ == "__main__":
    main()

