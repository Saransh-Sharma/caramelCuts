import puppeteer from "puppeteer-core";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";
mkdirSync(".work", { recursive: true });
const browser = await puppeteer.launch({
  executablePath:
    process.env.CHROME_PATH ||
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  headless: true,
  args: [
    "--mute-audio",
    "--disable-background-networking",
    "--no-first-run",
    "--disable-sync",
  ],
});
try {
  const p = await browser.newPage();
  const problems = [];
  p.on("pageerror", (e) => problems.push(e.message));
  p.on("requestfailed", (req) => {
    if (!req.failure().errorText.includes("ABORTED")) problems.push(req.url());
  });
  await p.setViewport({ width: 1368, height: 902 });
  await p.goto(pathToFileURL(resolve("index.html")).href, {
    waitUntil: "load",
  });
  await p.evaluate(() => document.fonts.ready);
  console.log(
    "Loaded",
    await p.evaluate(() => [
      media.duration,
      media.error?.message,
      document.querySelectorAll(".take").length,
    ]),
  );
  await p.screenshot({
    path: ".work/player-desktop.jpg",
    type: "jpeg",
    quality: 90,
  });
  await p.waitForFunction(() => media.duration === 55);
  await p.click("#lines button:nth-child(7)");
  await p.waitForFunction(() => !media.paused && media.currentTime > 18.04);
  await p.click("[data-mode=dialogue]");
  await p.waitForFunction(
    () =>
      !media.paused &&
      media.duration === 55 &&
      media.currentTime > 18 &&
      media.currentTime < 23,
  );
  console.log(
    "Dialogue",
    await p.evaluate(() => [
      media.currentTime,
      media.currentSrc.split("/").pop(),
    ]),
  );
  await p.click("[data-cut=teaser]");
  await p.waitForFunction(() => media.duration === 15 && media.currentTime < 3);
  await p.click("[data-mode=tall]");
  await p.waitForFunction(
    () => media.duration === 15 && media.videoWidth === 1080,
  );
  await p.evaluate(() => media.pause());
  await p.setViewport({
    width: 390,
    height: 844,
    isMobile: true,
    deviceScaleFactor: 1,
  });
  await p.click("[data-cut=teaser]");
  await p.click("[data-mode=tall]");
  await p.evaluate(() => {
    media.pause();
    media.load();
    window.scrollTo(0, 0);
  });
  await p.waitForFunction(
    () => media.duration === 15 && media.videoWidth === 1080,
  );
  await p.screenshot({
    path: ".work/player-mobile.jpg",
    fullPage: true,
    type: "jpeg",
    quality: 90,
  });
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth),
    390,
  );
  assert.equal(
    await p.evaluate(() => document.querySelectorAll(".take").length),
    4,
  );
  await p.click("[data-mode=wide]");
  await p.waitForFunction(
    () => media.duration === 15 && media.videoWidth === 1920,
  );
  {
    await p.click("[data-mode=tall]");
    await p.click("[data-cut=launch]");
    await p.waitForFunction(
      () => media.duration === 55 && media.videoWidth === 1080,
    );
  }
  assert.deepEqual(problems, []);
  console.log(
    "Native MP4, FLAC handoff, heading, cue seeks and orientation PASS",
  );
} finally {
  await browser.close();
}
