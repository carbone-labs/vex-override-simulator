"use strict";
// Yayınlanan sürüm. null iken düğme GitHub sayfasına gider ve hazırlandığı yazılır. ozet: kurulum dosyasının SHA-256 değeri.
const SURUM = {
  no: "1.0.0", mb: 147,
  adres: "https://github.com/carbone-labs/vex-override-simulator/releases/download/v1.0.0/Synapse-Kurulum.exe",
  ozet: "8599ce9783f4c86a88620973bab1aed38d911186f6e5e0639d2d03ce79e5c71b",
};

const EN = {
  n_neler: "What it does", n_sinir: "Its limits", n_kur: "Install", n_kod: "Source code",
  h1: "Test your autonomous without the robot next to you",
  giris: "Synapse brings the VEX V5 Override field and your robot to life on your computer in a physics simulation. You write VEXcode C++ or Python; the robot plays, and you see the score and AWP worked out by the rules.",
  indir: "Download for Windows", ucretsiz: "Free, no account needed. Runs VEXcode code only; PROS and LemLib are not supported.",
  planyazi: "The ready-made AWP sample, recorded from the simulation. Drag the bar: in 15 seconds two robots turn two toggles and fill two goals.",
  h_neler: "Your code, your field and your result in one window",
  f_kod: "Every task in the timeline carries the same number as the lines of code that do it. Click a task: the match rewinds to that moment and the lines are marked.",
  i1: "Your own robot", i1a: "Load your STEP or STL file and point out the wheels, lift and claw. No CAD? Enter ruler measurements. Correct speed and mass with real measurements, or from a video you filmed.",
  i2: "100 trials", i2a: "The autonomous is played a hundred times; each time the starting place, battery, motor power, floor and piece positions change a little. You get how often the AWP came, and why it didn't when it didn't.",
  i3: "2v2 match", i3a: "Four robots on one field, each running its own code. Score, the 12-point autonomous bonus and collisions.",
  i4: "60-second Skills", i4a: "The Skills layout and scoring, with optional red loaders and the GPS sensor.",
  i5: "Code generator", i5a: "Tries plans that suit your robot, or turns the route you draw on the field into code. You can choose the start and task conditions, and your partner's existing code can stay as it is. If it misses too often, it fine-tunes speed and turns.",
  i9: "Sensors", i9a: "Place distance, optical, rotation and line sensors on a picture of your robot; your code reads the value they really measure.",
  i10: "Compare runs", i10a: "Play earlier versions of your code side by side: which is faster, where points were lost, which lines changed.",
  i6: "Placement sheet", i6a: "An A4 page showing how far the robot sits from the wall and the corner. Print it and take it to the field.",
  i7: "Share in one file", i7a: "Put the robot, code and starting position in one file; your alliance partner opens it in their own Synapse.",
  i8: "Real matches", i8a: "Event and team results, with your own VEX Events access key.",
  f_mac: "2v2 match", f_ur: "Code generator: draw the route, the program writes the code",
  h_sinir: "What a simulation can't know",
  s1: "Worn tiles and wheels, a weak battery, a loose chain: you still have to test on the field. Synapse cuts down the number of tries, it does not replace the real one.",
  s2: "Motor and friction values of the built-in robots are calculated. Until you measure your own robot, times can be off by a few tenths of a second.",
  s3: "Not every VEXcode feature is there. On an unsupported line the program stops and tells you the line number. PROS projects do not open directly.",
  s4: "There is no driver control period; only the 15-second autonomous and the 60-second autonomous Skills run.",
  h_kur: "Install", k1: "Download the setup file and double-click it.",
  k2: "Windows may warn about an unknown publisher, because the file is not signed with a paid certificate. Choose \"More info\", then \"Run anyway\". You can check that the file is unchanged with the SHA-256 value below.",
  k3: "Open Synapse and press \"Watch the sample autonomous\".",
  gerek: "Windows 10 or 11 (64-bit), 8 GB of memory, 700 MB of free space. If you uninstall, your projects stay in Documents\\Synapse.",
  alt: "Synapse is an independent project. It is not affiliated with VEX Robotics, the REC Foundation or Innovation First; VEX and VEX V5 are trademarks of their owners.",
};
const SOZ = {
  tr: { oynat: "Oynat", dur: "Durdur", bekle: "Kurulum dosyası hazırlanıyor.", sag: "Assembly 2", sol: "Örnek robot", zaman: "Zaman", baslik: "Synapse: VEX V5 Override otonom simülatörü" },
  en: { oynat: "Play", dur: "Pause", bekle: "The setup file is being prepared.", sag: "Assembly 2", sol: "Sample robot", zaman: "Time", baslik: "Synapse: autonomous simulator for VEX V5 Override" },
};
const $ = (s) => document.querySelector(s);
const TR = {};
document.querySelectorAll("[data-m]").forEach((e) => { TR[e.dataset.m] = e.textContent; });
let dil = "tr", kare = 0, oynuyor = false, son = 0;

