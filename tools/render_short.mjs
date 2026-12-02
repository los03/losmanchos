// Beyin sayfasını dikey YouTube Short mp4'e render eder (chromium + ffmpeg).
// Kullanım: node tools/render_short.mjs [html] [out.mp4] [saniye]
// Kareler gerçek-zaman yakalanır; gerçek fps ölçülüp ffmpeg'e verilir (akıcı oynatım).
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync } from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");

const HTML = path.resolve(process.argv[2] || "reports/beyin-demo.html");
const OUT = path.resolve(process.argv[3] || "reports/beyin-short.mp4");
const SECS = parseInt(process.argv[4] || "20", 10);
const W = 1080, H = 1920, CW = 540, CH = 960, DIR = "/tmp/beyin_frames";

rmSync(DIR, { recursive: true, force: true });
mkdirSync(DIR, { recursive: true });

const b = await chromium.launch({ args: ["--force-color-profile=srgb"] });
const pg = await b.newPage({ viewport: { width: CW, height: CH }, deviceScaleFactor: 2 });
await pg.emulateMedia({ colorScheme: "dark" });
await pg.goto("file://" + HTML);
await pg.waitForTimeout(1800);                       // init + ilk kareler

const t0 = Date.now();
let n = 0;
while (Date.now() - t0 < SECS * 1000) {
  await pg.screenshot({ path: `${DIR}/f${String(n).padStart(4, "0")}.png` });
  n++;
}
const fps = Math.max(1, Math.round((n / (Date.now() - t0)) * 1000));
await b.close();
console.log(`${n} kare · ~${fps} fps · ${SECS}s`);

execFileSync("ffmpeg", [
  "-y", "-framerate", String(fps), "-i", `${DIR}/f%04d.png`,
  "-c:v", "libx264", "-preset", "medium", "-crf", "20",
  "-pix_fmt", "yuv420p", "-movflags", "+faststart",
  "-vf", `scale=${W}:${H}:flags=lanczos`, OUT,
], { stdio: "inherit" });
console.log("mp4:", OUT);
