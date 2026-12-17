"""Build a portable, offline listening panel from previously scored native runs."""
from collections import defaultdict
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from statistics import median
import base64
import json
import math
import argparse
import re
import time

if __package__:
    from .bench_page import checked_bytes, digest, document, snapshot, write_text, SNAPSHOTS
else:
    from bench_page import checked_bytes, digest, document, snapshot, write_text, SNAPSHOTS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RATE = 48_000

TITLES = {'dev_003': 'Start again', 'dev_004': 'The puppy', 'dev_013': 'The harbor',
          'dev_016': 'The generator', 'wrong-car': 'Wrong car'}
PANELS = {'validation': 'Release checks', 'short': 'Exploratory screen', 'long': 'Full script'}
FIELDS = ('warm_rtf', 'first_pcm_ms', 'min_preroll_ms', 'speaker_cosine', 'utmos')


def verify_summary(data):
    """Reject incomplete or mismatched summaries instead of silently pooling panels."""
    groups = defaultdict(list)
    for row in data['records']:
        groups[row['model'], row['schedule'], row['mode']].append(row)
    for group in data['summary']:
        rows = groups.pop((group['model'], group['schedule'], group['mode']))
        totals = dict(n=len(rows), failed=sum(bool(r.get('failure') or r.get('capped')) for r in rows))
        for key in ('edits', 'words', 'verbatim_edits', 'verbatim_words'):
            totals[key] = sum(r['n_' + key if key in ('edits', 'words') else key] for r in rows)
        for key in FIELDS:
            values = [r.get(key) for r in rows]
            totals[key] = median(values) if None not in values else None
        if any(group[key] != value for key, value in totals.items()):
            raise ValueError(f'Inconsistent summary for {group["model"]}, {group["schedule"]}')
    if groups:
        raise ValueError('One or more summary rows are missing.')


