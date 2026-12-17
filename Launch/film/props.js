// The same printer bills Bit in the launch and spits out a code review in the short.
function printer(feed, stamp = 0) {
  shade(0, 18, 306, 48);
  rect(
    -267,
    -158,
    534,
    185,
    gradient(-267, 0, 260, 0, "#452419", "#a06036", "#4d2714", "#311912"),
    34,
  );
  rect(
    -268,
    -172,
    536,
    172,
    gradient(-200, -180, 135, 6, "#ffe8b9", "#885a39", "#f2c087", "#6d412b"),
    32,
  );
  rect(
    -262,
    -165,
    524,
    158,
    gradient(0, -165, 0, -12, "#514139", "#231e1a", "#131211"),
    27,
  );
  for (let x of [-239, 239]) for (let y of [-144, -27]) screw(x, y, 6, x / 49);
  rect(-212, -140, 424, 36, "#090704", 12);
  rect(-210, -112, 420, 5, "#674831", 2);
  const rip = anim(C.tear, C.tear + 0.22);
  if (feed > 0) {
    g.save();
    g.beginPath();
    g.rect(-900, -1950, 1800, 1835);
    g.clip();
    const y = -120 - 376 * feed;
    at(
      0,
      y - 180 * rip,
      1,
      (-0.008 + Math.sin(94 * t) * 0.002) * (1 - rip) - 0.24 * rip,
      () => {
        g.shadowColor = "#090400ac";
        g.shadowBlur = 15;
        rect(
          -181,
          0,
          362,
          920,
          gradient(
            -181,
            0,
            181,
            0,
            "#ddc5a3",
            "#fff1d6",
            "#fff9e8",
            "#f7e6ce",
            "#e4caad",
          ),
        );
        g.shadowBlur = 0;
        for (let i = 0; i < 56; i++)
          ellipse(-177 + i * 6.44, -0.1, 1.6, 1.41, "#281912");
        const thermal = (s, x, y, n, al = "center", color = ink) =>
          mono(s, x, y, n, color, al, 308);
        thermal("BITS & BREATH", 0, 34, 22);
        thermal(
          T ? "PULL REQUEST   /   042" : "INVOICE   /   0001",
          0,
          66,
          12.5,
        );
        for (let y of [88, 229, 310])
          for (let i = -151; i < 150; i += 8)
            line(i, y, i + 4, y, "#38261b", 1.2);
        if (T) {
          const n = Math.round(
            1 + 86 * out(C.printer + 0.02, C.printer + 0.68),
          );
          label(n.toString(), 0, 152, 111, copper, "Geist", "center", 680, -6);
          thermal("REVIEW COMMENTS", 0, 212, 16);
          thermal("“One tiny suggestion”", 0, 258, 16);
          thermal("CHANGES REQUESTED", 0, 288, 14, "center", copper);
        } else {
          thermal("CLOUD SPEECH", -150, 121, 16, "left");
          thermal("$0.00", 150, 121, 16, "right");
          thermal("BILL TO", -150, 163, 16, "left");
          thermal("BIT", 150, 163, 16, "right");
          if (t >= R.L21.start) {
            thermal("LISTENING", -150, 204, 16, "left");
            thermal("01 MIN", 150, 204, 16, "right");
            thermal("TOTAL", -150, 270, 19, "left");
            thermal("1 COFFEE", 150, 270, 19, "right");
          } else {
            thermal("SERVICE FEE", -150, 204, 16, "left");
            thermal("DUE", 150, 204, 16, "right");
            thermal("THANK YOU FOR YOUR BUSINESS", 0, 271, 13);
          }
        }
        for (let i = 0; i < 75; i++)
          rect(
            -135 + i * 3.6,
            330,
            1.1 + Math.sin(i * i * 0.57) ** 2 * 2,
            23,
            ink,
          );
        if (stamp > 0) {
          prev(stamp, () =>
            at(7, 246, 1 + 0.44 * (1 - stamp), -0.159, () => {
              rect(-151, -29, 302, 58, "#a92d19", 5);
              rect(-148, -26, 296, 52, "#f9e1bd", 3);
              thermal("ROUNDED UP", 0, 2, 31, "center", "#aa2c15");
            }),
          );
        }
      },
    );
    g.restore();
  }
  rect(
    -214,
    -115,
    428,
    10,
    gradient(0, -115, 0, -105, "#9f724a", "#271a0f"),
    5,
  );
  mono("B & B    •    THERMAL", 0, -54, 19, "#e5c7a0");
  const led = feed > 0 ? orange : sage;
  halo(183, -55, 26, led + "7a");
  ellipse(183, -55, 6, 6, led);
}
function receiptShot() {
  const a = C.printer;
  const k = anim(a - 0.02, a + (T ? 0.57 : 1.05)),
    s = V ? 1.78 : 1.54;
  room(-0.28, 1.13, false);
  at(
    X,
    V ? 1420 : 922,
    s * (1 + 0.014 * Math.sin((t - a) * 3) + 0.016 * bop(t - a)),
    0.055 - 0.047 * k,
    () => {
      printer(k, T ? 0 : out(R.L23.start + 0.17, R.L23.start + 0.33));
    },
  );
  finishLens();
}
function dial() {
  const start = R.T01.start;
  const u = out(start + 0.52, start + 1.66);
  room(-0.73, 1.13, false);
  const x = V ? X : 510,
    y = V ? 1427 : 941;
  mic("bit", x, y, V ? 993 : 985, -0.065 + 0.1 * bop(t - start) + u * 0.1);
  at(V ? X : X + 377, V ? 343 : 436, 1, 0, () => {
    label(
      "Six tones.",
      0,
      -50,
      V ? 164 : 188,
      paper,
      "Italic",
      "center",
      400,
      -4,
      V ? 881 : 921,
    );
    for (let j = 0; j < 6; j++) {
      const x = (j - 2.5) * 101;
      const color = j / 6 < u ? orange : "#663a26";
      if (j / 6 < u) halo(x, 107, 89, "#fa91334c", 84);
      rect(x - 39, 90, 78, 32, "#120905", 11);
      rect(x - 36, 93, 72, 26, color, 9);
      rect(x - 29, 96, 58, 4, "#ffe1ba8f", 2);
    }
  });
  finishLens();
}
