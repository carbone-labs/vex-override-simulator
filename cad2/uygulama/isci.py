"""Arka plan işleri (ayrı süreçlerde, arayüz donmasın): 100 deneme testi ve video kaydı."""
import json
import math
import os
import re
import sys

import numpy as np

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from vexsim.sartlar import JITTER, cek      # noqa: E402

KAMERA = dict(lookat=(-0.40, -0.75, 0.0), distance=3.6, azimuth=90.0, elevation=-60.0)   # planla aynı yön: alt duvar altta

_cache = {}
ANAHTAR = ("OTURMADI", "İHLAL", "DEVRİLDİ", "HATASI", "duvara")       # başarısızlığı açıklayan olaylar


def _proje(klasor, veri):
    from vexsim.proje import Proje
    return Proje(klasor, veri)


def olcum_simdiki(robot):
    from vexsim import olcum
    return olcum.simdiki(robot)


def olcum_ayarla(robot, olcu):
    from vexsim import olcum
    return olcum.ayarla(robot, olcu)


def skills_kos(R):
    """60 saniyeyi oynat; programlar bitip sahadaki her şey 2 saniye durunca kalan süreyi beklemeden bitir (sonuç değişmez)."""
    m, sure, durgun = R.match, R.match.seconds, 0.0
    try:
        while not R.over:
            t = m.t
            R.tick()
            durgun = durgun + m.t - t if all(p is None or p.done for p in R.progs) and float(np.abs(m.data.qvel).max()) < .02 else 0.0
            if durgun > 2.0:
                m.seconds = m.t
    finally:
        m.seconds = sure
    return m.result


def deneme(klasor, veri, kaynaklar, tohumlar):
    """Verilen tohumlarla birer deneme. Model süreç başına bir kez kurulur, sonra yalnız sıfırlanır.
    Dönen: [(tohum, başlangıçlar, sonuç)]"""
    from vexsim.robots.kayitli import surum
    pr = _proje(klasor, veri)
    anahtar = (tuple((r["robot"], surum(r["robot"])) for r in pr.robotlar), tuple(bool(r.get("on_yukleme")) for r in pr.robotlar), pr.sure, pr.awp, pr.skills,
               json.dumps([pr.veri.get("yukleyiciler"), [[r.get("gps"), r.get("sensorler")] for r in pr.robotlar]], sort_keys=True))
    mac = _cache.get(anahtar)
    if mac is None:
        _cache.clear()
        mac = _cache[anahtar] = pr.mac(visual=False)
    mac.duvar_serbest = pr.duvarsizlar()
    out = []
    mac.reset(pr.baslangiclar())
    duvar = [mac.duvar_ekseni(i) for i in range(len(pr.robotlar))]      # duvara yaslı robot: hata yalnız duvar boyunca
    for t in tohumlar:
        rng = np.random.default_rng(t)
        starts = pr.baslangiclar(None if t == 0 else JITTER, rng, duvar)
        mac.reset(starts, cek(t, len(starts)))
        try:
            R = pr.kosucu(mac, kaynaklar)
            res = skills_kos(R) if mac.skills else R.run()
            hatalar = [f"r{i} program hatası: {p.error}" for i, p in enumerate(R.progs) if p and p.error]
            if hatalar:
                res = dict(res, awp=False, neden=hatalar + list(res.get("neden") or []))
        except Exception as e:                       # sözdizimi hatası: tüm denemeler aynı hatayı verir
            res = dict(awp=False, puan=0, neden=[f"program hatası: {e}"], yarim=0, goal=0)
        res = {k: v for k, v in res.items() if k != "temas"} | dict(temas={f"{a}": b for a, b in (res.get("temas") or {}).items()})
        res["ayrinti"] = [f"{t:.2f} s: {x}" for t, x in mac.events if any(k in x for k in ANAHTAR)]
        out.append((t, [tuple(map(float, s)) for s in starts], res))
    return out


