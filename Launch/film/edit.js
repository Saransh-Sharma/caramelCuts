function launch() {
  if (t < 1.32) single("bit", 0, 0, 1.04);
  else if (t < 3.52) cancelInsert();
  else if (t < 4.69) duo(0, -0.39, "button");
  else if (t < 5.59) {
    responseShot("breath", R.L02.start, "Done.");
    return false;
  } else if (t < 7.57) single("bit", 5.59, 0, 0.92, -0.14 * bop(t - 6.43));
  else if (t < 9.83) duo(0, -0.42 + 0.29 * out(7.6, 9.69), "button");
  else if (t < C.reveal) {
    responseShot("breath", R.L04.start, "We’ve all been\nwondering that.");
    return false;
  } else if (t < 13.32) bayWide();
  else if (t < 17.94) localReveal();
  else if (t < 19.7)
    single(
      "bit",
      17.94,
      0,
      1.09,
      0.16 * bop(t - 18.05) + 0.12 * bop(t - 18.42),
    );
  else if (t < 21.49) duo(0, -0.11);
  else if (t < C.title) single("breath", 21.5, 0, 0.95);
  else if (t < C.size) titleCard(C.title);
  else if (t < 29.25) storage();
  else if (t < 31.15) single("bit", 29.27, 0, 0.87);
  else if (t < C.memory) {
    responseShot("breath", R.L14.start, "Yours was a\nrounding error.");
    return false;
  } else if (t < C.invoice) bench();
  else if (t < C.printer) duo(0, -0.12, "print");
  else if (t < R.L18.end + 0.08) receiptShot();
  else if (t < 46.09) {
    responseShot("breath", R.L19.start, "My invoice.");
    return false;
  } else if (t < 47.19) single("bit", 46.09, 0, 1.06);
  else if (t < 48.51) {
    responseShot("breath", R.L21.start, "Listening\nto you.");
    return false;
  } else if (t < 50.27) duo(0, -0.2, "print");
  else if (t < C.logo) receiptShot();
  else titleCard(C.logo, true);
  return true;
}
function teaser() {
  if (t < 2.37) dial();
  else if (t < C.suggestion) single("breath", 2.37, 0, 0.97);
  else if (t < 6.21) {
    responseShot("bit", R.T03.start, "Looks great!");
    return false;
  } else if (t < C.notifications) {
    responseShot("bit", 6.21, "Just one tiny\nsuggestion…");
    return false;
  } else if (t < C.reaction) receiptShot();
  else if (t < 11.09)
    single(
      "breath",
      C.reaction,
      0,
      1,
      0.14 * bop(t - 9.8) + 0.17 * bop(t - 10.26),
    );
  else if (t < C.logo) duo(0, 0.2 - 0.2 * anim(11.2, 12.5));
  else titleCard(C.logo, true);
  return true;
}
function draw(sec) {
  t = clamp(sec, 0, ED.duration);
  g.save();
  g.setTransform(2, 0, 0, 2, 0, 0);
  g.imageSmoothingQuality = "high";
  rect(0, 0, W, H, dark);
  if (T ? teaser() : launch()) captions();
  if (!T) {
    shutter(C.memory, sage);
    shutter(C.invoice, orange);
  }
  g.restore();
}
// A property setter also runs when a frame is sought with callbacks suppressed.
const playhead = {};
let current = 0,
  ready = false;
Object.defineProperty(playhead, "seconds", {
  get() {
    return current;
  },
  set(v) {
    current = +v;
    if (ready) draw(current);
  },
});
const tl = gsap.timeline({ paused: true });
tl.to(
  playhead,
  { seconds: ED.duration, duration: ED.duration, ease: "none" },
  0,
);
window.__timelines = window.__timelines || {};
window.__timelines.root = tl;
window.stillReady = Promise.all([assets, typeready]).then(() => {
  ready = true;
  draw(current);
  // Force completion of the first paint before any capture worker seeks.
  g.getImageData(0, 0, 1, 1);
  return true;
});
// Images decoded in JS are not DOM media. Include them and the local fonts in
// HyperFrames' readiness barrier, even when several workers open at once.
window.__hf ??= {};
window.__hf.buildReady ??= {};
window.__hf.buildReady.studio = window.stillReady;
