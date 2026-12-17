// Assemble a fully local HyperFrames project per composition. No runtime HTTP dependencies.
import {
  mkdirSync,
  writeFileSync,
  copyFileSync,
  existsSync,
  readFileSync,
} from "node:fs";
import { join, resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
process.chdir(resolve(dirname(fileURLToPath(import.meta.url)), ".."));
const draft = process.argv.includes("--draft");
const source = (f) => readFileSync(f, "utf8");
const catalog = JSON.parse(source("../Brand/catalog.json")).models;
const model = catalog.find((m) => m.id === "Balanced-4D"),
  orig = catalog.find((m) => m.id === "Original");
const data = JSON.parse(source("../Reports/build-6-studio.json")).final.results;
const stats = data.coffee.build6.stats;
const facts = {
  size: (model.bytes / 1e6).toFixed(2),
  original: (orig.bytes / 1e9).toFixed(2),
  saving: (100 * (1 - model.bytes / orig.bytes)).toFixed(1),
  memory: (stats.process_peak_bytes.median / 1e9).toFixed(2),
  pcm: Math.round(stats.first_pcm_ms.median),
  audible: Math.round(stats.request_to_audible_ms.median),
  count: data.coffee.n + data["wrong-car"].n,
  gaps: data.coffee.build6.underruns + data["wrong-car"].build6.underruns,
};
if (
  facts.size !== "948.34" ||
  facts.original !== "2.39" ||
  facts.gaps !== 0 ||
  facts.count !== 21
)
  throw Error("Recheck the benchmark story");
const imgs = {
  booth: "film/booth.jpg",
  desk: "film/desk.jpg",
  mark: "../Brand/Marks/symbol.svg",
  mintmark: "../Brand/Marks/symbol-reverse.svg",
  word: "../Brand/Marks/primary.svg",
  lightword: "../Brand/Marks/reverse.svg",
  studio: "../Docs/Images/Mac-Studio.png",
  cover: "../Brand/Covers/Caramel-2-Core-4D-MLX.svg",
  bench: "../Docs/Images/Listening-Bench.png",
};
for (let who of ["bit", "breath"])
  for (let part of ["rear", "head", "stand"])
    imgs[who + part] = "studio/art/" + who + "-" + part + ".png";
const fonts = [
  ["Display", "InstrumentSerif-Regular.ttf", "normal", "400"],
  ["Display", "InstrumentSerif-Italic.ttf", "italic", "400"],
  ["Geist", "Geist-variable.ttf", "normal", "100 900"],
  ["Mono", "GeistMono-variable.ttf", "normal", "100 900"],
];
for (const cut of ["launch", "teaser"]) {
  const timeline = JSON.parse(source("sound/" + cut + ".json"));
  for (const shape of ["wide", "tall"]) {
    const id = cut + "-" + shape,
      dir = join(".work", id);
    if (process.env.ONLY && !process.env.ONLY.split(",").includes(id)) continue;
    mkdirSync(dir, { recursive: true });
    const save = (f, data) => writeFileSync(join(dir, f), data);
    const files = {};
    for (const [key, input] of Object.entries(imgs)) {
      if (draft && !existsSync(input)) {
        files[key] = "";
        continue;
      }
      files[key] = key + input.slice(input.lastIndexOf("."));
      copyFileSync(input, join(dir, files[key]));
    }
    const css = fonts
      .map(([family, f, style, weight]) => {
        copyFileSync("../Brand/Fonts/" + f, join(dir, f));
        return (
          "@font-face{font-family:" +
          family +
          ";font-style:" +
          style +
          ";font-weight:" +
          weight +
          ";src:url('./" +
          f +
          "') format('truetype');font-display:block}"
        );
      })
      .join("\n");
    const vertical = shape === "tall",
      w = vertical ? 2160 : 3840,
      h = vertical ? 3840 : 2160;
    if (
      !draft &&
      (!timeline.lines.every((l) => l.peaks.length > 0) ||
        !existsSync("sound/" + cut + ".flac"))
    )
      throw Error("Finish the mix before rendering " + id);
    let audio = existsSync("sound/" + cut + ".flac") && !draft;
    if (audio)
      execFileSync(process.env.HYPERFRAMES_FFMPEG_PATH || "ffmpeg", [
        "-nostdin",
        "-loglevel",
        "error",
        "-y",
        "-i",
        "sound/" + cut + ".flac",
        "-c:a",
        "pcm_s24le",
        join(dir, "master.wav"),
      ]);
    copyFileSync(
      "node_modules/gsap/dist/gsap.min.js",
      join(dir, "gsap.min.js"),
    );
    const js = ["stage", "studio", "inserts", "props", "edit"]
      .map((name) => source("film/" + name + ".js"))
      .join("\n");
    save("film.js", js);
    const config = JSON.stringify({
      cut,
      vertical,
      files,
      timeline,
      facts,
      draft,
    });
    const body =
      '<!doctype html><html lang="en"><head><meta charset="utf-8"><title>' +
      id +
      "</title><style>" +
      css +
      "html,body{margin:0;width:" +
      w +
      "px;height:" +
      h +
      'px;background:#160f0c;overflow:hidden}main{position:relative;isolation:isolate;width:100%;height:100%}canvas{display:block}</style><script src="gsap.min.js"></script></head><body>' +
      '<main id="stage" data-composition-id="root" data-width="' +
      w +
      '" data-height="' +
      h +
      '" data-start="0" data-fps="30" data-duration="' +
      timeline.duration +
      '">' +
      '<canvas class="clip" id="screen" data-start="0" data-duration="' +
      timeline.duration +
      '" data-track-index="0" width="' +
      w +
      '" height="' +
      h +
      '"></canvas>' +
      (audio
        ? '<audio id="mix" data-start="0" data-track-index="1" data-duration="' +
          timeline.duration +
          '" data-volume="1" src="master.wav" preload="auto"></audio>'
        : "") +
      "</main><script>window.FILM=" +
      config +
      '</script><script src="film.js"></script></body></html>';
    save("index.html", body);
    console.log(
      id,
      w + "x" + h,
      timeline.duration + "s",
      audio ? "mix" : "silent proof",
      createHash("sha256").update(js).digest("hex").slice(0, 10),
    );
  }
}
