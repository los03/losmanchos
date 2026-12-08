// beyin_template.html için bağımlılıksız "sahte DOM" smoke testi (jsdom YOK).
// Katı canvas stub'u: geçersiz renk / negatif yarıçap / NaN koordinat FIRLATIR —
// böylece gerçek çizim hataları (ör. '#9993a' gradient, donma) yakalanır.
// Kullanım: node tools/beyin_smoke.mjs [kareSayısı]   -> "SMOKE OK ..." + exit 0, hata -> exit 1.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";
import vm from "node:vm";

const HERE = dirname(fileURLToPath(import.meta.url));
const VCLK = { on: false, t: 0 };
const FRAMES = parseInt(process.argv[2] || "240", 10);

const HEX = /^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$/i;
function okColor(c) {
  if (typeof c !== "string") return false;
  c = c.trim();
  if (HEX.test(c)) return true;                 // #rgb / #rrggbb / #rrggbbaa
  if (c[0] === "#") return false;               // bozuk hex (ör. #9993a) -> HATA
  return /^(rgb|rgba|hsl|hsla)\(|^[a-z]+$/i.test(c); // adlı / fonksiyon renkler serbest
}
const num = (v) => (typeof v === "number" && isFinite(v));

function ctxStub() {
  const grad = { addColorStop(off, col) {
    if (!num(off)) throw new Error("addColorStop offset NaN: " + off);
    if (!okColor(col)) throw new Error("addColorStop geçersiz renk: " + JSON.stringify(col));
  } };
  const noop = () => {};
  const ctx = {
    save: noop, restore: noop, beginPath: noop, closePath: noop, fill: noop,
    stroke: noop, clip: noop, setLineDash: noop, fillRect: noop, clearRect: noop,
    strokeText: noop, fillText: noop, drawImage: noop, rect: noop,
    createRadialGradient() { return grad; }, createLinearGradient() { return grad; },
    measureText() { return { width: 8 }; },
    setTransform(a, b, c, d, e, f) { for (const v of [a, b, c, d, e, f]) if (!num(v)) throw new Error("setTransform NaN"); },
    moveTo(x, y) { if (!num(x) || !num(y)) throw new Error("moveTo NaN"); },
    lineTo(x, y) { if (!num(x) || !num(y)) throw new Error("lineTo NaN"); },
    quadraticCurveTo(a, b, c, d) { for (const v of [a, b, c, d]) if (!num(v)) throw new Error("quadraticCurveTo NaN"); },
    arc(x, y, r) { if (!num(x) || !num(y) || !num(r)) throw new Error("arc NaN"); if (r < 0) throw new Error("arc negatif yarıçap: " + r); },
    ellipse(x, y, rx, ry) { for (const v of [x, y, rx, ry]) if (!num(v)) throw new Error("ellipse NaN"); if (rx < 0 || ry < 0) throw new Error("ellipse negatif yarıçap"); },
  };
  // yazılabilir çizim özellikleri
  for (const p of ["fillStyle", "strokeStyle", "lineWidth", "font", "globalAlpha", "shadowColor", "shadowBlur", "lineCap", "lineJoin", "textAlign"]) ctx[p] = "";
  return ctx;
}

function el(tag) {
  const e = {
    tagName: tag, children: [], style: {}, dataset: {}, className: "", textContent: "",
    title: "", hidden: false, value: "", rows: 1, scrollTop: 0, scrollHeight: 100,
    offsetHeight: 300, clientHeight: 100,
    classList: { _s: new Set(),
      add(c) { this._s.add(c); }, remove(c) { this._s.delete(c); },
      toggle(c, f) { const has = this._s.has(c); const want = f === undefined ? !has : !!f; want ? this._s.add(c) : this._s.delete(c); return want; },
      contains(c) { return this._s.has(c); } },
    appendChild(c) { if (c && typeof c === "object") c._p = this; this.children.push(c); return c; },
    append(...cs) { for (const c of cs) { if (c && typeof c === "object") c._p = this; this.children.push(c); } },
    prepend(c) { if (c && typeof c === "object") c._p = this; this.children.unshift(c); return c; },
    removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); return c; },
    remove() { if (this._p) this._p.removeChild(this); }, removeAttribute: noop, setAttribute: noop, setPointerCapture: noop, releasePointerCapture: noop,
    addEventListener: noop, removeEventListener: noop, focus: noop,
    setProperty(k, v) { this.style[k] = v; }, getContext() { return ctxStub(); },
    querySelector() { return el("div"); }, querySelectorAll() { return []; },
    get childNodes() { return this.children; },
    get lastChild() { return this.children[this.children.length - 1] || null; },
    get firstChild() { return this.children[0] || null; },
  };
  e.style.setProperty = (k, v) => { e.style[k] = v; };
  return e;
}
const noop = () => {};

