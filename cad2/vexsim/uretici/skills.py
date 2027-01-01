"""Skills üreticisi: tek robotla 60 saniyede en çok puan.

Görevler (plan ışın aramasıyla kurulur, süreler profildeki ölçülerden):
  pin   ön yükleme pin'i ya da rulonun aldığı pin -> boş goal (yığınların tabanı)
  yığın sahadaki ya da yükleyicideki bardak + pin -> üstünde pin olan goal, robotun kaldırabildiği kata kadar
  tg    dört toggle'dan biri            rulo  AXON'un arka rulosuyla yerde yatan pin
  son   orta alanda bitiş (8 puan)
Ayarlama ve kod yazımı maç üreticisiyle ortaktır (kod.py: öğretmen sürüşü). Sıralama: sapmalı denemelerin ortalama puanı.
"""
import copy
import functools
import json
import math

import numpy as np

from vex3d.model import CLAW, Config3D
from vexsim import yukleyici as Y
from vexsim.game import COLOR, CUP_HALF, ORTA_IC, ORTA_PUAN, PIN_BOT, PIN_TOP, TG_SIDE, WALL_FACE, WEDGE, _layout, _stacks

from . import incelt, kod, plan

_layout = functools.lru_cache(None)(_layout)

SON = 59.0                      # tahmini bitiş sınırı (s); öğretmen sürüşü gerçek süreyi ölçer
GENISLIK = 120                  # ışın araması: her adımda tutulan durum
PUAN_SN = 1.0                   # aramada bir saniyenin değeri (puan)
TG_SN = 4.5                     # henüz çevrilmemiş toggle'ın beklenen süresi
KAT = CUP_HALF + .084           # her yığının goal'ü yükselttiği miktar (m)
YIGIN_Z = .1675
KAVRA, BIRAK = .33, .33
RULO_MS = int((.281 + CLAW[1]) / Config3D().roller_speed * 1000) + 150          # rulodan kıskaca
RULO_M = .281                   # rulo bittiğinde dönme merkezinin pine uzaklığı
AD = {**plan.AD_TR, "neu_top": "notr ust goal", "neu_right": "notr sag goal", "blue_top": "mavi ust goal", "blue_right": "mavi sag goal", "center": "orta goal",
      "right": "sag toggle", "top": "ust toggle", "alt": "alt yukleyici", "ust": "ust yukleyici"}
DUVAR = {"left": (0, -1), "right": (0, 1), "bottom": (1, -1), "top": (1, 1)}          # toggle -> (eksen, yön)
ham = lambda cpp, py: dict(tur="ham", cpp=cpp, py=py)
YAT = ham(["Kafa.spinToPosition(0, degrees, 100, velocityUnits::pct, false);   // kafa yatik: rulo pini alabilir"], ["kafa.spin_to_position(0, DEGREES, 100, PERCENT, False)   # kafa yatik: rulo pini alabilir"])
RULO_AC = ham(["Rulo.spin(forward, 100, velocityUnits::pct);"], ["rulo.spin(FORWARD, 100, PERCENT)"])
rulo_bekle = lambda no: ham([f"while (Brain.Timer.time(msec) - rulo{no} < {RULO_MS}) wait(10, msec);   // pin rulodan kiskaca ulassin"],
                             [f"while brain.timer.time(MSEC) - rulo{no} < {RULO_MS}:   # pin rulodan kiskaca ulassin", "    wait(10, MSEC)"])
YUK_HIZ = 45                    # yükleyicinin altına yavaş girilir (%)
KOSE = "stack712"               # alt yükleyicinin önündeki yığın
RULO_KAPA = ham(["Rulo.stop();"], ["rulo.stop()"])


