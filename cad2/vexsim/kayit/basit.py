"""CAD'siz basit robot: ölçülerden kutu ve silindirlerle bir robot kurar ve CAD'den eklenen robotla aynı biçimde kaydeder.

olcu (mm): en, boy, yuk (kulenin üstü), cap (teker), teker (yan başına 2-4), duz (ortadaki/hepsi düz teker mi: 0 yok, 1 orta, 2 hepsi),
  kiskac (bool), uzan (gövdenin önünden tutma noktasına), alt ve ust (tutma noktasının en alçak ve en yüksek yeri; eşitse kaldırma yok), tampon (bool)
Kaldırma düşey hareket eder (asansör gibi); kol ya da DR4B'nin öne-arkaya kaçması modelde yoktur.
"""
import io
import json
import os

import numpy as np

from . import kaydet as K
from . import tanima
from ..robots import kayitli

OLCU = "olcu.json"
TOGGLE_Z = 336                  # toggle'ın robota değdiği yükseklik (mm)
YUZ = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
VARSAYILAN = dict(en=330, boy=300, yuk=380, cap=82.55, teker=2, duz=0, kiskac=True, uzan=80, alt=160, ust=520, tampon=True)


def _kutu(*b):
    h = np.array(b, float) / 2
    return np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) * h, YUZ


def _disk(cap, kal, n=32):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c = np.c_[np.zeros(n), np.cos(a) * cap / 2, np.sin(a) * cap / 2]
    f = ([[i, (i + 1) % n, i + n] for i in range(n)] + [[(i + 1) % n, (i + 1) % n + n, i + n] for i in range(n)]
         + [[0, i, i + 1] for i in range(1, n - 1)] + [[n, n + i + 1, n + i] for i in range(1, n - 1)])
    return np.r_[c + [kal / 2, 0, 0], c - [kal / 2, 0, 0]], np.array(f)


def denetle(o):
    """Ölçülerdeki sorunlar (boş: uygun)."""
    h = []
    on = o["uzan"] + 45 if o["kiskac"] else 0
    if o["en"] > 457 or o["boy"] + on > 457 or max(o["yuk"], (o["alt"] + 25) if o["kiskac"] else 0) > 457:
        h.append("Robot başlangıçta 18 inçlik (457 mm) kutuya sığmıyor")
    if o["en"] < 200 or o["boy"] < 180:
        h.append("Gövde en az 200 mm geniş ve 180 mm uzun olmalı")
    if o["teker"] * (o["cap"] + 4) > o["boy"]:
        h.append("Bu kadar teker gövdenin boyuna sığmıyor")
    if o["kiskac"] and o["ust"] < o["alt"]:
        h.append("Kıskacın en yüksek yeri en alçak yerinden aşağıda")
    if o["tampon"] and o["yuk"] < TOGGLE_Z + 20:
        h.append(f"Toggle'ı çevirmek için robot en az {TOGGLE_Z + 20} mm yüksek olmalı")
    return h


def parcalar(o):
    """-> ([(ad, (köşeler, yüzler), yer mm)], teker sayısı, {parça: rol}). Yerler: x sağ, y ileri, z yukarı, yerden."""
    en, boy, r = o["en"], o["boy"], o["cap"] / 2
    dis, ic = en / 2 - 12.5, en / 2 - 67.5
    Y = np.linspace(-(boy / 2 - r - 4), boy / 2 - r - 4, o["teker"])
    p = [(f"omni wheel {2 * i + j}", _disk(o["cap"], 25), (s * (dis - 27.5), float(y), r)) for i, y in enumerate(Y) for j, s in enumerate((-1, 1))]
    n, rol = len(p), {}
    zr = max(r + 12, 52)
    for s in (-1, 1):
        p += [("dis ray", _kutu(25, boy, 45), (s * dis, 0, zr)), ("ic ray", _kutu(25, boy, 45), (s * ic, 0, zr)),
              ("kule", _kutu(25, 45, o["yuk"] - zr - 22), (s * ic, -boy / 2 + 50, (o["yuk"] + zr + 22) / 2))]
    p += [("arka", _kutu(en, 20, 45), (0, -boy / 2 + 10, zr)), ("beyin", _kutu(min(130, 2 * ic - 30), 90, 30), (0, -boy / 2 + 95, zr + 5))]
    if o["tampon"]:
        p.append(("tampon", _kutu(2 * ic + 25, 14, 36), (0, -boy / 2 - 5, TOGGLE_Z)))
        p.append(("tampon baglantisi", _kutu(2 * ic + 25, 30, 14), (0, -boy / 2 + 15, TOGGLE_Z)))

    def ekle(r_, *q):
        rol[len(p)] = r_
        p.append(q)
    if o["kiskac"]:
        z, yt = o["alt"], boy / 2 + o["uzan"]
        ekle("tasiyici", "tasiyici", _kutu(120, 20, 80), (0, yt - 78, z + 5))
        arka = -boy / 2 + 75
        ekle("tasiyici", "uzatma", _kutu(22, yt - 88 - arka, 22), (0, (yt - 88 + arka) / 2, z + 35))
        for s, ad in ((1, "cene_sag"), (-1, "cene_sol")):
            ekle(ad, ad, _kutu(12, 90, 45), (s * 38, yt - 20, z))
    return p, n, rol


