"""Yol bulma ve iş paylaştırma.

Konum = robotun DÖNME MERKEZİ (x, y); yön = ileri yönün dünya açısı (rad). Robot yalnız yerinde döner ve düz gider (ileri/geri).
İşler:  ("pin", goal)   ön yükleme pin'ini kırmızı goal'e koy
        ("al", yığın)   ("koy", goal)   yığını kavra / pinli goal'ün üstüne koy (hep ardışık)
        ("tg", ad)      toggle'ı çevir
"""
import copy
import itertools
import json
import math
import os

import numpy as np

from vex3d.model import ASSETS, GOAL_NAMES
from vexsim.game import TG_LEN, WALL_FACE, _stacks

DEGME = .015                    # oyunun duvara değme payı (game.start_rules)
PAY = .018                      # engellere bırakılan boşluk (m)
KENDI = ("neu_left", "neu_bottom", "red_left", "red_bottom")
TARAF = {"neu_left": "left", "red_left": "left", "neu_bottom": "bottom", "red_bottom": "bottom"}
KAVRA_S, BIRAK_S = .33, .33     # dur + kıskaç süresi
SURE_SINIR = 14.3
AD_TR = {"red_left": "kirmizi sol goal", "red_bottom": "kirmizi alt goal", "neu_left": "notr sol goal", "neu_bottom": "notr alt goal",
         "left": "sol toggle", "bottom": "alt toggle"}


def saha():
    """(engeller [x, y, r, h, ad], goal yerleri, sarı-sarı yığınlar {ad: xy})"""
    lay = json.load(open(os.path.join(ASSETS, "layout.json")))
    E, G, Y = [], {}, {}
    for (x, y, _), n in zip(lay["goals"], GOAL_NAMES):
        G[n] = (x, y)
        E.append((x, y, .071, .45, n))
    st = {s["name"]: s for s in _stacks(lay)}
    pinler = [i for i in lay["items"] if i["kind"] == "pin"]
    for c in (i for i in lay["items"] if i["kind"] == "cup"):
        x, y = c["pos"][:2]
        p = next((p for p in pinler if math.hypot(p["pos"][0] - x, p["pos"][1] - y) < .012), None)
        ad = f"stack{p['id']}" if p else f"cup{c['id']}"
        E.append((x, y, .041, .27 if p else .19, ad))
        if ad in st and st[ad]["halves"] == ["Y", "Y"] and st[ad]["cup_up"] == "clear" and st[ad]["cup_down"] == "dark":
            Y[ad] = (x, y)
    for p in pinler:                                        # yerde yatan pinler: hafif ama robotu saptırır
        if abs(p["axis"][2]) < .5:
            a = np.array(p["axis"][:2])
            for s in (-.05, 0, .05):
                E.append((p["pos"][0] + s * a[0], p["pos"][1] + s * a[1], .037, .075, f"pin{p['id']}"))
    return E, G, Y


def _parca_uzaklik(A, B, P):
    """A->B parçalarının (n,2) P noktalarına (m,2) uzaklığı (n,m)."""
    d = B - A
    L2 = np.maximum((d ** 2).sum(-1), 1e-12)
    t = np.clip(((P[None] - A[:, None]) * d[:, None]).sum(-1) / L2[:, None], 0, 1)
    return np.linalg.norm(A[:, None] + t[..., None] * d[:, None] - P[None], axis=-1)


def durus_bul(yon, i):
    """Başlangıç yönünden duruş (duvara bakan yüz). i: 0 sağ robot (alt duvar), 1 sol robot (sol duvar)"""
    return ("arka", "sol", "on", "sag")[round(math.degrees(yon - (math.pi / 2 if i == 0 else 0.0)) / 90) % 4]