const elements = {};
const getEl = (id) => (elements[id] || (elements[id] = el("div")));
const canvasEl = el("canvas"); canvasEl.width = 800; canvasEl.height = 600;
elements["c"] = canvasEl;

let rafCb = null;
const sandbox = {
  console, Math, Date, JSON, Object, Array, Set, Map, String, Number, Boolean,
  isFinite, isNaN, parseInt, parseFloat, performance: { now: () => (VCLK.on ? VCLK.t : Date.now()) },
  requestAnimationFrame: (cb) => { rafCb = cb; return 1; },
  setInterval: () => 0, setTimeout: (fn) => 0, clearInterval: noop, clearTimeout: noop,
  devicePixelRatio: 2, innerWidth: 800, innerHeight: 600,
  addEventListener: noop, removeEventListener: noop,
  matchMedia: () => ({ matches: false, addEventListener: noop }),
  getComputedStyle: () => ({ color: "#e8eaf0" }),
  Path2D: function Path2D() { return {
    moveTo(x, y) { if (!num(x) || !num(y)) throw new Error("Path2D.moveTo NaN"); },
    lineTo(x, y) { if (!num(x) || !num(y)) throw new Error("Path2D.lineTo NaN"); },
    quadraticCurveTo(a, b, c, d) { for (const v of [a, b, c, d]) if (!num(v)) throw new Error("Path2D.quadraticCurveTo NaN"); },
    bezierCurveTo(a, b, c, d, e, f) { for (const v of [a, b, c, d, e, f]) if (!num(v)) throw new Error("Path2D.bezierCurveTo NaN"); },
    arc(x, y, r) { if (!num(x) || !num(y) || !num(r)) throw new Error("Path2D.arc NaN"); if (r < 0) throw new Error("Path2D.arc negatif yarıçap: " + r); },
    ellipse(x, y, rx, ry) { for (const v of [x, y, rx, ry]) if (!num(v)) throw new Error("Path2D.ellipse NaN"); if (rx < 0 || ry < 0) throw new Error("Path2D.ellipse negatif yarıçap"); },
    rect(x, y, w, h) { for (const v of [x, y, w, h]) if (!num(v)) throw new Error("Path2D.rect NaN"); },
    closePath: noop,
  }; },
  Option: function Option() { return { style: { color: "" } }; },
  TextDecoder: function TextDecoder() { return { decode: () => "" }; },
  fetch: () => Promise.resolve({ ok: false, status: 0, json: () => Promise.resolve({}), body: null }),
  sessionStorage: {}, location: { search: "" },
  localStorage: { _d: {}, getItem(k) { return this._d[k] ?? null; }, setItem(k, v) { this._d[k] = String(v); }, removeItem(k) { delete this._d[k]; } },
  document: {
    getElementById: getEl, createElement: el, body: el("body"), documentElement: el("html"),
    querySelector: () => (elements["tabs"] || (elements["tabs"] = el("div"))),
    querySelectorAll: () => [], addEventListener: noop, hidden: false,
    createDocumentFragment: () => el("frag"),
  },
};
sandbox.window = sandbox;
sandbox.globalThis = sandbox;
sandbox.devicePixelRatio = 2;

