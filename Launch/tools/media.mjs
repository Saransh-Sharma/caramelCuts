import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

process.chdir(resolve(dirname(fileURLToPath(import.meta.url)), ".."));
const binary = (key, local, fallback) => {
  if (process.env[key]) return process.env[key];
  if (existsSync(local)) return (process.env[key] = resolve(local));
  return fallback;
};
export const ffmpeg = binary(
  "HYPERFRAMES_FFMPEG_PATH",
  "../.tools/ffmpeg",
  "ffmpeg",
);
export const ffprobe = binary(
  "HYPERFRAMES_FFPROBE_PATH",
  "node_modules/@ffprobe-installer/darwin-arm64/ffprobe",
  "ffprobe",
);
export const hf = resolve("node_modules/.bin/hyperframes");
export const masters = resolve("../Build/Launch");
export const cuts = [
  "teaser-wide",
  "teaser-tall",
  "launch-wide",
  "launch-tall",
];
export function targets() {
  const request = process.argv.slice(2).filter((v) => !v.startsWith("--"));
  if (request.some((n) => !cuts.includes(n)))
    throw new Error("Choose from " + cuts.join(", "));
  return request.length ? request : cuts;
}
export function probe(path) {
  return JSON.parse(
    execFileSync(
      ffprobe,
      ["-v", "error", "-show_streams", "-show_format", "-of", "json", path],
      { encoding: "utf8" },
    ),
  );
}
export function ff(...args) {
  execFileSync(
    ffmpeg,
    ["-nostdin", "-hide_banner", "-loglevel", "error", "-y", ...args],
    { stdio: "inherit" },
  );
}
