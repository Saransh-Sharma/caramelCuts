// Keep the transcript usable from file:// without a local web server.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
const cuts = {};
for (const name of ["launch", "teaser"]) {
  const { lines } = JSON.parse(readFileSync("sound/" + name + ".json", "utf8"));
  cuts[name] = lines.map(({ speaker, start, end, text }) => ({
    speaker,
    start,
    end,
    text,
  }));
}
mkdirSync("player", { recursive: true });
writeFileSync(
  "player/cues.js",
  "// Generated with npm run cues\nconst cuts = " +
    JSON.stringify(cuts, null, 2) +
    ";\n",
);
