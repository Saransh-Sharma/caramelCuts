"""Content and signal diagnostics. All original PCM diagnostics precede resampling."""
from functools import lru_cache
import re
import unicodedata

import numpy as np
import pyloudnorm as pyln
from scipy import fft, signal
from rapidfuzz.distance import Levenshtein


@lru_cache(maxsize=1)
def _whisper_normalizer():
    from whisper.normalizers import EnglishTextNormalizer
    return EnglishTextNormalizer()


def tokens(text, normalized):
    # The second pass retains false starts and filler words otherwise hidden by normalization.
    text = re.sub(r"<p:[0-9]+>", " ", text)
    if normalized:
        return _whisper_normalizer()(text).split()
    text = unicodedata.normalize("NFKC", text).replace("’", "'").casefold()
    return re.findall(r"[\w]+(?:'[\w]+)*", text)


def text_metrics(reference, transcript):
    ref = tokens(reference, True)
    hyp = tokens(transcript, True)
    raw_ref, raw_hyp = tokens(reference, False), tokens(transcript, False)
    edits = Levenshtein.editops(ref, hyp)
    by_kind = {k: sum(op.tag == k for op in edits) for k in ("replace", "insert", "delete")}
    return {
        "n_words": len(ref), "n_edits": len(edits), "substitutions": by_kind["replace"],
        "deletions": by_kind["delete"], "insertions": by_kind["insert"],
        "wer_pct": 100 * len(edits) / len(ref) if ref else None,
        "verbatim_words": len(raw_ref), "verbatim_edits": Levenshtein.distance(raw_ref, raw_hyp),
        "verbatim_match": raw_hyp == raw_ref,
        "normalized_match": ref == hyp,
    }


def pitch_median_hz(x16):
    """Autocorrelation pitch diagnostic, excluding low energy and unvoiced frames."""
    if len(x16) < 640:
        return None
    frames = np.lib.stride_tricks.sliding_window_view(x16, 640)[::320].copy()
    frames -= frames.mean(axis=1, keepdims=True)
    frames = frames[np.mean(frames ** 2, axis=1) > 1.e-5]
    if not len(frames):
        return None
    power = np.abs(fft.rfft(frames, n=1280)) ** 2
    ac = fft.irfft(power, n=1280)
    # Local maxima in 70–400 Hz. The first strong peak limits octave errors.
    ac = ac[:, :232] / np.maximum(ac[:, :1], 1e-8)
    near = ac[:, 40:230]
    peaks = (near >= ac[:, 39:229]) & (near > ac[:, 41:231])
    peaks &= near >= np.maximum(.42, near.max(axis=1, keepdims=True) * .9)
    lag = peaks[peaks.any(axis=1)].argmax(axis=1) + 40
    return float(np.median(16000 / lag)) if len(lag) else None


def signal_metrics(x, x16, rate):
    duration = len(x) / rate
    abs_x = np.abs(x)
    f, p = signal.welch(x, fs=rate, nperseg=min(2048, len(x)), scaling="density")
    band = float(10 * np.log10(max(1e-15, float(p[f >= 8000].sum()) / max(1e-15, float(p.sum())))))
    frame = rate // 100
    rms = np.sqrt(np.mean(x[:len(x)//frame*frame].reshape(-1, frame) ** 2, axis=1))
    active = np.flatnonzero(rms > max(10**(-55/20), .0125 * rms.max()))
    gaps = (np.diff(active) - 1) * 10
    gaps = gaps[gaps >= 100]
    # A large boundary difference is a review flag, not a claim that speech contains a click.
    jumps = np.abs(np.diff(x))
    boundaries = jumps[int(rate * .320) - 1::int(rate * .320)]
    loudness = pyln.Meter(rate).integrated_loudness(x.astype(np.float64)) if duration >= .4 else None
    return {
        "pcm_s": duration,
        "peak_dbfs": float(20 * np.log10(max(1e-12, float(abs_x.max())))),
        "clip_fraction": float(np.mean(abs_x >= .9999)),
        "lufs": float(loudness) if loudness is not None and np.isfinite(loudness) else None,
        "onset_ms": int(10 * active[0]) if len(active) else None,
        "pause_count": len(gaps), "max_pause_ms": int(gaps.max(initial=0)),
        "high_band_db": band, "pitch_hz": pitch_median_hz(x16),
        "boundary_max_jump": float(boundaries.max(initial=0)),
        "boundary_to_p999": float(boundaries.max(initial=0) / max(.00001, np.quantile(jumps, .999))),
    }
