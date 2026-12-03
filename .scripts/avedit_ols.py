#!/usr/bin/env python3
"""
Track Manager — interactive, lossless audio/subtitle manager for FFmpeg.

Requirements:
  ffmpeg, ffprobe, fzf, Python 3

Usage:
  track-manager.py /path/to/video.mp4
  track-manager.py /path/to/videos/ --recursive
  track-manager.py *.mp4 *.mkv

In each file:
  1. Choose audio tracks to KEEP (all are selected initially).
  2. Choose subtitle tracks to KEEP (all are selected initially).
  3. Optionally choose the default audio and subtitle track.
  4. Output is stream-copied into a "processed" subfolder; originals stay untouched.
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
    if shutil.which(name) is None:
        sys.exit(f"Missing dependency: {name}. Please install it and try again.")


def run_capture(args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout


def probe(path):
    raw = run_capture([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(path)
    ])
    return json.loads(raw)


def stream_label(stream):
    tags = stream.get("tags", {})
    lang = tags.get("language", "und")
    title = tags.get("title", "")
    codec = stream.get("codec_name", "unknown")
    channels = stream.get("channels")
    extra = f", {channels}ch" if channels else ""
    title_part = f" — {title}" if title else ""
    return (
        f"{stream['index']:>3} | {lang:<5} | {codec}{extra}"
        f"{title_part}"
    )


def fzf_choose(prompt, lines, multi=False, select_all=False):
    if not lines:
        return []
    cmd = ["fzf", "--prompt", prompt, "--height", "80%",
           "--layout", "reverse", "--border", "--no-sort"]
    if multi:
        cmd += ["--multi", "--header", "TAB: toggle  ENTER: confirm"]
    if select_all:
        cmd += ["--bind", "start:select-all"]
    result = subprocess.run(cmd, input="\n".join(lines), text=True,
                            stdout=subprocess.PIPE)
    if result.returncode not in (0, 1):
        raise RuntimeError("fzf exited unexpectedly")
    return result.stdout.splitlines() if result.returncode == 0 else []


def choose_tracks(path, kind, streams):
    if not streams:
        print(f"No {kind} tracks: {path.name}")
        return []
    print(f"\n{path.name}: choose {kind} tracks to KEEP.")
    print("All tracks start selected. Press TAB to deselect unwanted tracks.")
    lines = [stream_label(s) for s in streams]
    selected = fzf_choose(f"Keep {kind}> ", lines, multi=True, select_all=True)
    selected_indexes = {int(line.split("|", 1)[0].strip()) for line in selected}
    return [s for s in streams if s["index"] in selected_indexes]


def choose_default(path, kind, kept):
    if not kept:
        return None
    lines = ["NONE (no default)"] + [stream_label(s) for s in kept]
    selected = fzf_choose(f"Default {kind}> ", lines, multi=False)
    if not selected or selected[0].startswith("NONE"):
        return None
    index = int(selected[0].split("|", 1)[0].strip())
    return next(s for s in kept if s["index"] == index)


def process_file(path, output_dir, overwrite):
    print(f"\n=== {path} ===")
    info = probe(path)
    streams = info.get("streams", [])
    audio = [s for s in streams if s.get("codec_type") == "audio"]
    subs = [s for s in streams if s.get("codec_type") == "subtitle"]
    video = [s for s in streams if s.get("codec_type") == "video"]

    kept_audio = choose_tracks(path, "audio", audio)
    kept_subs = choose_tracks(path, "subtitle", subs)

    default_audio = choose_default(path, "audio", kept_audio)
    default_sub = choose_default(path, "subtitle", kept_subs)

    # Map every video stream, then only the chosen audio/subtitle streams.
    # Other stream types (data/attachments) are intentionally not copied.
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path)]
    for stream in video:
        cmd += ["-map", f"0:{stream['index']}"]
    for stream in kept_audio:
        cmd += ["-map", f"0:{stream['index']}"]
    for stream in kept_subs:
        cmd += ["-map", f"0:{stream['index']}"]

    if not video and not kept_audio and not kept_subs:
        print("Nothing selected; skipping.")
        return

    cmd += ["-map_metadata", "0", "-map_chapters", "0", "-c", "copy"]

    # Clear inherited defaults, then mark the chosen output track as default.
    if kept_audio:
        cmd += ["-disposition:a", "0"]
        if default_audio:
            out_audio_index = kept_audio.index(default_audio)
            cmd += [f"-disposition:a:{out_audio_index}", "default"]
    if kept_subs:
        cmd += ["-disposition:s", "0"]
        if default_sub:
            out_sub_index = kept_subs.index(default_sub)
            cmd += [f"-disposition:s:{out_sub_index}", "default"]

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / path.name
    if output.exists() and not overwrite:
        print(f"Output already exists, skipping: {output}")
        return

    if output.exists() and overwrite:
        output.unlink()

    temp_output = output.with_name(output.stem + ".track-manager-tmp" + output.suffix)
    if temp_output.exists():
        temp_output.unlink()
    cmd += ["-y", str(temp_output)]

    try:
        subprocess.run(cmd, check=True)
        temp_output.replace(output)
        print(f"\nDone: {output}")
    except subprocess.CalledProcessError:
        if temp_output.exists():
            temp_output.unlink()
        print(f"\nFFmpeg failed for {path}. Original file was not changed.")
        print("This can happen if the selected streams/codecs are incompatible with the MP4 container.")


def main():
    parser = argparse.ArgumentParser(
        description="Interactive lossless audio/subtitle track manager using FFmpeg + fzf."
    )
    parser.add_argument("paths", nargs="+", help="Video files and/or directories")
    parser.add_argument("-r", "--recursive", action="store_true",
                        help="Recursively scan supplied directories")
    parser.add_argument("-o", "--output-dir", default="processed",
                        help="Output folder (default: processed, relative to each input file)")
    parser.add_argument("--overwrite", action="store_true",
                        help="Replace files already present in the output folder")
    args = parser.parse_args()

    for program in ("ffmpeg", "ffprobe", "fzf"):
        require_program(program)

    files = []
    for raw in args.paths:
        p = Path(raw).expanduser()
        if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS:
            files.append(p.resolve())
        elif p.is_dir():
            iterator = p.rglob("*") if args.recursive else p.iterdir()
            files.extend(x.resolve() for x in iterator
                         if x.is_file() and x.suffix.lower() in VIDEO_EXTENSIONS)
        else:
            print(f"Not a supported video file or directory: {p}", file=sys.stderr)

    # Preserve order while removing duplicates.
    files = list(dict.fromkeys(files))
    if not files:
        sys.exit("No supported video files found.")

    print(f"Found {len(files)} video file(s). Originals will not be modified.")
    for path in files:
        # Put output in a processed directory beside each source file.
        out_dir = path.parent / args.output_dir
        try:
            process_file(path, out_dir, args.overwrite)
        except KeyboardInterrupt:
            print("\nCancelled.")
            break
        except (subprocess.CalledProcessError, json.JSONDecodeError, RuntimeError) as exc:
            print(f"Error processing {path}: {exc}", file=sys.stderr)


if __name__ == "__main__":
    main()