# ----------------------------------------------------------------------------- saha
class SkillsHarita(plan.Harita):
    YARI, PAY = False, .010

    def __init__(self, profil, itilen=(), tasi=False):
        self.itilen, self.TASI = dict(itilen), tasi
        self.ALCAK = profil.yuk_hiz < 80
        super().__init__(profil, "sol")
        self._oz = None
        ks = np.arange(-.8, .81, .02)                        # orta alan dardır: sık aralıkta en boş noktalar; ayrıca ortak yanaşma noktaları
        X = np.array([(x, y) for x in ks for y in ks if abs(x) + abs(y) < .95])
        X = X[self.bos(X, (), tasi)]
        X = X[np.argsort(-(np.linalg.norm(X[:, None] - self.P[None], axis=-1) - self.r - self.R).min(1))] if len(X) else X
        M = []
        for m in [*self.merkezler(), *X]:
            if np.linalg.norm(self.N - m, axis=1).min() > .03 and all(np.hypot(*(m - q)) > .09 for q in M):
                M.append(m)
        if M:
            self.N = np.concatenate([self.N, M])
            self.NN = self._gorus(np.repeat(self.N, len(self.N), 0), np.tile(self.N, (len(self.N), 1))).reshape(len(self.N), -1)

    def _saha(self):
        E, G, _ = plan.saha()
        S = {s["name"]: s for s in _stacks(_layout(), True)}
        yer = {e[4]: e[:2] for e in E}
        E = [(*self.itilen.get(e[4], e[:2]), *e[2:]) for e in E]
        E += [(sx * 1.74, sy * Y.Y, .06, .45, f"yuk_{sx}_{sy}") for sx in (-1, 1) for sy in (-1, 1)]
        self.yigin = S
        return E, G, {n: yer[n] for n in S if n not in self.itilen}

    def baslangiclar_oz(self):
        if self._oz is None:
            self._oz = self.baslangiclar()[::2]
        return self._oz

    def merkezler(self):
        """Yerinde (yığın taşırken de) dönülebilen, en çok hedefe düz uzanılan ayrık noktalar."""
        if not hasattr(self, "_mrk"):
            p, ks = self.p, np.arange(-1.5, 1.51, .04)
            X = np.array([(x, y) for x in ks for y in ks])
            X = X[self.bos(X, (), True)]
            n = np.zeros(len(X))
            top = np.zeros(len(X))
            for ad, h in [*self.Y.items(), *self.G.items()]:
                v = np.array(h) - X
                L = np.linalg.norm(v, axis=1)
                d = L - (p.al["uzan"] - p.kayma)
                g = (d > .04) & (d < .6)
                g[g] = self._gorus(X[g], X[g] + v[g] * (d[g] / L[g])[:, None], (ad,))
                n, top = n + g, top + np.where(g, d, 0)
            sec = []
            for i in np.lexsort((top / np.maximum(n, 1), -n)):
                if n[i] < 2 or len(sec) >= 16:
                    break
                if all(np.hypot(*(X[i] - X[j])) > .15 for j in sec):
                    sec.append(i)
            self._mrk = [X[i] for i in sec]
        return self._mrk

    # ------------------------------------------------------------ yol (plan.Harita.yol'un bütün saha için hızlı hali)
    def _tablo(self):
        k = np.linspace(0, 2 * math.pi, 1025)
        self._dt = plan.Harita._don(self, k)
        V = self.N[None] - self.N[:, None]
        D = np.linalg.norm(V, axis=-1)
        self.TH = np.arctan2(V[..., 1], V[..., 0])
        self.SD = np.where(self.NN & (D > .05), self._sur(D), np.inf)
        self._kay, self._var = {}, {}

    def _don(self, x):
        if not hasattr(self, "_dt"):
            self._tablo()
        return self._dt[(np.remainder(x, 2 * math.pi) * (1024 / (2 * math.pi)) + .5).astype(np.int32)]

    def _kaynak(self, a, ya):
        """a'dan (yön ya) ara konumlara tek ve iki bacakla varış süreleri."""
        k = (round(a[0], 3), round(a[1], 3), round(ya, 3))
        if k not in self._kay:
            don, P = self._don, np.array([0, math.pi])
            g, ta, da = self._komsu(a)
            A = np.where(g, don(ta + P[:, None] - ya) + da, np.inf)                       # (g1, n)
            I = np.nonzero(g)[0]
            T2, on, th = np.full((2, len(self.N)), np.inf), np.zeros((2, len(self.N)), int), np.zeros((2, len(self.N)))
            if len(I):
                for gm in (0, 1):
                    X = np.stack([A[g1][I][:, None] + don(self.TH[I] + P[gm] - ta[I][:, None] - P[g1]) + self.SD[I] for g1 in (0, 1)]).reshape(2 * len(I), -1)
                    j = X.argmin(0)
                    T2[gm], on[gm] = X[j, np.arange(X.shape[1])] + .03, j
                    th[gm] = self.TH[I[j % len(I)], np.arange(X.shape[1])]
            self._kay[k] = A, ta, I, T2, on, th
        return self._kay[k]

    def _varis(self, b, yb):
        k = (round(b[0], 3), round(b[1], 3), round(yb, 3))
        if k not in self._var:
            g, t, d = self._komsu(b)
            t = t + math.pi
            self._var[k] = t, np.stack([np.where(g, d + self._don(yb - t - x), np.inf) for x in (0, math.pi)])
        return self._var[k]

    def yol(self, a, ya, b, yb):
        k = (round(a[0], 3), round(a[1], 3), round(ya, 3), round(b[0], 3), round(b[1], 3), round(yb, 3))
        if k in self._yol:
            return self._yol[k]
        if not hasattr(self, "_dt"):
            self._tablo()
        a, b, don = np.array(a, float), np.array(b, float), self._don
        if np.hypot(*(b - a)) < .01:
            self._yol[k] = r = float(don(yb - ya)), []
            return r
        en, yol = math.inf, None
        if self.duz(a, b):
            t0 = math.atan2(*(b - a)[::-1])
            for g in (0, 1):
                t = float(don(t0 + g * math.pi - ya) + self._sur(np.hypot(*(b - a))) + don(yb - t0 - g * math.pi))
                if t < en:
                    en, yol = t, [(b, bool(g))]
        A, ta, I, T2, on, th = self._kaynak(a, ya)
        tb, B = self._varis(b, yb)
        P, N = (0, math.pi), self.N
        for g2 in (0, 1):
            for g1 in (0, 1):
                T = A[g1] + don(tb + P[g2] - ta - P[g1]) + B[g2] + .03
                j = int(T.argmin())
                if T[j] < en - .02:
                    en, yol = float(T[j]), [(N[j], bool(g1)), (b, bool(g2))]
        for g2 in (0, 1):
            for gm in (0, 1):
                T = T2[gm] + don(tb + P[g2] - th[gm] - P[gm]) + B[g2] + .03
                j = int(T.argmin())
                if T[j] < en - .02:
                    o = int(on[gm][j])
                    en, yol = float(T[j]), [(N[I[o % len(I)]], o >= len(I)), (N[j], bool(gm)), (b, bool(g2))]
        self._yol[k] = en, yol
        return self._yol[k]

    def sureler(self, a, ya, giris):
        """a'dan (yön ya) bir işin bütün yanaşmalarına yol() süreleri; giris: [(konum, yön)]"""
        if not hasattr(self, "_dt"):
            self._tablo()
        a, don = np.array(a, float), self._don
        Q, yb = np.array([g[0] for g in giris], float), np.array([g[1] for g in giris], float)
        v = Q - a
        L = np.hypot(v[:, 0], v[:, 1])
        t0 = np.arctan2(v[:, 1], v[:, 0])
        g = self._gorus(np.repeat(a[None], len(Q), 0), Q)
        d = self._sur(L)
        en = np.min([np.where(g, don(t0 + x - ya) + d + don(yb - t0 - x), np.inf) for x in (0, math.pi)], 0)
        A, ta, I, T2, on, th = self._kaynak(a, ya)
        k = tuple((round(q[0], 3), round(q[1], 3), round(y, 3)) for q, y in giris)
        if k not in self._var:
            V = [self._varis(q, y) for q, y in giris]
            tb, B = np.stack([x[0] for x in V]), np.stack([x[1] for x in V], 1)          # (m, n), (g2, m, n)
            J = np.nonzero(np.isfinite(B).any((0, 1)))[0]                                # yalnız hedefi gören ara konumlar
            self._var[k] = J, tb[:, J], B[:, :, J]
        J, tb, B = self._var[k]
        if not len(J):
            return np.where(L < .01, don(yb - ya), en)
        A, ta, T2, th = A[:, J], ta[J], T2[:, J], th[:, J]
        P = (0, math.pi)
        for g2 in (0, 1):
            for g1 in (0, 1):
                en = np.minimum(en, (A[g1] + don(tb + P[g2] - ta - P[g1]) + B[g2]).min(1) + .03)
                en = np.minimum(en, (T2[g1] + don(tb + P[g2] - th[g1] - P[g1]) + B[g2]).min(1) + .03)
        return np.where(L < .01, don(yb - ya), en)

    def _yer(self, hedef, uz, eng, h, rh, tasi, al=False, yonler=None):
        """Kıskacı hedefe getiren yanaşmalar."""
        p, out, ortak = self.p, [], []
        sb = p.sabit[h]
        if sb is not None and uz - sb[3] < rh - .006:
            return []
        hedef = np.array(hedef)
        for yon in np.arange(0, 2 * math.pi - .01, math.pi / 12) if yonler is None else yonler:
            u = np.array([math.cos(yon), math.sin(yon)])
            rc = hedef - (uz - p.kayma) * u
            for L in np.arange(.04, .75, .03):
                on = rc - L * u
                if self.bos(on, (), tasi)[0] and (not al or self.bos(on, eng, True)[0]):
                    if self.duz(on, rc, eng):
                        out.append(dict(on=on, yon=yon, uc=rc, geri=False, L=float(L)))
                    break
        for X in self.merkezler() if yonler is None else ():
            v = hedef - X
            L = float(np.hypot(*v)) - (uz - p.kayma)
            if .04 <= L <= .8:
                u = v / np.hypot(*v)
                if self.duz(X, X + L * u, eng):
                    ortak.append(dict(on=X, yon=math.atan2(u[1], u[0]), uc=X + L * u, geri=False, L=L))
        out.sort(key=lambda a: a["L"])
        ortak.sort(key=lambda a: a["L"])
        return ortak[:4] + out[:3 if ortak else 6]

    def yanasmalar(self, is_):
        """[dict(on, yon: giriş; cik, cik_yon: çıkış; s: iş anına, tam: çıkışa kadar süre)]"""
        if is_ in self._is:
            return self._is[is_]
        p, tur, ad = self.p, is_[0], is_[1]
        A = []
        if tur == "tg":
            k, s = DUVAR[ad]
            dis = np.zeros(2)
            dis[k] = s
            for yuz, y in p.yuzler.items():
                yon = math.atan2(*(dis if yuz == "on" else -dis)[::-1])
                for t in np.arange(-.36, .37, .06):
                    uc = np.zeros(2)
                    uc[k], uc[1 - k] = s * (WALL_FACE - y), t
                    self._ekle(A, uc + p.kayma * np.array([math.cos(yon), math.sin(yon)]), yon, dis, (), yuz == "arka", False)
            A = sorted(A, key=lambda a: (a["L"], abs(a["uc"][1 - k])))[::2][:5]
        elif tur == "al":
            A = self._yer(self.Y[ad], p.al["uzan"], (ad,), .27, .041, False, True) if ad in self.Y else []
        elif tur == "pin":
            q = pin_kati(p, GOAL_H[ad], len(is_) > 2)
            A = self._yer(self.G[ad], q["uzan"], (ad,), .075, .071, False) if q else []
        elif tur == "koy":
            q = kat(p, GOAL_H[ad] + .002 + KAT * is_[2])
            A = self._yer(self.G[ad], q["uzan"], (ad,), .075, .071, True) if q else []
        elif tur == "yuk":                                  # köşede dönmeye yer yok: sahanın içinden hafif açılı yanaşılır
            q = p.al_pin if is_[2] == "pin" else p.al
            sy = -1 if ad == "alt" else 1
            if q and yukleyiciye_uzanir(p, q):
                A = self._yer(Y.YER[ad], q["uzan"], (f"yuk_-1_{sy}",), .27, .037, False, True, [math.pi - sy * math.radians(a) for a in range(0, 25, 3) if yukleyici_aci(p, q, math.radians(a))])
        elif tur == "rulo":
            A = self._rulo(ad)
        for a in A:
            if "tam" not in a:
                h = YUK_HIZ if tur == "yuk" else hiz_koy(p, is_[2] if tur == "koy" else 0 if tur == "pin" and len(is_) > 2 else -1)
                s = float(p.sur(a["L"])) * (100 / h) ** .9
                a.update(cik=a["on"], cik_yon=a["yon"], s=s, tam=2 * s + (.25 if tur == "tg" else KAVRA if tur in ("al", "yuk") else BIRAK))
        self._is[is_] = A
        return A

    def _rulo(self, ad):
        """Yatan pine arkadan, kendi ekseninde (kümenin dışından) yanaşma; yolu kapatan yığın gerekirse yana itilir."""
        P, a = _yatan(ad)
        p, out = self.p, []
        yon, son = math.atan2(a[1], a[0]), P + RULO_M * a
        kume = tuple(n for n in self.ad if n.startswith("pin")) + (ad,)
        for d in (.44, .48, .52, .60):
            c0 = P + d * a
            if self.bos(c0)[0] and self.duz(c0, son, kume):
                s = float(p.don(.0) + p.sur(d - RULO_M) * 2.2 + .15)
                out.append(dict(on=c0, yon=yon, cik=son, cik_yon=yon, s=s, tam=s, son=son, it=None))
                break
        if out:
            return out
        on_ = p.kutu[.27][3] - p.kayma
        for n, S in self.Y.items():                         # önündeki yığını dik yönde it, yerine geç
            S = np.array(S)
            d = float((S - P) @ a)
            c0 = P + d * a
            if np.hypot(*(S - c0)) > .06 or not .42 < d < .7 or not self.bos(c0, (n,))[0] or not self.duz(c0, son, kume + (n,)):
                continue
            for w in (np.array([-a[1], a[0]]), np.array([a[1], -a[0]])):
                it = max(.06, p.R[.27] + .065 - on_ - .041)      # robot c0'da dönerken yığına değmeyecek kadar
                uc = c0 + it * w
                yeni = uc + (on_ + .041) * w                # yığın robotun önünde kalır
                eng = np.linalg.norm(self.P - yeni, axis=1) - self.r - .041
                if any(e < 0 and m != n for e, m in zip(eng, self.ad)) or not self.duz(c0, uc, (n,)):
                    continue
                for L in (.33, .39, .45, .51, .57):
                    on = c0 - L * w
                    if self.bos(on)[0] and self.duz(on, uc, (n,)):
                        s = float(p.sur(L + it) * 1.2 + p.sur(it) + p.don(math.pi / 2) + p.sur(d - RULO_M) * 2.2 + .3)
                        out.append(dict(on=on, yon=math.atan2(w[1], w[0]), cik=son, cik_yon=yon, s=s, tam=s, son=son, it=dict(uc=uc, c0=c0, ad=n, yeni=tuple(yeni))))
                        break
        return out[:1]


