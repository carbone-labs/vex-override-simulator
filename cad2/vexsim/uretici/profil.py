"""Robot profili: planlamanın ihtiyaç duyduğu ölçüler (kısa bir simülasyonla ölçülür).

Hepsi robot çerçevesinde (x sağ, y ileri), sürüş duruşunda (kıskaç açık, kaldırma kavrama yüksekliğinde, AXON'da kafa dik).
"""
import functools
import math
from types import SimpleNamespace

import mujoco
import numpy as np

from vexsim.game import CUP_HALF, HOLDERS, PIN_BOT, PIN_TOP, TG_AXLE, WALL_FACE, Match
from vexsim.vexcode.hardware import donanim

YUKSEKLIK = (.075, .19, .27, .45)          # engel yükseklik sınıfları: goal tabanı, pinli goal/bardak, yığın, yığınlı goal
YIGIN_Z = .1675                             # sahadaki yığında pin'in ortası
KALDIR_PAY = .025                           # yığını alttaki pin'in ucundan bu kadar yukarı kaldır


class Profil:
    """alan: ad, kiskac (var mı), kutu[h] = (x0, x1, y0, y1) o yükseklikten alçak gövdenin sınırları, R[h] dönme yarıçapı, W[h] yarı genişlik,
    kayma (dönme merkezi - gövde orijini, ileri yönde), yuz ('on'/'arka': toggle'a çarpan yüz) ve yuz_y (o yüzün y'si),
    al / koy[yükseklik]: dict(derece, uzan), kazanc (dönüş), yuk_hiz (kaldırma havadayken güvenli hız %), sur(d), don(a): saniye tahmini."""

    def sur(self, d):
        """d metre düz sürüş süresi (dur-kalk dahil)."""
        return float(np.interp(abs(d), self.sur_d, self.sur_t)) if abs(d) <= self.sur_d[-1] else self.sur_t[-1] + (abs(d) - self.sur_d[-1]) / self.hiz

    def don(self, a):
        a = abs(math.remainder(a, 2 * math.pi))
        return 0.0 if a < math.radians(1.5) else float(np.interp(a, self.don_a, self.don_t))


def _bekle(M, s):
    for _ in range(int(round(s / .01))):
        M.step(.01)


def _kaldirma_adi(r):
    return next((k for k in ("kaldirma", "lift") if k in r.mech), None)


