#!/usr/bin/env python3
"""Anime / Series Batch Track Manager (v2)

Configure audio and subtitle tracks once from the first episode, then apply
those per-type positions to every episode. All video streams are retained.
MKV attachments (e.g. ASS subtitle fonts) are retained when the output is MKV.
Originals are never modified; output goes to ./processed by default.

Dependencies: ffmpeg, ffprobe, fzf, Python 3
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

EXTS = {'.mp4', '.m4v', '.mkv', '.mov', '.avi', '.webm', '.ts', '.mts', '.m2ts', '.mpg', '.mpeg', '.wmv', '.flv', '.ogv'}


def need(name):
    if not shutil.which(name):
        sys.exit(f"Missing dependency: {name} (Arch: sudo pacman -S ffmpeg fzf python)")


def probe(path):
    p = subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', str(path)], text=True, capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or 'ffprobe failed')
    return json.loads(p.stdout)


def describe(s, ordinal):
    tags = s.get('tags') or {}
    lang = tags.get('language', 'und')
    title = tags.get('title', '')
    codec = s.get('codec_name', 'unknown')
    typ = s.get('codec_type', '?')
    extra = ''
    if typ == 'audio':
        extra = f" | {s.get('channels', '?')}ch | {s.get('sample_rate', '?')}Hz"
    elif typ == 'video':
        extra = f" | {s.get('width', '?')}x{s.get('height', '?')} | {s.get('profile', '')}"
    return f"{ordinal:02d} | {lang:<5} | {codec}{extra} | {title}".rstrip()


def choose_tracks(kind, streams, default_all=True):
    if not streams:
        print(f'  No {kind} tracks found.')
        return []
    print(f'\nSelect {kind} tracks to KEEP. TAB toggles; ENTER confirms.')
    # Use a load event, not start: start fires before piped input has loaded.
    cmd = ['fzf', '--multi', '--height=85%', '--layout=reverse', '--border',
           '--no-sort', '--prompt', f'Keep {kind}> ',
           '--header', 'TAB: toggle | ENTER: confirm | ESC: cancel']
    if default_all:
        cmd += ['--bind', 'load:select-all']
    labels = [describe(s, i) for i, s in enumerate(streams)]
    p = subprocess.run(cmd, input='\n'.join(labels) + '\n', text=True, capture_output=True)
    if p.returncode == 130:
        raise KeyboardInterrupt
    if p.returncode == 1:
        return []
    if p.returncode != 0:
        raise RuntimeError(f"fzf failed: {p.stderr.strip()}")
    selected = set()
    for line in p.stdout.splitlines():
        try:
            selected.add(int(line.split('|', 1)[0].strip()))
        except ValueError:
            continue
    return sorted(selected)


def choose_default(kind, keep, streams):
    if not keep:
        return None
    lines = ['NONE | no default'] + [describe(streams[i], i) for i in keep]
    p = subprocess.run(['fzf', '--height=70%', '--layout=reverse', '--border',
                         '--no-sort', '--prompt', f'Default {kind}> ',
                         '--header', 'Choose one default track or NONE'],
                        input='\n'.join(lines) + '\n', text=True, capture_output=True)
    if p.returncode == 130:
        raise KeyboardInterrupt
    if p.returncode == 1 or not p.stdout.strip() or p.stdout.startswith('NONE'):
        return None
    try:
        return int(p.stdout.splitlines()[0].split('|', 1)[0].strip())
    except (ValueError, IndexError):
        return None


def find_files(folder, recursive, output_name):
    it = folder.rglob('*') if recursive else folder.iterdir()
    out = (folder / output_name).resolve()
    return sorted(p.resolve() for p in it if p.is_file() and p.suffix.lower() in EXTS and out not in p.resolve().parents)


def process(path, outdir, keep_a, keep_s, def_a, def_s, overwrite):
    info = probe(path)
    streams = info.get('streams', [])
    videos = [s for s in streams if s.get('codec_type') == 'video']
    audios = [s for s in streams if s.get('codec_type') == 'audio']
    subs = [s for s in streams if s.get('codec_type') == 'subtitle']
    attachments = [s for s in streams if s.get('codec_type') == 'attachment']

    missing = [f'audio #{i+1}' for i in keep_a if i >= len(audios)]
    missing += [f'subtitle #{i+1}' for i in keep_s if i >= len(subs)]
    if missing:
        print(f"  SKIP (template tracks unavailable: {', '.join(missing)}): {path.name}")
        return False

    selected_a = [audios[i] for i in keep_a]
    selected_s = [subs[i] for i in keep_s]
    if not videos and not selected_a and not selected_s:
        print(f'  SKIP (nothing selected): {path.name}')
        return False

    outdir.mkdir(parents=True, exist_ok=True)
    output = outdir / path.name
    if output.exists() and not overwrite:
        print(f'  SKIP (output exists): {path.name}')
        return False
    temp = output.with_name(output.stem + '.track-manager-tmp' + output.suffix)
    if temp.exists():
        temp.unlink()

    cmd = ['ffmpeg', '-hide_banner', '-nostdin', '-i', str(path)]
    for s in videos + selected_a + selected_s:
        cmd += ['-map', f"0:{s['index']}"]
    # Attachments are meaningful for MKV (e.g. fonts used by ASS subtitles).
    if path.suffix.lower() == '.mkv':
        for s in attachments:
            cmd += ['-map', f"0:{s['index']}"]
    cmd += ['-map_metadata', '0', '-map_chapters', '0', '-c', 'copy']

    if selected_a:
        cmd += ['-disposition:a', '0']
        if def_a in keep_a:
            cmd += [f'-disposition:a:{keep_a.index(def_a)}', 'default']
    if selected_s:
        cmd += ['-disposition:s', '0']
        if def_s in keep_s:
            cmd += [f'-disposition:s:{keep_s.index(def_s)}', 'default']
    cmd += ['-y', str(temp)]
    try:
        p = subprocess.run(cmd, text=True, capture_output=True)
        if p.returncode:
            if temp.exists(): temp.unlink()
            tail = '\n'.join(p.stderr.splitlines()[-8:])
            print(f'  FAILED: {path.name}\n{tail}')
            return False
        temp.replace(output)
        print(f'  DONE: {path.name} (video {len(videos)}, audio {len(selected_a)}, subtitles {len(selected_s)}, attachments {len(attachments) if path.suffix.lower()==".mkv" else 0})')
        return True
    except Exception:
        if temp.exists(): temp.unlink()
        raise


def main():
    ap = argparse.ArgumentParser(description='Configure tracks once, batch-apply to anime/series episodes.')
    ap.add_argument('folder')
    ap.add_argument('-r', '--recursive', action='store_true')
    ap.add_argument('-o', '--output', default='processed')
    ap.add_argument('--overwrite', action='store_true')
    args = ap.parse_args()
    for x in ('ffmpeg', 'ffprobe', 'fzf'): need(x)
    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir(): sys.exit(f'Not a folder: {folder}')
    files = find_files(folder, args.recursive, args.output)
    if not files: sys.exit('No supported video files found.')

    print(f'Found {len(files)} video file(s).')
    print('All video streams are retained automatically; audio/subtitle choices come from the first file.')
    template = files[0]
    print(f'\nTemplate: {template.name}')
    info = probe(template)
    ss = info.get('streams', [])
    vids = [s for s in ss if s.get('codec_type') == 'video']
    audios = [s for s in ss if s.get('codec_type') == 'audio']
    subs = [s for s in ss if s.get('codec_type') == 'subtitle']
    atts = [s for s in ss if s.get('codec_type') == 'attachment']

    print('\nVideo streams (all will be kept):')
    for i, s in enumerate(vids): print('  ' + describe(s, i))
    print('\nAudio streams detected:')
    for i, s in enumerate(audios): print('  ' + describe(s, i))
    print('\nSubtitle streams detected:')
    for i, s in enumerate(subs): print('  ' + describe(s, i))
    print(f'\nEmbedded attachments detected: {len(atts)} (kept for MKV output)')

    keep_a = choose_tracks('audio', audios)
    keep_s = choose_tracks('subtitle', subs)
    def_a = choose_default('audio', keep_a, audios)
    def_s = choose_default('subtitle', keep_s, subs)

    print('\nBatch configuration:')
    print('  Audio kept: ' + (', '.join(str(i+1) for i in keep_a) or 'none'))
    print('  Subtitles kept: ' + (', '.join(str(i+1) for i in keep_s) or 'none'))
    print(f'  Default audio: {def_a+1 if def_a is not None else "none"}')
    print(f'  Default subtitle: {def_s+1 if def_s is not None else "none"}')
    print(f'  Output: {folder / args.output}')
    if input('\nApply to every file? [y/N] ').strip().lower() != 'y':
        print('Cancelled; no files changed.')
        return

    ok = bad = 0
    for p in files:
        try:
            if process(p, folder / args.output, keep_a, keep_s, def_a, def_s, args.overwrite): ok += 1
            else: bad += 1
        except KeyboardInterrupt:
            print('\nCancelled.')
            break
        except Exception as e:
            print(f'  ERROR: {p.name}: {e}')
            bad += 1
    print(f'\nFinished. Processed: {ok}; skipped/failed: {bad}.')

if __name__ == '__main__':
    main()