def _yatan(ad):
    """Yatan pinin yeri ve kümesinden dışarı bakan ekseni."""
    P, a = next((np.array(i["pos"][:2]), np.array(i["axis"][:2])) for i in _layout()["items"] if f"pin{i['id']}" == ad)
    return P, a / np.hypot(*a)


GOAL_H = dict(neu_left=.1465, neu_top=.1465, neu_bottom=.1465, neu_right=.1465, red_left=.0825, red_bottom=.0825, blue_right=.0825, blue_top=.0825, center=.2227)


def _sec(p, z0, z1):
    B = [b for b in p.tablo if z0 <= b[3] <= z1 and b[4] < 4.5]
    if not B:
        return None
    q0 = p.al["q"] if p.al else p.q0
    q, uz, yan, z, _ = min(B, key=lambda b: abs(b[0] - q0))
    return dict(q=q, derece=(q - p.q0) / p.per if p.per else 0.0, uzan=uz, yan=yan, z=z)


def uyarla(p):
    """Yığını pin'in ortasına yakın (alçak) tutan profil: aynı kaldırmayla daha yüksek kata konur. Dönme yarıçapı gerçek köşelerden alınır."""
    if p.ad != "axon":                                       # AXON'un kafası yolda yatıp kalkar: onda temkinli kutu değeri kalır
        p = copy.copy(p)
        p.R = p.R_gercek
    if not (p.al and p.per):
        return p
    a = next((q for q in (_sec(p, YIGIN_Z + d, YIGIN_Z + d + .003) for d in np.arange(.008, .042, .003)) if q), None)
    if a and a["z"] < p.al["z"]:
        p = copy.copy(p)
        p.al = a
    return p


