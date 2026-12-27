"""Gerçek robot ölçümleri: olcumler/<robot>.json. Yalnız bu bilgisayarda durur.

  surum, acik, olcu {kutle (kg), iki_metre, donus, kaldirma, kiskac (saniye)}, ayar {...}, sonuc {...}
Ölçüm yoksa ya da "acik" değilse robot hiç değişmez.

Ölçüm biçimi (takım gerçek robotta, dolu bataryayla yapar):
  iki_metre  robot dururken tam güç verilir, 2 metre çizgisini geçtiği an durdurulur (frenleme sayılmaz)
  donus      robot dururken yerinde tam güçle döner, 360 dereceyi geçtiği an durdurulur
  kaldirma   en alttan en üste, tam hız, yüksüz
  kiskac     tam açıktan tam kapalıya, boş

Ayar sırası (her adım bir öncekinin sonucuyla yapılır, çünkü kütle hızı, hız da dönüşü etkiler):
  1 kutle      -> gövdelerin kütlesi ve ataleti aynı oranda büyür ya da küçülür
  2 iki_metre  -> hiz_kat: tekerin ulaşabildiği en yüksek hız (motor eğrisindeki kayıplar)
  3 donus      -> donus_diren: yerinde dönerken tekerlerin yana sürtünmesi (N·m / (rad/s))
  4 kaldirma   -> tavan: mekanizmanın en yüksek hızı
  5 kiskac     -> motorluysa tavan, pnömatikse eklem söndürmesi
Simülasyon ölçülen süreye inemiyorsa değer uydurulmaz: en yakın ayar kullanılır ve "uymadı" diye bildirilir.
"""
import json
import math
import os

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLASOR = os.path.join(KOK, "olcumler")
SURUM = 1
ALANLAR = ("kutle", "iki_metre", "donus", "kaldirma", "kiskac")
SINIR = dict(kutle=(1.0, 15.0), iki_metre=(.8, 20.0), donus=(.4, 20.0), kaldirma=(.1, 20.0), kiskac=(.03, 5.0))
TOL = .03                       # ölçülen süreden en çok %3 (en az 20 ms) sapma "uydu" sayılır
HIZ_ALT, DIREN_UST, SON_UST = .25, 60.0, 400.0
IVME = 2.5                      # m/s²: VEXcode motor komutunun hızlanması (vexcode/api.py Motor._accel)


def _yol(robot):
    return os.path.join(KLASOR, os.path.basename(str(robot)) + ".json")