def olc(ad):
    """Robotu boş sahada kısa bir programla ölç."""
    M = Match([ad], [(-.897, -.897, 0.0)], preload=[False], visual=False)
    m, d, r = M.model, M.data, M.robots[0]
    p = Profil()
    p.ad, p.kiskac = ad, 0 in M.hold
    hw = donanim(ad)
    for it in M.items:                                     # ölçüm parçasız: yığınlar yoldan çekilsin
        d.qpos[it["q"]:it["q"] + 3] = [3 + it["body"] * .3, 3, .1]
    k = _kaldirma_adi(r)
    per = next((h["per_deg"] for h in hw["motors"].values() if h["kind"] == "mech" and h["mech"] == k), None) if k else None
    q0 = float(d.qpos[r.mech[k]["q"]]) if k else 0.0
    p.q0, p.per = q0, per
    if "pitch" in r.mech:
        r.goal["pitch"] = r.mech["pitch"]["range"][1]
    if "kiskac" in r.mech:
        r.goal["kiskac"] = r.mech["kiskac"]["range"][1]
    if p.kiskac:
        M.claw_command(0, True)
    _bekle(M, 1.6)
    p.acilis = {n: float(d.qpos[v["q"]]) for n, v in r.mech.items()}

    def tut():
        """(uzanma, yana kayma, yükseklik, eğim°)"""
        pos, yaw = r.pose()
        g = M.grip_point(0) - pos
        return g[0] * math.cos(yaw) + g[1] * math.sin(yaw), g[0] * math.sin(yaw) - g[1] * math.cos(yaw), float(M.grip_point(0)[2]), M._egim(0) if M.hold[0]["dik"] else 0.0

    p.al = None
    p.koy = {}
    if p.kiskac:
        tablo = []
        if k:
            lo, hi = r.mech[k]["range"]
            for q in np.linspace(lo, hi, 9):
                r.goal[k] = float(q)
                _bekle(M, .5)
                tablo.append((float(q), *tut()))
        else:
            tablo.append((0.0, *tut()))
        T = np.array(tablo)
        ince = np.linspace(T[0, 0], T[-1, 0], 200) if len(T) > 1 else T[:, 0]
        I = np.array([[np.interp(q, T[:, 0], T[:, j]) for j in range(1, 5)] for q in ince])
        uygun = lambda z0, z1: [(q, *x) for q, x in zip(ince, I) if z0 <= x[2] <= z1 and x[3] < 4.5]
        # kavrama: kıskaç pin boyunun içinde; başlangıç yüksekliğine en yakın olan
        A = uygun(YIGIN_Z - PIN_BOT + .008, YIGIN_Z + PIN_TOP - .006)
        p.tablo, p.al_pin = [tuple(map(float, (q, *x))) for q, x in zip(ince, I)], None       # Skills üreticisi: [(q, uzan, yan, z, eğim)]
        D = uygun(.0755 - PIN_BOT + .008, .0755 + PIN_TOP - .006)                             # yerde dik duran tek pin (yükleyici)
        if D:
            q4, uz4, yan4, z4, _ = min(D, key=lambda a: abs(a[0] - q0))
            p.al_pin = dict(q=q4, derece=0.0 if k is None else (q4 - q0) / per, uzan=uz4, yan=yan4, z=z4)
        if A:
            q, uz, yan, z, _ = min(A, key=lambda a: abs(a[0] - q0))
            p.al = dict(q=q, derece=0.0 if k is None else (q - q0) / per, uzan=uz, yan=yan, z=z)
            for ust, ad_ in ((.0845, "red"), (.148, "neu")):          # goal'deki pin'in merkez yüksekliği
                gerek = z + (ust + PIN_TOP) - (YIGIN_Z - .0845 - CUP_HALF + .002) + KALDIR_PAY
                B = uygun(gerek, gerek + .30)
                if B:
                    q2, uz2, yan2, z2, _ = B[0] if abs(B[0][0] - q) < abs(B[-1][0] - q) else B[-1]
                    p.koy[ad_] = dict(q=q2, derece=(q2 - q0) / per if k else 0.0, uzan=uz2, yan=yan2, z=z2)
            # ön yükleme pin'i kırmızı goal'e: pin'in altı goal'ün üstünde
            C = uygun(.0825 + .082 - .008, .0825 + .082 + .20)
            if C:
                q3, uz3, yan3, z3, _ = min(C, key=lambda a: abs(a[0] - q))
                p.koy["pin"] = dict(q=q3, derece=(q3 - q0) / per if k else 0.0, uzan=uz3, yan=yan3, z=z3)
        if k:
            r.goal[k] = p.al["q"] if p.al else q0
            _bekle(M, 1.5)
    # --- gövde sınırları
    pos, yaw = r.pose()
    c, s = math.cos(yaw), math.sin(yaw)
    G = [g for g in M.rgeoms[0] if m.geom_contype[g] > 0]
    muaf = M.hold[0]["muaf"] if p.kiskac else set()
    kose = []
    for g in G:
        h = m.geom_size[g].copy()
        if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_CYLINDER:
            h = np.array([h[0], h[0], h[1]])
        K = np.array([[i, j, n] for i in (-1, 1) for j in (-1, 1) for n in (-1, 1)]) * h @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g] - pos
        kose.append(np.c_[K[:, 0] * s - K[:, 1] * c, K[:, 0] * c + K[:, 1] * s, K[:, 2] + pos[2]])
    kose = np.array(kose)                                   # (geom, 8, xyz) robot çerçevesi
    a2 = ad == "assembly2"
    sabit = np.array([not (a2 or m.geom_bodyid[g] in muaf) for g in G])

    def sinir(z, sec=None):
        s_ = kose[:, :, 2].min(1) < z
        if sec is not None:
            s_ &= sec
        if not s_.any():
            return None
        P = kose[s_]
        return float(P[..., 0].min()), float(P[..., 0].max()), float(P[..., 1].min()), float(P[..., 1].max())
    p.kutu = {h: sinir(h) for h in YUKSEKLIK}
    p.sabit = {h: sinir(h, sabit) for h in YUKSEKLIK}        # kıskaç muafken bile çarpan gövde
    p.tum = sinir(9)
    Q = (kose[sabit] if sabit.any() else kose)[..., :2].reshape(-1, 2)
    yon_ = np.arange(48) * math.pi / 24
    p.kose = [tuple(map(float, Q[i])) for i in sorted({int(np.argmax(Q @ (math.cos(a), math.sin(a)))) for a in yon_})]        # gövdenin uç köşeleri (orta alanda bitiş)
    Q = kose[..., :2].reshape(-1, 2)
    p.on_kose = [tuple(map(float, Q[i])) for i in sorted({int(np.argmax(Q @ (math.cos(a), math.sin(a)))) for a in yon_})]    # kıskaç dahil uç köşeler (yükleyici)
    ust = kose[(kose[:, :, 2].max(1) > .285) & (kose[:, :, 0].min(1) < .06) & (kose[:, :, 0].max(1) > -.06)]
    p.on_ust = float(ust[..., 1].max()) if len(ust) else None     # kalkık yükleyicinin haznesine çarpacak yükseklikteki en ileri nokta
    # --- toggle'a hangi yüz değer: o yükseklikteki en uç nokta, robotun duvara değen (alçak) ucundan ne kadar geride
    z0, z1 = TG_AXLE[1] - .03, TG_AXLE[1] + .03
    alcak = sinir(.30)
    tg = kose[(kose[:, :, 2].min(1) < z1) & (kose[:, :, 2].max(1) > z0)]
    p.yuzler = {}
    if len(tg):
        for ad_, uc, en in (("on", tg[..., 1].max(), alcak[3]), ("arka", -tg[..., 1].min(), -alcak[2])):
            if uc > max(en, uc) - .004:                      # toggle duvardan ~7 mm taşar
                p.yuzler[ad_] = float(max(en, uc))
    # --- sürüş süreleri ve dönme merkezi (koddaki denetleyiciyle aynı kazançlar)
    from vexsim.uretici.kod import OLCUM, don_kazanci, ogretmen_programi, yuk_hizi
    p.sur_d, p.sur_t, p.don_a, p.don_t = np.array([0, .1]), np.array([0, .4]), np.array([0, math.pi]), np.array([0, 1.6])
    p.hiz, p.kayma = .7, 0.0
    p.kazanc = don_kazanci(p, M)
    olcumler = ogretmen_programi(p, M, OLCUM)
    p.kayma = olcumler["kayma"]
    p.sur_d, p.sur_t = np.array([0, *olcumler["sur"][0]]), np.array([0, *olcumler["sur"][1]])
    p.don_a, p.don_t = np.array([0, *olcumler["don"][0]]), np.array([0, *olcumler["don"][1]])
    p.yuk_hiz = yuk_hizi(p, M)
    p.hiz = float((p.sur_d[-1] - p.sur_d[-2]) / (p.sur_t[-1] - p.sur_t[-2]))
    rk = lambda b: max(math.hypot(x, y - p.kayma) for x in b[:2] for y in b[2:])
    p.R = {h: rk(b) for h, b in p.kutu.items()}
    p.W = {h: max(-b[0], b[1]) for h, b in p.kutu.items()}
    p.R_gercek = {h: float(np.hypot(kose[kose[:, :, 2].min(1) < h][..., 0], kose[kose[:, :, 2].min(1) < h][..., 1] - p.kayma).max(initial=0)) or p.R[h] for h in p.R}       # kutu yerine gerçek köşelerden (Skills)
    return p