def kat(p, ust):
    """Yığını, üst pin'inin merkezi 'ust' yüksekliğinde olan goal'e koyan kaldırma: dict(derece, uzan, yan, z) ya da None."""
    if p.al is None:
        return None
    gerek = p.al["z"] + (ust + PIN_TOP) - (YIGIN_Z - .0845 - CUP_HALF)
    return next((q for q in (_sec(p, gerek + a, gerek + a + .02) for a in (.03, .02, .012, .006)) if q), None)


def pin_kati(p, h, yerden=False):
    """Pin'i h yüksekliğindeki goal'e koyan kaldırma. yerden: pin yükleyicinin altından, kıskacın altında kalarak alındı (ön yükleme ve rulo pini ortalı durur)."""
    if yerden:
        gerek = p.al_pin["z"] + h - (.0755 - PIN_BOT)
        return next((q for q in (_sec(p, gerek + a, gerek + a + .02) for a in (.03, .02, .012, .006)) if q), None)
    return _sec(p, h + .078, h + .28) if p.al else None


def yukleyiciye_uzanir(p, q):
    """Kıskaç duvardan 49 mm'deki parçaya, gövde kalkık hazneye (duvardan 99 mm) ve duvara çarpmadan yetişiyor mu."""
    return (p.on_ust is None or p.on_ust <= q["uzan"] - .055) and p.tum[3] <= q["uzan"] + .044


def yukleyici_aci(p, q, a):
    """Yükleyiciye a radyan açıyla girince ön köşeler arka duvara değmiyor mu (parçadan duvara 43 mm; açık çeneler 5 cm yana taşar)."""
    return all((y - q["uzan"]) * math.cos(a) + (abs(x) + (.05 if y > q["uzan"] - .06 else 0)) * math.sin(a) < .038 for x, y in p.on_kose)


def hiz_koy(p, n):
    """Yığın n. kata koyulurken sürüş hızı (%): kaldırma ne kadar yüksekse o kadar yavaş."""
    return 100 if n < 0 or p.yuk_hiz >= 100 else p.yuk_hiz if n == 0 else max(30, int(p.yuk_hiz * .6))


def kaldirma_s(p, a, b):
    return abs(a - b) / 1000 + .15 if p.per else 0.0


# ----------------------------------------------------------------------------- puan
def goal_puani(g, yigin, toggles, orta):
    """yigin: görünen yarımlar [[...], ...]; game.Match._skills_goal ile aynı kural."""
    if g == "center":
        ana, sari = "RB", orta
    else:
        ana, sari = COLOR[TG_SIDE[WEDGE[g]]], WEDGE[g] in toggles
    return sum(5 if h in ana else 10 for pin in yigin for h in pin if h in ana or (h == "Y" and sari))


def puan(goller, toggles, orta):
    return sum(goal_puani(g, y, toggles, orta) for g, y in goller) + (ORTA_PUAN if orta else 0)


# ----------------------------------------------------------------------------- arama
class _D:
    """Arama durumu. T[j]: son işin j. yanaşmasından çıkış anı; geri: (önceki durum, iş, harita, seçilen önceki yanaşma[j], varış[j])"""
    __slots__ = ("T", "goller", "tg", "kul", "itilen", "yuk", "elde", "geri", "is_", "derin", "cik_it")

    def __init__(s, **k):
        for a, b in k.items():
            setattr(s, a, b)


