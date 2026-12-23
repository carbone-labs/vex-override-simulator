"""CAD parçalarından sürüş tabanını tanı: hangi parçalar teker, yukarı neresi, robot çerçevesi.

Sonuç yalnız ÖNERİdir; takım arayüzde düzeltir. Robot çerçevesi: x sağ, y ileri, z yukarı, metre;
orijin tekerlerin ortası, z = 0 zemin (tekerlerin altı).
"""
import re

import numpy as np

TEKER_ADI = re.compile(r"wheel|omni|teker|tire|traction", re.I)
TEKER_DEGIL = re.compile(r"gear|di[sş]li|sprocket|pulley|kasnak|collar|bearing|rulman|hub|insert|spacer|washer|motor|disc", re.I)
CAP_MM, KALINLIK_MM = (50.0, 135.0), (10.0, 60.0)       # VEX tekerleri 2"–5"
EKSENLER = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0), "+Z": (0, 0, 1), "-Z": (0, 0, -1)}


class Cad:
    """cad.py çıktısı."""

    def __init__(self, npz):
        d = np.load(npz, allow_pickle=False)
        self.bicim, self.T, self.ad = d["bicim_no"], d["T"], [str(a) for a in d["ad"]]
        self.hacim, self.olcu, self.yaricap = d["hacim"], d["olcu"], d["yaricap"]
        n = len(self.hacim)
        self.v, self.f = [d[f"v{i}"].astype(float) for i in range(n)], [d[f"f{i}"] for i in range(n)]
        self.n = len(self.bicim)

    def merkez(self, k):
        lo, hi = self.olcu[self.bicim[k]]
        return self.T[k][:3, :3] @ ((lo + hi) / 2) + self.T[k][:3, 3]

    def koseler(self, k):
        lo, hi = self.olcu[self.bicim[k]]
        c = np.array([[(lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[m][2]] for i in (0, 1) for j in (0, 1) for m in (0, 1)])
        return c @ self.T[k][:3, :3].T + self.T[k][:3, 3]

    def disk(self, k):
        """Parça disk biçimliyse (merkez, eksen, çap, kalınlık) mm, değilse None."""
        lo, hi = self.olcu[self.bicim[k]]
        s = hi - lo
        en = None
        for a in range(3):
            b, c = s[(a + 1) % 3], s[(a + 2) % 3]
            if min(b, c) <= 0 or abs(b - c) > .04 * max(b, c) or s[a] >= .95 * max(b, c):
                continue
            if en is None or abs(b - c) < en[0]:
                en = (abs(b - c), a, (b + c) / 2, s[a])
        if en is None:
            return None
        _, a, cap, kal = en
        if self.yaricap[self.bicim[k]][a] > cap / 2 * 1.08:       # kare levha değil, gerçekten yuvarlak mı: köşelerde malzeme olmamalı
            return None
        return self.merkez(k), self.T[k][:3, a] / np.linalg.norm(self.T[k][:3, a]), float(cap), float(kal)


def oner(cad):
    """-> dict(yukari='+Z' ..., tekerler=[parça no], neden=metin). Teker bulunamazsa tekerler boş."""
    aday = {}
    for k in range(cad.n):
        if TEKER_DEGIL.search(cad.ad[k]) and not TEKER_ADI.search(cad.ad[k]):
            continue
        d = cad.disk(k)
        if d and CAP_MM[0] <= d[2] <= CAP_MM[1] and KALINLIK_MM[0] <= d[3] <= KALINLIK_MM[1]:
            aday[k] = d
    M = np.array([cad.merkez(k) for k in range(cad.n)])
    orta = np.median(M, axis=0)
    en = None
    for ad, u in EKSENLER.items():
        u = np.array(u, float)
        yatay = {k: d for k, d in aday.items() if abs(d[1] @ u) < .05}
        for k0, d0 in yatay.items():
            alt0 = d0[0] @ u - d0[2] / 2
            grup = [k for k, d in yatay.items() if abs(d[1] @ d0[1]) > .995 and abs(d[0] @ u - d[2] / 2 - alt0) < 3]
            yan = [yatay[k][0] @ d0[1] for k in grup]
            if len(grup) < 2 or np.ptp(yan) < 100:                     # iki yanda da teker olmalı
                continue
            ust = (orta - np.mean([yatay[k][0] for k in grup], 0)) @ u    # gövde tekerlerin üstünde kalmalı
            isim = sum(bool(TEKER_ADI.search(cad.ad[k])) for k in grup)
            taban = np.percentile(M @ u, 5)                              # eşitlikte robotun altına en yakın olan
            puan = (isim, len(grup), ust > 0, -abs(alt0 - taban))
            if en is None or puan > en[0]:
                en = (puan, ad, sorted(grup))
    if en is None:
        return dict(yukari="+Z", tekerler=[], neden="teker biçiminde parça bulunamadı")
    return dict(yukari=en[1], tekerler=en[2], neden=f"{len(en[2])} teker bulundu" + (" (parça adından ve biçimden)" if en[0][0] else " (yalnız biçimden)"))


def cerceve(cad, yukari, on, tekerler):
    """CAD (mm) -> robot (m) dönüşümü: p_robot = R @ p_cad * 1e-3 - o. on: ileri yön ('+X' ...)."""
    z, y = np.array(EKSENLER[yukari], float), np.array(EKSENLER[on], float)
    if abs(z @ y) > .5:
        raise ValueError("Ön yön, yukarı yönle aynı eksende olamaz")
    R = np.stack([np.cross(y, z), y, z])
    M = np.array([R @ cad.merkez(k) for k in (tekerler or range(cad.n))]) * 1e-3
    o = (M.min(0) + M.max(0)) / 2
    if tekerler:
        o[2] = min((R @ cad.merkez(k))[2] * 1e-3 - cad.disk(k)[2] * .5e-3 for k in tekerler)
    else:
        o[2] = min((cad.koseler(k) @ R.T)[:, 2].min() for k in range(cad.n)) * 1e-3
    return R, o


def on_secenekleri(yukari, cad=None, tekerler=()):
    """Ön yön için iki aday (teker eksenine dik), teker yoksa dört aday."""
    z = np.array(EKSENLER[yukari], float)
    e = cad.disk(tekerler[0])[1] if cad is not None and tekerler else None
    return [a for a, v in EKSENLER.items() if abs(np.dot(v, z)) < .5 and (e is None or abs(np.dot(v, e)) < .3)]


def kutular(cad, R, o, govde, en_cok=80):
    """Gövde çarpışması: büyük parçaların yönlü kutuları (m, robot çerçevesi). -> (kutular, uyarılar)"""
    K = []
    for k in govde:
        lo, hi = cad.olcu[cad.bicim[k]]
        s = (hi - lo) / 2 * 1e-3
        d = np.sort(s)
        if d[2] < .02 or d[1] < .006:                    # vida, somun, mil, ara parça: çarpışmaya katkısı yok
            continue
        A = R @ cad.T[k][:3, :3]
        K.append(dict(parca=cad.ad[k], pos=R @ cad.merkez(k) * 1e-3 - o, half=np.maximum(s, .001), R=A, h=float(np.prod(s))))
    K.sort(key=lambda b: -b["h"])
    out, alt = [], []
    for b in K:
        kose = np.array([[i, j, m] for i in (-1, 1) for j in (-1, 1) for m in (-1, 1)]) * b["half"] @ b["R"].T + b["pos"]
        if kose[:, 2].min() < .0015:                     # zemine değen kutu robotu kaldırır
            alt.append(b["parca"])
            continue
        if any((np.abs((kose - c["pos"]) @ c["R"]) <= c["half"] + 1e-3).all() for c in out):
            continue                                     # daha büyük bir kutunun içinde
        out.append(b)
        if len(out) >= en_cok:
            break
    return out, alt