class Harita:
    """Bir robot için gidilebilir yerler, iş yanaşmaları ve yollar. Skills üreticisi (skills.py) bütün saha için genişletir."""
    PAY = PAY
    durus = None                                           # kullanıcının seçtiği duruş: duvara bakan yüz ("arka", "on", "sag", "sol"); None: arka, yalnız kurala uyan yerler
    istenen = None                                         # kullanıcının seçtiği başlangıç (duvar boyunca, m); None: program seçer
    YARI, ADIM, TASI, ALCAK = True, .075, False, False     # yalnız kendi yarı saha; ara konum aralığı; hep yığın taşıyarak; yığın alçakta taşınır

    def _saha(self):
        return saha()

    def __init__(self, profil, taraf):
        self.p, self.taraf = profil, taraf
        self.E, self.G, self.Y = self._saha()
        self.P = np.array([e[:2] for e in self.E])
        self.r = np.array([e[2] for e in self.E])
        self.h = [e[3] for e in self.E]
        self.ad = [e[4] for e in self.E]
        self.R = np.array([profil.R[h] for h in self.h])
        self.W = np.array([profil.W[h] for h in self.h])
        self.Rmax = max(profil.R.values())
        # yığın taşırken öne uzanan bardak (alçak engellerin üstünden geçer)
        tas = math.hypot(.041, (profil.al["uzan"] if profil.al else 0) - profil.kayma + .041)
        self.Rt = np.array([max(profil.R[h], tas if h > .19 or self.ALCAK else 0) for h in self.h])
        ks = np.arange(-1.55, 1.56, self.ADIM)
        X = np.array([(x, y) for x in ks for y in ks])
        self.N = X[self.bos(X, (), self.TASI)]
        self.NN = self._gorus(np.repeat(self.N, len(self.N), 0), np.tile(self.N, (len(self.N), 1))).reshape(len(self.N), -1)
        self._yol, self._yan, self._is, self._kon = {}, {}, {}, {}

    # ------------------------------------------------------------ boşluk denetimi
    def bos(self, X, haric=(), tasi=False):
        """X noktalarında yerinde dönülebilir mi?"""
        X = np.atleast_2d(X)
        k = np.array([a not in haric for a in self.ad])
        d = np.linalg.norm(X[:, None] - self.P[None], axis=-1) - self.r - (self.Rt if tasi else self.R) - self.PAY
        ok = (d[:, k] > 0).all(1) & (np.abs(X).max(1) < WALL_FACE - self.Rmax - self.PAY)
        return ok & (X.sum(1) + math.sqrt(2) * self.Rmax < -.0) if self.YARI else ok

    def _gorus(self, A, B, haric=()):
        k = np.array([a not in haric for a in self.ad])
        out = np.empty(len(A), bool)
        for i in range(0, len(A), 20000):
            d = _parca_uzaklik(A[i:i + 20000], B[i:i + 20000], self.P[k]) - self.r[k] - self.W[k] - self.PAY
            out[i:i + 20000] = (d > 0).all(1)
        return out

    def duz(self, a, b, haric=()):
        return bool(self._gorus(np.array([a], float), np.array([b], float), haric)[0])

    # ------------------------------------------------------------ başlangıçlar
    def baslangiclar(self):
        """Kılavuza uygun başlangıçlar: [(konum, yön, gövde orijini)]. Duruş seçilmediyse arka yüz duvarda, ileri yön sahaya."""
        T = np.arange(-1.15, 1.16, .05) if self.istenen is None else [self.istenen]
        L = [(t, self.bas_dene(t)[0]) for t in T]
        return [b for t, b in L if b is not None and (self.istenen is not None or not self.duvarsiz(t))]     # duvara değmeyen yeri program kendisi seçmez

    def _bosluk(self, t, durus):
        """Seçilen duruşta (duvar boyunca kaplanan aralık, duvarla boşluk, duvara değecek alçak parçanın duvara uzaklığı)"""
        from .profil import duruslar
        x0, x1, y0, y1 = self.p.tum
        o = duruslar(self.p.ad)[durus]
        a, b = {"arka": (-x1, -x0), "on": (x0, x1), "sag": (y0, y1), "sol": (-y1, -y0)}[durus]           # alt duvarda, +t yönünde
        if self.taraf == "sol":
            a, b = -b, -a
        on = t + a < TG_LEN / 2 + .01 and t + b > -TG_LEN / 2 - .01
        d = o["tg"] if on else o["dis"]
        return None if d is None else (d + o["uc"], d, d + o["alcak"], on)

    def duvarsiz(self, t):
        """Seçilen duruşta robot duvara değmiyor mu (toggle'ın önünde, ona değmeden duruyor)? SG1'e uymaz; kullanıcı bilerek seçer."""
        if self.durus is None or (self.durus == "arka" and self._eski(t)):
            return False
        b = self._bosluk(t, self.durus)
        return b is not None and b[2] > DEGME

    def duvarsiz_mi(self, bas):
        """Planın başlangıcı ((gövde orijini), yön) için duvarsiz()"""
        return bool(self.duvarsiz(float(bas[0][0 if self.taraf == "sağ" else 1])))

    def _eski(self, t):
        """Arkası duvara dönük duruş burada toggle'a değmeden duvara yaslanabiliyor mu?"""
        return not (abs(t) < TG_LEN / 2 + self.p.W[.45] + .01 and "arka" in self.p.yuzler)

    def yerden(self, b):
        """Aynı harita, yalnız verilen başlangıçtan (yol önbelleği ortak)."""
        h = copy.copy(self)
        h._bas, h._oz, h._yan = [b], [b], {}
        h.__dict__.pop("_cik", None)
        return h

    def bas_dene(self, t):
        """Duvar boyunca t'de başlanabilir mi? -> ((konum, yön, gövde orijini), None) ya da (None, neden)"""
        p = self.p
        yon = math.pi / 2 if self.taraf == "sağ" else 0.0
        ozel = self.durus is not None and not (self.durus == "arka" and self._eski(t))
        if ozel:
            from .profil import DURUS
            yon += math.remainder(DURUS[self.durus] - math.pi / 2, 2 * math.pi)
        u = np.array([math.cos(yon), math.sin(yon)])
        tg = abs(t) < TG_LEN / 2 + self.p.W[.45] + .01
        if not ozel and tg and "arka" in p.yuzler:
            return None, "robotun arkası toggle'a değiyor"                  # SG1
        uzak = -(WALL_FACE - (.005 if tg else .001) + min(p.kutu[.27][2], p.tum[2]))        # yüksekteki direk de duvarın dışına taşmaz
        kutu = list(p.tum)
        if ozel:
            b = self._bosluk(t, self.durus)
            if b is None:
                return None, "toggle'a ya da duvara değmeden durulamıyor"
            uzak = -(WALL_FACE - b[0])
            k = {"sol": 0, "sag": 1, "arka": 2, "on": 3}[self.durus]
            kutu[k] = (b[0] - b[1]) * (1 if k % 2 else -1)             # maç başındaki (kafası kapalı) hali
        org = np.array([t, uzak]) if self.taraf == "sağ" else np.array([uzak, t])
        x0, x1, y0, y1 = kutu
        sag = np.array([u[1], -u[0]])
        K = np.array([org + a * sag + b * u for a in (x0, x1) for b in (y0, y1)])
        if K.sum(1).max() > -.01:
            return None, "otonom çizgisini geçiyor"
        if K.min() < -WALL_FACE - .02:
            return None, "köşeye sığmıyor"
        f = self.P - org
        lx, ly = f @ sag, f @ u
        d = np.hypot(np.maximum(0, np.maximum(x0 - lx, lx - x1)), np.maximum(0, np.maximum(y0 - ly, ly - y1))) - self.r
        if d.min() < .012:
            return None, "bir oyun parçasına ya da goal'e değiyor"
        m = (K.min(0) + K.max(0)) / 2                   # kendi çeyreğinde mi
        if (self.taraf == "sağ" and not m[1] < -abs(m[0]) - .02) or (self.taraf == "sol" and not m[0] < -abs(m[1]) - .02):
            return None, "kendi çeyreğinin dışında kalıyor"
        return (org + p.kayma * u, yon, org), None

    # ------------------------------------------------------------ iş yanaşmaları
    def yanasmalar(self, is_):
        """[dict(on=ön konum, yon, uc=iş konumu, geri=bool, L)] en kısa yanaşmalar önce."""
        if is_ in self._is:
            return self._is[is_]
        p, out, ortak = self.p, [], []
        tur, ad = is_
        if tur == "tg":
            for yuz, y in p.yuzler.items():
                for s in np.arange(-.36, .37, .06):
                    uc = np.array([-(WALL_FACE - y), s]) if ad == "left" else np.array([s, -(WALL_FACE - y)])
                    dis = np.array([-1.0, 0]) if ad == "left" else np.array([0, -1.0])         # duvara doğru
                    yon = math.atan2(*(dis if yuz == "on" else -dis)[::-1])
                    rc = uc + p.kayma * np.array([math.cos(yon), math.sin(yon)])
                    self._ekle(out, rc, yon, dis, (), yuz == "arka", False)
        else:
            if not p.kiskac or p.al is None:
                self._is[is_] = []
                return []
            hedef = self.Y[ad] if tur == "al" else self.G[ad]
            uz = p.al["uzan"] if tur == "al" else (p.koy.get("pin") if tur == "pin" else p.koy.get("neu" if ad.startswith("neu") else "red"))
            if uz is None:
                self._is[is_] = []
                return []
            uz = uz if tur == "al" else uz["uzan"]
            eng = f"{ad}"
            h, rh = (.27, .041) if tur == "al" else (.075, .071)
            sb = p.sabit[h]
            if sb is not None and uz - sb[3] < rh - .006:
                self._is[is_] = []                          # gövde parçaya/goal'e kıskaçtan önce çarpıyor
                return []
            for yon in np.arange(0, 2 * math.pi - .01, math.pi / 12):
                u = np.array([math.cos(yon), math.sin(yon)])
                rc = np.array(hedef) - (uz - p.kayma) * u
                self._ekle(out, rc, yon, u, (eng,), False, tur == "koy")
            for X in self.merkezler():                       # birden çok işe uzanılan ortak noktalar
                v = np.array(hedef) - X
                L = float(np.hypot(*v)) - (uz - p.kayma)
                if L < .04 or L > .8:
                    continue
                u = v / np.hypot(*v)
                if self.duz(X, X + L * u, (eng,)):
                    ortak.append(dict(on=X, yon=math.atan2(u[1], u[0]), uc=X + L * u, geri=False, L=L))
        out.sort(key=lambda a: a["L"])
        self._is[is_] = ortak + out[:8 if ortak else 12]
        return self._is[is_]

    def merkezler(self):
        """Yerinde dönülebilen ve en çok hedefe (goal, yığın) düz uzanılan noktalar; en iyi 9'u, birbirinden ayrık."""
        if not hasattr(self, "_mrk"):
            p = self.p
            ks = np.arange(-1.5, 1.2, .025)
            X = np.array([(x, y) for x in ks for y in ks])
            X = X[self.bos(X, (), True)]
            n, top = np.zeros(len(X)), np.zeros(len(X))
            hedef = [(k, v) for k, v in self.Y.items()] + [(g, self.G[g]) for g in KENDI]
            for ad, h in hedef:
                v = np.array(h) - X
                L = np.linalg.norm(v, axis=1)
                d = L - (p.al["uzan"] - p.kayma)
                g = (d > .04) & (d < .6)
                g[g] = self._gorus(X[g], X[g] + v[g] * (d[g] / L[g])[:, None], (ad,))
                n += g
                top += np.where(g, d, 0)
            bosluk = (np.linalg.norm(X[:, None] - self.P[None], axis=-1) - self.r - self.Rt).min(1)
            sira = np.lexsort((-np.minimum(bosluk, .06) + .15 * top / np.maximum(n, 1), -n))
            sec = []
            for i in sira:
                if n[i] < 2 or len(sec) >= 9:
                    break
                if all(np.hypot(*(X[i] - X[j])) > .11 for j in sec):
                    sec.append(i)
            self._mrk = [X[i] for i in sec]
        return self._mrk

    def _ekle(self, out, rc, yon, u, haric, geri, tasi):
        """rc'ye u yönünde varan en kısa düz yanaşma: ön konumda serbestçe dönülebilmeli."""
        for L in np.arange(.04, .75, .02):
            on = rc - L * u
            if self.bos(on, (), tasi)[0]:
                if self.duz(on, rc, haric):
                    out.append(dict(on=on, yon=yon, uc=rc, geri=geri, L=float(L)))
                return

    # ------------------------------------------------------------ yol
    def _komsu(self, a):
        """a noktasından görülen ara konumlar: (görünür mü, a'dan ara konuma açı, süre)"""
        k = (round(a[0], 3), round(a[1], 3))
        if k not in self._kon:
            v = self.N - a
            L = np.linalg.norm(v, axis=1)
            g = self._gorus(np.repeat(a[None], len(v), 0), self.N) & (L > .05)
            self._kon[k] = g, np.arctan2(v[:, 1], v[:, 0]), self._sur(L)
        return self._kon[k]

    def _don(self, x):
        x = np.abs(np.remainder(x + math.pi, 2 * math.pi) - math.pi)
        return np.where(x < math.radians(1.5), 0, np.interp(x, self.p.don_a, self.p.don_t))

    def _sur(self, d):
        p = self.p
        return np.where(d < .004, 0, np.where(d <= p.sur_d[-1], np.interp(d, p.sur_d, p.sur_t), p.sur_t[-1] + (d - p.sur_d[-1]) / p.hiz))

    def yol(self, a, ya, b, yb):
        """(süre, [ara konumlar + b], ...) a'dan (yön ya) b'ye (son yön yb). Bacak: (konum, geri). Yoksa (inf, None)."""
        k = (round(a[0], 3), round(a[1], 3), round(ya, 3), round(b[0], 3), round(b[1], 3), round(yb, 3))
        if k in self._yol:
            return self._yol[k]
        p = self.p
        a, b = np.array(a, float), np.array(b, float)
        Ya = np.array([ya])
        en, yol = math.inf, None

        don, sur = self._don, self._sur
        if np.hypot(*(b - a)) < .01:
            r = (float(don(yb - ya)), [])
            self._yol[k] = r
            return r
        aci = lambda v: np.arctan2(v[..., 1], v[..., 0])
        if self.duz(a, b):
            t0 = aci(b - a)
            for g in (0, 1):
                t = float(don(t0 + g * math.pi - ya) + sur(np.hypot(*(b - a))) + don(yb - t0 - g * math.pi))
                if t < en:
                    en, yol = t, [(b, bool(g))]
        N = self.N
        (ga, ta, da), (gb, tb, db) = self._komsu(a), self._komsu(b)
        tb = tb + math.pi                                    # ara konumdan b'ye
        A = np.stack([np.where(ga, don(ta + g * math.pi - Ya) + da, np.inf) for g in (0, 1)])           # (2, n) ilk bacak
        B = np.stack([np.where(gb, db + don(yb - tb - g * math.pi), np.inf) for g in (0, 1)])            # (2, n) son bacak
        for g1 in (0, 1):
            for g2 in (0, 1):
                T = A[g1] + don(tb + g2 * math.pi - ta - g1 * math.pi) + B[g2] + .03
                j = int(np.argmin(T))
                if T[j] < en - .02:
                    en, yol = float(T[j]), [(N[j], bool(g1)), (b, bool(g2))]
        if yol is None:                                       # iki ara konum
            I, J = np.nonzero(np.isfinite(A).any(0))[0], np.nonzero(np.isfinite(B).any(0))[0]
            if len(I) and len(J):
                V = N[J][None] - N[I][:, None]
                D = np.linalg.norm(V, axis=-1)
                S = np.where(self.NN[np.ix_(I, J)] & (D > .05), sur(D), np.inf)
                th = aci(V)
                for g1, gm, g2 in itertools.product((0, 1), repeat=3):
                    T = (A[g1][I][:, None] + don(th + gm * math.pi - ta[I][:, None] - g1 * math.pi) + S
                         + don(tb[J][None] + g2 * math.pi - th - gm * math.pi) + B[g2][J][None] + .06)
                    j = np.unravel_index(int(np.argmin(T)), T.shape)
                    if T[j] < en - .02:
                        en, yol = float(T[j]), [(N[I[j[0]]], bool(g1)), (N[J[j[1]]], bool(gm)), (b, bool(g2))]
        self._yol[k] = (en, yol)
        return self._yol[k]

    def is_suresi(self, is_, y):
        """Yanaş + işi yap + ön konuma dön."""
        s = self.p.sur(y["L"])
        if is_[0] == "koy":
            s *= (100 / self.p.yuk_hiz) ** .8
        return (s, s + (.25 if is_[0] == "tg" else KAVRA_S if is_[0] == "al" else BIRAK_S) + s)

    # ------------------------------------------------------------ iş dizisi (Viterbi)
    def _ilk(self, is_):
        """Başlangıçtan işin her yanaşmasına: [(süre, başlangıç no, yol)]"""
        k = ("ilk", is_)
        if k not in self._yan:
            out = []
            for y in self.yanasmalar(is_):
                en = (math.inf, None, None)
                for si, d, n, yon, geri in self.cikislar():
                    t, yo = self.yol(n, yon, y["on"], y["yon"])
                    t += self.p.sur(d) + (self.p.don(math.pi / 2) if self.durus in ("sag", "sol") else 0)
                    if t < en[0]:
                        en = (t, si, [(n, geri)] + (yo or []))
                out.append(en)
            self._yan[k] = out
        return self._yan[k]

    def _gecis(self, a, b):
        """a işinden b işine geçiş süreleri (yanaşma x yanaşma)."""
        k = ("gecis", a, b)
        if k not in self._yan:
            A, B = self.yanasmalar(a), self.yanasmalar(b)
            self._yan[k] = np.array([[self.yol(x["on"], x["yon"], y["on"], y["yon"])[0] for y in B] for x in A]).reshape(len(A), len(B))
        return self._yan[k]

    def _tam(self, is_):
        k = ("tam", is_)
        if k not in self._yan:
            self._yan[k] = np.array([self.is_suresi(is_, y)[1] for y in self.yanasmalar(is_)])
        return self._yan[k]

    def dizi(self, isler):
        """En hızlı yanaşmalarla iş dizisi. -> dict(sure, bitis={iş: an}, bas, adim=[(iş, yanaşma, yol, varış)]) ya da None"""
        isler = tuple(isler)
        if isler in self._yan:
            return self._yan[isler]
        self._yan[isler] = None
        if not isler:
            c, yon, org = min(self.baslangiclar_oz(), key=lambda b: abs(b[0]).sum())
            self._yan[isler] = dict(sure=0.0, bitis={}, bas=(org, yon), adim=[])
            return self._yan[isler]
        if any(not self.yanasmalar(i) for i in isler):
            return None
        varis, onceki = [np.array([x[0] for x in self._ilk(isler[0])])], [None]
        for a, b in zip(isler, isler[1:]):
            T = (varis[-1] + self._tam(a))[:, None] + self._gecis(a, b)
            onceki.append(T.argmin(0))
            varis.append(T.min(0))
        son = varis[-1] + self._tam(isler[-1])
        i = int(np.argmin(son))
        if not math.isfinite(son[i]):
            return None
        sec = [i]
        for o in onceki[:0:-1]:
            sec.append(int(o[sec[-1]]))
        sec = sec[::-1]
        adim, bitis = [], {}
        for j, (is_, i) in enumerate(zip(isler, sec)):
            y, v = self.yanasmalar(is_)[i], float(varis[j][i])
            if j == 0:
                _, si, yo = self._ilk(is_)[i]
            else:
                o = self.yanasmalar(isler[j - 1])[sec[j - 1]]
                yo = self.yol(o["on"], o["yon"], y["on"], y["yon"])[1]
            adim.append((is_, y, yo, v))
            bitis[is_] = v + self.is_suresi(is_, y)[0] + (.6 if is_[0] == "tg" else .3)
        _, yon, org = self.baslangiclar_oz()[si]
        self._yan[isler] = dict(sure=float(son[sec[-1]]), bitis=bitis, bas=(org, yon), adim=adim)
        return self._yan[isler]

    def cikislar(self):
        """Başlangıçlardan düz çıkış noktaları: [(başlangıç no, mesafe, konum, yön, geri mi)] (önü duvara dönük robot geri geri çıkar; yerinde dönülebilen ilk nokta ve biraz ötesi)"""
        if not hasattr(self, "_cik"):
            self._cik = []
            for si, (c, yon, _) in enumerate(self.baslangiclar_oz()):
                if self.durus in ("sag", "sol"):
                    self._cik += self._yandan(si, c, yon)
                    continue
                D = np.arange(.05, 1.3, .05)
                geri = self.durus == "on"
                X = c + D[:, None] * np.array([math.cos(yon), math.sin(yon)]) * (-1 if geri else 1)
                ok = [i for i in np.nonzero(self.bos(X))[0] if self.duz(c, X[i])]
                self._cik += [(si, float(D[i]), X[i], yon, geri) for i in (ok[:1] + ok[2:3] + ok[5:6] + ok[9:10])]
        return self._cik

    def _yandan(self, si, c, yon):
        """Yanı duvara dönük başlangıç: robot olduğu yerde sahaya döner (duvar onu iter), sonra düz çıkar."""
        from .profil import yan_cikis
        k = 0 if self.taraf == "sağ" else 1
        u = np.array([0.0, 1.0]) if k == 0 else np.array([1.0, 0.0])                 # sahaya doğru
        y = yan_cikis(self.p, self.durus, self._bosluk(float(self._bas_t(c, yon)), self.durus)[3])
        if y is None:
            return []
        son = c + u * y[1]
        son[k] += y[0] if k == 0 else -y[0]
        if (_parca_uzaklik(np.array([c]), np.array([son]), self.P)[0] - self.r - self.R < .004).any():        # dönerken çevresindeki parçalar
            return []
        D = np.arange(.05, 1.3, .05)
        X = son + D[:, None] * u
        ok = [i for i in np.nonzero(self.bos(X))[0] if self.duz(son, X[i])]
        return [(si, float(D[i]), X[i], math.atan2(*(X[i] - c)[::-1]), False) for i in (ok[:1] + ok[2:3] + ok[5:6] + ok[9:10])]

    def _bas_t(self, c, yon):
        """Dönme merkezi -> gövde orijininin duvar boyunca yeri"""
        return (c - self.p.kayma * np.array([math.cos(yon), math.sin(yon)]))[0 if self.taraf == "sağ" else 1]

    def baslangiclar_oz(self):
        if not hasattr(self, "_bas"):
            self._bas = self.baslangiclar()
        return self._bas