class Arama:
    def __init__(self, p, on_yukleme, bildir=lambda x: None, sart=None):
        self.sart = sart or {}
        self.yasak = {tuple(x) for x in self.sart.get("dokunma") or ()}
        self.p = p = uyarla(p)
        self.on, self.bildir = bool(on_yukleme and p.al), bildir
        self._har, self._gec, self._son = {}, {}, {}
        self.rulo = p.ad == "axon"
        self.yuk_var = any(q and yukleyiciye_uzanir(p, q) for q in (p.al, p.al_pin))
        lay = _layout()
        self.yatan = [f"pin{i['id']}" for i in lay["items"] if i["kind"] == "pin" and abs(i["axis"][2]) < .5] if self.rulo else []
        self.pinY = {f"pin{i['id']}": i["halves"][0] for i in lay["items"] if i["kind"] == "pin"}

    def H(self, itilen=(), tasi=False):
        k = (itilen, tasi)
        if k not in self._har:
            if tasi and np.allclose(self.H(itilen).Rt, self.H(itilen).R):         # yük gövdenin içinde kalıyor: aynı harita
                self._har[k] = self._har[(itilen, False)]
                return self._har[k]
            self._har[k] = SkillsHarita(self.p, itilen, tasi)
            self._har[k].istenen = (self.sart.get("bas") or [None])[0]
            self._har[k].durus = (self.sart.get("durus") or [None])[0]
        return self._har[k]

    def gecis(self, itilen, tasi, a, b, a_it):
        """a'nın (a_it haritasında yapılan işin) çıkışından b'nin girişine süreler."""
        k = (itilen, tasi, a, b, a_it)
        if k not in self._gec:
            H, h0 = self.H(itilen, tasi), self.H(itilen)
            A, B = self._cikis(a, a_it), h0.yanasmalar(b)
            self._gec[k] = np.array([H.sureler(x["cik"], x["cik_yon"], [(y["on"], y["yon"]) for y in B]) for x in A]).reshape(len(A), len(B))
        return self._gec[k]

    def _cikis(self, a, itilen):
        """İşin çıkış yerleri. Rulonunki yalnız pine bağlıdır (yığın itilmeden önceki haritada tanımlanmıştı)."""
        if a[0] != "rulo":
            return self.H(itilen).yanasmalar(a)
        P, e = _yatan(a[1])
        return [dict(cik=P + RULO_M * e, cik_yon=math.atan2(e[1], e[0]))]

    def ekle(self, s, is_, tasi=False, ek=0.0):
        """s'nin ardına bir iş: yeni (T, geri) ya da None."""
        B = self.H(s.itilen).yanasmalar(is_)
        if not B:
            return None
        if s.is_ is None:
            I = self.H()._ilk(is_)
            V, o = np.array([x[0] for x in I]) + ek, None
        else:
            G = s.T[:, None] + self.gecis(s.itilen, tasi, s.is_, is_, s.cik_it) * (1.1 if tasi and self.p.yuk_hiz < 80 else 1.0) + ek
            o, V = G.argmin(0), G.min(0)
        T = V + np.array([b["tam"] for b in B])
        return (T, (s, is_, s.itilen, tasi, o, V)) if np.isfinite(T).any() and T.min() < SON else None

    def _yeni(self, s, r, is_, **k):
        d = dict(goller=s.goller, tg=s.tg, kul=s.kul, itilen=s.itilen, yuk=s.yuk, elde=s.elde, derin=s.derin + 1, cik_it=s.itilen)
        d.update(k)
        return _D(T=r[0], geri=r[1], is_=is_, **d)

    def _koyuldu(self, s, g, yarim, yigin):
        G = dict(s.goller)
        L = [list(x) for x in G.get(g, ())]
        if yigin and L and L[-1]:
            L[-1] = L[-1][1:]
        G[g] = tuple(tuple(x) for x in L + [list(yarim)])
        return tuple(sorted(G.items()))

    def ardil(self, s):
        """Bir durumdan yapılabilecek bütün görevler."""
        out, G, p = [], dict(s.goller), self.p
        for t in DUVAR:
            if t not in s.tg and ("tg", t) not in self.yasak and (r := self.ekle(s, ("tg", t))):
                out.append(self._yeni(s, r, ("tg", t), tg=s.tg | {t}))
        if not p.al:
            return out
        bos_ = [g for g in GOAL_H if g not in G and ("goal", g) not in self.yasak]
        if s.elde:
            for g in bos_:
                if r := self.ekle(s, ("pin", g), ek=0 if s.is_ else .1):
                    out.append(self._yeni(s, r, ("pin", g), elde=None, goller=self._koyuldu(s, g, s.elde, False)))
            return out
        if s.is_ is None and not self.on and not s.goller and not self.rulo and not self._yukler(s):
            return out                                       # taban olacak pin yok
        for n in self.yatan:                                # rulo: pin + goal
            if n in s.kul:
                continue
            r = self.ekle(s, ("rulo", n), ek=.3)
            if r is None:
                continue
            it = self.H(s.itilen).yanasmalar(("rulo", n))[0]["it"]
            if it and len(s.itilen) >= 2:
                continue
            ara = self._yeni(s, r, ("rulo", n), kul=s.kul | {n} | ({it["ad"]} if it else set()), itilen=tuple(sorted(s.itilen + (((it["ad"], it["yeni"]),) if it else ()))))
            for g in bos_:
                if r2 := self.ekle(ara, ("pin", g), ek=.5):
                    out.append(self._yeni(ara, r2, ("pin", g), derin=s.derin + 1, goller=self._koyuldu(s, g, [self.pinY[n]], False)))
        yy = [(("al", y), self.H().yigin[y]["halves"], None) for y in self.H(s.itilen).Y if y not in s.kul and ("al", y) not in self.yasak]
        yy += self._yukler(s)
        for al, yarim, yuk in yy:
            pin = al[0] == "yuk" and al[2] == "pin"
            r = self.ekle(s, al)
            if r is None:
                continue
            ara = self._yeni(s, r, al, kul=s.kul | ({al[1]} if al[0] == "al" else set()), yuk=yuk or s.yuk)
            if pin:
                for g in bos_:
                    q = pin_kati(p, GOAL_H[g], True)
                    if q is None:
                        continue
                    t = kaldirma_s(p, p.al_pin["derece"], q["derece"])
                    if r2 := self.ekle(ara, ("pin", g, "yer"), True, t if p.yuk_hiz < 80 else max(0, t - .8)):
                        out.append(self._yeni(ara, r2, ("pin", g, "yer"), derin=s.derin + 1, goller=self._koyuldu(s, g, [yarim[0]], False)))
                continue
            for g, L in G.items():
                q = kat(p, GOAL_H[g] + .002 + KAT * (len(L) - 1))
                if q is None:
                    continue
                is_ = ("koy", g, len(L) - 1)
                y2 = yarim
                if al[0] == "yuk":                           # rengi goal'e göre seç: üstte 5'lik renk, altta sarı
                    y2, yeni = self._renk(s.yuk, al, g)
                    if y2 is None:
                        continue
                    ara.yuk = yeni
                t = kaldirma_s(p, p.al["derece"], q["derece"])
                if r2 := self.ekle(ara, is_, True, t if p.yuk_hiz < 80 else max(0, t - .8)):
                    it = s.itilen + ((al[1], (9.0, 9.0)),) if self.yuk_var and al[1] == KOSE else s.itilen        # köşedeki yığın kalktı: alt yükleyicinin önü açık
                    out.append(self._yeni(ara, r2, is_, derin=s.derin + 1, yuk=ara.yuk, itilen=tuple(sorted(it)), goller=self._koyuldu(s, g, y2, True)))
        return out

    def _yukler(self, s):
        """Yükleyiciden alınabilecekler: [(iş, yarımlar, yeni liste)]"""
        out, H = [], self.H(s.itilen)
        for l in ("alt", "ust"):
            for tur in ("pin", "yigin"):
                if H.yanasmalar(("yuk", l, tur)):
                    if tur == "yigin":
                        out.append((("yuk", l, tur), "RY", None))
                    else:
                        for x in ("pin:Y/B", "pin:Y/R"):
                            if (y := self._listeye(s.yuk, l, x)) is not None:
                                out.append((("yuk", l, tur), "Y", y))
                                break
        return out

    @staticmethod
    def _listeye(yuk, l, x):
        y = tuple((k, v + (x,) if k == l else v) for k, v in yuk)
        try:
            Y.oku({k: list(v) for k, v in y})
        except ValueError:
            return None
        return y

    def _renk(self, yuk, al, g):
        ana = "RB" if g == "center" else COLOR[TG_SIDE[WEDGE[g]]] + ("B" if TG_SIDE[WEDGE[g]] == 1 else "R")
        for r in ana:
            if (y := self._listeye(yuk, al[1], f"yigin:{r}/Y")) is not None:
                return [r, "Y"], y
        return None, None

    def _girisler(self, H):
        """Orta alana giren son düz sürüşler: [(dönüş noktası, varış, yön, süre)], her nokta için en kısası."""
        if not hasattr(H, "_gir"):
            p, out = self.p, []
            for n in H.N[np.abs(H.N).sum(1) < ORTA_IC + .75]:
                en = None
                for yon in np.arange(0, 2 * math.pi - .01, math.pi / 8):
                    u = np.array([math.cos(yon), math.sin(yon)])
                    v = np.array([u[1], -u[0]])
                    K = np.array([(y - p.kayma) * u + x * v for x, y in p.kose])
                    for L in np.arange(0, .7, .04):
                        for g in (1, -1):
                            b = n + g * L * u
                            if np.abs(b + K).sum(1).min() < ORTA_IC - .05 and (en is None or L < en[0] - .01) and H.duz(n, b):
                                en = (L, b, yon)
                if en:
                    out.append((n, en[1], en[2], float(p.sur(en[0]))))
            H._gir = out
        return H._gir

    def orta(self, s, en_cok=2):
        """Orta alanda bitiş: (bitiş anı, önceki yanaşma, varış, yön, yol) en erkeni."""
        H = self.H(s.itilen)
        A, en = self._cikis(s.is_, s.cik_it), None
        for i in np.argsort(s.T)[:en_cok]:
            if not np.isfinite(s.T[i]):
                continue
            k = (s.itilen, s.cik_it, s.is_, int(i))
            if k not in self._son:
                a, e = A[i], None
                for n, b, yon, t in sorted(self._girisler(H), key=lambda g: np.hypot(*(g[0] - a["cik"])) + .5 * g[3])[:8]:
                    t1, yol = H.yol(a["cik"], a["cik_yon"], n, yon)
                    if math.isfinite(t1) and (e is None or t1 + t < e[0]):
                        e = (t1 + t, b, yon, list(yol) + ([(b, float((b - n) @ (math.cos(yon), math.sin(yon))) < 0)] if t > 0 else []))
                self._son[k] = e
            e = self._son[k]
            if e and (en is None or s.T[i] + e[0] < en[0]):
                en = (float(s.T[i] + e[0]), int(i), *e[1:])
        return en

    def ara(self, en_cok=14):
        """-> [plan] tahmini puanı en yüksek önce. plan: dict(puan, sure, isler=[...], yuk, ozet)"""
        ilk = _D(T=np.zeros(1), goller=(), tg=frozenset(), kul=frozenset(), itilen=(), yuk=(("alt", ()), ("ust", ())), elde=["Y"] if self.on else None, geri=None, is_=None, derin=0, cik_it=())
        isin, biten = [ilk], {}
        ister = {ad for t, ad in self.sart.get("mutlaka") or () if t == "al"}

        def eksik(n):
            return plan.eksik_isler(self.sart, {g for g, _ in n.goller}, n.tg, n.kul)
        for d in range(16):
            yeni = {}
            for j, s in enumerate(isin):
                if j % 10 == 0:
                    self.bildir(f"{d + 1}. görev, {j}/{len(isin)}")
                for n in self.ardil(s):
                    k = (n.goller, n.tg, n.kul, n.yuk, n.is_)
                    if k not in yeni or n.T.min() < yeni[k].T.min():
                        yeni[k] = n
            if not yeni:
                break

            def deger(n):
                gerek = {WEDGE[g] for g, L in n.goller if g != "center" and any("Y" in x for x in L)}
                return -12 * eksik(n) + puan(n.goller, n.tg | gerek, True) - PUAN_SN * (float(n.T.min()) + TG_SN * len(gerek - n.tg))
            isin = sorted(yeni.values(), key=deger, reverse=True)[:GENISLIK]
            for n in sorted(isin, key=lambda n: (eksik(n), -puan(n.goller, n.tg, True), n.T.min()))[:30]:
                k = (n.goller, n.tg, n.kul & ister)
                if k in biten and biten[k][1] <= n.T.min():
                    continue
                o = self.orta(n)
                orta = o is not None and o[0] < SON
                biten[k] = (puan(n.goller, n.tg, orta), o[0] if orta else float(n.T.min()), n, o if orta else None)
        gerekli = lambda n: n.tg <= {WEDGE[g] for g, L in n.goller if g != "center" and any("Y" in x for x in L)}
        L = sorted((b for b in biten.values() if b[0] > 0 and gerekli(b[2]) and not eksik(b[2])), key=lambda b: (-b[0], b[1]))
        return [self._plan(*b) for b in L[:en_cok]]

    def _plan(self, pu, sure, n, o):
        """Durum zincirini geriye doğru aç."""
        i = o[1] if o else int(np.argmin(n.T))
        isler = []
        s = n
        while s.geri is not None:
            once, is_, itilen, tasi, onceki, V = s.geri
            y, t = self.H(itilen).yanasmalar(is_)[i], float(V[i])
            if onceki is None:
                _, si, yol = self.H()._ilk(is_)[i]
                org, yon = self.H().baslangiclar_oz()[si][2], self.H().baslangiclar_oz()[si][1]
                bas = (float(org[0]), float(org[1]), float(yon))
            else:
                j = int(onceki[i])
                a = self._cikis(once.is_, once.cik_it)[j]
                yol = self.H(itilen, tasi).yol(a["cik"], a["cik_yon"], y["on"], y["yon"])[1]
                i = j
            isler.append(dict(is_=is_, yan=y, yol=yol, t=t, bitis=t + y["s"]))
            s = once
        isler.reverse()
        return dict(puan=int(pu), sure=float(sure), bas=bas, **(dict(duvarsiz=True) if self.H().duvarsiz_mi((bas[:2], bas[2])) else {}), isler=isler, son=None if o is None else dict(konum=o[2], yon=o[3], yol=o[4]),
                    yuk={k: list(v) for k, v in n.yuk}, ozet=ozet(isler, o is not None))


