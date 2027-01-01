"""Robota takılan V5 sensörleri: mesafe, renk (optical), dönüş (rotation / enkoder), çizgi ve basma düğmesi.

İsteğe bağlıdır: projedeki robotta "sensorler" bölümü yoksa hiçbir şey değişmez.
  "sensorler": [{tur, port, x_mm, y_mm, z_mm, yon, egim, takili, kaynak, cap_mm, ters}]
    tur     : mesafe | renk | donus | cizgi | dugme
    port    : 1-21 ya da "A".."H" (3 telli: cizgi, dugme, optik enkoder olarak donus)
    x, y, z : sensörün yeri, robotun ortasından (sağ +, ileri +), yerden yükseklik; maç başındaki duruşta
    yon     : baktığı yön (0 ileri, 90 sağ, 180 geri, 270 sol); egim: aşağı -90, yatay 0, yukarı +90
    takili  : govde | kiskac (kıskaçla birlikte hareket eder)
    kaynak  : donus için ne ölçtüğü: sol | sag (o yanın tekeri), kaldirma, iz (yerde serbest dönen ölçüm tekeri: yeri x, y, yönü yon, çapı cap_mm)
Belgelenmiş davranış (api.vex.com): mesafe 20-2000 mm ölçer, 200 mm altında hata yaklaşık ±15 mm, üstünde %5. Renk adlarının ton aralıkları
kirmizi 340-20, turuncu 20-40, sari 40-60, yesil 80-140, camgöbeği 140-200, mavi 200-240, mor 240-280.
VARSAYIM (belgelerde yok): bir şey görmeyince 9999 mm; mesafe sensörünün görüş açısı; renk sensörünün cismi gördüğü uzaklık; kendi robotunun
parçaları sensörü kapatmaz; çarpışma biçimleri görülür (duvar, goal, parça, toggle, öbür robotlar), ince ayrıntılar görülmez.
Hatasız koşuda okuma tamdır; 100 denemede sensör başına sabit bir hata eklenir (belgedeki sınırlar içinde).
"""
import colorsys
import math

import mujoco
import numpy as np

TURLER = ("mesafe", "renk", "donus", "cizgi", "dugme")
VARSAYILAN = dict(tur="mesafe", port=12, x_mm=0.0, y_mm=150.0, z_mm=80.0, yon=0.0, egim=0.0, takili="govde", kaynak="iz", cap_mm=69.85, ters=False)
SINIR = dict(x_mm=(-400, 400), y_mm=(-400, 400), z_mm=(0, 1000), yon=(0, 359.99), egim=(-90, 90), cap_mm=(20, 130))
MENZIL = (20.0, 2000.0)         # mm
GORUS = math.radians(4)         # mesafe sensörünün görüş konisi, yarım açı (varsayım)
RENK_UZAK = 100.0               # mm (varsayım)
CIZGI_UZAK = 15.0               # çizgi sensörü yere en çok bu kadar uzakta çalışır (varsayım)
DUGME = 6.0                     # düğmenin boyu: cisim bu kadar yaklaşınca basılı (varsayım)
SERIT = ((.017, .045, False), (.584, .612, True))        # beyaz bantlar: |x+y| ve |x|+|y| aralıkları (m)
BEYAZ, SIYAH = (0.0, 0.0, 95.0), (0.0, 0.0, 12.0)
ADLAR = ((20, "red"), (40, "orange"), (70, "yellow"), (140, "green"), (200, "cyan"), (240, "blue"), (340, "purple"), (361, "red"))


def _port(p):
    if isinstance(p, str) and p.strip().upper() in tuple("ABCDEFGH"):
        return p.strip().upper()
    p = int(p)
    if not 1 <= p <= 21:
        raise ValueError(f"Sensör portu 1 ile 21 arasında ya da A-H olmalı ({p} verildi).")
    return p


def oku(L):
    """proje.json bölümü -> denetlenmiş liste; sorun varsa ValueError."""
    out, portlar = [], set()
    for v in L or []:
        s = {**VARSAYILAN, **{k: v[k] for k in VARSAYILAN if k in v}}
        if s["tur"] not in TURLER or s["takili"] not in ("govde", "kiskac") or s["kaynak"] not in ("sol", "sag", "kaldirma", "iz"):
            raise ValueError("Sensör kaydı okunamadı: bilinmeyen tür.")
        s["port"] = _port(s["port"])
        uc = isinstance(s["port"], str)
        if uc and s["tur"] in ("mesafe", "renk"):
            raise ValueError("Mesafe ve renk sensörü 1-21 arası bir porta takılır.")
        if not uc and s["tur"] in ("cizgi", "dugme"):
            raise ValueError("Çizgi sensörü ve basma düğmesi A-H arası bir porta takılır.")
        if s["port"] in portlar:
            raise ValueError(f"İki sensör aynı portta: {s['port']}")
        portlar.add(s["port"])
        for k, (a, b) in SINIR.items():
            s[k] = float(s[k])
            if not a <= s[k] <= b:
                raise ValueError(f"Sensör ayarı {k} {a} ile {b} arasında olmalı ({s[k]:g} verildi).")
        s["ters"] = bool(s["ters"])
        out.append(s)
    return out


