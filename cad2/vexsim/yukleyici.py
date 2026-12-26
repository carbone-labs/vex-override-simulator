"""Yükleyiciler (Loader), yalnız Skills. Ölçüler kılavuz Ek A "Loader Specifications" ve "Field Element Locations" çizimlerinden:
  - 4 adet, köşelerde; ekseni yan duvardan 290,6 mm (merkezden 1492,6 mm); duvardan 95 mm taşar, 102,1 mm geniş.
  - İnikken üstü 365 mm; kalkıkken alt kenarı 301 mm, üstü 583,5 mm. Parça yeri: 86 mm'lik dairenin merkezi (duvardan ~49 mm).
Kurallar: RSC2 + SG11 ve resmî soru-cevap 3196 (6 Ağustos 2026): Skills'in otonomunda da parça verilebilir, yalnız kırmızı yükleyicilerden.
RSC4: en çok 3 kırmızı/sarı pin, 4 mavi/sarı pin ve 7 bardak.

Takım üyesinin davranışı (kullanıcı kararı, 2026-12-26): listesi olan yükleyici kalkık durur, ilk parça baştan altında hazırdır.
Robot parçayı alıp UZAK mesafeye çekilince süre başlar, bekleme_s sonra sıradaki parça dik konur.

proje.json: "yukleyiciler": {"alt": ["pin:Y/R", "yigin:Y/B", ...], "ust": [...], "bekleme_s": 2.0}
  "alt": kırmızı istasyonun alt duvar tarafındaki yükleyicisi, "ust": üst duvar tarafındaki.
  "pin:Y/R": tek pin, üstte sarı altta kırmızı. "yigin:Y/B": bardak + pin, pinin üstü sarı altı mavi.

  python -m vexsim.yukleyici        # kalkık yükleyicinin görüntü mesh'lerini yeniden üretir
"""
import math
import os

import numpy as np

from vex3d.model import ASSETS, _halves, fmt

DUVAR = 1.788
Y = 1.4926                      # merkezden yana uzaklık
DERIN, YARIM = .099, .051       # saha CAD'inde duvardan taşma ve yarı genişlik
INIK_UST, KALKIK_ALT, KALKIK_UST = .365, .301, .5835
KALKMA = KALKIK_UST - INIK_UST
YER = {"alt": (-(DUVAR - .049), -Y), "ust": (-(DUVAR - .049), Y)}
UZAK = .45                      # robotun ortası parça yerinden bu kadar uzaktaysa takım üyesi yeni parçayı koyar (m)
GITTI = .10                     # parça yerinden bu kadar ayrıldıysa yer boşalmıştır (m)
BEKLEME = 2.0
TURLER = ("pin:Y/R", "pin:R/Y", "pin:Y/B", "pin:B/Y", "yigin:Y/R", "yigin:R/Y", "yigin:Y/B", "yigin:B/Y")
SINIR = dict(R=3, B=4, bardak=7)
MESH = "field_e41c41.stl"       # saha CAD'inin kırmızı parçaları (kırmızı yükleyicilerin kızağı da bunda)
KLASOR = os.path.join(ASSETS, "yukleyici")


def oku(veri):
    """proje.json bölümü -> dict(alt=[...], ust=[...], bekleme_s). Hatalı ya da kurala aykırı liste ValueError verir."""
    veri = veri or {}
    out = {k: [str(x) for x in veri.get(k) or []] for k in YER}
    out["bekleme_s"] = float(veri.get("bekleme_s", BEKLEME))
    if not 0 <= out["bekleme_s"] <= 60:
        raise ValueError("Yükleyici bekleme süresi 0 ile 60 saniye arasında olmalı.")
    hepsi = out["alt"] + out["ust"]
    for x in hepsi:
        if x not in TURLER:
            raise ValueError(f"Yükleyici listesinde bilinmeyen parça: {x}")
    say = dict(R=sum("R" in x.split(":")[1] for x in hepsi), B=sum("B" in x.split(":")[1] for x in hepsi), bardak=sum(x.startswith("yigin") for x in hepsi))
    for k, ad in (("R", "kırmızı/sarı pin"), ("B", "mavi/sarı pin"), ("bardak", "bardak")):
        if say[k] > SINIR[k]:
            raise ValueError(f"Yükleyicilerde en çok {SINIR[k]} {ad} olabilir (listede {say[k]}).")
    return out