def ozet(isler, orta):
    """[(tür, parça, hedef)] görev listesi (ekran ve kod açıklaması için)."""
    out, elde = [], "pin"
    for x in isler:
        t, ad = x["is_"][:2]
        if t in ("al", "yuk", "rulo"):
            elde = ad if t != "yuk" else ("pin" if x["is_"][2] == "pin" else "stack") + f"@{ad}"
        elif t == "tg":
            out.append(("tg", ad, ad))
        else:
            out.append(("koy", elde, ad))
            elde = "pin"
    return out + ([("son", "", "center")] if orta else [])


# ----------------------------------------------------------------------------- plan -> adımlar
def adimlar(p, pl):
    A, p = [], uyarla(p)
    x, y, yon = pl["bas"]
    u_ = lambda a: np.array([math.cos(a), math.sin(a)])
    durum = dict(c=np.array([x, y]) + p.kayma * u_(yon), y=yon, kald=0.0, kafa="dik", cikis=True)
    D = durum
    orj = lambda n, a: tuple(np.array(n) - p.kayma * u_(a))
    axon = p.ad == "axon"
    sure = lambda d, h: int(round(max(900, p.sur(d) * 1150 * (100 / h) ** .9 + 400), -1))

    def sur(n, geri, hiz, not_=None, **k):
        n = np.array(n, float)
        d = float(np.hypot(*(n - D["c"])))
        if d < .005:
            return
        A.append(dict(tur="sur", hedef=orj(n, D["y"]), geri=geri, hiz=hiz, ms=k.pop("ms", sure(d, hiz)), **k, **({"not": not_} if not_ else {})))
        D["c"] = n

    def git(n, geri, hiz=100):
        n = np.array(n, float)
        f = n - D["c"]
        if np.hypot(*f) < .005:
            return
        a = math.atan2(f[1], f[0]) + (math.pi if geri else 0)
        fark = abs(math.remainder(a - D["y"], 2 * math.pi))
        if not (D["cikis"] and not geri and fark < 1e-3) and fark > math.radians(.3):
            A.append(dict(tur="don", hedef=tuple(n), geri=bool(geri)))
        D.update(cikis=False, y=a)
        sur(n, bool(geri), hiz)

    def don(a):
        if abs(math.remainder(a - D["y"], 2 * math.pi)) > math.radians(.3):
            A.append(dict(tur="don", hedef=None, yon=a, geri=False))
        D["y"] = a

    def kaldir(q):
        if p.per and abs(q - D["kald"]) > 3:
            A.append(dict(tur="kaldir", derece=q, bekle=False))
            D["kald"] = q

    def kafa(k):
        if axon and D["kafa"] != k:
            A.append(dict(tur="hazir") if k == "dik" else YAT)
            D["kafa"] = k

    def yanas(is_, yan, q, hedef, hiz, ac, not_, geri_hiz):
        kafa("dik")
        A.append(dict(tur="don", hedef=tuple(hedef), geri=False, yan=q["yan"]))
        if axon:
            A.append(dict(tur="hazir_bekle"))
        if p.per:
            A.append(dict(tur="kaldirma_bekle"))
        on = D["c"].copy()
        a = math.atan2(*(np.array(hedef) - on)[::-1])
        D["y"] = a
        uc = np.array(hedef) - (q["uzan"] - p.kayma) * u_(a)
        sur(uc, False, hiz, f"kiskac {not_} ekseninde", son=True, uzan=q["uzan"], nokta=tuple(hedef), ms=int(round(p.sur(yan["L"]) * 1100 * (100 / hiz) ** .9 + (600 if hiz == YUK_HIZ else 250), -1)))
        A.append(dict(tur="bekle", ms=150))
        A.append(dict(tur="kiskac", ac=ac))
        A.append(dict(tur="bekle", ms=170))
        return on, geri_hiz

    H = SkillsHarita(p)
    no, ruloda, I = 0, False, pl["isler"]
    for j, x in enumerate(I):
        is_, yan = x["is_"], x["yan"]
        t, ad = is_[0], is_[1]
        sonra = I[j + 1]["is_"] if j + 1 < len(I) else None
        if t in ("al", "yuk", "rulo", "tg") or (t == "pin" and not (j and I[j - 1]["is_"][0] in ("rulo", "yuk"))):
            no += 1
            hedef = AD[sonra[1]] if t in ("al", "yuk", "rulo") and sonra else AD.get(ad, "")
            A.append(dict(tur="yazi", metin=f"{no}) " + {"tg": f"{AD.get(ad)}", "pin": f"on yukleme pin'i -> {hedef}", "al": f"yigin {ad[5:]} -> {hedef}",
                                                         "yuk": f"{AD.get(ad)} -> {hedef}", "rulo": f"yatan pin {ad[3:]} (rulo) -> {hedef}"}[t]))
        if j == 0 and axon:
            A.append(dict(tur="hazir"))
        tasi = t == "koy"
        yerden = t == "pin" and len(is_) > 2                 # yükleyicinin altından alınan pin: yığın gibi alçak taşınır, goal'ün önünde kaldırılır
        q = (kat(p, GOAL_H[ad] + .002 + KAT * is_[2]) if tasi else pin_kati(p, GOAL_H[ad], yerden) if t == "pin" else p.al_pin if t == "yuk" and is_[2] == "pin" else p.al if t in ("al", "yuk") else None)
        hizli = p.yuk_hiz >= 80
        hz = 100 if not (tasi or yerden) or p.yuk_hiz >= 100 else 80
        if t == "rulo":
            kaldir(0.0)
            kafa("yat")
        elif t == "tg":
            kaldir(p.al["derece"] if p.al else 0.0)
        elif yerden and not hizli and p.per:
            kaldir(p.al_pin["derece"] + math.copysign(25, q["derece"] - p.al_pin["derece"]))
        elif not tasi:
            kaldir(q["derece"])
        if t in ("al", "yuk") and not any(a["tur"] == "kiskac" for a in A) and p.kiskac:
            A.append(dict(tur="kiskac", ac=True))
        yol = [(n, g) for n, g in x["yol"] or []]
        for k, (n, g) in enumerate(yol):
            git(n, g, hz)
            if ruloda and k == 0:                            # pin yolda kıskaca ulaşır: kapat, ruloyu durdur, kafayı dikle
                A += [rulo_bekle(ruloda), dict(tur="kiskac", ac=False), dict(tur="bekle", ms=150), RULO_KAPA]
                kafa("dik")
                ruloda = False
        if ruloda and t != "rulo":
            A += [rulo_bekle(ruloda), dict(tur="kiskac", ac=False), dict(tur="bekle", ms=150), RULO_KAPA]
            kafa("dik")
            ruloda = False
        if t == "tg":
            don(yan["yon"])
            uc = np.array(yan["uc"])
            A.append(dict(tur="carp", hedef=orj(uc, yan["yon"]), geri=yan["geri"], hiz=100, fazla=60, toggle=ad))
            D["c"] = uc
            sur(yan["on"], not yan["geri"], 100, "toggle'dan ayril")
        elif t == "rulo":
            if yan["it"]:
                it = yan["it"]
                don(yan["yon"])
                sur(it["uc"], False, 80, "onundeki yigini it")
                sur(it["c0"], True, 100, "geri gel")
            don(yan["cik_yon"])
            A += [ham(["waitUntil(Kafa.isDone());"], ["while not kafa.is_done():", "    wait(10, MSEC)"]), RULO_AC]
            sur(yan["son"], True, 40, "rulo pini alir", ms=3000)
            ruloda = no
            A.append(ham([f"double rulo{no} = Brain.Timer.time(msec);"], [f"rulo{no} = brain.timer.time(MSEC)"]))
        else:
            hedef = Y.YER[ad] if t == "yuk" else H.Y[ad] if t == "al" else H.G[ad]
            al = t in ("al", "yuk")
            if tasi or yerden:
                kaldir(q["derece"])
            h = hiz_koy(p, is_[2]) if tasi else hiz_koy(p, 0) if yerden else YUK_HIZ if t == "yuk" else 100
            on, _ = yanas(is_, yan, q, hedef, h, not al, "parca" if t == "yuk" else "yigin" if al else "goal", h)
            if al and sonra and sonra[0] == "koy":           # hafif robot yolda kaldırır; devrilebilen robot alçak taşır, goal'ün önünde kaldırır
                ust = kat(p, GOAL_H[sonra[1]] + .002 + KAT * sonra[2])["derece"]
                if hizli or not I[j + 1]["yol"]:
                    kaldir(ust)
                elif p.per:
                    kaldir(q["derece"] + math.copysign(25, ust - q["derece"]))
            sur(on, True, max(50, p.yuk_hiz) if al else h, "geri cekil")
    if pl["son"]:
        no += 1
        A.append(dict(tur="yazi", metin=f"{no}) orta alanda bitir"))
        if p.al:
            kaldir(p.al["derece"])
        for n, g in pl["son"]["yol"] or []:
            git(n, g)
        don(pl["son"]["yon"])
    return plan.duvardan_once(A) if plan.durus_bul(yon, 1) == "on" else A


