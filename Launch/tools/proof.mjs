import puppeteer from "puppeteer-core";
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { createCanvas, loadImage } from "@napi-rs/canvas";
const posters = process.argv[2] === "--posters";
const hf = resolve("node_modules/.bin/hyperframes");
const chrome =
  process.env.CHROME_PATH ||
  execFileSync(hf, ["browser", "path"], { encoding: "utf8" })
    .trim()
    .split("\n")
    .pop();
const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: "shell",
  args: [
    "--allow-file-access-from-files",
    "--disable-gpu",
    "--hide-scrollbars",
  ],
});
try {
  for (const name of (
    (!posters && process.argv[2]) ||
    "launch-wide,launch-tall,teaser-wide,teaser-tall"
  ).split(",")) {
    const v = name.endsWith("tall");
    const page = await browser.newPage();
    page.on("pageerror", (err) => console.error(err.message));
    page.on("console", (m) => {
      if (m.type() === "error") console.error(m.text());
    });
    await page.setViewport({ width: v ? 2160 : 3840, height: v ? 3840 : 2160 });
    await page.goto(
      pathToFileURL(resolve(".work/" + name + "/index.html")).href,
      { waitUntil: "load" },
    );
    await page.evaluate(() => window.stillReady);
    if (posters) {
      mkdirSync("posters", { recursive: true });
      await page.addScriptTag({ path: resolve("film/poster.js") });
      const cover = await page.evaluate(() => {
        const cv = document.querySelector("canvas");
        const thumb = document.createElement("canvas");
        thumb.width = cv.width / 2;
        thumb.height = cv.height / 2;
        const ctx = thumb.getContext("2d");
        ctx.imageSmoothingQuality = "high";
        ctx.drawImage(cv, 0, 0, thumb.width, thumb.height);
        return thumb.toDataURL("image/jpeg", 0.963).split(",")[1];
      });
      writeFileSync("posters/" + name + ".jpg", Buffer.from(cover, "base64"));
      await page.close();
      console.log("Cover", name);
      continue;
    }
    let frames = (
      process.argv[3] ||
      (name.startsWith("teaser")
        ? "1,3.5,6.5,8.6,9.35,11,13.8"
        : "0.3,1.9,3.3,4.7,6.5,8,11,13,15.1,16.5,18.7,20.7,22.1,24.6,25.7,26.6,28,30,32.4,34.6,38,40,42,44,45.8,47.8,49.4,51,53")
    )
      .split(",")
      .map(Number);
    const dir = ".work/proof/" + name;
    mkdirSync(dir, { recursive: true });
    let sw = v ? 225 : 432,
      sh = v ? 400 : 243,
      cols = v ? 6 : 3;
    const sheet = createCanvas(
      sw * cols,
      (sh + 23) * Math.ceil(frames.length / cols),
    );
    const ctx = sheet.getContext("2d");
    ctx.fillStyle = "#151414";
    ctx.fillRect(0, 0, sheet.width, sheet.height);
    for (let [i, t] of frames.entries()) {
      const b64 = await page.evaluate(
        ([t, px]) => {
          window.__timelines.root.seek(t);
          const c = document.getElementById("screen");
          const w = document.createElement("canvas");
          w.width = (c.width * px) / 3840;
          w.height = (c.height * px) / 3840;
          let g = w.getContext("2d");
          g.imageSmoothingQuality = "high";
          g.drawImage(c, 0, 0, w.width, w.height);
          return w.toDataURL("image/jpeg", 0.96).split(",")[1];
        },
        [t, Number(process.argv[4] || 1440)],
      );
      const buf = Buffer.from(b64, "base64");
      writeFileSync(dir + "/" + t + ".jpg", buf);
      const image = await loadImage(buf);
      const x = (i % cols) * sw,
        y = Math.floor(i / cols) * (sh + 23);
      ctx.drawImage(image, x, y, sw, sh);
      ctx.fillStyle = "#eee";
      ctx.font = "14px Arial";
      ctx.fillText(t + "s", x + 8, y + sh + 16);
    }
    await page.close();
    writeFileSync(
      ".work/proof/" + name + ".jpg",
      sheet.toBuffer("image/jpeg", 94),
    );
    console.log(name, frames.length, "frames");
  }
} finally {
  await browser.close();
}
