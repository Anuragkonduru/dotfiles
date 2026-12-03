#!/usr/bin/env python3
"""
Anime / Series Batch Track Manager
Configure audio and subtitle selections once on the first file, then apply
the same per-type track positions to every video in the folder.

Requirements: ffmpeg, ffprobe, fzf, Python 3
"""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

VIDEO_EXTENSIONS = {
    ".mp4", ".m4v", ".mkv", ".mov", ".avi", ".webm", ".ts", ".mts",
    ".m2ts", ".mpg", ".mpeg", ".wmv", ".flv", ".ogv",
}


def require_program(name):
    if not shutil.which(name):
        sys.exit(f"Missing dependency: {name}. Install with: sudo pacman -S ffmpeg fzf python")


def capture(args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout


def probe(path):
    return json.loads(capture([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path)
    ]))


def label(stream, ordinal):
    tags = stream.get("tags", {})
    lang = tags.get("language", "und")
    title = tags.get("title", "")
    codec = stream.get("codec_name", "unknown")
    channels = stream.get("channels")
    extra = f", {channels}ch" if channels else ""
    title = f" — {title}" if title else ""
    return f"{ordinal:>2} | {lang:<5} | {codec}{extra}{title}"


def fzf(prompt, lines, multi=False, all_selected=False):
    if not lines:
        return []
    cmd = [
        "fzf", "--prompt", prompt, "--height", "80%", "--layout", "reverse",
        "--border", "--no-sort",
    ]
    if multi:
        cmd += ["--multi", "--header", "TAB: toggle selection  ENTER: confirm"]
    if all_selected:
        cmd += ["--bind", "start:select-all"]
    result = subprocess.run(
        cmd, input="\n".join(lines), text=True, stdout=subprocess.PIPE
    )
    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise RuntimeError("fzf exited unexpectedly")
    return result.stdout.splitlines()


def choose_keep(kind, streams):
    if not streams:
        print(f"No {kind} tracks found in template.")
        return []
    print(f"\nChoose {kind} tracks to KEEP from the first episode.")
    print("All are selected initially. Press TAB to deselect unwanted tracks.")
    lines = [label(s, i) for i, s in enumerate(streams)]
    selected = fzf(f"Keep {kind}> ", lines, multi=True, all_selected=True)
    selected_ordinals = {
        int(line.split("|", 1)[0].strip()) for line in selected
    }
    return [i for i in range(len(streams)) if i in selected_ordinals]


def choose_default(kind, kept_ordinals, streams):
    if not kept_ordinals:
        return None
    lines = ["NONE (no default)"] + [
        label(streams[i], i) for i in kept_ordinals
    ]
    selected = fzf(f"Default {kind}> ", lines)
    if not selected or selected[0].startswith("NONE"):
        return None
    return int(selected[0].split("|", 1)[0].strip())


def get_files(folder, recursive, output_name):
    iterator = folder.rglob("*") if recursive else folder.iterdir()
    files = []
    output_resolved = (folder / output_name).resolve()
    for p in iterator:
        if not p.is_file() or p.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        if output_resolved in p.resolve().parents:
            continue
        files.append(p.resolve())
    return sorted(set(files))