# ============================================================================= iki robotun planı
def yarim_say(pinler, yiginlar, toggle):
    """(görünen yarım, >=2 yarımlı goal, puan) tahmini. pinler: kırmızı goal kümesi; yiginlar: {yığın: goal}"""
    top = goal = puan = 0
    for g in KENDI:
        if TARAF[g] not in toggle:
            continue
        dolu = g.startswith("neu") or g in pinler
        n = 0 if not dolu else 2 if g in yiginlar.values() else 1
        top, goal, puan = top + n, goal + (n >= 2), puan + 10 * n
    return top, goal, puan


def eksik_isler(sart, goller, tg, alinan):
    """Kullanıcının "mutlaka yap" dediklerinden yapılmayanların sayısı. İşler: ("goal", ad), ("tg", ad), ("al", yığın)"""
    return sum(ad not in dict(goal=goller, tg=tg, al=alinan)[tur] for tur, ad in (sart or {}).get("mutlaka") or ())


def ortak_dizi(ort):
    """Otonomu sabit ortağın ölçülen hareketi, plan dizisi yerine."""
    return dict(sure=0.0, bitis={}, bas=((ort["bas"][0], ort["bas"][1]), ort["bas"][2]), adim=[], iz=ort["iz"], pinler=ort["pin"], ister={g: t for g, (_, t) in ort["ister"].items()})