def encode(row, target, assets):
    """Apply constant gain before encoding so browser volume cannot change the match."""
    import numpy as np
    import pyloudnorm as pyln
    import soundfile as sf
    meter = pyln.Meter(RATE)
    raw = (ROOT / row['wav']).read_bytes()
    if sha256(raw).hexdigest() != row['wav_sha256']:
        raise ValueError(f'Unverified source {row["wav"]}')
    pcm, hz = sf.read(BytesIO(raw), dtype='float64')
    if (hz != RATE or pcm.ndim != 1 or len(pcm) != round(RATE * row['duration'])
            or not np.isfinite(pcm).all()):
        raise ValueError(f'Invalid waveform {row["wav"]}')
    gain = target - row['lufs']
    # Recheck the quantized audio. The absolute gate in the loudness meter
    # can admit or drop a very quiet block after gain adjustment.
    for _ in range(3):
        scaled = np.rint(pcm * (32768 * 10 ** (gain / 20)))
        peak = float(abs(scaled).max()) / 32768
        if not 0 < peak <= 10 ** (-1 / 20):
            raise ValueError(f'Insufficient sample headroom for {row["wav"]}')
        measured = float(meter.integrated_loudness(scaled / 32768))
        if math.isfinite(measured) and abs(measured - target) < .02:
            break
        gain += target - measured
    else:
        raise ValueError(f'Could not match {row["wav"]}')
    audio = BytesIO()
    sf.write(audio, scaled.astype(np.int16), RATE, format='FLAC', subtype='PCM_16')
    content = audio.getvalue()
    compressed, rate = sf.read(BytesIO(content), dtype='int16')
    if rate != RATE or not np.array_equal(compressed, scaled):
        raise ValueError('Embedded audio failed the lossless round trip.')
    key = sha256(content).hexdigest()[:24]
    assets[key] = base64.b64encode(content).decode('ascii')
    columns = np.abs(scaled[:len(scaled)//96*96]).reshape(96, -1).max(axis=1)
    bars = np.rint(42 * (columns / columns.max()) ** .60).astype(int).tolist()
    return {k: row[k] for k in ('model', 'schedule', 'steps', 'transcript', 'n_edits', 'n_words',
                                'verbatim_edits', 'verbatim_words', 'duration')} | dict(
        key=key, bars=bars, model_hash=row['manifest'], wav_sha256=row['wav_sha256'], media_sha256=digest(content), level=round(measured, 2), peak=round(20 * math.log10(peak), 2))


def panel(name, assets):
    path = HERE / f'native-{name}.json'
    data = json.loads(path.read_text())
    if data['panel'] != name or len({r['binary'] for r in data['records']}) != 1:
        raise ValueError(f'Unexpected source or mixed binaries in {path}')
    verify_summary(data)
    takes = defaultdict(dict)
    for r in data['records']:
        if r.get('failure') or r.get('capped'):
            continue
        key = (r['id'], r['text'], r['voice'], r['mode'], r['seed'])
        condition = (r['model'], r['schedule'])
        if condition in takes[key]:
            raise ValueError(f'Duplicate condition in {path}')
        takes[key][condition] = r
    groups = []
    for (pid, text, voice, mode, seed), available in sorted(takes.items()):
        if len(available) < 2:
            continue
        target = min(-20., *(r['lufs'] - r['peak_dbfs'] - 1.25 for r in available.values()))
        clips = {key: encode(row, target, assets) for key, row in available.items()}
        baseline = ('Balanced-4D', 'reference')
        original = ('Original', 'reference')
        plus = ('Balanced-4DPlus', 'reference')
        comparisons = []
        # Prefer a same-schedule comparison in the current release screen.
        for a, b in [(baseline, plus), (original, baseline), (original, plus),
                     (original, ('Balanced-5', 'reference')), (original, ('Lite-Adaptive', 'reference')),
                     (baseline, ('Balanced-4D', 'fast')), (baseline, ('Balanced-4D', 'sprint'))]:
            if a in clips and b in clips:
                comparisons.append(dict(kind='Package' if a[0] != b[0] else 'Step count',
                                        indices=[list(clips).index(a), list(clips).index(b)]))
        if not comparisons:
            raise ValueError(f'No matched pair for {pid}')
        groups.append(dict(id=pid, title=TITLES.get(pid, pid), voice=voice, mode=mode, seed=seed,
                           target=round(target, 2), text=text, clips=list(clips.values()), pairs=comparisons))
    if not groups:
        raise ValueError(f'No complete matched recordings in {path}')
    return dict(id=name, title=PANELS[name], file=path.name, groups=groups, summary=data['summary'],
                binary=data['records'][0]['binary'], source_sha256=digest(path.read_bytes()), scorer=data['scorer'])


def frozen_blind():
    """Resolve the published lossless playback copies without access to private recordings."""
    data = snapshot('blind')
    assets = {}
    expected = {'validation': 40, 'short': 40, 'long': 1}
    if [item['id'] for item in data['panels']] != list(expected):
        raise ValueError('Unexpected panel inventory')
    for item in data['panels']:
        name = item['id']
        path = HERE / f'native-{name}.json'
        raw = json.loads(checked_bytes(path, item['source_sha256']))
        verify_summary(raw)
        if (item['summary'] != raw['summary'] or item['scorer'] != raw['scorer']
            or sum(len(g['pairs']) for g in item['groups']) != expected[name]):
            raise ValueError(f'Stale results or incomplete comparisons in {name}')
        rows = {(r['id'], r['voice'], r['mode'], r['seed'], r['model'], r['schedule']):r
                for r in raw['records'] if not r.get('failure') and not r.get('capped')}
        for group in item['groups']:
            for clip in group['clips']:
                row = rows.pop((group['id'], group['voice'], group['mode'], group['seed'],
                                clip['model'], clip['schedule']))
                if (row['wav_sha256'] != clip['wav_sha256'] or row['manifest'] != clip['model_hash']
                    or item['binary'] != row['binary'] or group['text'] != row['text']
                    or any(clip[k] != row[k] for k in ('steps', 'duration', 'transcript', 'n_edits', 'n_words',
                                                       'verbatim_words', 'verbatim_edits'))):
                    raise ValueError(f'Wrong recording or measurement in {name}')
                key = clip['key']
                if not re.fullmatch('[0-9a-f]{24}', key) or not clip['media_sha256'].startswith(key):
                    raise ValueError('Invalid embedded media ID')
                content = checked_bytes(SNAPSHOTS/'Blind'/(key+'.flac'), clip['media_sha256'])
                if not content.startswith(b'fLaC'):
                    raise ValueError(f'Malformed recording {key}')
                assets[key] = base64.b64encode(content).decode('ascii')
        if rows:
            raise ValueError(f'Unaccounted recordings in {name}')
    if data['count'] != len(assets) or len(assets) != 58:
        raise ValueError('Incomplete blind media set')
    return data, assets


def render_blind(data, assets):
    sounds = '\n'.join(f'<script type="application/octet-stream" id="sound-{key}">{content}</script>'
                       for key, content in assets.items())
    return document('blind.html', data, portable=True, audio=sounds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=['snapshot', 'live'], default='snapshot',
                        help='Re-encode local WAVs only for an explicitly requested live comparison.')
    parser.add_argument('--output', type=Path, default=HERE/'Upgrade.html')
    args = parser.parse_args()
    started = time.monotonic()
    if args.mode == 'live':
        assets = {}
        panels = [panel(k, assets) for k in PANELS if k != 'validation' or (HERE / 'native-validation.json').exists()]
        data = dict(count=len(assets), panels=panels)
    else:
        data, assets = frozen_blind()
    write_text(args.output, render_blind(data, assets))
    print(f'{args.output.name} · {len(assets)} embedded FLACs · {args.output.stat().st_size/1e6:.2f} MB · '
          f'{time.monotonic()-started:.1f} s · default {data["panels"][0]["title"]}')


if __name__ == '__main__':
    main()
