"""Still Talking. An original keyboard, tuned percussion and double bass score.

All pitches, hits, room reflections and prop sounds are synthesized at 48 kHz.
The chart is fitted to the chosen performances. Time is always in seconds.
"""
from math import pi

import numpy as np
from scipy import signal

RATE = 48000
TAU = 2 * pi


def sec(t):
    return round(t * RATE)


def axis(d):
    return np.arange(sec(d)) / RATE


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


def db(d):
    return 10 ** (d / 20)


def filt(x, cutoff, kind="lowpass", order=2):
    return signal.sosfilt(signal.butter(order, cutoff, btype=kind, fs=RATE, output="sos"), x, axis=0)


def gate(t, attack=.002, release=.025):
    a = np.minimum(t / attack, 1) * np.minimum((t[-1] - t) / release, 1)
    return a * a * (3 - 2 * a)


class Stage:
    def __init__(self, seconds, seed):
        self.sound = np.zeros((sec(seconds), 2))
        self.rng = np.random.default_rng(seed)

    def noise(self, t, lo, hi):
        y = filt(self.rng.normal(size=len(t)), [lo, hi], "bandpass")
        return y / max(1e-6, y.std())

    def hit(self, time, x, level, pan=0):
        """Place one mono hit at a constant-power pan position."""
        pos = sec(time)
        a, b = max(0, -pos), min(len(x), len(self.sound) - pos)
        if a >= b:
            return
        v = np.pi * (1 + pan) / 4
        self.sound[pos + a:pos + b] += x[a:b, None] * (db(level) * np.array([np.cos(v), np.sin(v)]))

    def reeds(self, time, chord, length, level):
        # Slowly de-correlating, bowed partials with an upper-octave crescendo.
        t = axis(length)
        for j, n in enumerate(chord):
            for side in [-1, 1]:
                drift = self.rng.uniform(0, TAU)
                ph = TAU * hz(n + side * .049) * t
                ph += .09 * np.sin(TAU * 4.2 * t + drift) + drift
                partials = sum(np.sin(k * ph + .018 * k * k * t) / k ** 1.35 for k in range(1, 9))
                wav = partials * (.45 + .46 * (t / length) ** .6)
                wav += .026 * self.noise(t, 750, 3600)
                self.hit(time, wav * gate(t, .13 + .041 * j, .09), level, side * (.24 + .12 * j))

    def keys(self, time, note, length, level, pan=0, bright=.5):
        # An electric piano tine driven by a short, inharmonic hammer strike.
        t = axis(length)
        p = TAU * hz(note) * t
        strike = np.exp(-t * 22)
        pm = (bright * 3.1 * strike + .2 * np.exp(-3.1 * t)) * np.sin(2.006 * p)
        y = np.sin(p + pm) + .28 * np.sin(2.001 * p + pm) * np.exp(-4 * t)
        y += bright * .17 * np.sin(5.01 * p) * np.exp(-10 * t)
        y += self.noise(t, 450, 3100) * .022 * np.exp(-90 * t)
        y *= .94 + .06 * np.sin(2 * pi * 5.7 * t)
        self.hit(time, y * gate(t, .003, min(length * .33, .21)) * np.exp(-1.5 * t), level, pan)

    def mallet(self, time, note, length, level, pan=0, wood=False):
        t = axis(length)
        p = TAU * hz(note) * t
        parts = [(1, 1, 2.4), (4.012, .28, 14), (9.36, .05, 25)] if wood else [
            (1, 1, 1.9), (2.001, .31, 4.8), (3.982, .14, 9), (6.67, .09, 15), (8.06, .025, 24)]
        y = sum(np.sin(k * p) * a * np.exp(-t * d) for k, a, d in parts)
        y += self.noise(t, 700, 2700) * .064 * np.exp(-t * 108)
        self.hit(time, y * gate(t, .0015, .14), level, pan)

    def bass(self, time, note, length, level, slide=0):
        # A low string sharp at release, settling as it rings.
        t = axis(length)
        root = hz(note)
        ph = TAU * root * (t + .00097 * (1 - np.exp(-24 * t)))
        if slide:
            ph += TAU * root * (2 ** (slide / 12) - 1) * (1 - np.exp(-32 * t)) / 32
        y = sum(a * np.sin(k * ph * (1 + k * k * .000055)) * np.exp(-t * s)
                for k, a, s in [(1, 1, 2.5), (2, .69, 4.8), (3, .32, 6.2), (4, .21, 8.1), (6, .1, 15)])
        y += .088 * self.noise(t, 400, 1950) * np.exp(-42 * t)
        self.hit(time, np.tanh(1.3 * y) * gate(t, .003, .07), level, -.04)

    def kick(self, time, level):
        t = axis(.38)
        y = np.sin(TAU * (57 * t + 2.78 * (1 - np.exp(-47 * t))))
        y += .1 * self.noise(t, 900, 5500) * np.exp(-260 * t)
        self.hit(time, np.tanh(1.5 * y) * np.exp(-13 * t) * gate(t, .00065, .024), level)

    def hat(self, time, level, opened=False):
        t = axis(.31 if opened else .084)
        y = self.noise(t, 5300, 12100)
        y += sum(.135 * np.sin(TAU * f * t) for f in (5549, 7310, 9391, 10103, 11633))
        self.hit(time, y * np.exp(-(13 if opened else 58) * t) * gate(t, .001, .021), level, .32)

    def rim(self, time, level):
        t = axis(.205)
        y = sum(a * np.sin(TAU * f * t) * np.exp(-t * d)
                for a, f, d in ((.67, 303, 34), (.82, 491, 62), (.3, 874, 88), (.38, 1343, 60)))
        y += self.noise(t, 1300, 7600) * .61 * np.exp(-30 * t)
        self.hit(time, y * gate(t, .0008), level, -.14)

    def brush(self, time, length, level):
        t = axis(length)
        self.hit(time, self.noise(t, 2600, 8700) * gate(t, length * .87, length * .08), level, -.24)

    def room(self, level=-19, seconds=.52):
        # A short, dark stereo room. No pre-recorded impulses or samples.
        x = self.sound
        wet = np.zeros_like(x)
        t = axis(seconds)
        source = x.mean(axis=1)
        for ch in range(2):
            ir = self.rng.standard_normal(len(t)) * np.exp(-6.7 * t / seconds)
            ir = filt(ir, 5800 - ch * 710)
            ir[:sec(.024)] = 0
            ir /= np.linalg.norm(ir)
            for ms, gain in [(.017, .49), (.029, -.36), (.052, .22)]:
                ir[sec(ms + self.rng.uniform(-.003, .003))] += gain
            wet[:, ch] = signal.fftconvolve(source, ir)[:len(x)]
        return x + wet * db(level)