def oku(robot):
    """Kayıt ya da None (yok/bozuk)."""
    try:
        with open(_yol(robot), encoding="utf8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) and isinstance(v.get("ayar"), dict) else None
    except (OSError, ValueError):
        return None


def damga(robot):
    """Kayıt değişince değişen sayı (önbellek anahtarı); kayıt yoksa 0."""
    try:
        return os.stat(_yol(robot)).st_mtime_ns
    except OSError:
        return 0


def denetle(olcu):
    """Boş alanları atar, sınır dışındakileri ValueError ile bildirir."""
    out = {}
    for k in ALANLAR:
        x = olcu.get(k)
        if not x:
            continue
        x, (a, b) = float(x), SINIR[k]
        if not a <= x <= b:
            raise ValueError(f"{k}: {x:g} değeri {a:g} ile {b:g} arasında olmalı")
        out[k] = x
    return out


def kaydet(robot, olcu, ayar, sonuc, acik=True):
    os.makedirs(KLASOR, exist_ok=True)
    yol = _yol(robot)
    with open(yol + ".tmp", "w", encoding="utf8") as f:
        json.dump(dict(surum=SURUM, acik=bool(acik), olcu=olcu, ayar=ayar, sonuc=sonuc), f, ensure_ascii=False, indent=2)
    os.replace(yol + ".tmp", yol)


def ac_kapat(robot, acik):
    v = oku(robot)
    if v and bool(v.get("acik")) != bool(acik):
        kaydet(robot, v.get("olcu") or {}, v["ayar"], v.get("sonuc") or {}, acik)


def sil(robot):
    if os.path.exists(_yol(robot)):
        os.remove(_yol(robot))


def ayar(robot):
    """Uygulanacak ayar ya da None."""
    v = oku(robot)
    return v["ayar"] if v and v.get("acik") else None


# ---------------------------------------------------------------- fiziğe uygulama
def kiskac_adi(r):
    return "kiskac" if "kiskac" in r.mechanisms else None


def kaldirma_adi(r):
    return next((k for k in ("kaldirma", "lift") if k in r.mechanisms), None)


def _govdeler(m, kok):
    out = []
    for b in range(m.nbody):
        i = b
        while i > 0 and i != kok:
            i = int(m.body_parentid[i])
        if i == kok:
            out.append(b)
    return out


def _eklemler(m, r):
    """Kıskacın eklemleri (iki çene)."""
    import mujoco
    ad = [m.joint(j).name for j in range(m.njnt)]
    return [int(m.jnt_dofadr[j]) for j, a in enumerate(ad) if a.startswith(r.p + "kiskac") and m.jnt_type[j] != mujoco.mjtJoint.mjJNT_FREE]


def uygula(r, a, taban=None):
    """Bağlanmış (bind) robota ayarı işle. taban: önceki uygulamanın sakladığı özgün değerler (ayar aranırken yinelenir)."""
    import dataclasses

    import mujoco
    m, d = r.m, r.d
    if taban is None:
        g = _govdeler(m, r.body)
        e = _eklemler(m, r)
        taban = dict(g=g, m=m.body_mass[g].copy(), i=m.body_inertia[g].copy(), e=e, s=m.dof_damping[e].copy(), drive=r.drive)
    g, e = taban["g"], taban["e"]
    if a.get("kutle"):
        k = a["kutle"] / float(taban["m"].sum())
        m.body_mass[g], m.body_inertia[g] = taban["m"] * k, taban["i"] * k
        q, v = d.qpos.copy(), d.qvel.copy()
        mujoco.mj_setConst(m, d)
        d.qpos[:], d.qvel[:] = q, v
        mujoco.mj_forward(m, d)
        r.mass = float(m.body_subtreemass[r.body])
    r.drive = dataclasses.replace(taban["drive"], hiz_kat=a.get("hiz_kat", 1.0), donus_diren=a.get("donus_diren", 0.0))
    for ad, k in ((kaldirma_adi(r), "kaldirma_hiz"), (kiskac_adi(r), "kiskac_hiz")):
        if ad and a.get(k):
            r.mechanisms[ad] = dict(r.mechanisms[ad], tavan=a[k])       # bind her sıfırlamada bunu yeniden okur
            if ad in r.mech:
                r.mech[ad]["tavan"] = a[k]
    if a.get("kiskac_son"):
        m.dof_damping[e] = taban["s"] * a["kiskac_son"]
    return taban


# ---------------------------------------------------------------- ölçümün simülasyondaki karşılığı
class Tezgah:
    """Robot boş sahada tek başına; ölçümleri simülasyonda yineler."""

    def __init__(self, robot):
        from .arena import Arena
        self.a = Arena([robot], pieces=False, visual=False, starts=[(-1.1, 0.0, 0.0)], olcum=False)
        self.r = self.a.robots[0]
        m, ben = self.a.model, set(_govdeler(self.a.model, self.r.body))
        for g in range(m.ngeom):                                 # yalnız zemin kalsın: duvar ve goal'ler yolu kesmesin
            if int(m.geom_bodyid[g]) not in ben and m.geom(g).name != "floor":
                m.geom_contype[g] = m.geom_conaffinity[g] = 0
        self.taban = uygula(self.r, {})
        self.kutle = float(self.taban["m"].sum())

    def _kur(self, a, yer):
        uygula(self.r, a, self.taban)
        self.a.reset([yer])
        self.a.step(.3)                                          # robot yere otursun

    def _sur(self, sol, sag, bitti, ust):
        P, t, dt = self.r.drive, 0.0, self.a.dt
        v0 = P.free_rpm / 60 * 2 * math.pi * P.wheel_r
        while t < ust:
            g = min(1.0, IVME * t / v0)
            self.r.set_command(sol * g, sag * g)
            self.a.step(dt)
            t += dt
            if bitti():
                return t
        return math.inf

    def iki_metre(self, a, ust=30.0):
        self._kur(a, (-1.1, 0.0, 0.0))
        p0 = self.r.pose()[0]
        return self._sur(1, 1, lambda: math.hypot(*(self.r.pose()[0] - p0)[:2]) >= 2.0, ust)

    def donus(self, a, ust=30.0):
        self._kur(a, (0.0, 0.0, 0.0))
        s = dict(y=self.r.pose()[1], t=0.0)

        def bitti():
            y = self.r.pose()[1]
            s["t"] += (y - s["y"] + math.pi) % (2 * math.pi) - math.pi
            s["y"] = y
            return abs(s["t"]) >= 2 * math.pi
        return self._sur(1, -1, bitti, ust)

    def _mek(self, a, ad, bas, son, ust):
        self._kur(a, (0.0, 0.0, 0.0))
        r, v = self.r, self.r.mech[ad]
        r.set_target(**{ad: bas})
        self.a.step(2.5)
        q0, t = float(r.d.qpos[v["q"]]), 0.0
        r.set_target(**{ad: son})
        while t < ust:
            self.a.step(self.a.dt)
            t += self.a.dt
            if abs(float(r.d.qpos[v["q"]]) - q0) >= .97 * abs(son - q0):
                return t
        return math.inf

    def kaldirma(self, a, ust=30.0):
        ad = kaldirma_adi(self.r)
        return self._mek(a, ad, *self.r.mech[ad]["range"], ust)

    def kiskac(self, a, ust=8.0):
        lo, hi = self.r.mech["kiskac"]["range"]
        return self._mek(a, "kiskac", hi, lo, ust)


def _ara(f, hedef, a, b, artan, n=14):
    """f(x) süresi hedefe en yakın x. artan: x büyüdükçe süre uzar. Logaritmik ikiye bölme; [a, b] dışında kalırsa uç değer."""
    for _ in range(n):
        x = math.sqrt(a * b)
        t = f(x)
        if abs(t - hedef) <= .004:
            return x
        if (t < hedef) == artan:
            a = x
        else:
            b = x
    return math.sqrt(a * b)


def ayarla(robot, olcu, ilerleme=None):
    """Ölçümlerden ayar bul. -> (ayar, sonuc); sonuc: alan -> dict(olcum, once, sonra, uydu, neden)."""
    olcu = denetle(olcu)
    if not olcu:
        raise ValueError("Hiç ölçüm girilmedi")
    T = Tezgah(robot)
    a, sonuc = {}, {}

    def yaz(k, once, sonra, neden=""):
        h = olcu[k]
        uydu = abs(sonra - h) <= max(TOL * h, .02)
        sonuc[k] = dict(olcum=h, once=round(once, 3) if math.isfinite(once) else None, sonra=round(sonra, 3) if math.isfinite(sonra) else None,
                        uydu=uydu, neden="" if uydu else neden)

    def adim(k, fn, coz):
        if k not in olcu:
            return
        if ilerleme:
            ilerleme(k)
        ham, once = fn({}), fn(a)
        h = olcu[k]
        if abs(once - h) > .004:
            neden = coz(once, h)
        else:
            neden = ""
        yaz(k, ham, fn(a), neden)

    if "kutle" in olcu:
        a["kutle"] = olcu["kutle"]
        sonuc["kutle"] = dict(olcum=olcu["kutle"], once=round(T.kutle, 3), sonra=olcu["kutle"], uydu=True, neden="")

    def hiz(once, h):
        if h < once:
            return "hizli"                                      # motorun boştaki devrinden hızlı: kartuş, dişli ya da teker çapı yanlış olabilir
        a["hiz_kat"] = _ara(lambda x: T.iki_metre({**a, "hiz_kat": x}), h, HIZ_ALT, 1.0, False)
        return "yavas"

    def don(once, h):
        if h < once:
            return "hizli"
        a["donus_diren"] = _ara(lambda x: T.donus({**a, "donus_diren": x}, 2 * h + 1), h, 1e-3, DIREN_UST, True, 18)
        return "yavas"

    def tavan(k, fn, v):
        def coz(once, h):
            if h < once:
                return "hizli"
            a[k] = _ara(lambda x: fn({**a, k: x}), h, v / 60, v, False)
            return "yavas"
        return coz

    def son(once, h):
        a["kiskac_son"] = _ara(lambda x: T.kiskac({**a, "kiskac_son": x}), h, .02, SON_UST, True, 18)
        return "hizli" if h < once else "yavas"

    adim("iki_metre", T.iki_metre, hiz)
    adim("donus", T.donus, don)
    kal, kis = kaldirma_adi(T.r), kiskac_adi(T.r)
    if kal:
        adim("kaldirma", T.kaldirma, tavan("kaldirma_hiz", T.kaldirma, T.r.mechanisms[kal]["speed"]))
    if kis:
        adim("kiskac", T.kiskac, son if T.r.mechanisms[kis].get("kind") == "pnomatik" else tavan("kiskac_hiz", T.kiskac, T.r.mechanisms[kis]["speed"]))
    return {k: float(v) for k, v in a.items()}, sonuc


def simdiki(robot):
    """Ayarsız robotun simülasyondaki süreleri (formda karşılaştırma için)."""
    T = Tezgah(robot)
    out = dict(kutle=T.kutle, iki_metre=T.iki_metre({}), donus=T.donus({}))
    if kaldirma_adi(T.r):
        out["kaldirma"] = T.kaldirma({})
    if kiskac_adi(T.r):
        out["kiskac"] = T.kiskac({})
    return out
