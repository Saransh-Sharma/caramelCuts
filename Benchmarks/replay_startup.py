"""Offline iPhone queue replay. Run with python3 Benchmarks/replay_startup.py on macOS."""
import ctypes as ct
import hashlib
import itertools
import json
import math
from pathlib import Path
import subprocess
import tempfile
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'CaramelLab' / 'App'
PHONE = ROOT / 'Benchmarks' / 'iPhone'
REPORT = ROOT / 'Reports' / 'startup-replay.md'
COFFEE = "Hey, I made coffee. Want to sit outside for a minute?"

# Compile the exact production policy alongside a small offline driver. No
# inference, simulated time calls, audio device, or Xcode application build.
DRIVER = r'''
#include "AudioRing.h"
#include <math.h>

typedef struct {
    double start, reserve, required, rawGap, adaptiveGap;
    unsigned rawEvents, adaptiveEvents;
} Result;

// PCM arrives in blocks and drains continuously at 48 kHz. Resume immediately
// in raw mode. Adaptive recovery waits for 960 ms or the producer's EOS.
static double gaps(unsigned n, const double *times, const unsigned *ms,
                   double start, double end, bool adaptive, unsigned *events) {
    double through = start, missing = 0;
    for (unsigned i = 0; i < n; ++i) {
        if (times[i] > through + 1e-7) {
            double resume = times[i];
            if (adaptive) {
                unsigned queued = 0;
                resume = end;
                for (unsigned j = i; j < n; ++j) {
                    queued += ms[j];
                    if (queued >= 960) { resume = times[j]; break; }
                }
            }
            missing += resume - through;
            through = resume;
            ++*events;
        }
        through += ms[i];
    }
    return missing;
}

Result run(unsigned n, const double *times, double end, double expected,
           unsigned beats, unsigned nshort, const unsigned *shortAt) {
    LabStartup state = {0};
    Result r = {.start = end};
    unsigned ms[n], produced = 0, at = 0;
    bool started = false;
    for (unsigned i = 0; i < n; ++i) {
        ms[i] = 320;
        if (at < nshort && shortAt[at] == i) { ms[i] = 160; ++at; }
        r.required = fmax(r.required, times[i] - produced);
        produced += ms[i];
        if (!started && labReadyToPlay(&state, times[i], ms[i] * 48, expected, beats)) {
            r.start = times[i];
            r.reserve = produced;
            started = true;
        }
    }
    if (!started) r.reserve = produced;
    r.rawGap = gaps(n, times, ms, times[0], end, false, &r.rawEvents);
    r.adaptiveGap = gaps(n, times, ms, r.start, end, true, &r.adaptiveEvents);
    return r;
}
'''


class Result(ct.Structure):
    _fields_ = [(name, ct.c_double) for name in ('start', 'reserve', 'required', 'rawGap', 'adaptiveGap')]
    _fields_ += [(name, ct.c_uint) for name in ('rawEvents', 'adaptiveEvents')]


@contextmanager
def native():
    with tempfile.TemporaryDirectory(prefix='caramel-startup-') as temp:
        lib = Path(temp) / 'startup.dylib'
        subprocess.run(['clang', '-std=gnu11', '-O2', '-dynamiclib', '-I', str(APP),
                        str(APP / 'AudioRing.c'), '-x', 'c', '-', '-o', str(lib)],
                       input=DRIVER, text=True, check=True)
        run = ct.CDLL(str(lib)).run
        run.restype = Result
        run.argtypes = [ct.c_uint, ct.POINTER(ct.c_double), ct.c_double, ct.c_double,
                        ct.c_uint, ct.c_uint, ct.POINTER(ct.c_uint)]
        yield run


