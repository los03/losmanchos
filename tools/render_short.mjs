// Beyin sayfasını YouTube Shorts (1080x1920, 30 fps, h264+aac, <=60 sn) mp4'e render eder.
// Kullanım: node tools/render_short.mjs [html] [out.mp4] [saniye]
// Playwright sanal saati (page.clock) kullanır: her kare tam 1/30 sn ilerler -> akıcı, runner hızından bağımsız.
import { execFileSync } from "node:child_process";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";
const { chromium } = createRequire(import.meta.url)("playwright");
// Hata GitHub annotation olarak da yazilir (::error::) -> log indirilemese bile API'den okunur.
const ann = (m) => console.log("::error::" + String(m).replace(/\s+/g, " ").slice(0, 600));
process.on("uncaughtException", (e) => { ann("uncaught: " + (e && e.stack || e)); process.exit(1); });
process.on("unhandledRejection", (e) => { ann("rejection: " + (e && e.stack || e)); process.exit(1); });

const HTML = path.resolve(process.argv[2] || "reports/beyin-demo.html");
const OUT = path.resolve(process.argv[3] || "reports/beyin-short.mp4");
const SECS = Math.min(900, parseInt(process.argv[4] || "40", 10));   // en cok 900 sn; gorev bitince erken kesilir (Short icin <=178 ver)
const PREVIEW = process.argv[5] === "onizleme";
const FPS = 30, DIR = process.env.FRAMES_DIR || "/tmp/beyin_frames";
rmSync(DIR, { recursive: true, force: true });
mkdirSync(DIR, { recursive: true });

const b = await chromium.launch({ args: ["--force-color-profile=srgb"] });
const pg = await b.newPage({ viewport: { width: 540, height: 960 }, deviceScaleFactor: 2 });   // 1080x1920 çıktı
await pg.emulateMedia({ colorScheme: "dark" });
pg.on("pageerror", (e) => ann("pageerror: " + (e && e.stack || e)));
await pg.clock.install({ time: 0 });
const Q = ["short", "dur=" + SECS];
if (process.env.VIDEO_S) Q.push("s=" + encodeURIComponent(process.env.VIDEO_S));
if (process.env.VIDEO_HIZ) Q.push("hiz=" + encodeURIComponent(process.env.VIDEO_HIZ));
if (process.env.VIDEO_BASLIK) Q.push("baslik=" + encodeURIComponent(process.env.VIDEO_BASLIK));
if (process.env.VIDEO_GOREV) Q.push("gorev=" + encodeURIComponent(process.env.VIDEO_GOREV));
await pg.goto("file://" + HTML + "?" + Q.join("&"));
await pg.clock.runFor(1800);
if (PREVIEW) {                                   // hizli kontrol: yalniz birkac kare, video yok
  let at = 0;
  for (const sec of [1, 3, 6, 8, 11, 14, 18, 22, 27]) {
    await pg.clock.runFor((sec - at) * 1000); at = sec;
    await pg.screenshot({ path: path.join(path.dirname(OUT), `kare${sec}.png`) });
  }
  await b.close(); console.log("onizleme kareleri hazir"); process.exit(0);
}
const N = SECS * FPS, HOLD = parseFloat(process.env.VIDEO_HOLD || "3.5"), OUTRO_HOLD = parseFloat(process.env.VIDEO_OUTRO || "5.5");   // gorev bitince (bitis bandi) HOLD sn sonra video BITER
let used = N, finAt = -1, fin0 = -1;
for (let i = 0; i < N; i++) {
  await pg.clock.runFor(1000 / FPS);
  await pg.screenshot({ path: `${DIR}/f${String(i).padStart(4, "0")}.jpg`, type: "jpeg", quality: 92 });
  if (finAt < 0 && i % 4 === 0 && await pg.evaluate(() => !!(window.__outro && window.__outro()))) finAt = i;   // bitis ekrani (yalniz filigran) basladi
  if (finAt >= 0 && i >= finAt + Math.round(OUTRO_HOLD * FPS)) { used = i + 1; break; }
  if (fin0 < 0 && i % 4 === 0 && await pg.evaluate(() => !!(window.__fin && window.__fin()))) fin0 = i;   // yedek: bitis bandi var ama bitis ekrani gelmediyse HOLD+8 sn sonra kes
  if (finAt < 0 && fin0 >= 0 && i >= fin0 + Math.round((HOLD + 8) * FPS)) { used = i + 1; break; }
}
const REAL = Math.ceil(used / FPS);
const SFX = await pg.evaluate(() => window.__sfx || []);   // sayfa sesi (sanal saat ms)
await b.close();
writeFileSync("/tmp/sfx.json", JSON.stringify(SFX));
execFileSync("python3", ["-m", "tools.sfx_render", "/tmp/sfx.json", "/tmp/sfx.wav", "--offset", "1800", "--dur", String(REAL)], { stdio: "inherit" });
console.log(`${used} kare · ${FPS} fps · ${REAL}s (en çok ${SECS}s; görev bitince kesildi: ${used < N})`);

execFileSync("ffmpeg", [
  "-y", "-framerate", String(FPS), "-i", `${DIR}/f%04d.jpg`,
  "-i", "/tmp/sfx.wav", "-shortest",
  "-c:v", "libx264", "-preset", process.env.X264_PRESET || "medium", "-crf", "18", "-pix_fmt", "yuv420p",
  "-ac", "2", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart",
  "-vf", "scale=1080:1920:flags=lanczos,setsar=1", OUT,
], { stdio: "inherit" });
for (const t of [4, 9, 16, 28]) {
  if (t < REAL) execFileSync("ffmpeg", ["-y", "-ss", String(t), "-i", OUT, "-frames:v", "1", path.join(path.dirname(OUT), `kare${t}.png`)], { stdio: "ignore" });
}
console.log("mp4:", OUT);