DURUS = dict(arka=math.pi / 2, on=-math.pi / 2, sag=0.0, sol=math.pi)          # başlangıçta duvara bakan yüz -> alt duvardaki yön


@functools.lru_cache(maxsize=None)
def duruslar(ad):
    """Robot başlangıç duruşunda (ön yükleme pin'iyle) duvara ve toggle'a ne kadar yaklaşabilir? -> {yüz: dict(uc=gövde orijininden o yüzün
    en dış noktasına, dis=duvarla arada kalan boşluk, tg=toggle'ın önündeyken kalan boşluk, alcak=duvara değecek alçak parçanın uçtan ne kadar
    geride olduğu)} (m). Toggle duvardan yaklaşık 12 mm içeri çıkar."""
    M = Match([ad], [(0.0, -1.2, math.pi / 2)], preload=[True], visual=False)
    m, d, r, out = M.model, M.data, M.robots[0], {}
    pre = [g for g in range(m.ngeom) if (m.body(m.geom_bodyid[g]).name or "").startswith("pre") and m.geom_contype[g] | m.geom_conaffinity[g]]
    tg = [int(g) for g in M.tg["bottom"]["geoms"]]
    ft = np.zeros(6)
    for durus, yon in DURUS.items():
        M.reset([(0.0, -1.2, yon)])
        mujoco.mj_forward(m, d)
        P = M._corners(0)
        y = r.pose()[0][1] - P[:, 1]
        uc, al = float(y.max()), P[:, 2] < .30
        o = dict(uc=uc, alcak=uc - float(y[al].max()) if al.any() else 9.0, dis=None, tg=None)
        for mm in range(1, 60):
            M.reset([(0.0, -(WALL_FACE - uc - mm / 1000), yon)])
            mujoco.mj_forward(m, d)
            if any(_pin_ucu(m, d, g) < -WALL_FACE + .001 for g in pre):
                continue                                      # eldeki pin duvara giriyor
            if o["dis"] is None:
                o["dis"] = mm / 1000
            if M._toggle_touch("bottom", .002) is None and not any(mujoco.mj_geomDistance(m, d, t, g, .002, ft) < .002 for t in tg for g in pre):
                o["tg"] = mm / 1000 + (.003 if mm > 1 else 0)
                break
        out[durus] = o
    return out


