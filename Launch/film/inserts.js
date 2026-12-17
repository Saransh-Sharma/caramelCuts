// Inserts are built in camera space so fine print stays sharp in both masters.
function indexMark(k, name, darkbg = false) {
  const c = darkbg ? paper : ink;
  const m = V ? 76 : 95,
    y = V ? 193 : 88;
  mono("B&B   /   " + k, m, y, V ? 28 : 23, c, "left");
  mono(name, W - m, y, V ? 25 : 23, c, "right");
  line(m, y + 39, W - m, y + 39, darkbg ? "#ffead47a" : "#2a180e78", 1.6);
}
function titleCard(start, closing = false) {
  const d = t - start,
    z = out(start, start + 0.52),
    p = V ? 1 : 0;
  rect(0, 0, W, H, closing ? "#fbf5e8" : green);
  const y = V ? 875 : 495,
    c = closing ? ink : paper,
    sub = closing ? green : sage;
  const r = V ? X : W * 0.5;
  const big = V ? 238 : 272;
  const logoW = V ? 452 : 420;
  const pulse = 0.03 * bop(d);
  at(r, y + (1 - z) * 86, 1 + pulse, 0, () => {
    asset(
      closing ? "word" : "lightword",
      -logoW * 0.5,
      V ? -446 : -324,
      logoW,
      (logoW * 304) / 1600,
    );
    if (V) {
      label("Caramel", 0, -125, big, c, "Display", "center", 400, -7, 934);
      label(
        "Cuts",
        0,
        94,
        big,
        closing ? copper : orange,
        "Italic",
        "center",
        400,
        -7,
      );
    } else {
      font(big, "Display");
      const a = g.measureText("Caramel").width - 7 * 7;
      font(big, "Italic");
      const b = g.measureText("Cuts").width - 7 * 4;
      label("Caramel", -b / 2 - 21, -75, big, c, "Display", "center", 400, -7);
      label(
        "Cuts",
        a / 2 + 21,
        -75,
        big,
        closing ? copper : orange,
        "Italic",
        "center",
        400,
        -7,
      );
    }
    const base = V ? 290 : 135;
    if (closing) {
      label(
        T
          ? "Two voices. One 948 MB model."
          : "Both voices generated locally on a Mac.",
        0,
        base,
        V ? 43 : 42,
        c,
        "Geist",
        "center",
        520,
        -1,
        V ? 922 : 1580,
      );
      const link = "github.com/Saransh-Sharma/caramelCuts";
      mono(
        link,
        0,
        base + (V ? 137 : 106),
        V ? 34 : 34,
        sub,
        "center",
        V ? 935 : 1510,
      );
      const lw = V ? 845 : 837;
      line(
        -lw / 2,
        base + (V ? 174 : 142),
        -lw / 2 + lw * out(start + 0.05, start + 0.63),
        base + (V ? 174 : 142),
        copper,
        3,
      );
      label(
        "Caramel-2 by Cloudy",
        0,
        base + (V ? 251 : 220),
        V ? 34 : 32,
        "#674432",
        "Geist",
        "center",
        470,
        -0.3,
      );
    } else
      label(
        "Small models for the way we really talk.",
        0,
        base,
        V ? 49 : 52,
        sub,
        "Geist",
        "center",
        500,
        -1.2,
        V ? 910 : 1640,
      );
  });
  if (closing) {
    for (let s of [-1, 1])
      for (let j = 0; j < 14; j++) {
        const x = X + s * ((V ? 332 : 703) + j * (V ? 19 : 20));
        let amp =
          (V ? 154 : 138) *
          (1 + 0.23 * Math.sin(7 * d + j * 0.47)) *
          (0.2 + Math.cos(j * 0.82) ** 2);
        rect(
          x - 4,
          (V ? 415 : 212) - amp * 0.5,
          8,
          amp,
          j % 3 === 0 ? copper : "#e89962",
          4,
        );
      }
  }
}
function localReveal() {
  const a = R.L06.start;
  const d = t - a;
  const z = out(a - 0.06, a + 0.48);
  rect(0, 0, W, H, "#153f32");
  indexMark("01", "LOCAL SPEECH", true);
  const ax = V ? X : 491,
    ay = V ? 380 : 322;
  const cards = [
    ["Two voices.", 0.18],
    ["One model.", 1.6],
    ["On a Mac.", 2.75],
  ];
  let end = R.L06.end - a;
  cards.forEach(([words, atTime], i) => {
    const st = a + atTime * (end / 4.5),
      show = out(st, st + 0.33);
    prev(show, () =>
      label(
        words,
        ax,
        ay + (V ? 147 : 154) * i + 57 * (1 - show),
        V ? 157 : 149,
        i === 2 ? orange : paper,
        i === 2 ? "Italic" : "Display",
        "center",
        400,
        -4,
        V ? 890 : 809,
      ),
    );
  });
  const w = V ? 891 : 862,
    h = (w * im.studio.naturalHeight) / im.studio.naturalWidth;
  const cx = V ? X : 1393,
    cy = V ? 1092 : 508;
  at(
    cx + (V ? 0 : 90) * (1 - z),
    cy + (V ? 112 : 0) * (1 - z),
    0.965 + 0.035 * z + 0.012 * d,
    -0.037 + z * 0.027,
    () => {
      shade(0, h / 2 + 25, w * 0.59, h * 0.16);
      rect(-w / 2 - 13, -h / 2 - 13, w + 26, h + 26, "#0b2119", 32);
      asset("studio", -w / 2, -h / 2, w, h);
    },
  );
  if (!V) waveform(155, 806, 648, 100, "Breath", sage, 83);
}
function bench() {
  const d = t - C.memory;
  const reveal = anim(C.chart - 0.25, C.chart + 0.24);
  rect(0, 0, W, H, paper);
  indexMark("03", "CORE 4D    /    BUILD 6");
  const base = V ? 404 : 293;
  const left = V ? X : 127;
  const align = V ? "center" : "left";
  mono(
    "MEDIAN PEAK PROCESS MEMORY",
    left,
    base - 71,
    V ? 30 : 26,
    green,
    align,
  );
  label(
    F.memory + " GB",
    left,
    base + 84 + (1 - out(C.memory, C.memory + 0.34)) * 75,
    V ? 244 : 221,
    ink,
    "Display",
    align,
    400,
    -7,
    V ? 930 : 791,
  );
  const end = V ? 665 : 545;
  label(
    "M4 iMac   ·   20 warm Coffee takes",
    left,
    end,
    V ? 39 : 35,
    green,
    "Geist",
    align,
    550,
    -0.9,
    V ? 940 : 825,
  );
  const cx = V ? X : 1380,
    cy = V ? 1078 : 514;
  const scale = V ? 0.927 : 0.878;
  at(cx, cy, scale, -0.02 * (1 - reveal), () => {
    let w = V ? 908 : 879;
    if (reveal < 0.999) {
      let h = (w * im.bench.naturalHeight) / im.bench.naturalWidth;
      rect(-w / 2 - 12, -h / 2 - 12, w + 24, h + 24, ink, 26);
      asset("bench", -w / 2, -h / 2, w, h);
    }
    prev(reveal, () => {
      rect(-w / 2, -322, w, 644, green, 26);
      const x = -w / 2 + 58;
      mono("ADAPTIVE PLAYBACK", x, -257, 27, sage, "left");
      for (const [i, b] of [
        [0, ["FIRST PCM", F.pcm, orange]],
        [1, ["EST. AUDIBLE", F.audible, paper]],
      ]) {
        const y = -145 + i * 158;
        mono(b[0], x, y, 27, paper, "left");
        label(b[1] + " ms", -x, y - 1, 53, paper, "Geist", "right", 540, -1.4);
        rect(x, y + 43, -x * 2, 19, "#406854", 7);
        rect(
          x,
          y + 43,
          ((-x * 2 * b[1]) / 450) *
            out(C.chart + 0.07 * i, C.chart + 0.52 + i * 0.05),
          19,
          b[2],
          7,
        );
      }
      line(x, 122, -x, 122, "#acd0ab77", 1.5);
      label(
        F.gaps + " gaps in " + F.count + " matched takes",
        x,
        192,
        45,
        paper,
        "Geist",
        "left",
        520,
        -1,
        -2 * x,
      );
      mono("CORE 4D   /   WARM   /   48 KHZ", x, 259, 22, sage, "left");
    });
  });
  if (!V) {
    line(134, 666, 845, 666, "#75563a73", 2);
    mono("MACOS   /   REFERENCE STEPS", 134, 720, 25, ink, "left");
  }
}
function modelBox(x, y, w, h, compressed) {
  const s = compressed,
    dep = 88 - 51 * s;
  at(x, y, 1, 0.025 - 0.05 * s, () => {
    shade(0, h / 2 + dep * 0.21, w * 0.74, 62);
    g.save();
    g.transform(1, 0.0, -0.72, 1, 0, 0);
    rect(
      -w / 2 - h * 0.36,
      -h / 2 - dep,
      w,
      dep,
      gradient(-w / 2, -h / 2 - dep, 0, -h / 2, "#fed4a1", "#b86432"),
    );
    g.restore();
    g.save();
    g.transform(1, 0, -0.72, 1, 0, 0);
    for (let i = 1; i <= 4; i++)
      line(
        -w / 2 - h * 0.36,
        -h / 2 - (dep * i) / 5,
        w / 2 - h * 0.36,
        -h / 2 - (dep * i) / 5,
        "#72371088",
        1.5,
      );
    g.restore();
    g.beginPath();
    g.moveTo(w / 2, -h / 2);
    g.lineTo(w / 2 + 0.72 * dep, -h / 2 - dep);
    g.lineTo(w / 2 + 0.72 * dep, h / 2 - dep);
    g.lineTo(w / 2, h / 2);
    g.closePath();
    g.fillStyle = "#8c3e1d";
    g.fill();
    rect(
      -w / 2,
      -h / 2,
      w,
      h,
      gradient(0, -h / 2, 0, h / 2, "#fff3d4", "#ebcca0"),
      2,
    );
    if (s < 0.99) {
      mono(
        "CLOUDY   /   ORIGINAL",
        -w / 2 + 33,
        -h / 2 + 47,
        22,
        ink,
        "left",
        w - 66,
      );
      label(
        "Caramel-2",
        -w / 2 + 32,
        1,
        h * 0.3,
        ink,
        "Display",
        "left",
        400,
        -2,
        w - 75,
      );
      for (let i = 0; i < 53; i++) {
        let bar = Math.sin(i * 65) ** 2;
        rect(-w / 2 + 34 + i * 4, h / 2 - 89, 1 + bar * 2, 51, ink);
      }
    }
    if (s > 0) prev(s, () => asset("cover", -w / 2, -h / 2, w, h));
  });
}
function storage() {
  const a = C.size,
    sh = anim(C.compress - 0.24, C.compress + 0.24);
  const change = out(C.comparison - 0.08, C.comparison + 0.32);
  rect(0, 0, W, H, "#f5d8ae");
  indexMark("02", "PACKAGE SIZE    /    MLX");
  const ax = V ? X : 1320,
    ay = V ? 1119 : 410,
    mag = 0.88 + 0.12 * out(a, a + 0.6);
  const w = V ? 749 : 725;
  at(
    V ? X : 482,
    V ? 676 : 557,
    mag * (V ? 0.888 : 0.94) - 0.05 * sh + 0.035 * bop(t - C.compress),
    -0.08 + 0.04 * sh,
    () => {
      const h = w * (0.565 - 0.065 * sh);
      const by = 119 - h * 0.5;
      modelBox(0, by, w, h, sh);
      // An engraved enamel mechanical scale with a responsive sprung pointer.
      rect(
        -w * 0.52,
        122,
        w * 1.04,
        45,
        gradient(0, 122, 0, 166, "#fff2cc", "#735340", "#332115"),
        18,
      );
      rect(
        -w * 0.44,
        166,
        w * 0.88,
        128,
        gradient(0, 166, 0, 294, "#315f4b", "#0a3024"),
        32,
      );
      rect(-w * 0.38, 190, w * 0.76, 77, "#10251b", 14);
      for (let i = -19; i <= 19; i++) {
        const x = w * 0.0165 * i;
        line(
          x,
          205,
          x,
          205 + (i % 5 === 0 ? 34 : 17),
          paper,
          i % 5 === 0 ? 2.8 : 1.4,
        );
      }
      const needle = (0.24 - 0.418 * sh + 0.06 * bop(t - C.compress)) * w;
      line(needle, 204, needle, 256, orange, 7);
    },
  );
  const x = V ? X : 1375;
  at(x, ay, 1, 0, () => {
    mono(
      sh < 0.5 ? "ORIGINAL   /   ON DISK" : "CORE 4D   /   ON DISK",
      0,
      -120,
      V ? 31 : 25,
      green,
    );
    label(
      sh < 0.5 ? F.original + " GB" : F.size + " MB",
      0,
      22,
      V ? 202 : 183,
      ink,
      "Display",
      "center",
      400,
      -5,
      V ? 930 : 799,
    );
    prev(change, () => {
      label(
        F.saving + "% smaller",
        0,
        176 + 70 * (1 - change),
        V ? 99 : 85,
        green,
        "Italic",
        "center",
        400,
        -1,
      );
      mono("2,390.18 MB    →    948.34 MB", 0, 279, V ? 28 : 24, ink);
    });
  });
}