def parcalar(liste, cfg, visual):
    """Listelerdeki parçaların cisimleri (saha dışında bekler) ve maç katmanındaki kayıtları."""
    B, items = [], []
    for a, ad in enumerate(YER):
        for k, x in enumerate(liste[ad]):
            tur, (ust, alt) = x.split(":")[0], x.split(":")[1].split("/")
            pin = _halves(dict(halves=[ust, alt], axis=[0, 0, 1]), visual)
            n = f"{'pin' if tur == 'pin' else 'stack'}9{a + 1}{k + 1}"
            z = .076 if tur == "pin" else .0833
            park = np.array([-2.35 - .13 * (k % 4), YER[ad][1] * .5 + .15 * (k // 4) * math.copysign(1, YER[ad][1]), z])
            govde = (f'<geom name="{n}" type="cylinder" size=".037 .075" mass="{cfg.pin_mass}" rgba="0 0 0 0" class="obj"/>{pin}' if tur == "pin" else
                     f'<geom name="{n}" type="cylinder" size=".04 .1245" pos="0 0 .0425" mass="{cfg.pin_mass + cfg.cup_mass}" rgba="0 0 0 0" class="obj"/>'
                     f'<body pos="0 0 .085">{pin}</body>' + _halves(dict(halves=["clear", "dark"], axis=[0, 0, 1]), visual))
            B.append(f'<body name="{n}" pos="{fmt(park)}"><freejoint name="{n}"/>{govde}</body>')
            it = dict(name=n, kind="pin" if tur == "pin" else "stack", owner=None, halves=[ust, alt], yukleyici=ad, park=park, z=z,
                      grip=np.zeros(3) if tur == "pin" else np.array([0, 0, .084]))
            if tur != "pin":
                it.update(cup_up="clear", cup_down="dark")
            items.append(it)
    return B, items


def govdeler(kalkik, visual):
    """Dört yükleyicinin katı gövdesi. kalkik: kaldırılmış (listesi olan) kırmızı yükleyiciler."""
    out = []
    for sx, taraf in ((-1, "kırmızı"), (1, "mavi")):
        for ad, (_, y) in YER.items():
            n, kal = f"yukleyici_{taraf}_{ad}", sx < 0 and ad in kalkik
            kutu = lambda k, x, dy, z, h: (f'<geom name="{n}{k}" type="box" size="{fmt(h)}" pos="{fmt([sx * (DUVAR - x), y + dy, z])}" '
                                           f'rgba="0.7 0.7 0.75 {0 if visual else .4}" class="fix"/>')
            if kal:
                z0, z1 = KALKIK_ALT, KALKIK_UST
                out += [kutu("", DERIN / 2, 0, (z0 + z1) / 2, [DERIN / 2, YARIM, (z1 - z0) / 2]),
                        kutu("_arka", .003, 0, z0 / 2, [.003, YARIM, z0 / 2])]
                if visual:                                  # saydam hazne
                    out.append(f'<geom type="box" size="{fmt([DERIN / 2 - .002, YARIM - .004, (z1 - z0) / 2 - .02])}" '
                               f'pos="{fmt([sx * (DUVAR - DERIN / 2), y, (z0 + z1) / 2])}" rgba="0.85 0.9 0.95 .18" class="vis"/>')
            else:
                out.append(kutu("", DERIN / 2, 0, INIK_UST / 2, [DERIN / 2, YARIM, INIK_UST / 2]))
    return out


def mesh_xml(kalkik):
    """(asset, geom): kırmızı saha mesh'i yerine yükleyicisiz hali + her kırmızı yükleyicinin kızağı (kalkıksa yukarıda)."""
    rgb = " ".join(f"{int(MESH[6:12][i:i + 2], 16) / 255:.3f}" for i in (0, 2, 4))
    A, W = [], []
    for ad, z in (("saha", 0), *((k, KALKMA if k in kalkik else 0) for k in YER)):
        A.append(f'<mesh name="yuk_{ad}" file="yukleyici/{ad}.stl" inertia="shell"/>')
        W.append(f'<geom type="mesh" mesh="yuk_{ad}" pos="0 0 {z}" rgba="{rgb} 1" class="vis"/>')
    return "".join(A), "".join(W)


class Yukleyiciler:
    """Maç sırasında parçaları sırayla koyar. Match bunu her adımda çağırır."""

    def __init__(self, mac, liste, items):
        self.mac, self.bekleme = mac, liste["bekleme_s"]
        self.sira = {ad: [it for it in items if it["yukleyici"] == ad] for ad in YER if liste[ad]}
        self.durum = {}

    def reset(self):
        for ad, L in self.sira.items():
            for it in L:
                it["state"] = "bekliyor"
                self._yerlestir(it, it["park"], sabit=True)
            self.durum[ad] = dict(k=0, bos=None, devrik=False)
            self._koy(ad)

    def _yerlestir(self, it, p, sabit):
        m, d = self.mac.model, self.mac.data
        d.qpos[it["q"]:it["q"] + 7] = [*p, 1, 0, 0, 0]
        d.qvel[it["v"]:it["v"] + 6] = 0
        d.eq_active[it["otur"]] = int(sabit)
        if sabit:
            m.eq_data[it["otur"], 3:6], m.eq_data[it["otur"], 6:10] = p, [1, 0, 0, 0]

    def _koy(self, ad):
        D, L = self.durum[ad], self.sira[ad]
        it = L[D["k"]]
        D.update(k=D["k"] + 1, bos=None, devrik=False)
        it["state"] = "field"
        self._yerlestir(it, [*YER[ad], it["z"]], sabit=False)
        self.mac.log(f"{ad} yükleyiciye {it['name']} kondu (kalan {len(L) - D['k']})")

    def adim(self):
        M = self.mac
        for ad, L in self.sira.items():
            D, yer = self.durum[ad], np.array(YER[ad])
            it = L[D["k"] - 1]
            if it["state"] == "field" and np.hypot(*(M.data.xpos[it["body"]][:2] - yer)) < GITTI:
                D["bos"] = None
                if not D["devrik"] and M.data.xmat[it["body"]][8] < .9:
                    D["devrik"] = True
                    M.log(f"{ad} yükleyicideki {it['name']} devrildi")
                continue
            if D["k"] >= len(L) or any(np.hypot(*(r.pose()[0][:2] - yer)) < UZAK for r in M.robots):
                D["bos"] = None
            elif D["bos"] is None:
                D["bos"] = M.t
            if D["bos"] is not None and M.t - D["bos"] >= self.bekleme - 1e-9:
                self._koy(ad)


def _uret():
    from .lod import read_stl, write_stl
    V, F = read_stl(os.path.join(ASSETS, MESH))
    c = V[F].mean(1)
    os.makedirs(KLASOR, exist_ok=True)
    kalan = np.ones(len(F), bool)
    for ad, (x, y) in YER.items():
        s = (np.abs(c[:, 0] - x) < .12) & (np.abs(c[:, 1] - y) < .08) & (c[:, 2] > .004)
        kalan &= ~s
        print(ad, s.sum())
        write_stl(os.path.join(KLASOR, f"{ad}.stl"), V, F[s])
    write_stl(os.path.join(KLASOR, "saha.stl"), V, F[kalan])


if __name__ == "__main__":
    _uret()