def dagilimlar(yuklu, yiginlar, esik, sart=None):
    """Bütün iş paylaşımları: ([r0 işleri], [r1 işleri], (yarım, goal, puan)). yuklu: ön yüklemeli robotlar.
    sart: dict(mutlaka, dokunma: [(tür, ad)], ortak: otonomu sabit ortağın yaptıkları (calis.ortak_isi))"""
    out, sart = [], sart or {}
    ort, yasak = sart.get("ortak"), {tuple(x) for x in sart.get("dokunma") or ()}
    o_pin, o_koy, o_tg = (ort["pin"], ort["koy"], tuple(ort["tg"])) if ort else ({}, {}, ())
    kimler = (1 - ort["i"],) if ort else (0, 1)
    KENDI = [g for g in globals()["KENDI"] if ("goal", g) not in yasak and g not in o_koy.values()]
    yiginlar = [y for y in yiginlar if ("al", y) not in yasak and not (ort and y in ort["al"])]
    K = [g for g in ("red_left", "red_bottom") if ("goal", g) not in yasak and g not in o_pin]
    yuklu = [i for i in yuklu if i in kimler]
    pin_sec = [dict(zip(yuklu, s)) for s in itertools.permutations(K, len(yuklu))] if yuklu else [{}]
    if (ort or yasak) and len(K) < len(yuklu):                # boşta goal kalmadıysa pin elde kalır
        pin_sec = [dict(zip(y, s)) for n in range(len(K), -1, -1) for y in itertools.combinations(yuklu, n) for s in itertools.permutations(K, n)]
    for pin in pin_sec:
        for n in range(len(yiginlar), -1, -1):
            for ys in itertools.combinations(sorted(yiginlar), n):
                for gs in itertools.permutations(KENDI, n):
                    if any(g.startswith("red") and g not in pin.values() and g not in o_pin for g in gs):
                        continue
                    for tg in (("left", "bottom"), ("left",), ("bottom",), ()):
                        bek = {y: g for g, (y, _) in ort["ister"].items() if g in pin.values() and g not in gs} if ort else {}
                        if any(t in o_tg or ("tg", t) in yasak for t in tg):
                            continue
                        if eksik_isler(sart, {*pin.values(), *gs, *o_pin, *o_koy.values()}, {*tg, *o_tg}, {*ys, *(ort["al"] if ort else ())}):          # ortağın koyacağı yığın benim pinime bağlıysa o da sayılır
                            continue
                        puan = yarim_say({*pin.values(), *o_pin}, {**dict(zip(ys, gs)), **o_koy, **bek}, (*tg, *o_tg))
                        for kim in itertools.product(kimler, repeat=n + len(tg)):
                            J = [[], []]
                            for i, g in pin.items():
                                J[i].append(("pin", g))
                            for (y, g), i in zip(zip(ys, gs), kim):
                                J[i].append(("yigin", y, g))
                            for t, i in zip(tg, kim[n:]):
                                J[i].append(("tg", t))
                            out.append((J[0], J[1], puan))
    awp = [o for o in out if o[2][0] >= esik[0] and o[2][1] >= esik[1]]
    return awp, out