def layouts(metrics, early, segments):
    """Yield zero-based indices of 160 ms blocks, preserving the exact total length."""
    count = len(metrics['chunk_ready_ms'])
    frames = metrics['audio_seconds'] * 48000
    if not 1 <= count <= 282 or count != metrics['chunks'] or not 0 < frames <= 45 * 48000:
        raise ValueError('Expected a complete trace within the 45-second PCM ring.')
    if metrics.get('chunk_frames') is not None:
        actual = metrics['chunk_frames']
        if (len(actual) != count or any(n not in (7680, 15360) for n in actual)
                or abs(sum(actual) - frames) >= 0.5):
            raise ValueError('Invalid chunk_frames.')
        yield tuple(i for i, n in enumerate(actual) if n == 7680)
        return
    short = round(2 * count - frames / 7680)
    if not 0 <= short <= count or abs((2 * count - short) * 7680 - frames) >= 0.5:
        raise ValueError('Duration is inconsistent with the 160 ms patch size.')
    opening = (0,) if early else ()
    missing = short - len(opening)
    if missing < 0 or missing > segments:
        raise ValueError('Chunk count contradicts the recorded generation path.')
    if missing == 0:
        yield opening
    elif segments == 1:
        yield opening + (count - 1,)
    else:
        # Each source segment can end with one unpaired patch. If all do,
        # the final chunk is known too. Otherwise allow every possible layout.
        tail = (count - 1,) if missing == segments else ()
        slots = range(len(opening), count - len(tail))
        n = missing - len(tail)
        if math.comb(len(slots), n) > 1_000_000:
            raise ValueError('Too many ambiguous layouts. Supply measured chunk_frames.')
        for placement in itertools.combinations(slots, n):
            yield opening + placement + tail


def prior(text, beats):
    # Same duration estimate as Speech.generate for the archived English prompts.
    return 320 * beats + sum({'<p:200>': 200, '<p:900>': 900}.get(word, 500) for word in text.split())


def replay(run, metrics, text, *, early, segments, beats):
    times = metrics['chunk_ready_ms']
    end = metrics['generation_ms']
    if (not times or times != sorted(times) or times[0] < 0 or end < times[-1]
            or not all(map(math.isfinite, [*times, end])) or metrics.get('cap_hit')):
        raise ValueError('Incomplete or invalid arrival trace.')
    source = (ct.c_double * len(times))(*times)
    expected = prior(text, beats)
    columns = [k for k, _ in Result._fields_]
    bounds = {k: [math.inf, -math.inf] for k in columns}
    count = 0
    for short in layouts(metrics, early, segments):
        indices = (ct.c_uint * len(short))(*short)
        result = run(len(times), source, end, expected, beats, len(short), indices)
        count += 1
        for key in columns:
            value = getattr(result, key)
            span = bounds[key]
            if value < span[0]:
                span[0] = value
            if value > span[1]:
                span[1] = value
    if not count:
        raise ValueError('No possible chunk layout.')
    return dict(layouts=count, audio=metrics['audio_seconds'], raw=times[0], full=end, **bounds)


def archived():
    corpus = {row['id']: row['text'] for row in map(json.loads, (ROOT / 'Benchmarks/Corpus/evaluation.jsonl').read_text().splitlines())}
    report = PHONE / 'first-4d-quick-b2/report.json'
    for row in json.loads(report.read_text())['observations']:
        # Build 2 used one unsplit decoder stream even for narration. The
        # current playback prior counts the two sentences of evaluation_061.
        beats = {'evaluation_021': 1, 'evaluation_061': 2}[row['prompt']]
        label = ' · '.join([row['phase'].capitalize(), row['mode'], row['voice'].split('-')[-1]])
        yield label, report, row['metrics'], corpus[row['prompt']], dict(early=False, segments=1, beats=beats)
    for name in ('script-balanced-4d-b3', 'script-balanced-5-b3', 'script-lite-adaptive-b3'):
        folder = PHONE / name
        model = json.loads((folder / 'report.json').read_text())['model']
        preview = folder / 'preview.json'
        yield f'Coffee · {model}', preview, json.loads(preview.read_text()), COFFEE, dict(early=True, segments=1, beats=1)
    preview = PHONE / 'wrong-car-b4/preview.json'
    scripts = json.loads((ROOT / 'CaramelLab/LongScripts.json').read_text())
    script = next(row['text'] for row in scripts if row['title'] == 'Wrong car')
    beats = len(script.splitlines())
    yield 'Wrong car · Balanced-4D', preview, json.loads(preview.read_text()), script, dict(early=True, segments=beats, beats=beats)


