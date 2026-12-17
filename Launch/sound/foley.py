"""Original, procedural prop sounds for the two desktop sets."""
import numpy as np

from score import Stage, RATE, TAU, axis, db, gate, sec


def lever(s, at, gain, pan=0, pitch=1.0):
    """One spring snap, a deeper switch body impact and a short contact bounce."""
    for dt, f, weight, sign in [(-.038, 680, -12, 1), (0, 295, 0, -1), (.011, 489, -7, 1), (.025, 732, -14, -1)]:
        t = axis(.115)
        n = s.noise(t, 1280, 8600) * np.exp(-260 * t)
        ring = sum(amp * np.sin(TAU * pitch * f * k * t) * np.exp(-t * decay)
                   for k, amp, decay in [(1, 1, 65), (1.89, .66, 105), (3.66, .38, 114), (7.2, .32, 140)])
        s.hit(at + dt, (ring + n * .9) * gate(t, .00028) * sign, gain + weight, pan)
    t = axis(.16)
    s.hit(at, np.sin(TAU * (92*t + 1.3 * (1-np.exp(-70*t)))) * np.exp(-36*t) * gate(t, .001), gain + 1, pan)


def zoom(s, at, length, gain, pan=0, up=True):
    """The pivot and shadow pass the camera, with a subtle stereo air path."""
    t = axis(length)
    u = t / length if up else 1 - t / length
    for side in [-1, 1]:
        wave = s.noise(t, 82, 287) + (.05 + u ** 3 * .6) * s.noise(t, 520, 1670)
        wave *= (.1 + u ** 1.4) * np.exp(-10*(u-.73)**2) * gate(t, length*.18, length*.14)
        s.hit(at - length * (.84 if up else .16) + side * .0161, wave, gain, pan + side*.31)


def hinge(s, at, gain, pan, pitch=1):
    t = axis(.26)
    squeak = 610 * pitch * (1 + .34 * np.sin(11*t) - 1.45*t) * (1 + .013*np.sin(311*t))
    p = TAU * np.cumsum(squeak) / RATE
    env = gate(t, .058, .12) * (.86 + .14*np.sin(81*t))
    x = .67*np.sin(p) + .19*np.sin(2.026*p) + .21*s.noise(t, 580, 2800)
    s.hit(at, x*env, gain, pan)
    lever(s, at + .218, gain + 2, pan, .75)


def paper(s, at, length, gain, pan=0, tearing=False):
    t = axis(length)
    x = s.noise(t, 490, 4900) * .68 + s.noise(t, 5400, 10400) * .27
    rip = np.zeros_like(t)
    time = 0
    while time < length:
        speed = .005 if tearing else .018
        a = sec(time)
        z = axis(s.rng.uniform(.003, speed*1.6))
        count = min(len(z), len(t) - a)
        rip[a:a+count] += (s.rng.uniform(.21, 1.15)*np.exp(-z/speed*2.45))[:count]
        time += s.rng.uniform(speed*.33, speed*1.3)
    s.hit(at, x*(.16+rip)*gate(t, length*.08, length*.31), gain, pan)


def printer(s, at, length, gain):
    """Split the slip into two passes. The feed motor slows at the paper edge."""
    lever(s, at+.005, gain-1, .14, .81)
    for k, (offset, duration) in enumerate([(.045, .34), (.468, .488)]):
        t = axis(length*duration)
        ramp = gate(t, .035, .071)
        speed = (82 + 32*k + 4*np.cos(12*t)) * (.64 + .36*ramp) + 3.5 * np.sin(16*t)
        phase = TAU*np.cumsum(speed)/RATE
        whine = np.sin(phase * 4.02) + .46*np.sin(phase * 7) + .18*np.sin(phase * 11.016)
        chatter = (np.maximum(0, np.cos(phase)) ** 6) * s.noise(t, 420, 3400)
        rumble = .4*s.noise(t, 140, 480)
        y = (.27*whine + chatter + rumble)*ramp
        start = at + offset * length
        s.hit(start, y, gain-4, .17)
        paper(s, start, length*duration, gain - 2, -.12)
        lever(s, start + length*duration - .012, gain-7, .08, 1.16)
    paper(s, at + .92*length, .19, gain-1, .16)


def teardown(s, at):
    paper(s, at-.16, .22, -7, -.15, True)
    lever(s, at, -10, -.14, 1.14)
    paper(s, at+.053, .18, -13, .27)


def alert(s, at, pitch, gain, pan):
    """Two struck porcelain partials, with a muted relay tick behind the button."""
    s.mallet(at, pitch, .41, gain, pan)
    s.mallet(at+.037, pitch+7, .37, gain-3.5, pan)
    lever(s, at, gain-9, pan, 1.28)


def props(cut, edit):
    rows = {r["id"]:r for r in edit["lines"]}
    c = edit["cues"]
    s = Stage(edit["duration"], 691)
    if cut == "launch":
        # Track the top of the mechanical switch and the ringing casing separately.
        x = c["switch"]
        zoom(s, x-.057, .28, -19, .20)
        lever(s, x, -3, .21)
        t = axis(.27)
        y = np.sin(TAU * (73*t + 33*(1-np.exp(-10*t)))) * gate(t, .008, .19)
        s.hit(x+.009, y, -15, -.23)
        hinge(s, rows["L04"]["end"] + .13, -17, -.16)
        zoom(s, c["reveal"], .43, -15, -.1)
        zoom(s, c["title"], .39, -15)
        lever(s, c["size"], -10, -.21, .71)
        zoom(s, c["compress"], .33, -15, .13)
        lever(s, c["compress"]+.01, -7, .05, .79)
        lever(s, c["comparison"], -13, .28, 1.26)
        hinge(s, rows["L14"]["end"] + .21, -19, -.19, .79)
        zoom(s, c["memory"], .39, -16, .11)
        # Soft keyboard and tally marks coincide with the benchmark push-in.
        for j, delay in enumerate([0, .095, .21, .29, .51, .68, .74, .88]):
            lever(s, c["chart"] + delay, -22 + (j % 3), -.24 + j*.057, .9 + s.rng.uniform(-.2,.24))
        for j in range(3):
            s.mallet(c["proof"] + j*.19, [69, 74, 76][j], .25, -17, -.22+j*.22, True)
        zoom(s, c["invoice"], .38, -21, -.08, False)
        printer(s, c["printer"], min(1.07, rows["L18"]["start"]-c["printer"]-.03), -6)
        paper(s, c["receipt"], .25, -13, .10)
        # Leave the question, answer, and pause completely dry.
        teardown(s, c["tear"])
    else:
        lever(s, .045, -14, -.18)
        hinge(s, rows["T02"]["start"] - .18, -22, .14, 1.08)
        zoom(s, c["suggestion"], .22, -22, .10)
        a, b = c["notifications"], c["reaction"]
        for delay, note, level, pan in [(0, 76, -10, -.32), (.258, 76, -11, .19), (.47, 81, -12, -.08)]:
            alert(s, a + delay, note, level, pan)
        for i in range(11):
            u = i/11
            dt = (b-c["printer"]-.25)*(1-(1-u)**1.45)
            s.mallet(c["printer"]+dt, [74, 77, 81, 84, 86][i%5], .21, -17-i*.45, (-1)**i * .47)
        printer(s, c["printer"], b - c["printer"] - .21, -6)
        teardown(s, b - .04)
    zoom(s, c["logo"]+.07, .34, -18)
    return s.room(-18, .29)