def cad(o):
    p, n, rol = parcalar(o)
    d = dict(bicim_no=np.arange(len(p)), ad=np.array([x[0] for x in p]))
    T, olcu, yc = [], [], []
    for i, (_, (v, f), yer) in enumerate(p):
        M = np.eye(4)
        M[:3, 3] = yer
        T.append(M)
        d[f"v{i}"], d[f"f{i}"] = v.astype("f4"), f.astype("i4")
        olcu.append([v.min(0), v.max(0)])
        yc.append([np.linalg.norm(np.delete(v, a, 1), axis=1).max() for a in range(3)])
    b = io.BytesIO()
    np.savez(b, T=np.array(T), hacim=np.array([np.prod(np.ptp(x[1][0], axis=0)) * .3 for x in p]), olcu=np.array(olcu), yaricap=np.array(yc), **d)
    b.seek(0)
    return tanima.Cad(b), n, rol


def kaydet(ad, o, surus, kutle, kal_port=(), piston="A"):
    """-> (kimlik, uyarılar). surus: robot.json'daki biçim. kal_port: kaldırma motorlarının portları (sol, sağ)."""
    sorun = denetle(o)
    if sorun:
        raise ValueError("\n".join(sorun))
    c, n, rol = cad(o)
    m = lambda *q: [x * 1e-3 for x in q]
    kal = kis = None
    if o["kiskac"]:
        yt, z = o["boy"] / 2 + o["uzan"], o["alt"]
        kis = dict(tur="pnomatik", miller=dict(sag=m(38, yt - 65, z), sol=m(-38, yt - 65, z)), eksen=dict(sag=[0, 0, 1], sol=[0, 0, 1]), aralik=[0, -.6],
                   tutma=m(0, yt, z), tol_mm=14, port=piston, acik_true=True, motor="5.5W", kartus="200", motor_dis=12, mek_dis=36)
        if o["ust"] - o["alt"] >= 5:
            kal = dict(tur="asansor", duz=False, miller={}, aralik=[0, (o["ust"] - o["alt"]) / 1000], motor="11W", kartus="200", motor_dis=12, mek_dis=84, mm_tur=100,
                       sol_port=list(kal_port[:1]), sag_port=list(kal_port[1:2]))
    orta = {i for i in range(n) if 0 < i // 2 < o["teker"] - 1}
    duz = set(range(n)) if o["duz"] == 2 else orta if o["duz"] == 1 else set()
    kimlik, uy = K.kaydet(c, ad, "+Z", "+Y", list(range(n)), [], duz, surus, kutle, "ölçülerden (CAD'siz)", rol=rol, kaldirma=kal, kiskac=kis)
    d = os.path.join(kayitli.ROBOT_KLASORU, kimlik)
    with open(os.path.join(d, OLCU), "w", encoding="utf8") as f:          # sonradan düzenlemek için
        json.dump(o, f, indent=1)
    if os.path.exists(os.path.join(d, "duzen.npz")):                      # aynı adla CAD'den kaydedilmiş eski robotun düzenleme bilgisi
        os.remove(os.path.join(d, "duzen.npz"))
    return kimlik, uy


def olculeri(kimlik):
    """CAD'siz kurulan robotun ölçüleri; öyle bir robot değilse None."""
    try:
        with open(os.path.join(kayitli.ROBOT_KLASORU, kimlik, OLCU), encoding="utf8") as f:
            return {**VARSAYILAN, **json.load(f)}
    except (OSError, ValueError):
        return None