def fmt(value):
    if isinstance(value, (tuple, list)):
        return '–'.join(dict.fromkeys(fmt(v) for v in value))
    return f'{value / 1000:.3f}'


def report(run):
    rows = []
    results = []
    for label, source, metrics, text, kwargs in archived():
        row = replay(run, metrics, text, **kwargs)
        results.append(row)
        link = f'[{label}](../{source.relative_to(ROOT)})'
        values = [link, f"{row['audio']:.2f}", *(fmt(row[k]) for k in ('raw', 'rawGap', 'start', 'adaptiveGap', 'full', 'required'))]
        rows.append('| ' + ' | '.join(values) + ' |')
    digest = hashlib.sha256((APP / 'AudioRing.c').read_bytes()).hexdigest()[:16]
    story = results[-1]
    uninterrupted = sum(row['adaptiveGap'][1] == 0 for row in results)
    return f"""# The Listening Bench · Offline playback replay

The table estimates when playback could start and how much silence the queue would insert using archived iPhone 15 Plus chunk arrivals. These are simulations in seconds. They do not measure a new app build or audible output on a phone. The first seven requests used Balanced-4D.

**Wrong car** could start after {fmt(story['start'])} seconds with adaptive buffering, compared with {fmt(story['full'])} seconds for full buffering. The adaptive simulation had no queue starvation on {uninterrupted} of {len(results)} traces across every tested layout. The two warm live traces both needed more than half a second of startup delay even with perfect knowledge of future arrivals.

| Archived trace | Audio | Immediate start | Immediate gaps | Adaptive start | Adaptive gaps | Full start | Earliest gap-free start |
|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

Full buffering starts at generation completion and has zero simulated gaps. The last column uses future knowledge of every chunk. It gives the earliest continuous start possible if all timing were known in advance. Adaptive playback only sees the chunks already delivered.

## How to read the estimates

- The clock starts at inference. A gate can release as soon as a whole chunk arrives. PCM drains continuously at 48 kHz. Gaps are the total inserted silence between chunks. Model loading, audio session setup, WAV finalization, render scheduling, device latency and leading silence are excluded. Actual callbacks consume audio in blocks, so measured gaps can differ.
- The replay runs the app's C startup policy. It estimates duration from 120 words per minute, explicit pauses and 320 ms per beat. It reserves extra audio for timing variation and rising generation costs. After starvation it waits for 960 ms of PCM or generation completion. All takes fit the 45-second queue.
- The historical quick suite used 320 ms blocks and an optional last 160 ms block. Its narration came from one decoder stream. The playback prior counts two sentences. Changing synthesis or segmentation could change the arrivals.
- Coffee uses one 160 ms opening followed by 320 ms blocks. The 2.40 s take has eight blocks. Wrong car has 114 blocks totaling 35.84 s, including four 160 ms blocks. The historical Studio mode fixes the opening at 160 ms. The ranges cover all {story['layouts']:,} placements of the three other short blocks. This conservative set can include unlikely beat boundaries. No durations were guessed from arrival gaps.
- Reproduce on macOS with `python3 Benchmarks/replay_startup.py`. The script compiles [AudioRing.c](../CaramelLab/App/AudioRing.c) in a temporary directory. Its SHA-256 prefix for this replay is `{digest}`.
"""


if __name__ == '__main__':
    with native() as native_run:
        REPORT.write_text(report(native_run))
    print(REPORT)