// --- örnek veri (çok yönlü: bölgeler, araçlar, dış düğümler, değişiklik/commit/pano/aktivite) ---
const DATA = {
  generated: "2026-11-28T12:00:00Z",
  stats: { nodes: 0, tools: 2, born_nodes: 0, born_edges: 0 },
  nodes: [
    { id: "losmanchos", kind: "mod", reg: "core", lines: 600, doc: "giriş" },
    { id: "agent.loop", kind: "mod", reg: "agent", lines: 1400, doc: "orkestratör" },
    { id: "agent.client", kind: "mod", reg: "agent", lines: 300, doc: "DeepSeek" },
    { id: "agent.memory", kind: "mod", reg: "agent", lines: 200 },
    { id: "agent.autopilot", kind: "mod", reg: "agent", lines: 250 },
    { id: "agent.evolution_engine", kind: "mod", reg: "agent", lines: 180 },
    { id: "tools.beyin_graph", kind: "mod", reg: "tools", lines: 700 },
    { id: "tool:find_nodes", kind: "tool", reg: "tool", set: "files", doc: "ara" },
    { id: "tool:shell", kind: "tool", reg: "tool", set: "code", doc: "kabuk" },
    { id: "ext:KULLANICI", kind: "ext", reg: "ext", lines: 0 },
    { id: "ext:LLM", kind: "ext", reg: "ext", lines: 0 },
    { id: "ext:GIT", kind: "ext", reg: "ext", lines: 0 },
    { id: "ajan:claude", kind: "ext", reg: "ext", lines: 0 },
    { id: "ajan:actions", kind: "ext", reg: "ext", lines: 0 },
    { id: "ajan:termux", kind: "ext", reg: "ext", lines: 0 },
  ],
  edges: [
    { s: "losmanchos", t: "agent.loop", k: "def" },
    { s: "agent.loop", t: "agent.client", k: "def" },
    { s: "agent.loop", t: "agent.memory", k: "def" },
    { s: "agent.loop", t: "agent.autopilot", k: "def" },
    { s: "agent.loop", t: "tool:find_nodes", k: "tool" },
    { s: "agent.loop", t: "tool:shell", k: "tool" },
    { s: "agent.evolution_engine", t: "agent.loop", k: "def" },
    { s: "tools.beyin_graph", t: "agent.loop", k: "def" },
  ],
  signals: [
    { ts: 1795850000, in: 1200, out: 800, ok: true, purpose: "plan", model: "deepseek", secs: 1.2 },
    { ts: 1795850100, in: 600, out: 200, ok: false, purpose: "düzelt", model: "deepseek", secs: 0.8 },
  ],
  events: [{ kind: "tool", name: "find_nodes", ts: 1795850050, ok: true, secs: 0.3 }],
  usage: { "agent.loop": 5, "agent.client": 3 },
  changes: {
    dirty: [{ f: "agent/loop.py", add: 12, del: 3, m: "agent.loop" }],
    commits: [{ h: "abc1234", s: "live: iş", ts: "2026-11-28T11:55:00+00:00", src: "claude",
      files: [{ f: "agent/loop.py", add: 10, del: 2, m: "agent.loop" }], r: false }],
  },
  board: [{ ts: "2026-11-28T11:50:00+00:00", ev: "claim", id: "ab12", who: "termux-x" }],
  agents: { termux: { id: "ab12", text: "iş yapılıyor" } },
  activity: {
    KULLANICI: { on: true, age: 2 }, LLM: { on: true, ok: false, age: 1, text: "plan" },
    claude: { on: true, age: 3, text: "düzenliyor" }, actions: { on: false, age: 120 },
    termux: { on: true, age: 1 },
  },
  say: [{ id: "agent.loop", ts: Math.floor(Date.now() / 1000), text: "merhaba", focus: ["agent.loop"] }],
  evrim: { gen: 2, steps: [
    { ts: "2026-11-28T11:40:00Z", action: "done", msg: "", id: "g1", idea: "testsiz modüle test ekle", gen: 1 },
    { ts: "2026-11-28T11:50:00Z", action: "fail", msg: "test kapısı kırmızı", id: "g2", idea: "x refactor", gen: 1 },
    { ts: "2026-11-28T11:55:00Z", action: "done", msg: "", id: "g3", idea: "ölü kod temizliği", gen: 2 },
  ] },
  ortam: { venue: "termux", bins: ["git", "python", "node"], termux: { notification: true, torch: true, "camera-info": true },
    aygitlar: { kamera: ["/dev/video0"], ses: true }, ag: { proxy: false, beklenen_erisim: "açık (telefon ağı)" },
    disdunya: { web_getir: "httpx", tarayici: ["termux-open-url"], mcp: ["losmanchos"] },
    yetki: { sir_env_var: ["GH_TOKEN", "DEEPSEEK_TOKEN"], yazilabilir_kok: true }, ts: "2026-11-28T12:00:00Z" },
  kapasite: { venues: {
      termux: { venue: "termux", termux: ["notification", "torch"], aygitlar: ["kamera"], ag: "açık (telefon ağı)" },
      "github-actions": { venue: "github-actions", termux: [], aygitlar: [], ag: "açık (internet + sırlar)" },
      sandbox: { venue: "sandbox", termux: [], aygitlar: [], ag: "allowlist (paket depoları + GitHub)" },
    }, bus: [
      { id: "a1", ts: "2026-11-28T12:01:00Z", venue: "termux", ok: true, out: "pil %87 · CHARGING", kind: "tool" },
      { id: "a2", ts: "2026-11-28T12:02:00Z", venue: "termux", ok: false, out: "reddedildi: guard 'block'", kind: "shell" },
    ] },
  cam: { latest: "los_1795900289.jpg", list: ["los_1795900289.jpg", "los_1795899911.jpg"] },
};

