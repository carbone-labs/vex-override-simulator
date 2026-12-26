"""VEX V5 GPS sensörü. API: https://api.vex.com/v5/home/cpp/Smart_Port_Devices/GPS_Sensor.html

İsteğe bağlıdır (kullanıcı kararı, 2026-12-26): projedeki robotta "gps" bölümü yoksa sensör yoktur ve hiçbir şey değişmez.
  "gps": {port, x_mm, y_mm, yon, hata_mm, hata_derece, kor_mm}
    x_mm, y_mm : sensörün robottaki yeri, gövde ortasından (sağ +, ileri +)
    yon        : kameranın robotta baktığı yön (0 ileri, 90 sağ, 180 geri)
Belgelenmiş davranış:
  - (0, 0) saha ortası; x sağa, y yukarıya (kılavuz Ek A çizimindeki yön); heading 0 = +y, saat yönünde artar.
  - kalite 100: konum ve yön geçerli; ~90: konum şeritten değil, tahminle; 0-80: yalnız yön geçerli, düşmeye devam eder; 0: her şey donar.
  - Koddaki ox, oy ve açı kayması sensörün robottaki yerini söyler; okumalar robotun referans noktasına çevrilir.
VARSAYIM (VEX sayı yayımlamıyor; projede değiştirilir): hatanın büyüklüğü, şeridin kaç mm'den yakında görülemediği ve
şerit görünmeyince kalitenin ne hızla düştüğü. Parçaların ve öbür robotların kamerayı kapatması hesaba katılmaz.
"""
import math

import numpy as np

VARSAYILAN = dict(port=20, x_mm=0.0, y_mm=-150.0, yon=180.0, hata_mm=15.0, hata_derece=0.5, kor_mm=400.0)
SINIR = dict(port=(1, 21), x_mm=(-300, 300), y_mm=(-300, 300), yon=(0, 359.99), hata_mm=(0, 200), hata_derece=(0, 10), kor_mm=(0, 1500))
YENILEME = .02                  # s
HATA_S = .5                     # hatanın yavaşça değişme süresi (durup beklemek ortalamayı iyileştirir)
TAHMIN_S = .5                   # şerit kaybolunca konumun tahminle sürdüğü süre (kalite 90)
DUSUS = 20.0                    # sonra kalitenin saniyede düşüşü
DUVAR = 1.788


def oku(v):
    """proje.json bölümü -> tam sözlük; yoksa None. Aralık dışı değer ValueError verir."""
    if not v:
        return None
    out = {k: float(v.get(k, d)) for k, d in VARSAYILAN.items()}
    for k, (a, b) in SINIR.items():
        if not a <= out[k] <= b:
            raise ValueError(f"GPS ayarı {k} {a} ile {b} arasında olmalı ({out[k]:g} verildi).")
    out["port"] = int(out["port"])
    return out


class Alici:
    """Sensörün kendisi: robot başına bir tane, her 10 ms'de güncellenir."""

    def __init__(self, ctx, ayar):
        self.ctx, self.a = ctx, ayar
        p, yaw = ctx.robot.pose()
        self.rng = np.random.default_rng(np.frombuffer(np.array([p[0], p[1], yaw], float).round(6).tobytes(), np.uint32))      # aynı başlangıç -> aynı hata
        self.e = self.rng.standard_normal(3)
        self.gormedi, self.son = 1e9, None
        self.konum, self.cw, self.kalite = np.zeros(2), 0.0, 0
        self.elle = None                            # setLocation ile verilen (konum kayması, yön kayması)
        self.t = -1.0
        self.guncelle()

    def gercek(self):
        """(konum mm, kameranın saat yönündeki açısı °, sahadaki bakış yönü rad)"""
        (x, y), yaw = self.ctx.robot.pose()[0][:2], self.ctx.robot.pose()[1]
        c, s = math.cos(yaw), math.sin(yaw)
        gx, gy = self.a["x_mm"] / 1000, self.a["y_mm"] / 1000        # sağ, ileri
        kam = yaw - math.radians(self.a["yon"])
        return np.array([x + gy * c + gx * s, y + gy * s - gx * c]) * 1000, 90.0 - math.degrees(kam), kam

    def gorur(self, p, kam):
        """Kameranın baktığı duvar şeridi yeterince uzakta mı."""
        u, x = (math.cos(kam), math.sin(kam)), p / 1000
        d = min((DUVAR * math.copysign(1, k) - q) / k for k, q in zip(u, x) if abs(k) > 1e-9)
        return d * 1000 >= self.a["kor_mm"]

    def guncelle(self):
        t = self.ctx.match.t
        if t - self.t < YENILEME - 1e-9:
            return
        dt, self.t = (t - self.t if self.t >= 0 else 0.0), t
        k = math.exp(-dt / HATA_S)
        self.e = self.e * k + math.sqrt(1 - k * k) * self.rng.standard_normal(3)
        p, cw, kam = self.gercek()
        if self.gorur(p, kam):
            self.gormedi, self.kalite, self.elle = 0.0, 100, None
        else:
            self.gormedi += dt
            self.kalite = 90 if self.gormedi <= TAHMIN_S else max(0, int(80 - DUSUS * (self.gormedi - TAHMIN_S)))
        dp, da = self.elle or (np.zeros(2), 0.0)
        if self.kalite >= 90:
            self.konum = p + dp + self.e[:2] * self.a["hata_mm"]
        if self.kalite > 0:
            self.cw = cw + da + float(self.e[2]) * self.a["hata_derece"]

    def yerlestir(self, konum, cw):
        """setLocation: şerit görünmüyorken başlangıç yerini koddan al (görününce şerit geçerli olur)."""
        p, g, _ = self.gercek()
        self.elle = (np.asarray(konum, float) - p, cw - g)
        self.gormedi = 0.0                          # buradan sonra tahminle sürer
        self.t = -1.0
        self.guncelle()