def siralar(isler):
    """Bir robotun iş sıraları: ön yükleme pin'i yığından önce bırakılır (SG6: elde tek pin)."""
    for s in itertools.permutations(isler):
        pin = [i for i, x in enumerate(s) if x[0] == "pin"]
        yig = [i for i, x in enumerate(s) if x[0] == "yigin"]
        if pin and yig and min(yig) < pin[0]:
            continue
        yield tuple(a for x in s for a in ([("al", x[1]), ("koy", x[2])] if x[0] == "yigin" else [x]))


def bacaklar(H, d, bekleme=None):
    """Dizi -> zaman çizelgesi: [(t0, t1, konum0, yön0, konum1, yön1)] (dönme merkezi)."""
    if "iz" in d:
        return d["iz"]
    p, L = H.p, []
    bekleme = bekleme or {}
    org, yon = d["bas"]
    c = np.array(org) + p.kayma * np.array([math.cos(yon), math.sin(yon)])
    t, y = 0.0, yon

    def ekle(s, c2, y2):
        nonlocal t, c, y
        if s > 0:
            L.append((t, t + s, c, y, c2, y2))
        t, c, y = t + s, c2, y2
    for j, (is_, yan, yol, _) in enumerate(d["adim"]):
        if bekleme.get(j):
            ekle(bekleme[j], c, y)
        for (n, geri) in yol:
            n = np.array(n)
            if np.hypot(*(n - c)) < .005:
                continue
            a = math.atan2(*(n - c)[::-1]) + (math.pi if geri else 0)
            ekle(p.don(a - y), c, a)
            ekle(p.sur(np.hypot(*(n - c))), n, a)
        ekle(p.don(yan["yon"] - y), c, yan["yon"])
        s, tum = H.is_suresi(is_, yan)
        ekle(s, yan["uc"], yan["yon"])
        ekle(tum - 2 * s, yan["uc"], yan["yon"])
        ekle(s, yan["on"], yan["yon"])
    return L