def groove(s, start, stop, bars, part):
    """Swing a D minor ninth vamp around the cut. The key change lands on proof."""
    chart = [
        (38, [53, 60, 64, 69]), (36, [55, 58, 62, 69]),
        (34, [53, 57, 60, 65]), (33, [55, 58, 61, 65]),
        (38, [53, 60, 64, 69]), (41, [57, 60, 65, 67]),
        (40, [55, 59, 62, 66]), (33, [55, 58, 61, 64]),
    ]
    beat = (stop - start) / (4 * bars)
    for bar in range(bars):
        index = (part + bar) % len(chart)
        root, chord = chart[index]
        top = start + bar * beat * 4
        accent = bar % 4 == 3
        # Stagger the pianist's left and right hands.
        for offset, duration, gain in [(0, 1.1, -16), (1.56, .52, -19), (3.55, .38, -18)]:
            if bar == bars - 1 and offset > 3:
                continue
            for k, p in enumerate(chord):
                s.keys(top + beat * offset + k * .009, p, beat * duration, gain - .6 * k, -.27 + .18 * k)
        line = [(0, 0, .78), (.58, 12, .33), (1.57, 7, .87), (2.65, 0, .53), (3.54, 12, .38)]
        if bar % 2:
            line = [(0, 0, 1.17), (1.55, 7, .71), (2.57, 12, .71), (3.19, 7, .49)]
        for pos, n, length in line:
            s.bass(top + pos * beat, root + n, length * beat, -7 if n == 0 else -10,
                   slide=-3 if pos == 0 and bar % 3 == 0 else 0)
        for x in [0, 1.56, 2.56]:
            s.kick(top + beat * x, -8 if x == 0 else -12)
        for x in [1, 3]:
            s.rim(top + beat * x + .012, -11 if x == 3 else -13)
        for n in range(8):
            offset = n // 2 + (n % 2) * .566
            if n == 7 and bar == bars - 1:
                continue
            s.hat(top + beat * offset + s.rng.uniform(-.006, .006),
                  -25 if n % 2 else -23, opened=n == 5 and bar % 2)
        if accent:
            s.brush(top + 3.53 * beat, .42 * beat, -33)
            s.rim(top + beat * 3.84, -20)
        if bar % 2 == 0:
            for off, step, pan in [(2.53, 0, -.32), (3.01, -5, .19), (3.57, -2, .1)]:
                s.mallet(top + off * beat, chord[-1] + step, .45 * beat, -21, pan, True)


