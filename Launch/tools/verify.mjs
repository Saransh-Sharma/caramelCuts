// Independent decode checks. Run with --masters to include local 4K exports.
import { strict as assert } from "node:assert";
import { createHash } from "node:crypto";
import { execFileSync, spawnSync } from "node:child_process";
import { readFileSync, statSync } from "node:fs";
import { ffmpeg, masters, probe, targets } from "./media.mjs";
const read = (f) => readFileSync(f, "utf8");
const json = (f) => JSON.parse(read(f));
const sha = (f) => createHash("sha256").update(readFileSync(f)).digest("hex");
function binary(file, ...args) {
  return execFileSync(
    ffmpeg,
    ["-nostdin", "-v", "error", "-xerror", "-i", file, ...args, "pipe:1"],
    { maxBuffer: 16 * 1024 * 1024 },
  );
}
function mono(path) {
  const a = binary(path, "-vn", "-ar", "12000", "-ac", "1", "-f", "s16le");
  return new Int16Array(a.buffer, a.byteOffset, a.byteLength / 2);
}
function correlation(x, y, a, b) {
  let xx = 0,
    yy = 0,
    xy = 0;
  for (let i = Math.round(a * 12000); i < Math.round(b * 12000); i++) {
    xx += x[i] * x[i];
    yy += y[i] * y[i];
    xy += x[i] * y[i];
  }
  return xy / Math.sqrt(xx * yy);
}
function loudness(file) {
  const result = spawnSync(
    ffmpeg,
    [
      "-v",
      "info",
      "-nostdin",
      "-xerror",
      "-i",
      file,
      "-vn",
      "-af",
      "ebur128=peak=true:framelog=verbose",
      "-f",
      "null",
      "-",
    ],
    { encoding: "utf8" },
  );
  assert.equal(result.status, 0, result.stderr);
  const integrated = Number(result.stderr.match(/\bI:\s+(-?[\d.]+) LUFS/)?.[1]);
  const peak = Number(result.stderr.match(/Peak:\s+(-?[\d.]+) dBFS/)?.[1]);
  assert.ok(
    Math.abs(integrated + 16) < 0.5 && peak <= -1,
    file + " audio outside delivery limits " + [integrated, peak],
  );
  return [integrated, peak];
}
const takes = json("voices/takes.json");
const script = json("voices/dialogue.json");
assert.equal(sha("voices/dialogue.json"), takes.script_sha256);
assert.equal(
  sha("../Reports/Manifests/Balanced-4D.json"),
  takes.manifest_sha256,
);
assert.equal(script.length, 27);
const expectedCues = JSON.parse(
  read("player/cues.js").split("const cuts = ")[1].trim().replace(/;$/, ""),
);
const cache = {};
function checkEdit(cut) {
  if (cache[cut]) return cache[cut];
  const edit = json("sound/" + cut + ".json"),
    d = edit.duration;
  const vtt = read("sound/" + cut + ".vtt"),
    srt = read("sound/" + cut + ".srt");
  const rows = script.filter(([id]) => id[0] === cut[0].toUpperCase());
  assert.equal(rows.length, edit.lines.length);
  assert.deepEqual(
    expectedCues[cut],
    edit.lines.map(({ speaker, start, end, text }) => ({
      speaker,
      start,
      end,
      text,
    })),
    "Refresh the player transcript with npm run cues",
  );
  let prev = 0,
    n = 0;
  for (const [i, l] of edit.lines.entries()) {
    const [id, who, tone, text] = rows[i],
      take = takes.takes[id];
    assert.deepEqual(
      [l.id, l.speaker, l.text, take.tone],
      [id, who, text, tone],
    );
    assert.equal(sha("voices/clips/" + id + ".flac"), take.sha256);
    assert.equal(
      take.keep_frames[1] - take.keep_frames[0],
      Math.round((l.end - l.start) * 48000),
    );
    assert.ok(l.start >= prev && l.end > l.start && l.end < edit.cues.logo);
    assert.equal(l.peaks.length, Math.ceil((l.end - l.start) * 30 - 1e-7));
    assert.equal(l.phrases.map((p) => p.text).join(" "), l.text);
    prev = l.start;
    for (const phrase of l.phrases) {
      assert.ok(
        phrase.start === prev && phrase.end > prev && phrase.end <= l.end,
      );
      assert.ok(
        srt.includes(who + ": " + phrase.text + "\n") &&
          vtt.includes("<v " + who + ">" + phrase.text + "</v>"),
      );
      prev = phrase.end;
      n++;
    }
    assert.equal(l.end, prev);
  }
  for (const sidecar of [srt, vtt])
    assert.equal(sidecar.split(" --> ").length - 1, n);
  for (const suffix of ["", "-dialogue"]) {
    const file = "sound/" + cut + suffix + ".flac";
    const [s] = probe(file).streams;
    assert.deepEqual(
      [
        s.codec_name,
        +s.sample_rate,
        s.channels,
        s.bits_per_raw_sample * 1,
        +s.duration,
      ],
      ["flac", 48000, 2, 24, d],
    );
    loudness(file);
  }
  return (cache[cut] = { edit, reference: mono("sound/" + cut + ".flac") });
}
function checkFile(file, w, h, edit, reference) {
  const { streams, format } = probe(file);
  assert.equal(streams.length, 2);
  const [v, a] = streams;
  const n = edit.duration * 30;
  assert.deepEqual(
    [v.codec_name, v.pix_fmt, v.width, v.height, v.r_frame_rate, +v.nb_frames],
    ["h264", "yuv420p", w, h, "30/1", n],
  );
  assert.deepEqual(
    [a.codec_name, +a.sample_rate, a.channels],
    ["aac", 48000, 2],
  );
  for (const stream of [v, a, format]) {
    assert.ok(
      Math.abs(Number(stream.duration) - edit.duration) < 0.002 &&
        +stream.start_time === 0,
    );
  }
  const [lufs, pk] = loudness(file);
  const x = mono(file);
  const worst = Math.min(
    ...edit.lines.map((l) => correlation(x, reference, l.start, l.end)),
  );
  assert.ok(worst > 0.98, file + " mix differs from source at zero offset");
  // Decode every frame and catch missing shots or a stuck animation clock.
  const stride = 64 * 36;
  const frames = binary(
    file,
    "-an",
    "-vf",
    "scale=64:36:flags=fast_bilinear,format=gray",
    "-f",
    "rawvideo",
  );
  assert.equal(frames.length, n * stride);
  let longest = 0,
    held = 0;
  for (let i = 0; i < n; i++) {
    const f = frames.subarray(i * stride, (i + 1) * stride);
    assert.ok(Math.max(...f) > 36, file + " dark frame " + i);
    if (i && f.equals(frames.subarray((i - 1) * stride, i * stride))) held++;
    else held = 0;
    longest = Math.max(longest, held);
  }
  assert.ok(longest < 90, file + " frozen for at least 3 seconds");
  console.log(
    file,
    w + "×" + h,
    n + " frames",
    lufs + " LUFS",
    pk + " dBTP",
    "lowest per-line correlation",
    worst.toFixed(5),
  );
}
for (const name of targets()) {
  const [cut, shape] = name.split("-");
  const [w, h] = shape === "wide" ? [1920, 1080] : [1080, 1920];
  const { edit, reference } = checkEdit(cut);
  const file = "release/" + name + ".mp4";
  assert.ok(statSync(file).size < 50 * 1024 * 1024);
  const [poster] = probe("posters/" + name + ".jpg").streams;
  assert.deepEqual([poster.width, poster.height], [w, h]);
  checkFile(file, w, h, edit, reference);
  if (process.argv.includes("--masters"))
    checkFile(masters + "/" + name + "-4k.mp4", 2 * w, 2 * h, edit, reference);
}
