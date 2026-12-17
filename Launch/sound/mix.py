#!/usr/bin/env python3
"""Rebuild the stereo films and audition-only dialogue from the approved voices."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pyloudnorm as pyln
import soundfile as sf
from scipy import ndimage, signal

from edit import CUTS
from foley import props
from score import RATE, Stage, db, filt, music, sec

HERE = Path(__file__).resolve().parent
VOICES = HERE.parent / "voices"
METER = pyln.Meter(RATE, block_size=.4)
FPS = 30


def loudness(audio):
    # A few isolated replies are shorter than a loudness gate.
    if len(audio) < sec(.4):
        audio = np.pad(audio, [(0, sec(.4) - len(audio))] + [(0, 0)] * (audio.ndim - 1))
    return METER.integrated_loudness(audio)


def level(audio, target):
    return audio * db(target - loudness(audio))


def measure(audio):
    """Return integrated LUFS and an oversampled intersample peak in dBTP."""
    pk = 0
    step = 8 * RATE
    for i in range(0, len(audio), step):
        a, b = max(0, i - 32), min(len(audio), i + step + 32)
        over = signal.resample_poly(audio[a:b], 4, 1, axis=0, window=("kaiser", 8.0))
        pk = max(pk, float(abs(over).max()))
    return loudness(audio), 20*np.log10(pk)


def limit(audio):
    # Linked stereo gain. Retain transients, with 4 ms of anticipation and
    # 46 ms of recovery. Use a smooth, noncausal envelope for an offline edit.
    a = abs(audio).max(axis=1)
    block = 48
    n = int(np.ceil(len(a)/block))
    frame_peak = np.pad(a, (0, n*block - len(a))).reshape(-1, block).max(axis=1)
    local = ndimage.maximum_filter1d(frame_peak, 13, origin=1, mode="nearest")
    reduction = np.maximum(0, 20*np.log10(np.maximum(local, .00001)) + 1.85)
    reduction = np.maximum.reduce([np.roll(reduction, i) * np.exp(-i/46) for i in range(0, 104, 3)])
    smooth = ndimage.gaussian_filter1d(reduction, 1.18)
    gain = db(-np.interp(np.arange(len(a))/block, np.arange(n)+.5, smooth))
    return audio * gain[:, None]


def master(audio):
    output = level(audio, -16.0)
    for _ in range(2):
        output = level(limit(output), -16.0)
    _, pk = measure(output)
    if pk > -1.5:
        output *= db(-1.52 - pk)
    return output


def peaks(audio):
    # Peak and power blend reduces flicker. Each cell describes its own 1/30 s
    # of the selected, unmixed take, aligned to that clip's first actual sample.
    frames = RATE // FPS
    padded = np.pad(audio, (0, -len(audio) % frames)).reshape(-1, frames)
    activity = .44 * np.max(abs(padded), axis=1) + .56 * np.sqrt(np.mean(padded**2, axis=1))
    return np.round(np.sqrt(activity / max(1e-9, max(activity))), 3).tolist()


def clock(seconds, sep):
    ms = int(round(seconds * 1000))
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}{sep}{ms%1000:03}"


def captions(edit, vtt=False):
    entries = ["WEBVTT"] if vtt else []
    sep = "." if vtt else ","
    index = 1
    for n, line in enumerate(edit["lines"]):
        following = edit["lines"][n+1]["start"] if n+1 < len(edit["lines"]) else edit["cues"]["logo"]
        for p in line["phrases"]:
            a, b = p["start"], p["end"]
            if b == line["end"]:
                b = max(b, min(b + .12, following - .025))
            text = p["text"]
            prefix = f'<v {line["speaker"]}>' if vtt else line["speaker"] + ": "
            suffix = "</v>" if vtt else ""
            label = "" if vtt else f"{index}\n"
            entries.append(f"{label}{clock(a, sep)} --> {clock(b, sep)}\n{prefix}{text}{suffix}")
            index += 1
    return "\n\n".join(entries) + "\n"


def script(cut, voice_dir=VOICES):
    spec = CUTS[cut]
    raw = json.loads((voice_dir / "dialogue.json").read_text())
    ordered = [r for r in raw if r[0].startswith(cut[0].upper())]
    out = np.zeros((sec(spec["duration"]), 2))
    lines = []
    previous = 0
    for (key, speaker, _, text), at in zip(ordered, spec["starts"], strict=True):
        audio, rate = sf.read(voice_dir / "clips" / f"{key}.flac")
        assert rate == RATE and audio.ndim == 1 and np.isfinite(audio).all()
        assert 0 < np.abs(audio).max() < 1
        a = sec(at)
        b = a + len(audio)
        assert a >= previous and b <= len(out), (key, a/RATE, b/RATE, previous/RATE)
        previous = b
        # Mild equal-power stage position. Preserve the two voices in mono.
        pan = -.058 if speaker == "Bit" else .058
        angle = (1+pan)*np.pi/4
        clip = level(audio, -18.2)
        samples = sec(.0025)
        edge = np.sin(np.linspace(0, np.pi/2, samples))**2
        clip[:samples] *= edge
        clip[-samples:] *= edge[::-1]
        out[a:b] = clip[:, None] * np.array([np.cos(angle), np.sin(angle)])
        # Break longer lines on phrase boundaries at the recorded syllables.
        cuts = spec["breaks"].get(key, [])
        words = text.split()
        segments = [(0, 0)] + cuts + [(len(words), len(audio)/RATE)]
        phrases = []
        for (u, t), (v, z) in zip(segments, segments[1:]):
            assert 0 <= u < v <= len(words) and 0 <= t < z <= len(audio)/RATE
            phrases.append(dict(start=round(a/RATE+t, 5), end=round(a/RATE+z, 5), text=" ".join(words[u:v])))
        lines.append(dict(id=key, speaker=speaker, text=text, start=round(a/RATE, 5),
                          end=round(b/RATE, 5), peaks=peaks(audio), phrases=phrases))
    assert lines[-1]["end"] <= spec["cues"]["logo"]
    return dict(duration=spec["duration"], lines=lines, cues=spec["cues"]), out


def duck(voices):
    # A 45 ms look-ahead and unhurried release prevent music from surging
    # between consonants. Do not key the score from a synthetic click track.
    n = RATE // 100
    env = np.sqrt(np.mean(voices.reshape(-1, n, 2)**2, axis=(1, 2)))
    busy = np.clip(env / db(-32), 0, 1)
    busy = ndimage.maximum_filter1d(busy, 25, origin=6, mode="constant")
    return np.interp(np.arange(len(voices))/n, np.arange(len(busy)), ndimage.gaussian_filter1d(busy, 4))


def print_mix(cut, output=HERE, voice_dir=VOICES, stems=False):
    edit, dry = script(cut, voice_dir)
    base = output / cut
    base.with_suffix(".json").write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n")
    for fmt in ("srt", "vtt"):
        base.with_suffix("."+fmt).write_text(captions(edit, fmt == "vtt"))
    score = music(cut, edit)
    fx = props(cut, edit)
    key = duck(dry)[:, None]
    # Leave space around the one-to-four-kilohertz speech band and the
    # actual hesitation and laugh. The cue chart also has intentional rests.
    score -= filt(score, [910, 4100], "bandpass") * .36
    score = level(score, -23.5) * db(-8.4 * key)
    fx = level(fx, -23.5 if cut == "launch" else -22.4) * db(-4.5 * key)
    room = Stage(edit["duration"], 391)
    room.sound = dry
    voice = room.room(-27, .305)
    for x in [score, fx]:
        x[:sec(.01)] *= np.linspace(0,1,sec(.01))[:,None]
        x[-sec(.125):] *= np.linspace(1,0,sec(.125))[:,None]
    mix = master(voice + score + fx)
    dry_master = master(dry)
    tracks = {"": mix, "-dialogue": dry_master}
    if stems:
        tracks.update({"-music": score, "-foley": fx})
    for key, x in tracks.items():
        file = output / f"{cut}{key}.flac"
        assert np.isfinite(x).all() and np.max(np.abs(x)) < 1, file
        sf.write(file, x, RATE, subtype="PCM_24")
        mastered, rate = sf.read(file)
        lufs, pk = measure(mastered)
        print(file.name, f"{len(x)/rate:.2f} s   {lufs:.2f} LUFS   {pk:.2f} dBTP", flush=True)
        if key in ("", "-dialogue"):
            assert abs(lufs + 16) < .4 and pk <= -1.35, (file, lufs, pk)
    return edit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cut", choices=CUTS)
    parser.add_argument("--check", action="store_true", help="Recreate in isolation, compare PCM and cue sheets")
    parser.add_argument("--stems", action="store_true", help="Also export the ducked score and Foley to the local build directory")
    args = parser.parse_args()
    local = HERE.parents[1] / "Build" / "Launch" / "Stems"
    for name in ([args.cut] if args.cut else CUTS):
        if args.check or args.stems:
            with TemporaryDirectory() as folder:
                print_mix(name, Path(folder), stems=args.stems)
                for file in Path(folder).iterdir():
                    if file.stem.endswith(("-music", "-foley")):
                        local.mkdir(parents=True, exist_ok=True)
                        (local / file.name).write_bytes(file.read_bytes())
                        if args.check:
                            a, rate = sf.read(HERE / "stems" / file.name)
                            b, _ = sf.read(file)
                            assert rate == RATE and a.shape == b.shape and np.max(abs(a-b)) < 2.e-6, file
                    elif args.check:
                        reference = HERE / file.name
                        if file.suffix == ".flac":
                            a, rate = sf.read(reference)
                            b, _ = sf.read(file)
                            assert rate == RATE and a.shape == b.shape and np.max(abs(a-b)) < 2.e-6, file
                        else:
                            assert reference.read_bytes() == file.read_bytes(), file
        else:
            print_mix(name)


if __name__ == "__main__":
    main()