def _an(L, t):
    for a, b, c0, y0, c1, y1 in L:
        if t < b:
            u = max(0.0, (t - a) / (b - a))
            return c0 + (c1 - c0) * u, y0 + math.remainder(y1 - y0, 2 * math.pi) * u
    return (L[-1][4], L[-1][5]) if L else None


def _dik(p, c, y, pay):
    u = np.array([math.cos(y), math.sin(y)])
    s = np.array([u[1], -u[0]])
    o = c - p.kayma * u
    x0, x1, y0, y1 = p.tum
    return np.array([o + a * s + b * u for a, b in ((x0 - pay, y0 - pay), (x1 + pay, y0 - pay), (x1 + pay, y1 + pay), (x0 - pay, y1 + pay))])


def _kesisir(A, B):
    for P in (A, B):
        for i in range(2):
            n = P[(i + 1) % 4] - P[i]
            a, b = A @ n, B @ n
            if a.max() < b.min() or b.max() < a.min():
                return False
    return True


def carpisma(HA, LA, HB, LB, pay=.02):
    """İki robotun ilk çakışma anı ya da None."""
    son = max([L[-1][1] for L in (LA, LB) if L] or [0])
    for t in np.arange(0, son + .1, .1):
        a, b = _an(LA, t), _an(LB, t)
        if a is None or b is None:
            return None
        if np.hypot(*(a[0] - b[0])) < HA.Rmax + HB.Rmax + 2 * pay and _kesisir(_dik(HA.p, *a, pay), _dik(HB.p, *b, pay)):
            return float(t)
    return None