// ---------------------------------------------------------------- saha planı
const NS = "http://www.w3.org/2000/svg", K = 640, PAY = 22, O = (K - 2 * PAY) / (2 * VERI.ic);
const X = (x) => K / 2 + x * O, Y = (y) => K / 2 - y * O;
const RENK = { R: "var(--kirmizi)", B: "var(--mavi)", Y: "var(--sari)" };
const svg = $("#plan");
function ekle(ad, oz, ust = svg) {
  const e = document.createElementNS(NS, ad);
  for (const k in oz) e.setAttribute(k, oz[k]);
  return ust.appendChild(e);
}
const cizgi = (x1, y1, x2, y2, oz) => ekle("line", { x1: X(x1), y1: Y(y1), x2: X(x2), y2: Y(y2), ...oz });
function altigen(x, y, r) {
  return Array.from({ length: 6 }, (_, j) => `${X(x) + r * Math.cos(j * Math.PI / 3)},${Y(y) + r * Math.sin(j * Math.PI / 3)}`).join(" ");
}
const TG = {}, ROBOT = [], PARCA = [], IZ = [];
(function ciz() {
  const I = VERI.ic, c = "var(--cizgi)";
  for (let i = 1; i < 6; i++) {
    const t = -I + (i * 2 * I) / 6;
    cizgi(t, -I, t, I, { stroke: "var(--ince)" }); cizgi(-I, t, I, t, { stroke: "var(--ince)" });
  }
  cizgi(-I, I, I, -I, { stroke: c, "stroke-dasharray": "6 5" });
  const o = VERI.orta;
  ekle("polygon", { points: [[-o, 0], [0, o], [o, 0], [0, -o]].map(([a, b]) => `${X(a)},${Y(b)}`).join(" "), fill: "none", stroke: c, "stroke-dasharray": "6 5" });
  ekle("rect", { x: X(-I), y: Y(I), width: 2 * I * O, height: 2 * I * O, fill: "none", stroke: c, "stroke-width": 2.5 });
  for (const [x, y] of VERI.bardak) ekle("rect", { x: X(x) - 6, y: Y(y) - 6, width: 12, height: 12, fill: "none", stroke: c });
  for (const [x, y, h, e] of VERI.pin) {
    if (Math.abs(e[2]) < .5) {
      cizgi(x, y, x + e[0] * .08, y + e[1] * .08, { stroke: RENK[h[0]], "stroke-width": 2.5 });
      cizgi(x, y, x - e[0] * .08, y - e[1] * .08, { stroke: RENK[h[1]], "stroke-width": 2.5 });
    } else ekle("circle", { cx: X(x), cy: Y(y), r: 3.6, fill: "none", stroke: RENK[h[e[2] > 0 ? 0 : 1]] || c, "stroke-width": 1.5 });
  }
  for (const [x, y, r] of VERI.goal) ekle("polygon", { points: altigen(x, y, 14), fill: "none", stroke: RENK[r], "stroke-width": 1.8 });
  const b = VERI.tg / 2;
  for (const [ad, x, y] of [["left", -I, 0], ["bottom", 0, -I], ["right", I, 0], ["top", 0, I]])
    TG[ad] = ekle("rect", { x: X(x) - (x ? 6 : b * O), y: Y(y) - (x ? b * O : 6), width: x ? 12 : 2 * b * O, height: x ? 2 * b * O : 12, stroke: c, "stroke-width": 1.5 });
  VERI.robot.forEach(() => IZ.push(ekle("polyline", { fill: "none", stroke: "var(--olcu)", "stroke-width": 2 })));
  VERI.robot.forEach((_, i) => {
    const g = ekle("g", {}), [ar, on, sa, so] = VERI.ayak[i];
    ekle("rect", { x: ar * O, y: -so * O, width: (on - ar) * O, height: (so - sa) * O, fill: "var(--kagit)", stroke: "var(--koyu)", "stroke-width": 2.2 }, g);
    ekle("path", { d: `M0 0H${on * O * .8}m-8 -6l8 6l-8 6`, fill: "none", stroke: "var(--koyu)", "stroke-width": 1.8 }, g);
    const ad = ekle("text", { "text-anchor": "middle", fill: "var(--koyu)", stroke: "var(--kagit)", "stroke-width": 4, "paint-order": "stroke" });
    ad.textContent = i ? SOZ.tr.sol : SOZ.tr.sag;
    ROBOT.push([g, ad]);
  });
  VERI.parca.forEach((_, i) => {
    const g = ekle("g", {});
    if (VERI.parca_tur[i] !== "pin") ekle("rect", { x: -7, y: -7, width: 14, height: 14, fill: "var(--koyu)" }, g);
    ekle("circle", { r: 4.5, fill: VERI.parca_tur[i] === "pin" ? "var(--kirmizi)" : "#e8c23e", stroke: "var(--koyu)" }, g);
    PARCA.push(g);
  });
})();
const TG_RENK = { "1": "var(--kirmizi)", "0": "#e8c23e", "-1": "var(--mavi)" };
function goster(n) {
  kare = Math.max(0, Math.min(VERI.puan.length - 1, n));
  VERI.robot.forEach((r, i) => {
    const [x, y, a] = r[kare], [g, ad] = ROBOT[i];
    g.setAttribute("transform", `translate(${X(x)} ${Y(y)}) rotate(${-a * 180 / Math.PI})`);
    const asagi = y > VERI.ic * .8;
    ad.setAttribute("x", Math.max(60, Math.min(K - 60, X(x)))); ad.setAttribute("y", Y(y) + (asagi ? 54 : -46));
    IZ[i].setAttribute("points", r.slice(0, kare + 1).map(([p, q]) => `${X(p)},${Y(q)}`).join(" "));
  });
  VERI.parca.forEach((p, i) => PARCA[i].setAttribute("transform", `translate(${X(p[kare][0])} ${Y(p[kare][1])})`));
  for (const k in TG) TG[k].setAttribute("fill", TG_RENK[VERI.toggle[kare][k]]);
  $("#zaman").value = kare;
  const t = Math.min(VERI.sure, kare * VERI.dt).toFixed(1);
  $("#saat").textContent = (dil === "tr" ? t.replace(".", ",") : t) + " s";
  $("#zaman").setAttribute("aria-valuetext", $("#saat").textContent + ", " + VERI.puan[kare]);
  $("#puan").textContent = VERI.puan[kare];
}
function dongu(z) {
  if (!oynuyor) return;
  const n = Math.floor((z - son) / (VERI.dt * 1000));
  if (n > 0) { son += n * VERI.dt * 1000; goster(kare + n); }
  if (kare >= VERI.puan.length - 1) return oynat(false);
  requestAnimationFrame(dongu);
}
function oynat(v) {
  oynuyor = v;
  $("#oynat").textContent = SOZ[dil][v ? "dur" : "oynat"];
  if (v) {
    if (kare >= VERI.puan.length - 1) goster(0);
    son = performance.now();
    requestAnimationFrame(dongu);
  }
}
$("#zaman").max = VERI.puan.length - 1;
$("#zaman").addEventListener("input", (e) => { oynat(false); goster(+e.target.value); });
$("#oynat").addEventListener("click", () => oynat(!oynuyor));