# ----------------------------------------------------------------------------- süreçlerde çalışan işler
_mac = {}


def mac_al(robot, yuk, liste):
    from vexsim.game import Match
    k = (robot, bool(yuk), json.dumps(liste, sort_keys=True))
    if k not in _mac:
        _mac.clear()
        _mac[k] = Match([robot], [(-1.4, .3, 0.0)], preload=[bool(yuk)], visual=False, seconds=60.0, skills=True, yukleyici=liste)
    return _mac[k]


def proje_verisi(robot, yuk, pl, dil, ad="Üretilen Skills"):
    uz = "cpp" if dil == "cpp" else "py"
    x, y, yon = pl["bas"]
    v = dict(ad=ad, surum=1, oyun="override", mod="skills", sure_s=60,
             robotlar=[dict(robot=robot, taraf="sol", baslangic=dict(x=round(x, 4), y=round(y, 4), yon_derece=round(math.degrees(yon), 2)), on_yukleme=bool(yuk),
                            kod=f"{robot}_main.{uz}", dil=dil, gorev=ozet_yazi(pl), **(dict(duvarsiz=True) if pl.get("duvarsiz") else {}))])
    if any(pl["yuk"].values()):
        v["yukleyiciler"] = {**pl["yuk"], "bekleme_s": Y.BEKLEME}
    return v


