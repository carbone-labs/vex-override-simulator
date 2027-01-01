"""Proje: bir klasör = proje.json + robotların kod dosyaları.

proje.json:
  ad, surum, oyun, sure_s, awp ("6/2" ya da "7/3"),
  mod ("skills": 60 saniyelik Skills otonomu, tek robot; yoksa normal otonom),
  yukleyiciler (yalnız Skills): {alt: [parça], ust: [parça], bekleme_s}; vexsim/yukleyici.py,
  robotlar: [ {robot, taraf, baslangic: {x, y, yon_derece}, on_yukleme, kod, dil, gorev, gps (isteğe bağlı; vexsim/vexcode/gps.py),
             duvarsiz (isteğe bağlı: toggle önünde bilerek duvardan boşluklu; SG1'e uymaz, denemelerde ceza sayılmaz)} ]
Koordinatlar metre; +x sahaya doğru (kırmızı sürücü kutusundan bakış), sağ = y < 0, yön 0° = +x, saat yönünün tersi +.
"""
import json
import math
import os

import mujoco
import numpy as np

from .yer import ROBOTLAR          # noqa: E402


def sapma(s, jitter, rng, eksen=None):
    """Başlangıç pozuna yerleştirme hatası; eksen = 0/1: robot duvara yaslı, hata yalnız duvar boyunca.
    2/3: toggle'ın hemen önünde duvardan boşluklu; duvara dik hata yalnız sahaya doğru (hakem toggle'a değen robotu düzelttirir)."""
    x, y, a = s
    ex = rng.uniform(-1, 1) * jitter[0]
    ey = rng.uniform(-1, 1) * jitter[0]
    ea = rng.uniform(-1, 1) * jitter[1]
    if eksen == 0:
        ey = ea = 0.0
    elif eksen == 1:
        ex = ea = 0.0
    elif eksen == 2:
        ey = -math.copysign(.001 + abs(ey), y)
    elif eksen == 3:
        ex = -math.copysign(.001 + abs(ex), x)
    return x + ex, y + ey, a + ea


def _guvenli_yaz(yol, metin):
    """Önce yanına yazılır, sonra yerine geçer: yarıda kesilirse eski dosya bozulmaz."""
    with open(yol + ".tmp", "w", encoding="utf8", newline="\n") as f:
        f.write(metin)
    try:
        os.replace(yol + ".tmp", yol)
    except OSError:
        os.remove(yol + ".tmp")
        raise


class OnayYok(ValueError):
    """Başkasından gelen projenin kodu henüz onaylanmadı."""

    def __init__(self):
        super().__init__("Bu proje başkasından geldi. Önce Kod sayfasında açıp kodunun çalışmasına izin verin.")


