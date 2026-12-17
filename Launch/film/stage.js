// HyperFrames supplies the clock. Every pose, cursor and meter is a pure function of it.
"use strict";
const { cut, vertical: V, files, timeline: ED, facts: F, draft } = window.FILM;
const cv = document.getElementById("screen"),
  g = cv.getContext("2d", { alpha: false });
const W = cv.width / 2,
  H = cv.height / 2,
  X = W / 2,
  Y = H / 2;
const paper = "#fff5df",
  ink = "#25160f",
  orange = "#ffae67",
  copper = "#c6551b",
  sage = "#b5e1c4",
  green = "#174c3c",
  dark = "#170f0d";
const R = Object.fromEntries(ED.lines.map((l) => [l.id, l])),
  C = ED.cues;
const T = cut === "teaser";
let t = 0;
const im = {};
const clamp = (x, min = 0, max = 1) => Math.max(min, Math.min(max, x)),
  lerp = (a, b, x) => a + (b - a) * x;
const smooth = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x)),
  ease = (x) => 1 - (1 - clamp(x)) ** 4,
  progress = (a, b) => clamp((t - a) / (b - a));
const anim = (a, b) => smooth(progress(a, b)),
  out = (a, b) => ease(progress(a, b));
const bop = (x) => (x <= 0 ? 0 : Math.exp(-x * 6) * Math.sin(x * 22));
const prev = (x, fn) => {
  g.save();
  g.globalAlpha *= clamp(x);
  fn();
  g.restore();
};
function at(x, y, scale, rot, fn) {
  g.save();
  g.translate(x, y);
  g.rotate(rot);
  g.scale(scale, scale);
  fn();
  g.restore();
}
function rect(x, y, w, h, color, r = 0) {
  g.fillStyle = color;
  g.beginPath();
  if (r > 0) g.roundRect(x, y, w, h, r);
  else g.rect(x, y, w, h);
  g.fill();
}
function line(x, y, x2, y2, col, width = 1) {
  g.strokeStyle = col;
  g.lineWidth = width;
  g.beginPath();
  g.moveTo(x, y);
  g.lineTo(x2, y2);
  g.stroke();
}
function ellipse(x, y, rx, ry, c) {
  g.fillStyle = c;
  g.beginPath();
  g.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  g.fill();
}
function gradient(x, y, x2, y2, ...colors) {
  let z = g.createLinearGradient(x, y, x2, y2);
  colors.forEach((c, i) => z.addColorStop(i / (colors.length - 1), c));
  return z;
}
function halo(x, y, r, col, ry = r) {
  at(x, y, 1, 0, () => {
    g.scale(1, ry / r);
    const z = g.createRadialGradient(0, 0, 0, 0, 0, r);
    z.addColorStop(0, col);
    z.addColorStop(1, col.slice(0, 7) + "00");
    rect(-r, -r, 2 * r, 2 * r, z);
  });
}
function font(n, f = "Geist", weight = 520) {
  g.font =
    (f === "Italic" ? "italic 400 " : f === "Display" ? "400 " : weight + " ") +
    n +
    "px " +
    (f === "Italic" ? "Display" : f);
}
function label(
  txt,
  x,
  y,
  n,
  c = ink,
  f = "Geist",
  align = "center",
  weight = 520,
  spacing = 0,
  max = Infinity,
) {
  g.save();
  g.textAlign = align;
  g.textBaseline = "middle";
  g.fillStyle = c;
  g.letterSpacing = spacing + "px";
  font(n, f, weight);
  if (Number.isFinite(max) && g.measureText(txt).width > max) {
    font((n * max) / g.measureText(txt).width, f, weight);
  }
  g.fillText(txt, x, y);
  g.restore();
}
function mono(s, x, y, n, c = ink, align = "center", max = Infinity) {
  label(s, x, y, n, c, "Mono", align, 580, n * 0.075, max);
}
function asset(key, x, y, w, h) {
  const a = im[key];
  if (a) g.drawImage(a, x, y, w, h || (w * a.naturalHeight) / a.naturalWidth);
}
function shade(x, y, w, h, r = 0) {
  halo(x, y, w, "#070302da", h);
  halo(x, y, w * 0.68, "#090400ed", h * 0.62);
}
function active(time = t) {
  return ED.lines.find((l) => time >= l.start && time <= l.end);
}
function level(who, time = t) {
  const l = active(time);
  if (!l || l.speaker !== who) return 0;
  const p = l.peaks,
    i = Math.round((time - l.start) * 30);
  if (!p.length) return draft ? 0.45 + 0.21 * Math.sin(time * 27) : 0;
  return (
    (p[i - 2] || 0) * 0.12 +
    (p[i - 1] || 0) * 0.25 +
    (p[i] || 0) * 0.42 +
    (p[i + 1] || 0) * 0.21
  );
}
function waveform(x, y, w, h, who, col, count = 70) {
  const play = active() || ED.lines.findLast((a) => a.start < t) || ED.lines[0];
  for (let i = 0; i < count; i++) {
    const a = who
      ? level(who, t - (count - i) * 0.016)
      : play.peaks[Math.floor((i / count) * play.peaks.length)] || 0;
    const hp = Math.max(3.5, a * h);
    let step = w / count;
    rect(
      x + i * step,
      y - hp / 2,
      step * 0.57,
      hp,
      col,
      Math.min(3, step * 0.3),
    );
  }
}
function makeStill(width, height, fn) {
  const a = document.createElement("canvas");
  a.width = width;
  a.height = height;
  fn(a.getContext("2d"));
  return a;
}
const assets = Promise.all(
  Object.entries(files).map(async ([k, path]) => {
    if (!path) return;
    const a = new Image();
    a.src = path;
    await a.decode();
    im[k] = a;
  }),
);
const typeready = Promise.all(
  [
    "400 68px Display",
    "italic 400 68px Display",
    "600 50px Geist",
    "500 22px Mono",
  ].map((f) => document.fonts.load(f)),
);
function activeLine() {
  return ED.lines.find((l) => t >= l.start - 0.033 && t < l.end + 0.085);
}
function captions() {
  const l = activeLine();
  if (!l) return;
  const p =
    l.phrases?.find((a) => t >= a.start - 0.005 && t < a.end) ||
    ((l.phrases || []).length
      ? t < l.start
        ? l.phrases[0]
        : l.phrases.at(-1)
      : l);
  const txt = p.text.replaceAll("'", "’").replaceAll("...", "…");
  const w = V ? 868 : 1470,
    n = V ? 56 : 48;
  font(n, "Geist", 600);
  const words = txt.split(" ");
  let a = [],
    s = "";
  for (const word of words) {
    if (s && g.measureText(s + " " + word).width > w) {
      a.push(s);
      s = word;
    } else {
      s += (s ? " " : "") + word;
    }
  }
  if (s) a.push(s);
  if (a.length === 2 && a[1].length < a[0].length * 0.52) {
    const b = a[0].split(" ");
    while (b.length > 1 && a[1].length + 4 < b.join(" ").length) {
      a[1] = b.pop() + " " + a[1];
    }
    a[0] = b.join(" ");
  }
  const isBit = l.speaker === "Bit",
    c = isBit ? "#ffcb96" : "#d3f3dc";
  let base = V ? H - 360 : H - 100,
    xp = V ? X - 19 : X;
  const height = n * 1.19;
  const opacity =
    clamp((t - l.start + 0.05) / 0.065) * clamp((l.end + 0.085 - t) / 0.095);
  prev(opacity, () => {
    const yy = base - (a.length - 1) * height;
    const lite =
      !T && ((t >= C.size && t < 29.25) || (t >= C.memory && t < C.invoice));
    const fill = gradient(
      0,
      yy - 172,
      0,
      base + 75,
      "#10070200",
      lite ? "#100702b6" : "#1007027a",
      lite ? "#100702f8" : "#100702d6",
    );
    rect(0, yy - 172, W, H - (yy - 172), fill);
    a.forEach((s, i) => {
      g.shadowColor = "#0f0605ed";
      g.shadowBlur = 12;
      g.shadowOffsetY = 4;
      label(
        s,
        xp,
        yy + i * height + 7 * (1 - opacity),
        n,
        c,
        "Geist",
        "center",
        610,
        -0.85,
        w + 4,
      );
    });
  });
}
function shutter(start, color = orange) {
  const d = (t - start) / 0.28;
  if (d < -0.5 || d > 0.5) return;
  const k = smooth(d + 0.5);
  at(-W * 0.9 + k * W * 2.8, Y, 1, -0.13, () => {
    rect(-W * 0.68, -H, W * 1.36, H * 2, color);
    rect(-W * 0.64, -H, W * 0.047, H * 2, ink);
  });
}
function finishLens() {
  const grad = g.createRadialGradient(
    X,
    Y,
    H * 0.2,
    X,
    Y,
    Math.hypot(X, Y) * 1.05,
  );
  grad.addColorStop(0, "#0a030000");
  grad.addColorStop(0.65, "#0a030010");
  grad.addColorStop(1, "#05010093");
  rect(0, 0, W, H, grad);
}
function symbol(x, y, w, reverse = false) {
  asset(
    reverse ? "mintmark" : "mark",
    x - w / 2,
    y - w * 0.31055,
    w,
    w * 0.6211,
  );
}