def ozet_yazi(pl):
    tr = lambda x: x.replace("kirmizi", "kırmızı").replace("notr", "nötr").replace("sag", "sağ").replace("ust", "üst")
    out = []
    for t, parca, hedef in pl["ozet"]:
        out.append("orta alanda bitiş" if t == "son" else tr(AD[hedef]) if t == "tg" else f"{'yığın' if parca.startswith('stack') else 'pin'} → {tr(AD[hedef])}")
    return ", ".join(out)


def ara_isi(robot, yuk, profil, sart=None):
    b = ((sart or {}).get("bas") or [None])[0]
    if b is not None:
        h = SkillsHarita(uyarla(profil))
        h.durus = (sart.get("durus") or [None])[0]
        neden = h.bas_dene(b)[1]
        if neden:
            return [], f"{kod.ROBOT_AD.get(robot, robot)} seçilen yerde başlayamaz: {neden}"
    L = Arama(profil, yuk, sart=sart).ara()
    if sart and (not L or L[0]["puan"] <= 0):
        return [], "Seçtiğin başlangıç ve görev şartlarına uyan bir plan yok. Şartlardan birini kaldırıp yeniden dene."
    if not L or L[0]["puan"] <= 0:
        return [], "Puan getiren bir Skills planı bulunamadı"
    return L, f"{len(L)} plan bulundu, tahmini en çok {L[0]['puan']} puan"


# Ölçüm (AXON, 68 puanlık plan, şart farklı 12 deneme): ayarsız ortalama 32, yönü sensörle tutunca 42, bu ayarla 50 puan.
AYAR = dict(hiz=88, don_esik=.4)


def ogret(robot, yuk, profil, pl, dil="cpp", tur=4):
    """Önce dayanıklı ayarla; plan bu hızla 60 saniyeye sığmaz ve puan kaybederse tam hızla da dene, puanı yüksek olanı al."""
    r = _ogret(robot, yuk, profil, pl, dil, tur, AYAR)
    if r["puan"] < pl["puan"] - 8:
        h = _ogret(robot, yuk, profil, pl, dil, tur, {})
        if h["puan"] > r["puan"]:
            return h
    return r


def _ogret(robot, yuk, profil, pl, dil, tur, ayar):
    """Planı sürerek sabitleri bul, kodu yaz ve kodu 60 saniyelik koşuda dene. -> dict(kaynak={0}, puan, son, hata, neden, olay)"""
    from vexsim.vexcode.interp import Runner
    M = mac_al(robot, yuk, pl["yuk"])
    M.duvar_serbest = {0} if pl.get("duvarsiz") else set()
    profil = uyarla(profil)
    AD_, bas, duz, en, L = incelt.uygula(adimlar(profil, pl), ayar), [pl["bas"]], None, None, []
    for a in AD_:
        if a["tur"] == "sur":
            a["tut"] = True                                    # düz giderken yönü sensörle tut (sensörü olan robotta)
    for t in range(tur):
        M.reset(bas)
        o = kod.Ogretmen(M, 0, profil, AD_, duz)
        M.seconds = 75.0
        try:
            kod.ogretmen_kos(M, [o], sure=75.0, dur=True)
        finally:
            M.seconds = 60.0
        L.append((o.bitis.get(-1), M.points()))
        if -1 not in o.yer:
            k = max(o.yer, default=0)
            return dict(kaynak=None, puan=0, son=75.0, hata=99.0, neden=[f"{len(AD_)} adımın {k}. adımında kaldı"], olay=list(M.events), turlar=L)
        o.carpma = {ad: next((e[0] for e in M.events if e[1].startswith("r0 ") and f"{ad} toggle'a çarptı" in e[1]), None) for ad in DUVAR}
        hata = o.hatalar()
        duz = o.duzelt
        if t > 0 and (en is None or (M.points(), -hata) > (en[4], -en[0])):
            en = (hata, dict(o.sabit), o.bitis[-1], None, M.points())
        if t > 0 and hata < 3 and M.points() >= pl["puan"] - 8:
            break
        if t == 1 and M.points() < pl["puan"] * .55:         # ikinci sürüşte de olmuyorsa plan tutmuyor
            break
    hata, sabit, son, _, _ = en
    y = kod.ROBOT_AD.get(robot, robot)
    x0, y0, a0 = pl["bas"]
    sade = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    bas_ = [f"Otonom uretici (Skills): {y}, 60 saniye, tek robot", f"Baslangic : x={x0:.3f} y={y0:.3f} yon {math.degrees(a0):.0f} derece"]
    metin = ozet_yazi(pl).translate(sade).replace("→", "->").split(", ")
    bas_ += [("Gorevler  : " if i == 0 else "            ") + ", ".join(metin[i:i + 3]) for i in range(0, len(metin), 3)]
    bas_ += [f"Son is    : ~{son:.1f} s", "Yer hesabi: donus jiroskopla, mesafe tekerden; kod sahadaki yerini bilmez"]
    K = kod.yaz(robot, "sol", AD_, sabit, dil, bas_, profil.kazanc)
    M.reset(bas)
    r = Runner(M, [(0, f"r0.{'cpp' if dil == 'cpp' else 'py'}", K)]).run()
    return dict(kaynak={0: K}, puan=r["puan"], neden=r["neden"], son=float(son), hata=round(hata, 1), olay=list(M.events), turlar=L, gorev=[round(min((o.basla[j] for j in o.basla if j >= k), default=son), 2) for k, a in enumerate(AD_) if a["tur"] == "yazi"])


def dene(robot, yuk, pl, kaynak, dil, tohumlar):
    """Hazır kodu başlangıç hatasıyla dene (100 deneme testiyle aynı sapma). -> [(tohum, puan, orta alanda mı)]"""
    from vexsim.sartlar import JITTER, cek
    from vexsim.proje import Proje
    from vexsim.vexcode.interp import Runner
    M = mac_al(robot, yuk, pl["yuk"])
    M.duvar_serbest = {0} if pl.get("duvarsiz") else set()
    P = Proje(".", proje_verisi(robot, yuk, pl, dil))
    M.reset(P.baslangiclar())
    duvar, out = [M.duvar_ekseni(0)], []
    for t in tohumlar:
        M.reset(P.baslangiclar(JITTER, np.random.default_rng(t), duvar), cek(t, 1))
        r = Runner(M, [(0, f"r0.{'cpp' if dil == 'cpp' else 'py'}", kaynak[0])]).run()
        out.append((t, r["puan"], bool(r["ortada"])))
    return out