class Proje:
    def __init__(self, klasor, veri):
        self.klasor, self.veri = klasor, veri

    # ------------------------------------------------------------ dosya
    @classmethod
    def ac(cls, klasor):
        with open(os.path.join(klasor, "proje.json"), encoding="utf8") as f:
            return cls(klasor, json.load(f))

    def kaydet(self, kaynaklar=None, klasor=None):
        """kaynaklar: {robot sırası: metin}. klasor verilirse 'farklı kaydet'."""
        if klasor:
            os.makedirs(klasor, exist_ok=True)
            if kaynaklar is None:
                kaynaklar = {i: self.kaynak(i) for i in range(len(self.robotlar))}
            self.klasor = klasor
        for i, metin in (kaynaklar or {}).items():
            _guvenli_yaz(self.yol(i), metin)
        _guvenli_yaz(os.path.join(self.klasor, "proje.json"), json.dumps(self.veri, ensure_ascii=False, indent=2))

    @property
    def onaysiz(self):
        return bool(self.veri.get("disaridan"))

    @property
    def ad(self):
        return self.veri.get("ad", os.path.basename(self.klasor))

    @property
    def robotlar(self):
        return self.veri["robotlar"]

    @property
    def sure(self):
        return float(self.veri.get("sure_s", 60 if self.skills else 15))

    @property
    def awp(self):
        """AWP eşiği: '6/2' (normal etkinlik) ya da '7/3' (Dünya Şampiyonası'na doğrudan eleme, SC8)."""
        return self.veri.get("awp", "6/2")

    @property
    def skills(self):
        return self.veri.get("mod") == "skills"

    def yol(self, i):
        return os.path.join(self.klasor, self.robotlar[i]["kod"])

    def kaynak(self, i):
        with open(self.yol(i), encoding="utf8") as f:
            return f.read()

    def baslangic(self, i):
        b = self.robotlar[i]["baslangic"]
        return (float(b["x"]), float(b["y"]), math.radians(float(b["yon_derece"])))

    def baslangic_ayarla(self, i, x, y, yaw):
        if math.dist(self.baslangic(i)[:2], (x, y)) > .002 or abs(math.remainder(self.baslangic(i)[2] - yaw, 2 * math.pi)) > .01:
            self.robotlar[i].pop("duvarsiz", None)              # izin yalnız üreticide seçilen yer içindir
        self.robotlar[i]["baslangic"] = dict(x=round(float(x), 4), y=round(float(y), 4),
                                            yon_derece=round(math.degrees(yaw), 2))

    def duvarsizlar(self):
        return {i for i, r in enumerate(self.robotlar) if r.get("duvarsiz")}

    def baslangiclar(self, jitter=None, rng=None, duvar=None):
        """Başlangıç pozları; jitter=(xy m, yön rad) verilirse yerleştirme hatası eklenir.
        duvar[i] = 0/1: robot duvara yaslı; hata yalnız duvar boyunca (0: x ekseni, 1: y ekseni), yönde ve duvara dik hata yok
        (takım robotu duvara dayar, duvar onu hizalar)."""
        out = []
        for i in range(len(self.robotlar)):
            x, y, a = self.baslangic(i)
            if jitter:
                x, y, a = sapma((x, y, a), jitter, rng, duvar[i] if duvar else None)
            out.append((x, y, a))
        return out

    # ------------------------------------------------------------ simülasyon
    def mac(self, visual=True, jitter=None, rng=None):
        from .game import Match
        m = Match([r["robot"] for r in self.robotlar], self.baslangiclar(),
                  preload=[bool(r.get("on_yukleme")) for r in self.robotlar], visual=visual, seconds=self.sure, awp=self.awp, skills=self.skills,
                  yukleyici=self.veri.get("yukleyiciler") if self.skills else None,
                  gps=[r.get("gps") for r in self.robotlar], sensor=[r.get("sensorler") for r in self.robotlar])
        m.duvar_serbest = self.duvarsizlar()
        if jitter:
            m.reset(self.baslangiclar(jitter, rng, [m.duvar_ekseni(i) for i in range(len(self.robotlar))]))
        return m

    def kosucu(self, mac, kaynaklar=None):
        """Runner kur. kaynaklar verilmezse dosyalar okunur. Sözdizimi hatası CppError olarak yükselir."""
        from .vexcode import Runner
        if self.onaysiz:
            raise OnayYok()
        kaynaklar = kaynaklar or {}
        return Runner(mac, [(i, self.yol(i), kaynaklar.get(i)) for i in range(len(self.robotlar))])


def donuk(s):
    """Kırmızı başlangıç pozunun mavideki karşılığı: saha merkezi etrafında 180° döner (saha buna göre simetriktir)."""
    x, y, a = s
    return (-x, -y, math.remainder(a + math.pi, 2 * math.pi))