def sting(s, at, end):
    """A rising fifth, a small fall, and an open major ninth to sign off."""
    z = min((end - at - .15) / 2, 1)
    for delta, n, pan, level in [(0, 62, -.18, -9), (.16, 69, .12, -9),
                                 (.30, 67, .18, -12), (.55, 76, .04, -9)]:
        s.mallet(at + delta * z, n, (1.42 - delta * .4) * z, level, pan)
    for delay, n, gain in [(0, 38, -10), (.55, 26, -8)]:
        s.bass(at + delay * z, n, .74 * z, gain)
    for k, n in enumerate([50, 57, 61, 64, 66, 69]):
        s.keys(at + (.528 + k * .013) * z, n, 1.23 * z, -14 - .5 * k, -.38 + .16 * k, .22)
    s.kick(at + .55 * z, -12)
    s.brush(at + .32 * z, .22 * z, -29)


def music(cut, edit):
    d, c = edit["duration"], edit["cues"]
    rows = {line["id"]: line for line in edit["lines"]}
    s = Stage(d, 1731)
    if cut == "launch":
        sw = c["switch"]
        s.reeds(.012, [38, 50, 57, 65, 76], sw + .1, -23)
        s.bass(.035, 26, min(sw, 1.75), -6, -3)
        s.kick(.03, -10)
        for at, n in zip([0, .18, .33, .61, .95, 1.56, 1.73, 1.98], [50, 57, 62, 65, 69, 69, 76, 81]):
            s.keys(.04 + at * sw / 2.55, n, .80, -15, -.36 + at * .32)
        s.brush(sw * .58, sw * .43, -28)
        # The power cut mutes the score. The voice continues cleanly.
        s.sound[sec(sw):] = 0
        s.sound[sec(sw) - 480:sec(sw)] *= np.linspace(1, 0, 480)[:, None]
        # A dry reaction before the rhythm section comes back.
        s.bass(rows["L04"]["end"] + .09, 38, .22, -8)
        s.mallet(rows["L04"]["end"] + .14, 62, .24, -15, .09, True)
        groove(s, c["reveal"], c["size"], 5, 0)
        groove(s, c["size"], rows["L14"]["start"] - .03, 4, 4)
        s.brush(c["title"] - .30, .29, -28)
        for delay, n in [(0, 62), (.15, 69), (.31, 76)]:
            s.mallet(c["title"] + delay, n, .85, -14, .15)
        for j, n in enumerate([53, 57, 60, 65]):
            s.keys(rows["L14"]["end"] + .11 + .035 * j, n, .56, -18, -.3 + .20*j)
        # Give the receipt printer and the final comeback their own silence.
        groove(s, c["memory"], c["printer"] - .05, 4, 2)
        s.brush(c["proof"] - .4, .405, -28)
        for delta, n in [(0, 62), (.28, 69), (.56, 67), (.88, 65), (1.44, 64), (1.76, 62)]:
            s.mallet(c["proof"] + delta, n, .48, -15, -.13, True)
    else:
        groove(s, .04, c["suggestion"] - .02, 3, 0)
        s.mallet(c["suggestion"], 69, .38, -14, .15, True)
        s.mallet(c["suggestion"] + .194, 62, .32, -15, -.05, True)
    sting(s, c["logo"], d)
    y = s.room(-16.5, .61)
    if cut == "launch":
        # Hard room cut is part of the cancellation gag.
        a = sec(c["switch"])
        y[a:a + 360] *= np.linspace(1, 0, 360)[:, None]
        y[a + 360:sec(rows["L04"]["end"])] = 0
    return y