def _zamanla(H, D):
    """İki dizi için gereken beklemeler: sıra kısıtı (pin önce, yığın sonra) ve çarpışma. -> (süre, beklemeler) ya da None"""
    W = [{}, {}]
    for _ in range(14):
        L = [bacaklar(H[i], D[i], W[i]) for i in (0, 1)]
        bitis = []
        for i in (0, 1):
            ek, b = 0.0, {}
            for j, a in enumerate(D[i]["adim"]):
                ek += W[i].get(j, 0)
                b[j] = D[i]["bitis"][a[0]] + ek
            bitis.append(b)
        if max(max(b.values(), default=0) for b in bitis) > SURE_SINIR:
            return None
        pin = {a[0][1]: bitis[i][j] for i in (0, 1) for j, a in enumerate(D[i]["adim"]) if a[0][0] == "pin"}
        for d in D:
            pin.update(d.get("pinler") or {})
        degisti = False
        for i in (0, 1):
            for j, a in enumerate(D[i]["adim"]):
                if a[0][0] == "koy" and a[0][1] in pin and bitis[i][j] < pin[a[0][1]] + .4:
                    W[i][j] = W[i].get(j, 0) + pin[a[0][1]] + .4 - bitis[i][j]
                    degisti = True
                    break
            if degisti:
                break
        if degisti:
            continue
        t = carpisma(H[0], L[0], H[1], L[1])
        if t is None:
            if any(g in pin and pin[g] > s - .3 for d in D for g, s in (d.get("ister") or {}).items()):
                return None                                   # ortak yığını getirdiğinde goal'de pin olmalı
            return max(max(b.values(), default=0) for b in bitis), W
        # hangi robot beklesin: ikisini de dene, çakışmayı en geç/hiç yapan ve az bekleyen
        en = None
        for i in (0, 1):
            if "iz" in D[i]:
                continue
            j = max([j for j, b in bitis[i].items() if (min([x for x in bitis[i].values()]) if j == 0 else bitis[i].get(j - 1, 0)) <= t or j == 0], default=0)
            for s in (.4, .8, 1.3, 2.0, 2.8):
                W2 = [dict(W[0]), dict(W[1])]
                W2[i][j] = W2[i].get(j, 0) + s
                t2 = carpisma(H[0], bacaklar(H[0], D[0], W2[0]), H[1], bacaklar(H[1], D[1], W2[1]))
                puan = (99 if t2 is None else t2) - s * .8
                if (t2 is None or t2 > t + .2) and (en is None or puan > en[0]):
                    en = (puan, W2)
                if t2 is None:
                    break
        if en is None:
            return None
        W = en[1]
    return None


def ara(H, yuklu, esik, en_cok=40, bildir=lambda s: None, sart=None):
    """İki robot için aday planlar, tahmini en hızlı önce. H: [Harita, Harita]
    -> [dict(sure, D=[dizi, dizi], W=[bekleme, bekleme], tahmin=(yarım, goal, puan), awp=bool)]"""
    awp, hepsi = dagilimlar(yuklu, H[0].Y, esik, sart)
    ort = (sart or {}).get("ortak")
    baska = [[h] for h in H]
    if ort and H[1 - ort["i"]].istenen is None:             # ortağın yolu sabit: çakışmayan bir yol için her başlangıç yerini ayrı dene
        baska[1 - ort["i"]] += [H[1 - ort["i"]].yerden(b) for b in H[1 - ort["i"]].baslangiclar_oz()[::2]]
    puanlar = sorted({o[2][2] for o in hepsi if o[2][2] > 0}, reverse=True)
    # önce eşiği geçen paylaşımlar; hiçbiri çizelgeye sığmazsa puanı en yüksekten başlayarak inilir
    for liste, tam in [(awp, True)] + [([o for o in hepsi if o[2][2] == x], False) for x in puanlar]:
        aday = []
        for n, (a, b, puan) in enumerate(liste):
            en = []
            for i, J in ((0, a), (1, b)):
                if ort and i == ort["i"]:
                    en.append([ortak_dizi(ort)])
                    continue
                ds = [d for d in (h.dizi(s) for h in baska[i] for s in siralar(J)) if d is not None and max(d["bitis"].values(), default=0) < SURE_SINIR]
                en.append(sorted(ds, key=lambda d: d["sure"])[:40 if ort else 4])
            if n % 10 == 0:
                bildir(f"{n + 1}/{len(liste)} iş paylaşımı")
            for d0 in en[0]:
                for d1 in en[1]:
                    aday.append((max(max(d["bitis"].values(), default=0) for d in (d0, d1)), d0["sure"] + d1["sure"], len(aday), d0, d1, puan))
        aday.sort(key=lambda x: x[:3])
        out = []
        for a in aday[:260]:
            if len(out) >= en_cok and a[0] > out[-1]["sure"]:
                break
            z = _zamanla(H, (a[3], a[4]))
            if z:
                out.append(dict(sure=z[0], D=[a[3], a[4]], W=z[1], tahmin=a[5], awp=tam))
        if out:
            out.sort(key=lambda o: (o["sure"], sum(d["sure"] for d in o["D"])))
            return out[:en_cok]
    return []


def ozet(pl):
    """Planın kısa Türkçe açıklaması (robot başına)."""
    out = []
    for d in pl["D"]:
        s = []
        for a in d["adim"]:
            t, n = a[0]
            if t in ("al", "gec"):
                continue
            s.append({"tg": f"{AD_TR.get(n)}", "pin": f"pin → {AD_TR.get(n)}", "koy": f"yığın → {AD_TR.get(n)}"}[t].replace("kirmizi", "kırmızı").replace("notr", "nötr"))
        out.append(", ".join(s) or "görev yok")
    return out


