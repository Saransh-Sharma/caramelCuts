// Capture the original 4K composition once. Both deliveries encode audio directly
// from the lossless mix to avoid cascading AAC compression or shifting a punchline.
import { execFileSync } from "node:child_process";
import { mkdirSync, renameSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { ff, ffmpeg, hf, probe, masters, targets } from "./media.mjs";
const reuse = process.argv.includes("--encode-only");
const jobs = targets();
mkdirSync(masters, { recursive: true });
mkdirSync("release", { recursive: true });
if (!reuse)
  execFileSync(process.execPath, ["tools/compose.mjs"], {
    env: { ...process.env, ONLY: jobs.join(",") },
    stdio: "inherit",
  });
for (const name of jobs) {
  const [cut, shape] = name.split("-");
  const source = resolve(".work/" + name + "-video.mp4");
  const title =
    "Bits & Breath | Caramel Cuts | " +
    (cut === "launch" ? "Still Talking" : "One Tiny Suggestion");
  if (!reuse) {
    execFileSync(
      hf,
      [
        "render",
        ".work/" + name,
        "-f",
        "30",
        "--workers",
        process.env.WORKERS || "3",
        "--crf",
        "14",
        "-q",
        "looks",
        "--strict-all",
        "--no-best-effort",
        "--keyframe-interval",
        "2",
        "-o",
        source,
      ],
      { stdio: "inherit" },
    );
  }
  const duration = cut === "launch" ? 55 : 15;
  const video = probe(source).streams.find((s) => s.codec_type === "video");
  if (
    !video ||
    video.codec_name !== "h264" ||
    video.width !== (shape === "wide" ? 3840 : 2160) ||
    video.height !== (shape === "wide" ? 2160 : 3840) ||
    +video.nb_frames !== duration * 30
  )
    throw Error("Invalid HyperFrames capture for " + name);
  // Reject an unpainted opening before it can replace a previous good export.
  // All four edits start with a lit microphone in shot.
  const stride = 64 * 36;
  const opening = execFileSync(ffmpeg, [
    "-nostdin",
    "-v",
    "error",
    "-xerror",
    "-i",
    source,
    "-an",
    "-frames:v",
    "30",
    "-vf",
    "scale=64:36:flags=fast_bilinear,format=gray",
    "-f",
    "rawvideo",
    "pipe:1",
  ]);
  for (let i = 0; i < 30; i++) {
    const frame = opening.subarray(i * stride, (i + 1) * stride);
    if (frame.length !== stride || Math.max(...frame) <= 36)
      throw Error("Incomplete first paint in " + name + " at frame " + i);
  }
  const inputs = [
    "-i",
    source,
    "-i",
    "sound/" + cut + ".flac",
    "-map",
    "0:v:0",
    "-map",
    "1:a:0",
  ];
  const mux = [
    "-map_metadata",
    "-1",
    "-metadata",
    "title=" + title,
    "-metadata",
    "artist=Bits & Breath",
    "-metadata",
    "comment=Two local voices generated with Caramel-2 by Cloudy, Core 4D on Mac.",
    "-metadata:s:a:0",
    "language=eng",
    "-c:a",
    "aac",
    "-b:a",
    "256k",
    "-ar",
    "48000",
    "-movflags",
    "+faststart",
  ];
  const master = masters + "/" + name + "-4k.mp4",
    release = "release/" + name + ".mp4";
  ff(...inputs, "-c:v", "copy", ...mux, master + ".partial.mp4");
  renameSync(master + ".partial.mp4", master);
  ff(
    ...inputs,
    "-vf",
    "scale=iw/2:ih/2:flags=lanczos,setsar=1",
    "-pix_fmt",
    "yuv420p",
    "-c:v",
    "libx264",
    "-preset",
    "fast",
    "-crf",
    "16",
    "-g",
    "60",
    "-maxrate",
    "6500k",
    "-bufsize",
    "10M",
    ...mux,
    release + ".partial.mp4",
  );
  if (statSync(release + ".partial.mp4").size >= 50 * 1024 * 1024)
    throw Error("HD delivery exceeds 50 MiB");
  renameSync(release + ".partial.mp4", release);
  console.log("Finished", name, "in UHD and HD");
}