def process(path, output_dir, keep_audio, keep_subs, default_audio,
            default_sub, overwrite):
    info = probe(path)
    streams = info.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video"]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    subtitles = [s for s in streams if s.get("codec_type") == "subtitle"]

    # Track positions are relative to their own type, not global FFmpeg indexes.
    missing = []
    selected_audio = []
    selected_subs = []
    for ordinal in keep_audio:
        if ordinal < len(audios):
            selected_audio.append(audios[ordinal])
        else:
            missing.append(f"audio track #{ordinal + 1}")
    for ordinal in keep_subs:
        if ordinal < len(subtitles):
            selected_subs.append(subtitles[ordinal])
        else:
            missing.append(f"subtitle track #{ordinal + 1}")

    if missing:
        print(f"  SKIP (missing {', '.join(missing)}): {path.name}")
        return False

    if not videos and not selected_audio and not selected_subs:
        print(f"  SKIP (nothing selected): {path.name}")
        return False

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / path.name
    if output.exists() and not overwrite:
        print(f"  SKIP (output exists): {output.name}")
        return False

    temp = output.with_name(output.stem + ".batch-track-manager-tmp" + output.suffix)
    if temp.exists():
        temp.unlink()

    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path)]
    for s in videos + selected_audio + selected_subs:
        cmd += ["-map", f"0:{s['index']}"]
    cmd += ["-map_metadata", "0", "-map_chapters", "0", "-c", "copy"]

    if selected_audio:
        cmd += ["-disposition:a", "0"]
        if default_audio is not None:
            if default_audio not in keep_audio:
                print(f"  WARNING: default audio choice not in kept tracks for {path.name}")
            else:
                out_idx = keep_audio.index(default_audio)
                if out_idx < len(selected_audio):
                    cmd += [f"-disposition:a:{out_idx}", "default"]

    if selected_subs:
        cmd += ["-disposition:s", "0"]
        if default_sub is not None:
            if default_sub not in keep_subs:
                print(f"  WARNING: default subtitle choice not in kept tracks for {path.name}")
            else:
                out_idx = keep_subs.index(default_sub)
                if out_idx < len(selected_subs):
                    cmd += [f"-disposition:s:{out_idx}", "default"]

    cmd += ["-y", str(temp)]
    try:
        subprocess.run(cmd, check=True)
        temp.replace(output)
        print(f"  DONE: {path.name}")
        return True
    except subprocess.CalledProcessError:
        if temp.exists():
            temp.unlink()
        print(f"  FAILED: {path.name} (original untouched)")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Configure track selections once, then batch-process an anime/series folder."
    )
    parser.add_argument("folder", help="Folder containing episodes")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="Include subfolders")
    parser.add_argument("-o", "--output", default="processed",
                        help="Output folder inside the series folder (default: processed)")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace outputs that already exist")
    args = parser.parse_args()

    for program in ("ffmpeg", "ffprobe", "fzf"):
        require_program(program)

    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        sys.exit(f"Not a folder: {folder}")

    files = get_files(folder, args.recursive, args.output)
    if not files:
        sys.exit("No supported video files found.")

    print(f"Found {len(files)} video file(s).")
    print("The first file is used as the track-selection template.")
    print("Original files will not be modified.")
    template = files[0]
    print(f"\nTemplate: {template.name}")

    info = probe(template)
    streams = info.get("streams", [])
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    subs = [s for s in streams if s.get("codec_type") == "subtitle"]

    keep_audio = choose_keep("audio", audios)
    keep_subs = choose_keep("subtitle", subs)
    default_audio = choose_default("audio", keep_audio, audios)
    default_sub = choose_default("subtitle", keep_subs, subs)

    print("\nBatch configuration:")
    print("  Audio positions kept: " + (", ".join(str(i + 1) for i in keep_audio) or "none"))
    print("  Subtitle positions kept: " + (", ".join(str(i + 1) for i in keep_subs) or "none"))
    print(f"  Default audio position: {default_audio + 1 if default_audio is not None else 'none'}")
    print(f"  Default subtitle position: {default_sub + 1 if default_sub is not None else 'none'}")
    print(f"  Output folder: {folder / args.output}")

    answer = input("\nApply this configuration to all episodes? [y/N] ").strip().lower()
    if answer != "y":
        print("Cancelled. No files changed.")
        return

    success = skipped_or_failed = 0
    output_dir = folder / args.output
    for path in files:
        if path == template:
            # Template is processed too, just like the remaining episodes.
            pass
        try:
            if process(path, output_dir, keep_audio, keep_subs,
                       default_audio, default_sub, args.overwrite):
                success += 1
            else:
                skipped_or_failed += 1
        except (subprocess.CalledProcessError, json.JSONDecodeError, OSError) as exc:
            print(f"  ERROR: {path.name}: {exc}")
            skipped_or_failed += 1

    print(f"\nFinished. Processed: {success}; skipped/failed: {skipped_or_failed}.")


if __name__ == "__main__":
    main()