# ============================================================================= plan -> adımlar (kod.py)
def adimlar(H, d, W, hazir=True):
    """Dizi -> kod adımları (kod.py biçimi)."""
    p, A = H.p, []
    org, yon = d["bas"]
    y = yon
    c = np.array(org) + p.kayma * np.array([math.cos(yon), math.sin(yon)])
    yaz = lambda m: A.append(dict(tur="yazi", metin=m))
    orj = lambda n, a: tuple(np.array(n) - p.kayma * np.array([math.cos(a), math.sin(a)]))
    ilk_is, kald = True, 0.0
    cikis = True
    hz = lambda: p.yuk_hiz if tur == "koy" or tasi else 100            # yığın havadayken robotu yatırmayan hız
    for j, (is_, yan, yol, _) in enumerate(d["adim"]):
        tur, ad = is_
        num = str(ad).replace("stack", "")
        tasi = any(a[0][0] == "al" for a in d["adim"][:j]) and next(a[0][0] for a in d["adim"][:j][::-1] if a[0][0] in ("al", "koy")) == "al"
        yaz({"gec": "ara nokta" if tur == "gec" else "", "tg": f"{AD_TR.get(ad)}", "pin": f"on yukleme pin'i -> {AD_TR.get(ad)}", "al": f"yigin {num}: al", "koy": f"yigin -> {AD_TR.get(ad)}"}[tur])
        if j == 0:
            A.append(dict(tur="hazir"))
        if tur == "al" and not any(a[0][0] == "pin" for a in d["adim"][:j]) and not any(a[0][0] == "al" for a in d["adim"][:j]) and p.kiskac:
            A.append(dict(tur="kiskac", ac=True))
        if W.get(j):
            A.append(dict(tur="bekle", ms=int(round(W[j] * 1000, -1))))
        if tur in ("al", "pin") and p.per:
            q = p.al["derece"] if tur == "al" else p.koy["pin"]["derece"]
            if abs(q - kald) > 3:
                A.append(dict(tur="kaldir", derece=q, bekle=False))
                kald = q
        for (n, geri) in yol:
            n = np.array(n)
            if np.hypot(*(n - c)) < .005:
                continue
            a = math.atan2(*(n - c)[::-1]) + (math.pi if geri else 0)
            if cikis and not geri and abs(math.remainder(a - y, 2 * math.pi)) < 1e-3:
                pass                                          # duvardan düz çıkış: dönüş yok
            elif abs(math.remainder(a - y, 2 * math.pi)) > math.radians(.3):
                A.append(dict(tur="don", hedef=tuple(n), geri=geri))
            cikis = False
            A.append(dict(tur="sur", hedef=orj(n, a), geri=geri, hiz=hz()))
            c, y = n, a
        if tur == "gec":
            continue
        uc, yo = np.array(yan["uc"]), yan["yon"]
        if tur == "tg":
            if abs(math.remainder(yo - y, 2 * math.pi)) > math.radians(.3):
                A.append(dict(tur="don", hedef=None, yon=yo, geri=yan["geri"]))
            A.append(dict(tur="carp", hedef=orj(uc, yo), geri=yan["geri"], hiz=100, fazla=60, toggle=ad))
            son = j == len(d["adim"]) - 1
            u = (np.array(yan["on"]) - uc) / yan["L"]
            hed = uc + u * (min(.10, yan["L"]) if son else yan["L"])
            A.append(dict(tur="sur", hedef=orj(hed, yo), geri=not yan["geri"], hiz=100, **({"not": "toggle'dan ve duvardan ayril"} if son else {})))
            c, y = hed, yo
            continue
        bilgi = p.al if tur == "al" else p.koy["pin" if tur == "pin" else "neu" if ad.startswith("neu") else "red"]
        hedef = H.Y[ad] if tur == "al" else H.G[ad]
        A.append(dict(tur="don", hedef=hedef, geri=False, yan=bilgi["yan"]))
        if ilk_is and hazir:
            A.append(dict(tur="hazir_bekle"))
            ilk_is = False
        if p.per and (tur == "koy" or tur == "al" or tur == "pin"):
            A.append(dict(tur="kaldirma_bekle"))
        A.append(dict(tur="sur", hedef=orj(uc, yo), geri=False, hiz=hz(), son=True, ms=int(round(p.sur(yan["L"]) * 1100 * (100 / hz()) ** .8 + 200, -1)), uzan=bilgi["uzan"], nokta=hedef,
                      **{"not": "kiskac " + ("yigin" if tur == "al" else "goal") + " ekseninde"}))
        A.append(dict(tur="bekle", ms=130))
        A.append(dict(tur="kiskac", ac=tur != "al"))
        A.append(dict(tur="bekle", ms=170))
        if tur == "al" and p.per:
            g = next((a[0][1] for a in d["adim"][j + 1:] if a[0][0] == "koy"), "red_left")
            kald = p.koy["neu" if g.startswith("neu") else "red"]["derece"]
            A.append(dict(tur="kaldir", derece=kald, bekle=False))
        A.append(dict(tur="sur", hedef=orj(yan["on"], yo), geri=True, hiz=p.yuk_hiz if tur == "al" else hz(), **{"not": "geri cekil"}))
        c, y = np.array(yan["on"]), yo
    return duvardan_once(A) if durus_bul(yon, 0 if H.taraf == "sağ" else 1) == "on" else A


def duvardan_once(A):
    """Önü duvara dönük robot: kafa, kıskaç ve kaldırma ancak robot duvardan ayrılınca çalışır."""
    k = next((i for i, a in enumerate(A) if a["tur"] == "sur"), None)
    if k is None:
        return A
    sonra = [a for a in A[:k] if a["tur"] in ("hazir", "kiskac", "kaldir", "ham")]
    return [a for a in A[:k + 1] if not any(a is b for b in sonra)] + sonra + A[k + 1:]