// --- script'i şablondan çıkar, DATA/LIVE enjekte et, çalıştır ---
const html = readFileSync(join(HERE, "beyin_template.html"), "utf-8");
const i = html.indexOf("<script>"), j = html.lastIndexOf("</script>");
if (i < 0 || j < 0) { console.error("script bulunamadı"); process.exit(1); }
let code = html.slice(i + "<script>".length, j);
code = code.replace(/<\/script>\s*<script>/g, "\n;\n");   // mercek bloğu ayrı <script>: tek betik olarak birleştir
code = code.replace("/*DATA*/null", JSON.stringify(DATA)).replace("/*LIVE*/false", "false");
code += "\n;try{globalThis.__N=N;globalThis.__draw=draw;globalThis.__ex={" +
  "palRender:typeof palRender==='function'?palRender:null," +
  "focusNode:typeof focusNode==='function'?focusNode:null," +
  "info:typeof info==='function'?info:null," +
  "showCmd:typeof showCmd==='function'?showCmd:null," +
  "setComm:(v)=>{commMode=v}," +
  "emit:typeof emit==='function'?emit:null," +
  "toolEv:typeof toolEv==='function'?toolEv:null," +
  "renderTL:typeof renderTL==='function'?renderTL:null," +
  "replay:typeof replay==='function'?replay:null," +
  "healthChip:typeof healthChip==='function'?healthChip:null," +
  "stability:typeof stability==='function'?stability:null," +
  "renderEvrim:typeof renderEvrim==='function'?renderEvrim:null," +
  "updateEv:typeof updateEv==='function'?updateEv:null," +
  "renderOrtam:typeof renderOrtam==='function'?renderOrtam:null," +
  "updateOrt:typeof updateOrt==='function'?updateOrt:null," +
  "updateCam:typeof updateCam==='function'?updateCam:null," +
  "camRes:typeof camRes==='function'?camRes:null," +
  "camOp:typeof camOp==='function'?camOp:null," +
  "stageShow:typeof stageShow==='function'?stageShow:null};}catch(_){}";