@functools.lru_cache(maxsize=None)
def _yan_cikis(ad, yuz, onunde, kazanc, kayma):
    from vexsim.uretici.kod import Ogretmen, ogretmen_kos
    o = duruslar(ad)[yuz]
    bosluk = o["tg"] if onunde else o["dis"]
    if bosluk is None:
        return None
    p = SimpleNamespace(ad=ad, kazanc=kazanc, kayma=kayma)
    M = Match([ad], [(0.0, -1.2, 0.0)], preload=[True], visual=False)
    yon, don = DURUS[yuz], math.pi / 2 if yuz == "sag" else -math.pi / 2
    u = lambda a: np.array([math.cos(a), math.sin(a)])
    M.seconds = 6.0
    for t in ((0.0,) if onunde else (-.75, -.6, -.9, -1.05, .75, .6, -.45, .9)):
        org = np.array([t, -(WALL_FACE - o["uc"] - bosluk)])
        M.reset([(*org, yon)])
        if any("parça" in x or "goal" in x or "toggle" in x for _, x in M.start_rules()):
            continue
        O = Ogretmen(M, 0, p, [dict(tur="don", yon=yon + don, hedef=None, geri=False), dict(tur="bekle", ms=200)])
        ogretmen_kos(M, [O], sure=3.0, dur=True)
        if 0 not in O.yer or any("toggle'a çarptı" in e[1] or "temas" in e[1] and "duvar" not in e[1] for e in M.events):
            continue
        x, y, a = O.yer[0]
        k = np.array([x, y]) + kayma * u(a) - org - kayma * u(yon)
        if abs(math.remainder(a - yon - don, 2 * math.pi)) < math.radians(4) and O.bitis[0] < 1.3 and np.hypot(*k) < .12:
            return float(k[0]), float(k[1]), float(O.bitis[0])
    return None


def yan_cikis(p, yuz, onunde):
    """Yanı duvara yaslı robot sahaya doğru 90° dönünce dönme merkezi ne kadar kayar (duvar onu iter)?
    -> alt duvarda (x kayması, duvardan uzaklaşma, süre) ya da None: dönemiyor, toggle'a çarpıyor ya da duvarda sıkışıyor."""
    return _yan_cikis(p.ad, yuz, bool(onunde), p.kazanc, p.kayma)


def _pin_ucu(m, d, g):
    """Geom'un y'deki en uç (en küçük) noktası."""
    R, h = d.geom_xmat[g].reshape(3, 3)[1], m.geom_size[g]
    if m.geom_type[g] in (mujoco.mjtGeom.mjGEOM_CYLINDER, mujoco.mjtGeom.mjGEOM_CAPSULE):
        u = h[1] * abs(R[2]) + h[0] * (1 if m.geom_type[g] == mujoco.mjtGeom.mjGEOM_CAPSULE else math.hypot(R[0], R[1]))
    elif m.geom_type[g] == mujoco.mjtGeom.mjGEOM_BOX:
        u = float(np.abs(R) @ h)
    else:
        u = m.geom_rbound[g]
    return float(d.geom_xpos[g][1] - u)


assert HOLDERS and WALL_FACE