def mac_deneme(kadro, sure, awp, tohumlar):
    """2'ye 2 maçın sapmalı denemeleri. Dönen: [(tohum, başlangıçlar, sonuç)]; sonuçta ittifak/bonus/kazanan ve program hataları."""
    from vexsim.proje import Karsilasma
    from vexsim.robots.kayitli import surum
    K = Karsilasma(kadro, sure, awp)
    anahtar = ("mac", tuple((u["robot"], surum(u["robot"]), u["on_yukleme"], u["ittifak"], json.dumps([u.get("gps"), u.get("sensorler")], sort_keys=True)) for u in kadro), sure, awp)
    mac = _cache.get(anahtar)
    if mac is None:
        _cache.clear()
        mac = _cache[anahtar] = K.mac(visual=False)
    mac.duvar_serbest = K.duvarsizlar()
    mac.reset(K.baslangiclar())
    duvar = [mac.duvar_ekseni(i) for i in range(len(kadro))]
    out = []
    for t in tohumlar:
        starts = K.baslangiclar(None if t == 0 else JITTER, np.random.default_rng(t), duvar)
        mac.reset(starts, cek(t, len(starts)))
        R = K.kosucu(mac)                    # derleme hatası çağırana yükselir
        r = R.run()
        R.kapat()
        hata = [f"r{i} program hatası: {p.error}" for i, p in enumerate(R.progs) if p and p.error]
        out.append((t, [tuple(map(float, s)) for s in starts], dict(ittifak=r["ittifak"], bonus=r["bonus"], kazanan=r["kazanan"], hata=hata)))
    return out


def ozet(sonuclar):
    """Deneme listesinden özet (tohum 0 = nominal, hariç)."""
    from collections import Counter
    rs = [r for t, s, r in sonuclar if t != 0]
    n = len(rs)
    if not n:
        return dict(n=0, awp_yuzde=0.0, puan_ort=0.0, puan_min=0, puan_max=0, nedenler=[])
    def tur(r):                               # ayrıntıdaki sayıları atıp aynı türü say
        a = [re.sub(r"[\d.]+", "#", x.split(": ", 1)[-1]) for x in r.get("ayrinti") or []]
        return a or (r.get("neden") or ["?"])
    nom = next((r["puan"] for t, s, r in sonuclar if t == 0), 0)
    kotu = lambda r: r["puan"] < nom if r.get("skills") else not r["awp"]      # Skills'te AWP yok: hatasız koşudan az puan alan deneme
    nedenler = Counter(x for r in rs if kotu(r) for x in tur(r))
    return dict(n=n, awp_yuzde=100.0 * sum(r["awp"] for r in rs) / n, puan_ort=float(np.mean([r["puan"] for r in rs])),
                puan_min=int(min(r["puan"] for r in rs)), puan_max=int(max(r["puan"] for r in rs)),
                nedenler=nedenler.most_common())