try {
  vm.createContext(sandbox);
  vm.runInContext(code, sandbox, { timeout: 8000 });
  if (typeof rafCb !== "function") throw new Error("requestAnimationFrame(draw) kurulmadı");
  let ts = 1000;
  for (let f = 0; f < FRAMES; f++) { rafCb(ts); ts += 16; }
  if (sandbox.__draw && sandbox.__draw.err) throw new Error("draw() çizim hatası yakalandı (donar)");
  const n = (sandbox.__N && sandbox.__N.length) || 0;
  if (!n) throw new Error("düğüm yüklenmedi (N boş) — veri/DOM stub sorunu");
  // etkileşim denemesi: palet arama + odak + info (çalışma-anı hataları yakalansın)
  const ex = sandbox.__ex || {};
  if (ex.palRender) { ex.palRender("loop"); ex.palRender("agent"); ex.palRender(""); }
  if (ex.focusNode) ex.focusNode("agent.loop");
  if (ex.showCmd) Promise.resolve(ex.showCmd("agent.loop göster")).catch(() => {});
  if (ex.setComm) ex.setComm(true);                     // topluluk modu halolarını çizdir
  // zaman tüneli + replay: olay kaydı + panel render + oynat
  if (ex.emit) { ex.emit({ in: 900, out: 300, ok: true, purpose: "plan", model: "deepseek" }); ex.emit({ in: 200, out: 50, ok: false, purpose: "x" }); }
  if (ex.toolEv) ex.toolEv({ name: "find_nodes", ok: true, secs: 0.2 });
  if (ex.stageShow) {                                     // mesaj hikâyesi: 6 adımın hepsi hatasız çalışmalı
    for (const st of ["mesaj", "niyet", "yonlendirici", "llm", "arac", "cevap"])
      ex.stageShow({ kind: "stage", step: st, why: "neden " + st, turn: 1, preview: "merhaba" });
    if (!elements["story"] || !String(elements["story"].innerHTML || "").includes("Reply ready"))
      throw new Error("hikaye kartı render edilmedi");
  }
  // B (bitiş animasyonu): sanal saatle cevap sonrası yeşil dalga + banner (FIN) kurulmalı, çizim hatasız
  if (ex.stageShow && sandbox.__fin) {
    VCLK.on = true; VCLK.t = Date.now();
    for (const st of ["mesaj", "niyet", "yonlendirici", "llm", "arac", "cevap"])
      ex.stageShow({ kind: "stage", step: st, why: "neden " + st, turn: 2, preview: "merhaba" });
    for (let f = 0; f < 3000 && !sandbox.__fin(); f++) { VCLK.t += 16; rafCb(VCLK.t); }
    const fin = sandbox.__fin();
    if (!fin || !(fin.nodes >= 1) || fin.sec == null) throw new Error("bitiş animasyonu (FIN) başlamadı");
    for (let f = 0; f < 120; f++) { VCLK.t += 16; rafCb(VCLK.t); }
    if (sandbox.__draw && sandbox.__draw.err) throw new Error("bitiş animasyonu çizim hatası");
    VCLK.on = false;
  }
  elements["tl"].hidden = false;
  if (ex.renderTL) ex.renderTL();
  elements["evp"].hidden = false;
  if (ex.updateEv) ex.updateEv();
  if (ex.renderEvrim) ex.renderEvrim();
  elements["ortp"].hidden = false;
  if (ex.updateOrt) ex.updateOrt();
  if (ex.renderOrtam) ex.renderOrtam();
  if (ex.updateCam) ex.updateCam();
  if (ex.camRes) ex.camRes("test sonuç");                 // kamera sonuç kutusu
  if (ex.camOp) Promise.resolve(ex.camOp("/goru", "camsee", "bak")).catch(() => {});  // vision/OCR butonu (fetch stub)
  if (ex.replay) ex.replay();
  if (ex.healthChip) Promise.resolve(ex.healthChip()).catch(() => {});
  if (ex.stability) { const st = ex.stability(); if (st != null && (st < 0 || st > 1)) throw new Error("stability aralık dışı: " + st); }
  for (let f = 0; f < 60; f++) { rafCb(ts); ts += 16; }
  if (sandbox.__draw && sandbox.__draw.err) throw new Error("etkileşim sonrası çizim hatası");
  if (ex.setComm) ex.setComm(false);
  console.log(`SMOKE OK · ${n} düğüm · ${FRAMES} kare · çizim hatasız`);
  process.exit(0);
} catch (e) {
  console.error("SMOKE FAIL:", e && e.message ? e.message : e);
  if (process.env.SMOKE_STACK && e && e.stack) console.error(e.stack);
  process.exit(1);
}