class Karsilasma:
    """2'ye 2 maç. kadro: [dict(ittifak "kirmizi"/"mavi", takim, robot, taraf, baslangic, on_yukleme, yol, kaynak)]
    Robot kayıtları kırmızıya göre yazılır (projedeki gibi); mavinin kodu değişmez, robotu sahada 180° döndürülmüş başlar.
    kadro düz veridir (süreçler arası gönderilebilir); kod metni kurulurken okunup içine alınır."""

    def __init__(self, kadro, sure=15.0, awp="6/2"):
        self.kadro, self.sure, self.awp = kadro, float(sure), awp

    @staticmethod
    def uye(pr, i, ittifak, takim=""):
        r = pr.robotlar[i]
        if pr.onaysiz:
            raise OnayYok()
        return dict(ittifak=ittifak, takim=takim, robot=r["robot"], taraf=r["taraf"], baslangic=pr.baslangic(i),
                    on_yukleme=bool(r.get("on_yukleme")), gps=r.get("gps"), sensorler=r.get("sensorler"), duvarsiz=bool(r.get("duvarsiz")), yol=pr.yol(i), kaynak=pr.kaynak(i))

    @classmethod
    def projelerden(cls, kirmizi, mavi):
        """İki proje; süre ve AWP eşiği kırmızı projeden."""
        if kirmizi.skills or mavi.skills:
            raise ValueError("Skills projesi 2'ye 2 maçta oynatılamaz.")
        return cls([cls.uye(pr, i, al, pr.ad) for pr, al in ((kirmizi, "kirmizi"), (mavi, "mavi")) for i in range(len(pr.robotlar))],
                   kirmizi.sure, kirmizi.awp)

    @property
    def ittifaklar(self):
        return [1 if u["ittifak"] == "kirmizi" else -1 for u in self.kadro]

    def baslangiclar(self, jitter=None, rng=None, duvar=None):
        ham = []
        for i, u in enumerate(self.kadro):
            s = tuple(u["baslangic"])
            if jitter:
                s = sapma(s, jitter, rng, duvar[i] if duvar else None)
            ham.append(s if u["ittifak"] == "kirmizi" else donuk(s))
        return ham

    def mac(self, visual=True):
        from .game import Match
        m = Match([u["robot"] for u in self.kadro], self.baslangiclar(), preload=[u["on_yukleme"] for u in self.kadro],
                  visual=visual, seconds=self.sure, awp=self.awp, ittifak=self.ittifaklar, gps=[u.get("gps") for u in self.kadro],
                  sensor=[u.get("sensorler") for u in self.kadro])
        m.duvar_serbest = self.duvarsizlar()
        return m

    def duvarsizlar(self):
        return {i for i, u in enumerate(self.kadro) if u.get("duvarsiz")}

    def kosucu(self, mac):
        from .vexcode import Runner
        return Runner(mac, [(i, u["yol"], u["kaynak"]) for i, u in enumerate(self.kadro)])


def yerlesim_kontrol(mac):
    """Başlangıç konumu uyarıları (mac.reset(starts) sonrası, fizik adımı atılmadan).

    Denetlenen: saha içinde olma, kendi yarı sahada olma (otonom çizgisi x+y <= 0), duvara / saha parçasına /
    diğer robota girmeme ve kılavuzun başlangıç kuralı SG1 (18" kutu, kendi çeyreği, çeyrek başına bir robot,
    duvara değme, goal/toggle/oyun parçasına değmeme).
    """
    m, d = mac.model, mac.data
    mujoco.mj_forward(m, d)
    uyarilar = []
    from .game import WALL_FACE
    for i, r in enumerate(mac.robots):
        P = mac._corners(i)
        if float(np.abs(P[:, :2]).max()) > WALL_FACE:
            uyarilar.append((i, "saha dışına / duvara taşıyor"))
        if not mac.skills and float((mac.alliance[i] * (P[:, 0] + P[:, 1])).max()) > mac.cfg.line_tolerance:
            uyarilar.append((i, "otonom çizgisini geçiyor (rakip yarı saha)"))
    n = d.ncon
    goruldu = set()
    for k in range(n):
        c = d.contact[k]
        if c.dist > -0.002:                      # 2 mm'den az girişim: değme sayılır, uyarı değil
            continue
        r1, r2 = mac.body_robot[m.geom_bodyid[c.geom1]], mac.body_robot[m.geom_bodyid[c.geom2]]
        if r1 >= 0 and r2 >= 0 and r1 != r2:
            key = (int(min(r1, r2)), "diğer robotun içine giriyor")
        elif (r1 >= 0) ^ (r2 >= 0):
            i, other = (int(r1), c.geom2) if r1 >= 0 else (int(r2), c.geom1)
            if other == mac.floor:
                continue
            b = int(m.geom_bodyid[other])
            nm = m.body(b).name if b else (m.geom(other).name or "sabit saha parçası")
            if nm.startswith("pre"):
                continue
            key = (i, f"{'duvar' if nm.startswith('wall') else nm} ile iç içe")
        else:
            continue
        if key not in goruldu:
            goruldu.add(key)
            uyarilar.append(key)
    for i, t in mac.start_rules():                 # başlangıç kuralı SG1 (kılavuz)
        key = (i, "SG1: " + t)
        if key not in goruldu:
            goruldu.add(key)
            uyarilar.append(key)
    return uyarilar