def video(klasor, veri, kaynaklar, yol, starts=None, tohum=None, fps=30):
    """Saha + kod paneli videosu (mp4). Dönen: maç sonucu."""
    import imageio_ffmpeg
    import mujoco
    from PIL import Image, ImageDraw, ImageFont

    pr = _proje(klasor, veri)
    mac = pr.mac(visual=True)
    if starts:
        mac.reset(starts, cek(tohum, len(starts)))
    R = pr.kosucu(mac, kaynaklar)
    W, H = 960, 720
    ren = mujoco.Renderer(mac.model, H, W)
    cam = mujoco.MjvCamera()
    cam.lookat[:], cam.distance, cam.azimuth, cam.elevation = KAMERA["lookat"], KAMERA["distance"], KAMERA["azimuth"], KAMERA["elevation"]

    def font(size):
        for f in ("C:/Windows/Fonts/consola.ttf", "C:/Windows/Fonts/cour.ttf", "DejaVuSansMono.ttf"):
            try:
                return ImageFont.truetype(f, size)
            except OSError:
                pass
        return ImageFont.load_default()

    f, small, big = font(15), font(13), font(19)
    srcs = [p.source.splitlines() for p in R.progs]
    npr = len(R.progs)
    pw = W // npr if npr > 2 else W // 2
    writer = imageio_ffmpeg.write_frames(yol, (W + pw * npr, H), fps=fps, quality=7, macro_block_size=8)
    writer.send(None)
    step = 1.0 / fps
    try:
        while mac.t < mac.seconds + 2.0 - 1e-9:
            target = mac.t + step
            while mac.t < target - 1e-9:
                R.tick()
            ren.update_scene(mac.data, cam)
            img = Image.new("RGB", (W + pw * npr, H), (250, 250, 247))
            img.paste(Image.fromarray(ren.render()), (0, 0))
            d = ImageDraw.Draw(img)
            d.rectangle([0, 0, W, 34], fill=(0, 0, 0))
            d.text((10, 7), durum_yazisi(mac)[:118], font=small, fill=(255, 255, 255))
            for i, p in enumerate(R.progs):
                x0, rows = W + i * pw, 40
                col = (176, 0, 32) if i % 2 == 0 else (11, 83, 148)
                d.text((x0 + 8, 6), f"r{i} {mac.robots[i].name.upper()}", font=big, fill=col)
                d.text((x0 + 8, 30), (p.status or "")[:52], font=small, fill=(60, 60, 60))
                cur = p.current_line or (len(srcs[i]) if p.done else 1)
                first = max(1, min(cur - rows // 2, len(srcs[i]) - rows + 1))
                for k in range(rows):
                    n = first + k
                    if n > len(srcs[i]):
                        break
                    y = 52 + k * 16.5
                    if n == p.current_line:
                        d.rectangle([x0 + 2, y - 1, x0 + pw - 4, y + 15], fill=(255, 224, 102))
                    d.text((x0 + 6, y), f"{n:3d} {srcs[i][n - 1][:54]}", font=f, fill=(20, 20, 20))
                d.line([x0, 0, x0, H], fill=(180, 180, 180), width=2)
            writer.send(np.asarray(img).tobytes())
    finally:
        writer.close()
        ren.close()
    return {k: v for k, v in (mac.result or {}).items() if k != "temas"}


def durum_yazisi(mac):
    from uygulama.adlar import YER
    if mac.skills:
        tg = " ".join(f"{YER[n]}:{ {1: 'kırmızı', -1: 'mavi'}.get(v, 'nötr')}" for n, v in mac.toggles.items())
        return f"SKILLS  t = {mac.t:5.2f} / {mac.seconds:.0f} s  |  toggle {tg}  |  orta alanda: {'evet' if mac.ortada else 'hayır'}  |  puan {mac.points()}"
    h, g = mac.awp_counts()
    tg = " ".join(f"{YER[n]}:{'KIRMIZI' if mac.toggles[n] == 1 else 'nötr'}" for n in ("left", "bottom"))
    s = f"t = {mac.t:5.2f} / {mac.seconds:.0f} s  |  toggle {tg}  |  yarım {h}/{mac.cfg.awp_halves}, goal {g}/{mac.cfg.awp_goals}  |  puan {mac.points()}"
    if mac.result:
        s += "  |  " + ("AWP KAZANILDI" if mac.result["awp"] else "AWP YOK: " + "; ".join(mac.result["neden"]))
    return s


def kosu_kaydi(klasor, veri, kaynaklar, tohum=None):
    """Koşu karşılaştırması için hatasız tek koşu. -> dict(t=[..], poz=[[(x, y, yön) robot başına]], puan=[..], gorevler=[[Gorev]], sonuc, ayak {robot: kutu}, hata,
    parca=[dict(ilk=(x, y) ya da None, tur, renk, T=[(t, x, y)])] yerinden oynayanlar, toggle=[(t, ad)]). tohum: 100 denemedeki o denemenin aynısı"""
    from uygulama import plan
    from uygulama.akis import Izleyici
    pr = _proje(klasor, veri)
    mac = pr.mac(visual=False)
    for i, r in enumerate(pr.robotlar):
        plan.ayak_izi(mac, i, r["robot"])
    if tohum is not None:
        mac.reset(pr.baslangiclar(JITTER, np.random.default_rng(tohum), [mac.duvar_ekseni(i) for i in range(len(pr.robotlar))]), cek(tohum, len(pr.robotlar)))
    kos = pr.kosucu(mac, kaynaklar)
    iz = Izleyici(mac, kos, kaynaklar)
    yer = lambda it: tuple(map(float, mac.data.qpos[it["q"]:it["q"] + 2]))
    PR = [dict(ilk=yer(it), tur=it["kind"], renk=(it.get("halves") or ["Y"])[0], T=[(0.0, *yer(it))]) for it in mac.items]
    TG = []
    T, P, S = [0.0], [[(*map(float, r.pose()[0][:2]), float(r.pose()[1])) for r in mac.robots]], [mac.points()]
    try:
        while not kos.over:
            kos.tick()
            iz.adim()
            if mac.t - T[-1] >= .05 - 1e-6:
                T.append(float(mac.t))
                P.append([(*map(float, r.pose()[0][:2]), float(r.pose()[1])) for r in mac.robots])
                S.append(int(mac.points()))
                for it, q in zip(mac.items, PR):
                    x, y = yer(it)
                    if math.hypot(x - q["T"][-1][1], y - q["T"][-1][2]) > .01:
                        q["T"].append((float(mac.t), x, y))
        G = [iz.gorevler(i) for i in range(len(mac.robots))]
    finally:
        kos.kapat()
    r = mac.result
    for e in mac.events:
        if " toggle KIRMIZI konuma oturdu" in e[1]:
            TG.append((float(e[0]), e[1].split(" ")[0]))
    return dict(parca=[q for q in PR if len(q["T"]) > 1], toggle=TG, t=T, poz=P, puan=S, gorevler=G, sonuc=dict(puan=int(r["puan"]), awp=bool(r.get("awp")), neden=list(r.get("neden") or [])), ayak=dict(plan.AYAK),
                hata=[p.error for p in kos.progs if p and p.error])
