// The camera and the rear wall move independently of the microphones.
function room(cam = 0, zoom = 1, lit = true) {
  const horizon = V ? 1245 : 736;
  const w = Math.max(W * 1.23, horizon * 2.55) * zoom;
  const x = X - w * 0.5 - cam * w * 0.116;
  asset("booth", x, -horizon * (zoom - 0.95), w, horizon * (zoom + 0.01));
  asset("desk", x, horizon, w, H - horizon + 5);
  halo(X + cam * X * 0.8, horizon + 6, W * 0.47, "#ffa96032", 75);
  if (lit) {
    // Soft focus studio tally light.
    at(X - cam * w * 0.13, V ? 380 : 190, V ? 1.03 : 1, 0, () => {
      halo(0, 0, 310, "#d4421e50", 178);
      rect(-146, -47, 292, 95, "#0f09099c", 19);
      rect(-138, -40, 276, 80, "#601b1499", 15);
      g.shadowColor = "#ff321a";
      g.shadowBlur = 33;
      mono("ON AIR", 0, 2, 46, "#ff9264");
    });
  }
  rect(
    0,
    0,
    W,
    H,
    gradient(0, 0, 0, H, "#05020148", "#05020100", "#05020100", "#0c04002d"),
  );
}
function mic(name, x, bottom, h, rot = 0, roll = 0, ghost = false) {
  const bit = name === "bit",
    speaker = bit ? "Bit" : "Breath",
    sgn = bit ? 1 : -1;
  const a = level(speaker),
    v = level(speaker, t - 0.08),
    z = level(speaker, t - 0.15);
  const angle =
    rot + sgn * (0.004 * Math.sin(t * 2.8) + 0.021 * (v - z) + 0.013 * v);
  const w = h * 0.75,
    px = 0,
    py = -0.53 * h;
  at(x, bottom, 1, roll, () => {
    if (!ghost) {
      // Specular desk reflection and the contact patch under the foot.
      const rim = bit ? "#dd8b4b3f" : "#f0d3a14c";
      halo(0, 0, w * 0.62, rim, h * 0.14);
      shade(0, 0, w * 0.49, h * 0.062);
      shade(0, -h * 0.01, w * 0.38, h * 0.031);
      prev(0.22, () => {
        g.beginPath();
        g.rect(-w * 0.37, -h * 0.003, w * 0.74, h * 0.125);
        g.clip();
        g.scale(1, -0.75);
        asset(name + "rear", -w / 2, -h * 0.95, w, h);
      });
    }
    function plate(part) {
      const key = name + part;
      if (im[key]) asset(key, -w / 2, -h * 0.95, w, h);
    }
    plate("rear");
    at(px, py, 1, angle, () => {
      g.translate(-px, -py);
      plate("head");
      const lx = (bit ? 0.0972 : -0.1062) * w,
        ly = ((bit ? 0.4618 : 0.3383) - 0.95) * h;
      if (a > 0.004) {
        g.globalCompositeOperation = "screen";
        prev(clamp(a * 1.22), () => {
          halo(lx, ly, w * 0.24, bit ? "#ff6a173b" : "#ffb55139", w * 0.14);
          halo(lx, ly, w * 0.15, "#ffa846a0", w * 0.023);
          halo(lx, ly, w * 0.073, "#ffcf6699", w * 0.009);
        });
        g.globalCompositeOperation = "source-over";
      }
    });
    plate("stand");
  });
}
function duo(stage = 0, focus = 0, props = "none") {
  const p = V ? 1 : 0;
  const step = V ? 254 : 480;
  const height = V ? 904 : 925;
  const bottom = V ? 1375 : 900;
  const factor = 1 + 0.023 * Math.sin((t + stage) * 1.57);
  focus *= V ? 0.43 : 1;
  const scale = factor + 0.34 * Math.abs(focus);
  room(0.6 * focus, 1 + 0.09 * Math.abs(focus));
  at(X - focus * step * scale * 0.96, V ? 882 : 450, scale, 0, () => {
    const y = bottom - (V ? 882 : 450);
    mic(
      "bit",
      -step,
      y,
      height,
      0.016 +
        0.021 * Math.sin(2.4 * t) +
        0.04 * bop(t - (T ? C.suggestion : C.printer)),
    );
    mic(
      "breath",
      step,
      y - 9,
      height,
      -0.015 +
        0.03 * Math.sin(2 * t) +
        0.05 * bop(t - (T ? C.reaction : C.switch)),
    );
    if (props === "button")
      at(0, y - 32, V ? 0.68 : 0.86, 0, () => switchBox(t >= C.switch));
    if (props === "print") at(0, y - 12, V ? 0.73 : 0.76, 0, () => printer(0));
  });
  finishLens();
}
function single(name, atTime, side = 0, amount = 1, reaction = 0) {
  const bit = name === "bit",
    dir = bit ? 1 : -1,
    delta = t - atTime;
  const dolly =
    1 +
    0.044 * Math.sin(delta * 1.07) +
    0.035 * (1 - out(atTime, atTime + 0.57));
  const h = (V ? 1830 : 1470) * amount * dolly;
  const x =
    X + side * (V ? 188 : 494) + dir * (V ? 23 : 38) * Math.sin(delta * 0.86);
  const y = (V ? 889 : 487) + h * 0.54;
  room(-dir * 0.945, 1.14, false);
  halo(
    x - dir * h * 0.15,
    y - h * 0.58,
    h * 0.53,
    bit ? "#eb763d29" : "#78e3c523",
    h * 0.55,
  );
  mic(
    name,
    x,
    y,
    h,
    -dir * 0.047 +
      reaction +
      dir * (0.022 * Math.sin(delta * 2.7) + 0.083 * bop(delta)),
  );
  finishLens();
}
function screw(x, y, r = 11, a = 0.6) {
  at(x, y, 1, a, () => {
    ellipse(0, 1, r + 3, r + 3, "#100807c9");
    ellipse(
      0,
      0,
      r,
      r,
      gradient(0, -r, 0, r, "#fff0ce", "#b38964", "#593819", "#f1be8a"),
    );
    rect(-r * 0.82, -r * 0.125, r * 1.64, r * 0.25, "#211411", 2);
  });
}
function switchBox(disconnected) {
  const f = anim(C.switch - 0.06, C.switch + 0.085);
  // Cast-metal switch block and ceramic paddle.
  shade(12, 24, 293, 58);
  rect(-224, -202, 448, 245, "#170d09", 33);
  rect(
    -220,
    -200,
    440,
    234,
    gradient(-220, 0, 220, 0, "#844322", "#3f2017", "#3c1d10", "#190f0d"),
    32,
  );
  rect(
    -222,
    -214,
    444,
    226,
    gradient(-150, -200, 95, 16, "#ffe4b5", "#683c27", "#d29b6c", "#5b331d"),
    33,
  );
  rect(-217, -209, 434, 214, gradient(0, -207, 0, 2, "#382e26", "#161514"), 29);
  for (let x of [-191, 191])
    for (let y of [-181, -22]) screw(x, y, 6, x / 50 + y * 0.2);
  mono(
    disconnected ? "CLOUD  /  OFF" : "CANCEL CLOUD PLAN",
    0,
    -163,
    26,
    disconnected ? sage : paper,
  );
  rect(-102, -122, 204, 92, "#0b0907", 32);
  rect(-96, -117, 192, 82, gradient(0, -120, 0, -35, "#0c0707", "#31221b"), 28);
  at(52 - f * 104, -78 + f * 2, 1, 0, () => {
    const c = disconnected ? "#93d9b0" : "#ff8238";
    halo(0, 0, 105, c + "88", 66);
    rect(
      -37,
      -32,
      74,
      69,
      gradient(-32, -32, 37, 31, c, disconnected ? "#3d7961" : "#a52804"),
      19,
    );
    rect(
      -32,
      -32,
      64,
      54,
      gradient(0, -32, 0, 22, disconnected ? "#cefae8" : "#ffd7ac", c),
      17,
    );
    rect(-2, -22, 4, 29, "#2b1811a8", 1);
  });
}
function cancelInsert() {
  const f = anim(C.switch - 0.095, C.switch + 0.14),
    s = V ? 1.88 : 2.74;
  room(0, 1.12, false);
  at(
    X,
    Y + (V ? 98 : 200),
    s * (1 + 0.044 * (t - C.switch) + 0.035 * bop(t - C.switch)),
    -0.06 + 0.028 * f,
    () => {
      rect(
        -1240,
        -650,
        2480,
        1500,
        gradient(-530, 100, 530, 0, "#161216", "#63301b", "#22140d", "#0b211c"),
      );
      asset("desk", -1100, -666, 2200, 1350);
      for (let x of [-326, 326]) {
        shade(x, -82, 94, 130);
        ellipse(x, -97, 70, 75, "#120e0a");
        ellipse(
          x,
          -109,
          63,
          66,
          gradient(x - 61, -148, x + 53, -61, "#b49e7a", "#4c4234", "#1c1712"),
        );
        ellipse(x, -112, 56, 59, "#151312");
        line(x, -162, x, -139, paper, 4);
      }
      switchBox(f >= 0.5);
    },
  );
  finishLens();
}
function responseShot(name, start, phrase, override = false) {
  const bit = name === "bit",
    dir = bit ? 1 : -1,
    delta = t - start;
  const words = phrase.split("\n");
  room(bit ? -0.56 : 0.56, 1.04, false);
  mic(
    name,
    V ? X + dir * 17 : X - dir * 505,
    V ? 1460 : 928,
    V ? 985 : 926,
    dir * (0.02 + 0.052 * Math.sin(delta * 2.3) + 0.1 * bop(delta)),
  );
  const cx = V ? X : X + dir * 381;
  const top = V
    ? words.length === 1
      ? 346
      : 263
    : 449 - (words.length - 1) * 84;
  prev(out(start - 0.06, start + 0.18), () => {
    if (V) rect(0, 0, W, 450, gradient(0, 0, 0, 450, "#100803c6", "#10080300"));
    else halo(cx, 447, 715, "#0a0503e9", 540);
    words.forEach((line, i) => {
      let last = i === words.length - 1;
      label(
        line,
        cx,
        top +
          (V ? 142 : 162) * i +
          32 * (1 - out(start + i * 0.05, start + i * 0.05 + 0.28)),
        V ? 147 : 169,
        last ? (bit ? orange : sage) : paper,
        last ? "Italic" : "Display",
        "center",
        400,
        -3,
        V ? 899 : 891,
      );
    });
  });
  finishLens();
}
function bayWide() {
  const s = C.reveal,
    f = anim(s, s + 0.8);
  room(0, 1 + 0.21 * (1 - f));
  const h = V ? 935 : 875,
    bottom = V ? 1332 : 905,
    space = V ? 249 : 484;
  at(X, V ? 894 : 483, 1 + 0.32 * (1 - f), 0, () => {
    mic("bit", -space, bottom - (V ? 894 : 483), h, 0.05 * bop(t - s) + 0.013);
    mic(
      "breath",
      space,
      bottom - (V ? 894 : 483),
      h,
      -0.048 * bop(t - s - 0.12) - 0.032,
    );
  });
  const ys = V ? 402 : 474,
    xx = V ? X : X,
    dist = V ? 264 : 483;
  if (V)
    rect(
      0,
      162,
      W,
      345,
      gradient(0, 160, 0, 507, "#0e080500", "#0e0805a9", "#0e080500"),
    );
  for (const [i, who] of ["Bit", "Breath"].entries()) {
    const px = V ? X + (i === 0 ? -dist : dist) : xx + (i === 0 ? -122 : 122);
    const py = V ? ys : ys + (i === 0 ? -76 : 83);
    prev(out(s + 0.17 + i * 0.13, s + 0.52 + i * 0.13), () => {
      label(who, px, py - 35, V ? 84 : 70, i ? sage : orange, "Italic");
      waveform(px - 75, py + 26, 150, 42, who, i ? sage : orange, 25);
    });
  }
  finishLens();
}