def _ton(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(float(c) for c in rgb[:3]))
    return (h * 360, s, v * 100)


class Sensor:
    """Robottaki bir sensör; okuma istenince hesaplanır, aynı anda yeniden istenirse saklanan değer döner."""

    def __init__(self, ctx, a, no):
        self.ctx, self.a = ctx, a
        mac, r = ctx.match, ctx.robot
        m, d = mac.model, mac.data
        b = r.body
        if a["takili"] == "kiskac" and ctx.idx in mac.hold:
            b = mac.hold[ctx.idx]["body"]
        (x, y, _), yaw = r.pose()
        c, s = math.cos(yaw), math.sin(yaw)
        ileri, sag = np.array([c, s, 0.0]), np.array([s, -c, 0.0])
        p = np.array([x, y, 0.0]) + ileri * a["y_mm"] / 1000 + sag * a["x_mm"] / 1000 + [0, 0, a["z_mm"] / 1000]
        w, e = math.radians(a["yon"]), math.radians(a["egim"])
        u = (ileri * math.cos(w) + sag * math.sin(w)) * math.cos(e) + np.array([0, 0, math.sin(e)])
        R = d.xmat[b].reshape(3, 3)
        self.b, self.p, self.u = b, R.T @ (p - d.xpos[b]), R.T @ u
        sart = getattr(mac, "sart", None)
        self.hata = float(np.random.default_rng([sart["parca"], 7920, ctx.idx, no]).uniform(-1, 1)) if sart else 0.0
        self._t, self._son = None, None
        self.hiz = self._onceki = None
        # dönüş
        self.q0, self.yol, self.yol_hiz, self._iz = self._ham(), 0.0, 0.0, self._iz_yer()

    # ------------------------------------------------------------ dönüş
    def _ham(self):
        r, k = self.ctx.robot, self.a["kaynak"]
        if k in ("sol", "sag"):
            return math.degrees(r.enc["L" if k == "sol" else "R"])
        if k == "kaldirma" and "kaldirma" in r.mech:
            per = next((h["per_deg"] for h in self.ctx.hw["motors"].values() if h.get("mech") == "kaldirma"), None)
            return float(self.ctx.match.data.qpos[r.mech["kaldirma"]["q"]]) / per if per else 0.0
        return 0.0

    def _iz_yer(self):
        (x, y, _), yaw = self.ctx.robot.pose()
        c, s, gx, gy = math.cos(yaw), math.sin(yaw), self.a["x_mm"] / 1000, self.a["y_mm"] / 1000
        return x + gy * c + gx * s, y + gy * s - gx * c, yaw

    def guncelle(self, dt):
        """Her 10 ms: ölçüm tekerinin yerde aldığı yol."""
        if self.a["tur"] != "donus" or self.a["kaynak"] != "iz":
            return
        x, y, yaw = self._iz_yer()
        x0, y0, yaw0 = self._iz
        w = yaw0 + math.remainder(yaw - yaw0, 2 * math.pi) / 2 - math.radians(self.a["yon"])
        ds = (x - x0) * math.cos(w) + (y - y0) * math.sin(w)
        self._iz = (x, y, yaw)
        self.yol += ds
        self.yol_hiz = ds / dt if dt > 0 else 0.0

    def derece(self):
        g = math.degrees(self.yol / (self.a["cap_mm"] / 2000)) if self.a["kaynak"] == "iz" else self._ham() - self.q0
        return -g if self.a["ters"] else g

    def dps(self):
        if self.a["kaynak"] == "iz":
            g = math.degrees(self.yol_hiz / (self.a["cap_mm"] / 2000))
        elif self.a["kaynak"] in ("sol", "sag"):
            r = self.ctx.robot
            g = math.degrees(r.side_v["L" if self.a["kaynak"] == "sol" else "R"] / r.drive.wheel_r)
        else:
            g = 0.0
        return -g if self.a["ters"] else g

    # ------------------------------------------------------------ ışın
    def _geomlar(self):
        mac = self.ctx.match
        k = f"_isin_{self.ctx.idx}"
        if not hasattr(mac, k):                              # kendi robotu dışındaki bütün çarpışan biçimler
            m = mac.model
            parca = {g for it in mac.items for g in it["geoms"]}         # kıskaçtaki parçanın çarpışması kapalı olabilir
            setattr(mac, k, np.array([g for g in range(m.ngeom) if (m.geom_contype[g] or m.geom_conaffinity[g] or g in parca) and mac.body_robot[m.geom_bodyid[g]] != self.ctx.idx
                                      and m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH], int))
        return getattr(mac, k)

    def isin(self, yari=0.0):
        """En yakın cisim: (uzaklık m, geom, nokta) ya da None. yari: görüş konisinin yarım açısı."""
        m, d = self.ctx.match.model, self.ctx.match.data
        R = d.xmat[self.b].reshape(3, 3)
        p, u = d.xpos[self.b] + R @ self.p, R @ self.u
        L = [u]
        if yari:
            a = np.cross(u, [0, 0, 1.0] if abs(u[2]) < .9 else [1.0, 0, 0])
            a /= np.linalg.norm(a)
            b = np.cross(u, a)
            L += [u * math.cos(yari) + (a * math.cos(w) + b * math.sin(w)) * math.sin(yari) for w in np.arange(8) * math.pi / 4]
        G = self._geomlar()
        v = d.geom_xpos[G] - p
        boy = np.clip(v @ u, 0, None)
        uzak = np.linalg.norm(v - boy[:, None] * u, axis=1)
        G = G[(m.geom_rbound[G] == 0) | (uzak <= m.geom_rbound[G] + .02 + boy * math.tan(yari + 1e-6))]
        en = None
        for g in G:
            M, c, s, t = d.geom_xmat[g], d.geom_xpos[g], m.geom_size[g], m.geom_type[g]
            for w in L:
                x = mujoco.mju_rayGeom(c, M, s, p, w, t)
                if x >= 0 and (en is None or x < en[0]):
                    en = (float(x), int(g), p + x * w)
        return en

    def _sakla(self, f):
        t = self.ctx.match.t
        if self._t != t:
            self._t, self._son = t, f()
        return self._son

    def mesafe(self):
        """mm ya da None (görülen cisim yok)."""
        def olc():
            r = self.isin(GORUS)
            if r is None or r[0] * 1000 > MENZIL[1]:
                x = None
            else:
                x = max(MENZIL[0], r[0] * 1000)
                x = max(MENZIL[0], x + self.hata * (15.0 if x < 200 else .05 * x))
            t, o = self.ctx.match.t, self._onceki
            self.hiz = (x - o[1]) / 1000 / (t - o[0]) if x is not None and o and o[1] is not None and 0 < t - o[0] < .25 else 0.0
            self._onceki = (t, x)
            return x
        return self._sakla(olc)

    def basili(self):
        r = self._sakla(self.isin)
        return r is not None and r[0] * 1000 <= DUGME

    def renk(self, uzak=RENK_UZAK):
        """(ton derece, doygunluk 0-1, parlaklık %) ya da None (yakında cisim yok)."""
        def olc():
            r = self.isin()
            return None if r is None else (r[0], self._yuzey(r[1], r[2]))
        s = self._sakla(olc)
        return s[1] if s and s[0] * 1000 <= uzak else None

    def _yuzey(self, g, p):
        mac = self.ctx.match
        m, d = mac.model, mac.data
        if g == mac.floor:
            x, y = float(p[0]), float(p[1])
            return BEYAZ if any(a <= (abs(x) + abs(y) if kose else abs(x + y)) <= b for a, b, kose in SERIT) else (0.0, 0.0, 30.0)
        ad = m.geom(g).name
        if ad.startswith("tg_"):
            return _ton(m.geom_rgba[g])
        b = m.geom_bodyid[g]
        if mac.body_robot[b] >= 0 or b == 0 and ad.startswith("wall"):
            return (0.0, 0.0, 55.0)
        # oyun parçası: değilen yükseklikteki renkli yarı (saydam bardak yarısının ardındaki pin görünür)
        k = f"_yarim_{g}"
        if not hasattr(mac, k):
            V = []
            for v in range(m.ngeom):
                w = m.geom_bodyid[v]
                ust = w == b or b and m.body_parentid[w] == b
                if m.geom_rgba[v][3] > 0 and m.geom_contype[v] == 0 and m.geom_conaffinity[v] == 0 and (ust if b else m.body_parentid[w] == 0 and w and np.hypot(*(d.geom_xpos[v] - d.geom_xpos[g])[:2]) < .03):
                    V.append(v)
            setattr(mac, k, V)
        V = [v for v in getattr(mac, k) if abs((p - d.geom_xpos[v]) @ d.geom_xmat[g].reshape(3, 3)[:, 2]) < .05]
        renkli = [m.geom_rgba[v] for v in sorted(V, key=lambda v: float(np.linalg.norm(p - d.geom_xpos[v])))]
        koyu = [c for c in renkli if max(c[:3]) < .5]
        dolu = [c for c in renkli if c[3] > .9 and max(c[:3]) >= .5]
        if koyu:
            return SIYAH
        return _ton(dolu[0]) if dolu else (0.0, 0.0, 55.0)


def renk_adi(r):
    """(ton, doygunluk, parlaklık) -> VEX renk adı"""
    if r is None:
        return "transparent"
    if r[1] < .2:
        return "white" if r[2] >= 50 else "black"
    return next(ad for s, ad in ADLAR if r[0] % 360 < s)