// ---------------------------------------------------------------- dil ve indirme
function dilSec(d) {
  dil = d;
  document.documentElement.lang = d;
  document.title = SOZ[d].baslik;
  document.querySelectorAll("[data-m]").forEach((e) => { e.textContent = (d === "en" ? EN : TR)[e.dataset.m]; });
  document.querySelectorAll("[data-g]").forEach((e) => { e.src = `gorsel/${e.dataset.g}_${d}.webp`; });
  $("#dil").textContent = d === "tr" ? "English" : "Türkçe";
  $("#dil").lang = d === "tr" ? "en" : "tr";
  $("#zaman").setAttribute("aria-label", SOZ[d].zaman);
  $("#oynat").textContent = SOZ[d][oynuyor ? "dur" : "oynat"];
  $("#surum").textContent = SURUM ? `${SURUM.no}, ${SURUM.mb} MB` : SOZ[d].bekle;
  $("#ozet").textContent = SURUM ? `SHA-256: ${SURUM.ozet}` : "";
  goster(kare);
}
$("#dil").addEventListener("click", () => {
  dilSec(dil === "tr" ? "en" : "tr");
  try { localStorage.setItem("dil", dil); } catch { /* gizli pencere */ }
});
if (SURUM) document.querySelectorAll("[data-indir]").forEach((e) => { e.href = SURUM.adres; });
let ilk = null;
try { ilk = localStorage.getItem("dil"); } catch { /* gizli pencere */ }
dilSec(ilk || (navigator.language.toLowerCase().startsWith("tr") ? "tr" : "en"));
if (matchMedia("(prefers-reduced-motion: reduce)").matches) goster(VERI.puan.length - 1); else oynat(true);
