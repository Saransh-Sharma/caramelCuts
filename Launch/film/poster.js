// A still sitting with the two performers, separate from the timed edit.
function coverArt() {
  t = T ? 7.3 : 12.67;
  g.save();
  g.setTransform(2, 0, 0, 2, 0, 0);
  g.imageSmoothingQuality = "high";
  rect(0, 0, W, H, dark);
  room(0, 1.085, false);
  const dy = V ? 1624 : 926;
  if (V) {
    halo(X, 495, 990, "#080601e6", 760);
    mic("bit", X - 249, dy, 932, 0.075);
    mic("breath", X + 246, dy - 11, 920, -0.073);
  } else if (T) {
    halo(625, 431, 957, "#0b0403ff", 718);
    mic("bit", 1474, 968, 1030, 0.067);
  } else {
    halo(X, 437, 814, "#0e0703ef", 748);
    mic("bit", 325, dy, 931, 0.091);
    mic("breath", W - 321, dy - 9, 928, -0.086);
  }
  const x = V ? X : T ? 623 : X;
  const w = V ? 440 : T ? 390 : 347;
  asset("lightword", x - w / 2, V ? 159 : 115, w, (w * 304) / 1600);
  const y = V ? 427 : 365;
  const title = T ? ["One tiny", "suggestion."] : ["Still", "talking."];
  const n = V ? (T ? 193 : 234) : T ? 212 : 229;
  label(
    title[0],
    x,
    y,
    n,
    paper,
    "Display",
    "center",
    400,
    -4,
    V ? 959 : T ? 1015 : 792,
  );
  label(
    title[1],
    x,
    y + n * 0.89,
    n,
    T ? sage : orange,
    "Italic",
    "center",
    400,
    -4,
    V ? 957 : T ? 1065 : 805,
  );
  const voice = V ? 1767 : 893;
  const wh = V ? 240 : 188;
  waveform(
    x - wh / 2,
    V ? y + n * 0.89 + 147 : 768,
    wh,
    58,
    null,
    T ? sage : orange,
    32,
  );
  mono(
    "CARAMEL CUTS    /    " + (T ? "15 SEC" : "55 SEC"),
    x,
    voice,
    V ? 34 : 26,
    paper,
  );
  finishLens();
  g.restore();
}
coverArt();
