"""Sample actual FPV flight frames for a manual lighting and imaging-mode review.

Frames are evidence, not an automatic day/night classifier. Review the sampled frames
and the source clip before assigning a label. Monochrome imaging alone does not
establish the time of day or the camera's sensor technology.
"""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.request import urlopen

from PIL import Image, ImageDraw, ImageFont
from matplotlib.font_manager import findfont

from figures import load_catalog


def sample_times(video):
    segments = sorted(video['segments'], key=lambda item: item['time'])
    flights = []
    new_flights = []
    for index, segment in enumerate(segments[:-1]):
        if segment['type'] not in {'flight_start', 'new_flight_start'} or segment.get('enabled') is False:
            continue
        start, end = segment['time'], segments[index + 1]['time']
        if end > start + 0.3:
            timestamp = round(start + min(2, (end - start) / 2), 3)
            flights.append(timestamp)
            if segment['type'] == 'new_flight_start':
                new_flights.append(timestamp)
    if not flights:
        raise ValueError(f"No bounded flight segment for {video['slug']}")
    return sorted(set([flights[0], *new_flights, flights[-1]]))


def extract_frame(video, timestamp, target, source):
    if target.exists():
        try:
            with Image.open(target) as frame:
                frame.load()
            return
        except OSError:
            target.unlink()
    with tempfile.NamedTemporaryFile(dir=target.parent, suffix='.jpg', delete=False) as stream:
        temporary = Path(stream.name)
    command = [
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-threads', '1',
        '-rw_timeout', '15000000', '-ss', str(timestamp), '-i', str(source),
        '-frames:v', '1', '-vf', 'scale=320:-1', '-threads', '1', '-y', str(temporary),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=60)
        if result.returncode:
            raise RuntimeError(f"{video['slug']} at {timestamp}s: {result.stderr[-400:]}")
        with Image.open(temporary) as frame:
            frame.load()
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def prepare_video(video, output, video_cache, review_times=None):
    times = review_times or sample_times(video)
    targets = [output / f"{video['slug']}_{timestamp:.3f}.jpg" for timestamp in times]
    source = video['videoUrl']
    if video_cache and not all(target.exists() for target in targets):
        source = video_cache / video['videoFile']
        if not source.exists():
            # A single download avoids the many range requests made by remote seeking.
            temporary = source.with_suffix('.part')
            try:
                with urlopen(video['videoUrl'], timeout=60) as response, temporary.open('wb') as stream:
                    shutil.copyfileobj(response, stream)
                temporary.rename(source)
            finally:
                temporary.unlink(missing_ok=True)
    frames = []
    for timestamp in times:
        target = output / f"{video['slug']}_{timestamp:.3f}.jpg"
        extract_frame(video, timestamp, target, source)
        frames.append(target.name)
    return {'id': video['slug'], 'date': video['date'], 'times': times,
            'frames': frames, 'video_url': video['videoUrl']}


def contact_sheets(records, output):
    font = ImageFont.truetype(findfont('DejaVu Sans'), 12)
    panels = []
    for record in records:
        for offset in range(0, len(record['frames']), 2):
            panels.append({**record, 'frames': record['frames'][offset:offset + 2],
                           'times': record['times'][offset:offset + 2]})
    for start in range(0, len(panels), 12):
        batch = panels[start:start + 12]
        sheet = Image.new('RGB', (1320, 6 * 218), '#000000')
        draw = ImageDraw.Draw(sheet)
        for index, record in enumerate(batch):
            x, y = (index % 2) * 660, (index // 2) * 218
            draw.text((x + 5, y + 2), f"{start + index + 1:03d}  {record['id']}",
                      fill='white', font=font)
            for frame_index, filename in enumerate(record['frames']):
                with Image.open(output / filename) as frame:
                    sheet.paste(frame, (x + 5 + frame_index * 325, y + 20))
                draw.text((x + 5 + frame_index * 325, y + 202),
                          f"{record['times'][frame_index]:.3f}s", fill='white', font=font)
        path = output / f"sheet_{start // 12 + 1:02d}.jpg"
        sheet.save(path, quality=90)
        print(path, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, help='Previously downloaded public videos.json')
    parser.add_argument('--labels', type=Path, help='Reproduce the exact timestamps in a review TSV')
    parser.add_argument('--workers', type=int, default=2)
    parser.add_argument('--video-cache', type=Path, help='Video cache directory (defaults to <out>/videos)')
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    args.video_cache = args.video_cache or args.out / 'videos'
    args.video_cache.mkdir(parents=True, exist_ok=True)
    if args.manifest:
        manifest = json.loads(args.manifest.read_text())
    else:
        with urlopen('https://d2fioemadmrru3.cloudfront.net/data/videos.json', timeout=30) as response:
            manifest = json.load(response)
    ids = {row['id'] for row in load_catalog(None)}
    videos = sorted((video for video in manifest['videos'] if video['slug'] in ids),
                    key=lambda video: video['slug'])
    if {video['slug'] for video in videos} != ids:
        raise ValueError('Public manifest does not cover the pinned catalog')
    review_times = {}
    if args.labels:
        with args.labels.open(encoding='utf-8', newline='') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                review_times[row['id']] = [float(value) for value in row['review_times_seconds'].split(',')]
        if review_times.keys() != ids:
            raise ValueError('Review labels must cover the pinned catalog exactly')
    records = {}
    failures = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(prepare_video, video, args.out, args.video_cache, review_times.get(video['slug'])): video['slug'] for video in videos}
        for future in as_completed(futures):
            try:
                record = future.result()
                records[record['id']] = record
                print(f"{len(records)}/{len(videos)} {record['id']}", flush=True)
            except Exception as error:
                failures.append(str(error))
                print(str(error), flush=True)
    ordered = [records[video['slug']] for video in videos if video['slug'] in records]
    (args.out / 'samples.json').write_text(json.dumps(ordered, indent=2) + '\n')
    contact_sheets(ordered, args.out)
    if failures:
        raise RuntimeError('\n'.join(failures))
