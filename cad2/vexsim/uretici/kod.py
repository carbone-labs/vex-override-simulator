"""Adım listesi -> VEXcode C++ / Python kodu ve simülasyonda "öğretmen" sürüşü.

Adım (dict): tur =
  don      : hedef noktaya (x, y) dön; geri=True ise arkasını dön.                  sabit YON_k
  sur      : hedef noktaya kadar düz git (geri=True: geri geri). hiz yüzde.          sabit MM_k
  carp     : duvardaki toggle'a sür; zaman sınırıyla biter.                          sabit MM_k, SURE_k
  bekle    : ms      kiskac: ac=True/False      kaldir: derece, bekle=True/False      yazi: açıklama satırı
  ham      : cpp=[satır], py=[satır]
Öğretmen sürüşü aynı kodu çalıştırır, ama her sabiti o anda robotun gerçek yerine bakarak hesaplar ve kaydeder; kayıtlı
sabitlerle yazılan kod aynı hareketi yapar. Kalan küçük hatalar sonraki turda düzeltilir.
"""
import math
import os
import re

import numpy as np

from vexsim.robots import kayitli

from ..yer import ORNEKLER as ORNEK
DON_ESIK = 1.0
KAZANCLAR = (6.0, 4.5, 3.5, 2.5, 1.8, 1.2)          # dönüş kazancı adayları; robota uyan en hızlısı seçilir (don_kazanci)
OLCUM = "olcum"
ROBOT_AD = {"assembly2": "Assembly 2", "axon": "AXON", "ornek_robot": "Örnek robot"}


# ----------------------------------------------------------------------------- robotun kod adları
def adlar(ad, dil):
    """dict(ayar=port bölümü, surus, kaldirma, ac=[satır], kapa=[satır], hazir=[satır], hazir_mi=ifade|None, imu)"""
    cpp = dil == "cpp"
    if ad in ("assembly2", "axon"):
        yol = os.path.join(ORNEK, *(("senaryo_A_assembly2_sag_axon_sol", f"{ad}_main.cpp") if cpp else ("senaryo_A_python", f"{ad}_main.py")))
        src = open(yol, encoding="utf8").read()
        im = "//" if cpp else "#"
        ayar = src[src.index(f"{im} ============================ robot-config"):src.index(f"{im} ============================ ayarlar")].rstrip()
        axon = ad == "axon"
        if cpp:
            k = "PinKiskac" if axon else "Kiskac"
            return dict(ayar=ayar, surus="Surus", kaldirma="Kaldirma", ac=f"{k}.set(true);", kapa=f"{k}.set(false);", imu="Imu",
                        hazir="Kafa.spinToPosition(1386, degrees, 100, velocityUnits::pct, false);   // kafayi dikle" if axon else None,
                        hazir_mi="Kafa.isDone()" if axon else None)
        k = "pin_kiskac" if axon else "kiskac"
        return dict(ayar=ayar, surus="surus", kaldirma="kaldirma", ac=f"{k}.set(True)", kapa=f"{k}.set(False)", imu="imu",
                    hazir="kafa.spin_to_position(1386, DEGREES, 100, PERCENT, False)   # kafayi dikle" if axon else None,
                    hazir_mi="kafa.is_done()" if axon else None)
    v = kayitli.oku(ad)
    c = v.get("kiskac")
    out = dict(ayar=kayitli.cpp_ayar(ad) if cpp else kayitli.py_ayar(ad), surus="Surus" if cpp else "surus", kaldirma="Kaldirma" if cpp else "kaldirma",
               ac=None, kapa=None, hazir=None, hazir_mi=None, imu=("Imu" if cpp else "imu") if v["surus"].get("imu_port") else None)
    if c and c["tur"] == "pnomatik":
        yaz = lambda x: ("true" if x else "false") if cpp else str(bool(x))
        for n, x in (("ac", c["acik_true"]), ("kapa", not c["acik_true"])):
            out[n] = f"Kiskac.set({yaz(x)});" if cpp else f"kiskac.set({yaz(x)})"
    elif c:
        lo, hi = kayitli.aralik(c)
        d = (hi - lo) / kayitli.birim_derece(c)
        for n, x in (("ac", d), ("kapa", 0)):
            out[n] = f"Kiskac.spinToPosition({x:.0f}, degrees, 100, velocityUnits::pct, false);" if cpp else f"kiskac.spin_to_position({x:.0f}, DEGREES, 100, PERCENT, False)"
    return out


DUZ_CPP = """// Yonu sensorle tutarak duz git: sol ve sag motorlar esit guclu degilse bile robot yana kaymaz.
// mesafe: mm (eksi = geri), hiz: yuzde, yon: tutulacak yon (derece), sinir: en cok sure (ms)
void duzGit(double mesafe, double hiz, double yon, double sinir) {{
  double bas = Brain.Timer.time(msec);
  double hedef = mesafe * {k:.5f};   // mm -> motor derecesi
  double sol0 = SolSurus.position(degrees), sag0 = SagSurus.position(degrees);
  while (Brain.Timer.time(msec) - bas < sinir) {{
    double kalan = hedef - (SolSurus.position(degrees) - sol0 + SagSurus.position(degrees) - sag0) / 2;
    if (fabs(kalan) < 4) break;
    double v = fmin({dur:.2f} * sqrt(fabs(kalan)), {son:.3f} * fabs(kalan) + 1.7);   // hedefe yaklasinca yavasla
    if (v > hiz) v = hiz;
    if (kalan < 0) v = -v;
    double duzelt = (yon - {imu}.rotation(degrees)) * {tut:g};
    SolSurus.spin(forward, v + duzelt, percent);
    SagSurus.spin(forward, v - duzelt, percent);
    wait(10, msec);
  }}
  {surus}.stop(brake);
}}
"""
DUZ_PY = """# Yonu sensorle tutarak duz git: sol ve sag motorlar esit guclu degilse bile robot yana kaymaz.
# mesafe: mm (eksi = geri), hiz: yuzde, yon: tutulacak yon (derece), sinir: en cok sure (ms)
def duz_git(mesafe, hiz, yon, sinir):
    bas = brain.timer.time(MSEC)
    hedef = mesafe * {k:.5f}   # mm -> motor derecesi
    sol0, sag0 = sol_surus.position(DEGREES), sag_surus.position(DEGREES)
    while brain.timer.time(MSEC) - bas < sinir:
        kalan = hedef - (sol_surus.position(DEGREES) - sol0 + sag_surus.position(DEGREES) - sag0) / 2
        if abs(kalan) < 4:
            break
        v = min(hiz, {dur:.2f} * abs(kalan) ** 0.5, {son:.3f} * abs(kalan) + 1.7)   # hedefe yaklasinca yavasla
        if kalan < 0:
            v = -v
        duzelt = (yon - {imu}.rotation(DEGREES)) * {tut:g}
        sol_surus.spin(FORWARD, v + duzelt, PERCENT)
        sag_surus.spin(FORWARD, v - duzelt, PERCENT)
        wait(10, MSEC)
    {surus}.stop(BRAKE)
"""
TUT = 4.0                       # yön tutma: 1 derece sapmada her yana eklenen hız (yüzde)


def duz_islevi(A, dil):
    """Kodun başına yazılan düz sürüş fonksiyonu; robotun teker ve dişli bilgisi port bölümünden okunur."""
    m = re.search(r"(?:smartdrive|SmartDrive)\(\w+, \w+, \w+, ([\d.]+), [\d.]+, [\d.]+, \w+, ([\d.]+)\)", A["ayar"])
    yol, oran = float(m[1]), float(m[2])
    kart = re.search(r"(?i)ratio_?(\d+)_1", A["ayar"])
    dps = {6: 600, 18: 200, 36: 100}[int(kart[1]) if kart else 18] * 6.0
    dur = 100 * math.sqrt(2 * 2500 / yol * 360 * oran) / dps                     # 2,5 m/s² yavaşlama (driveFor ile aynı)
    return (DUZ_CPP if dil == "cpp" else DUZ_PY).format(k=360 * oran / yol, dur=dur, son=800 / dps, imu=A["imu"], surus=A["surus"], tut=TUT)


# ----------------------------------------------------------------------------- adımlar -> satırlar
def _govde(adimlar, A, dil, sayi, yon=None):
    """autonomous() gövdesi. sayi(k, tur) -> koda yazılacak ifade. yon(k): k. dönüşte verilen yönün ifadesi (None: henüz dönülmedi)."""
    cpp = dil == "cpp"
    S, out = A["surus"], []
    im = "//" if cpp else "#"
    son = ";" if cpp else ""
    ek = lambda t: out.append("  " * (1 if cpp else 2) + t)
    zaman, esik, son_don = None, DON_ESIK, None

    def sinir(ms):
        nonlocal zaman
        if zaman != ms:
            zaman = ms
            ek(f"{S}.setTimeout({ms}, msec);" if cpp else f"{S}.set_timeout({ms}, MSEC)")
    for k, a in enumerate(adimlar):
        t = a["tur"]
        if t == "yazi":
            out.append("")
            ek(f"{im} {a['metin']}")
        elif t == "don":
            sinir(2000)
            son_don = k
            if a.get("esik", DON_ESIK) != esik:
                esik = a.get("esik", DON_ESIK)
                ek(f"{S}.setTurnThreshold({esik:g});" if cpp else f"{S}.set_turn_threshold({esik:g})")
            h = a.get("hiz")
            ek(f"{S}.turnToRotation({sayi(k, 'YON')}, degrees{f', {h}, velocityUnits::pct' if h else ''});" if cpp else
               f"{S}.turn_to_rotation({sayi(k, 'YON')}, DEGREES{f', {h}, PERCENT' if h else ''})")
        elif t == "sur" and a.get("tut") and A["imu"]:
            ek(f"{'duzGit' if cpp else 'duz_git'}({'-' if a['geri'] else ''}{sayi(k, 'MM')}, {a['hiz']}, {yon(son_don)}, {a.get('ms', 3000)}){son}")
        elif t in ("sur", "carp"):
            sinir(a.get("ms", 3000) if t == "sur" else sayi(k, "SURE"))
            if cpp:
                ek(f"{S}.driveFor({'reverse' if a['geri'] else 'forward'}, {sayi(k, 'MM')}, mm, {a['hiz']}, velocityUnits::pct);")
            else:
                ek(f"{S}.drive_for({'REVERSE' if a['geri'] else 'FORWARD'}, {sayi(k, 'MM')}, MM, {a['hiz']}, PERCENT)")
        elif t == "bekle":
            ek(f"wait({a['ms']}, {'msec' if cpp else 'MSEC'}){son}")
        elif t == "kiskac":
            ek(A["ac"] if a["ac"] else A["kapa"])
        elif t == "kaldir":
            b = a["bekle"]
            ek(f"{A['kaldirma']}.spinToPosition({a['derece']:.0f}, degrees, 100, velocityUnits::pct, {'true' if b else 'false'});" if cpp else
               f"{A['kaldirma']}.spin_to_position({a['derece']:.0f}, DEGREES, 100, PERCENT, {b})")
        elif t == "kaldirma_bekle":
            ek(f"waitUntil({A['kaldirma']}.isDone());" if cpp else f"while not {A['kaldirma']}.is_done():")
            if not cpp:
                ek("    wait(10, MSEC)")
        elif t == "ham":                                          # hazır satırlar (rulo, kafa)
            for x in a[dil if cpp else "py"]:
                ek(x)
        elif t == "hazir":
            if A["hazir"]:
                ek(A["hazir"])
        elif t == "hazir_bekle":
            if A["hazir_mi"]:
                ek(f"waitUntil({A['hazir_mi']});" if cpp else f"while not {A['hazir_mi']}:")
                if not cpp:
                    ek("    wait(10, MSEC)")
    return out


ACIKLAMA = dict(YON="derece (baslangica gore, saga +): {n}. donus", MM="{n}. surus", SURE="ms: toggle'a carpinca yaslanip bekleme")


def yaz(ad, taraf, adimlar, sabit, dil, baslik, kazanc):
    """Son kod metni. sabit: {(k, tur): değer}. baslik: yorum satırları."""
    A = adlar(ad, dil)
    cpp = dil == "cpp"
    isim, sat, sira = {}, [], dict(YON=0, MM=0, SURE=0)
    for k, a in enumerate(adimlar):
        for tur in ({"don": ("YON",), "sur": ("MM",), "carp": ("MM", "SURE")}.get(a["tur"], ())):
            sira[tur] += 1
            n = f"{tur}_{sira[tur]}"
            isim[(k, tur)] = n
            v = f"{sabit[(k, tur)]:.1f}" if tur == "YON" else f"{sabit[(k, tur)]:.0f}"
            not_ = a.get("not") or ACIKLAMA[tur].format(n=sira[tur])
            if tur == "SURE":
                not_ = ACIKLAMA["SURE"]
            sat.append(f"const double {n:8s} = {v:>6s};   // {not_}" if cpp else f"{n:8s} = {v:>6s}   # {not_}")
    jiro = " * JIRO" if A["imu"] and sira["YON"] else ""
    if jiro:
        n = "robotu elle tam 10 tur cevirin; JIRO = ekranda okunan derece / 3600"
        sat.insert(0, f"const double JIRO     = 1.0000;   // yon sensoru ayari: {n}" if cpp else f"JIRO     = 1.0000   # yon sensoru ayari: {n}")
    govde = _govde(adimlar, A, dil, lambda k, t: isim[(k, t)] + (jiro if t == "YON" else ""), lambda k: "0" if k is None else isim[(k, "YON")] + jiro)
    duz = duz_islevi(A, dil) + "\n" if A["imu"] and any(a.get("tut") for a in adimlar) else ""
    if cpp:
        bas = "\n".join(["/*----------------------------------------------------------------------------*/"] + [f"/*  {b}" for b in baslik]
                        + ["/*----------------------------------------------------------------------------*/"])
        kal = f"  {A['imu']}.calibrate();\n  while ({A['imu']}.isCalibrating()) {{\n    wait(50, msec);\n  }}\n" if A["imu"] else ""
        kapa = f"  {A['kapa']}\n" if A["kapa"] else ""
        return (f"{bas}\n#include \"vex.h\"\n\nusing namespace vex;\n\n{A['ayar']}\n\n"
                "// ============================ ayarlar =======================================\n"
                "// Bu sayilari simulasyon hesapladi; gercek robotta once buradan duzeltin.\n" + "\n".join(sat)
                + f"\n\n{duz}void pre_auton(void) {{\n{kal}{kapa}}}\n\nvoid autonomous(void) {{\n  Brain.Timer.clear();\n  {A['surus']}.setStopping(brake);\n"
                f"  {A['surus']}.setTurnVelocity(100, percent);\n  {A['surus']}.setTurnConstant({kazanc});\n  {A['surus']}.setTurnThreshold({DON_ESIK:g});\n"
                + "\n".join(govde) + "\n  Brain.Screen.print(\"bitti %.1f s\", Brain.Timer.time(sec));\n}\n\n"
                "void usercontrol(void) {\n  while (true) {\n    wait(20, msec);\n  }\n}\n\nint main() {\n  Competition.autonomous(autonomous);\n"
                "  Competition.drivercontrol(usercontrol);\n  pre_auton();\n  while (true) {\n    wait(100, msec);\n  }\n}\n")
    kal = f"{A['imu']}.calibrate()\nwhile {A['imu']}.is_calibrating():\n    wait(50, MSEC)\n" if A["imu"] else ""
    kapa = f"{A['kapa']}\n" if A["kapa"] else ""
    return ("\n".join(f"# {b}" for b in baslik) + f"\nfrom vex import *\n\n{A['ayar']}\n\n"
            "# ============================ ayarlar =====================================\n"
            "# Bu sayilari simulasyon hesapladi; gercek robotta once buradan duzeltin.\n" + "\n".join(sat) + f"\n\n\n{duz + chr(10) if duz else ''}def autonomous():\n"
            f"    brain.timer.clear()\n    {A['surus']}.set_stopping(BRAKE)\n    {A['surus']}.set_turn_velocity(100, PERCENT)\n"
            f"    {A['surus']}.set_turn_constant({kazanc})\n    {A['surus']}.set_turn_threshold({DON_ESIK:g})\n" + "\n".join(govde)
            + "\n    brain.screen.print(\"bitti\", round(brain.timer.time(SECONDS), 1), \"s\")\n\n\ndef driver_control():\n    while True:\n        wait(20, MSEC)\n\n\n"
            f"# ============================ mac oncesi (pre_auton) ======================\n{kal}{kapa}\ncompetition = Competition(driver_control, autonomous)\n")


# ----------------------------------------------------------------------------- öğretmen
class Ogretmen:
    """Bir robotun adımlarını sürer; sabitleri gerçek duruma göre hesaplayıp kaydeder."""

    def __init__(self, M, i, profil, adimlar, duzelt=None):
        self.M, self.i, self.p, self.ad = M, i, profil, adimlar
        self.sabit, self.duzelt = {}, dict(duzelt or {})
        self.basla, self.bitis = {}, {}                     # adım -> maç zamanı
        self.yer, self.tut = {}, {}                         # adım bitince (x, y, yön) ve kıskaç noktası
        self.carpma = {}
        self.yaw0 = M.robots[i].pose()[1]
        self.don_son = 0.0                                  # son istenen toplam dönüş (360'ı geçebilir)

    def poz(self):
        q, y = self.M.robots[self.i].pose()
        return q[:2].copy(), y

    def pusula(self, a):
        """dünya açısı (rad) -> robotun heading değeri (derece, başlangıç 0, saat yönü +)"""
        return math.degrees(self.yaw0 - a) % 360.0

    def deger(self, k, tur):
        a = self.ad[k]
        xy, yaw = self.poz()
        T = self.M.t
        if tur == "SURE":
            v = self.duzelt.get((k, "SURE"), 3000.0) + a.get("ek_ms", 0)
        elif tur == "YON":
            self.basla[k] = T
            if a.get("yon") is not None:
                hedef = a["yon"]
            else:
                rc = xy + self.p.kayma * np.array([math.cos(yaw), math.sin(yaw)])
                f = np.array(a["hedef"]) - rc
                hedef = math.atan2(f[1], f[0]) + (math.pi if a["geri"] else 0.0)
                L = float(np.hypot(*f))
                if a.get("yan"):                             # kıskaç gövde ekseninde değilse
                    hedef += math.asin(max(-1, min(1, a["yan"] / max(L, .05))))
            v = round(self.don_son + math.remainder(self.pusula(hedef + self.duzelt.get((k, "YON"), 0.0)) - self.don_son, 360.0), 1)
            self.don_son = v
        else:
            self.basla[k] = T
            u = np.array([math.cos(yaw), math.sin(yaw)]) * (-1 if a["geri"] else 1)
            v = max(5.0, round(float((np.array(a["hedef"]) - xy) @ u) * 1000 + self.duzelt.get((k, "MM"), 0.0) + a.get("fazla", 0)))
        self.sabit[(k, tur)] = v
        return v

    def bitti(self, k):
        xy, yaw = self.poz()
        self.bitis[k], self.yer[k] = self.M.t, (*xy, yaw)
        if k >= 0 and self.ad[k].get("son"):
            self.tut[k] = self.M.grip_point(self.i)[:2].copy()

    def kaynak(self):
        """Öğretmen kodu: sabit yerine _s(k, tur), her adımdan sonra _b(k)."""
        A = adlar(self.p.ad, "py")
        ad, sat = self.ad, []
        g = _govde(ad, A, "py", lambda k, t: f"_s({k}, '{t}')", lambda k: "_y()")
        duz = duz_islevi(A, "py") if A["imu"] and any(a.get("tut") for a in ad) else ""
        # adım sonlarını işaretle: don/sur/carp satırlarının hemen ardına
        sira = iter([k for k, a in enumerate(ad) if a["tur"] in ("don", "sur", "carp")])
        for s in g:
            sat.append(s)
            if ".turn_to_rotation(" in s or ".drive_for(" in s or "duz_git(" in s:
                sat.append(f"    _b({next(sira)})")
        kal = f"{A['imu']}.calibrate()\nwhile {A['imu']}.is_calibrating():\n    wait(50, MSEC)\n" if A["imu"] else ""
        kapa = f"{A['kapa']}\n" if A["kapa"] else ""
        return (f"from vex import *\n\n{A['ayar']}\n\n{duz}\ndef autonomous():\n    {A['surus']}.set_stopping(BRAKE)\n    {A['surus']}.set_turn_velocity(100, PERCENT)\n"
                f"    {A['surus']}.set_turn_constant({self.p.kazanc})\n    {A['surus']}.set_turn_threshold({DON_ESIK:g})\n" + "\n".join(sat)
                + f"\n    _b(-1)\n\n{kal}{kapa}competition = Competition(None, autonomous)\n")

    def hatalar(self):
        """Sonraki tur için düzeltmeler (radyan / mm). En büyük kalan kıskaç hatasını (mm) döndürür."""
        en, D = 0.0, self.duzelt

        def ekle(k, v, sinir):
            """Hata işaret değiştiriyorsa (dönüş eşiği yüzünden iki değer arasında gidip gelme) adımı yarıla."""
            once, kat = D.get(("iz", k), (0.0, 1.0))
            if once * v < 0:
                kat *= .5
            D[("iz", k)] = (v, kat)
            D[k] = max(-sinir, min(sinir, D.get(k, 0.0) + kat * v))
        son_don = None
        for k, a in enumerate(self.ad):
            if a["tur"] == "don":
                son_don = k
            if k not in self.yer:
                continue
            x, y, yaw = self.yer[k]
            sonraki = next((b for b in self.ad[k + 1:] if b["tur"] in ("sur", "carp")), {})
            if a["tur"] == "don" and a.get("yon") is None and not sonraki.get("son"):
                f = np.array(a["hedef"]) - (x, y)
                if float(np.hypot(*f)) > .06:
                    h = math.atan2(f[1], f[0]) + (math.pi if a["geri"] else 0.0)
                    ekle((k, "YON"), math.remainder(h - yaw, 2 * math.pi), .1)
            elif a["tur"] == "sur":
                u = np.array([math.cos(yaw), math.sin(yaw)])
                if k in self.tut:                            # kıskaç hedefin üstünde mi: boyuna -> mesafe, yanal -> önceki dönüş
                    e = np.array(a["nokta"]) - self.tut[k]
                    en = max(en, float(np.hypot(*e)) * 1000)
                    ekle((k, "MM"), float(e @ u) * 1000, 40)
                    if son_don in self.yer:
                        L = float(np.hypot(*(np.array(a["nokta"]) - self.yer[son_don][:2])))
                        ekle((son_don, "YON"), float(e @ (-u[1], u[0])) / max(L, .1), .12)
                else:
                    ekle((k, "MM"), float((np.array(a["hedef"]) - (x, y)) @ (u * (-1 if a["geri"] else 1))) * 1000, 40)
            elif a["tur"] == "carp":                         # çarptıktan 0,3 s sonra komut bitsin
                t = self.carpma.get(a["toggle"])
                D[(k, "SURE")] = round((t - self.basla[k] + .3) * 1000, -1) if t and t > self.basla[k] else 3000.0
        return en


def ogretmen_kos(M, ogretmenler, sure=None, dur=None, ek=()):
    """Öğretmenleri aynı maçta sür (M önceden reset edilmiş olmalı). ek: otonomu sabit ortağın programı [(robot, dosya, kaynak)]"""
    from vexsim.vexcode.interp import Runner
    R = Runner(M, [(o.i, "ogretmen.py", o.kaynak()) for o in ogretmenler] + list(ek))
    B = R.progs[:len(ogretmenler)]
    # sabit işlevlerini programların ad alanına koy
    for o, pr in zip(ogretmenler, R.progs):
        pr.g["_s"], pr.g["_b"], pr.g["_y"] = o.deger, o.bitti, lambda o=o: o.don_son
    n = int(round((sure or M.seconds) * 100))
    for _ in range(n):
        R.tick()
        if all(p.done for p in B) and dur:
            break
    hata = [p.error for p in B if p.error]
    if not R.over:
        for p, c in zip(R.progs, R.ctx):
            p.stop()
            c.disable()
    if hata:
        raise RuntimeError(hata[0])
    return R


def don_kazanci(p, M):
    """Dönüş komutu bitince robot en çok 0,8° daha dönsün: bu şartı tutan en yüksek kazanç."""
    from vexsim.vexcode.interp import Runner
    r, eski = M.robots[0], M.seconds
    M.seconds = 60.0
    try:
        for kz in KAZANCLAR:
            p.kazanc = kz
            r.place(-.897, -.897, 0.0)
            r.set_command(0, 0)
            M.data.qvel[:] = 0
            M.arena.t = M.t = 0.0
            ad = []
            for a in (-90, -45, -180, -20):
                ad += [dict(tur="don", yon=math.radians(a), hedef=None, geri=False), dict(tur="bekle", ms=350)]
            o = Ogretmen(M, 0, p, ad)
            R = Runner(M, [(0, "olcum.py", o.kaynak())])
            son = {}
            R.progs[0].g["_s"], R.progs[0].g["_b"] = o.deger, o.bitti
            for _ in range(900):
                R.tick()
                for k in o.yer:
                    if k >= 0 and M.t - o.bitis[k] < .33:
                        son[k] = o.poz()[1]
                if R.progs[0].done:
                    break
            tamam = R.progs[0].done
            R.progs[0].stop()
            if tamam and all(abs(math.degrees(math.remainder(son[k] - o.yer[k][2], 2 * math.pi))) < .8 for k in son):
                return kz
        return KAZANCLAR[-1]
    finally:
        M.seconds = eski


def yuk_hizi(p, M):
    """Kaldırma yığın koyma yüksekliğindeyken robotu yatırmayan en yüksek hız (%): kalk-dur denemesi."""
    r = M.robots[0]
    k = next((n for n in ("kaldirma", "lift") if n in r.mech), None)
    if not p.koy or k is None:
        return 100
    q = max((v["q"] for v in p.koy.values()), key=lambda q: abs(q - p.q0))
    eski, M.seconds = M.seconds, 60.0
    try:
        for h in (100, 80, 65, 50, 40):
            r.place(-1.2, -.897, 0.0)
            r.set_command(0, 0)
            r.goal[k] = q
            M.arena.t = M.t = 0.0
            for _ in range(120):
                M.step(.01)
            ad = [dict(tur="sur", geri=g, hiz=h, hedef=None, mm=m) for g, m in ((False, 450), (True, 300), (False, 150))]
            o = Ogretmen(M, 0, p, ad)
            o.deger = lambda j, tur, ad=ad: ad[j]["mm"]
            from vexsim.vexcode.interp import Runner
            R = Runner(M, [(0, "olcum.py", o.kaynak())])
            R.progs[0].g["_s"], R.progs[0].g["_b"] = o.deger, o.bitti
            dik = 1.0
            for _ in range(700):
                R.tick()
                dik = min(dik, r.up())
                if R.progs[0].done:
                    break
            R.progs[0].stop()
            if dik > math.cos(math.radians(3.0)):
                return h
        return 30
    finally:
        M.seconds = eski


def ogretmen_programi(p, M, _ne):
    """Profil ölçümü: 4 dönüş, 5 sürüş; süre ve dönme merkezi."""
    d, r = M.data, M.robots[0]
    xy = np.array([-.897, -.897])
    r.place(*xy, 0.0)
    r.set_command(0, 0)
    M.arena.t = M.t = 0.0
    acilar = [30, 90, 180, 60, 135, 0]
    D = [.1, -.1, .25, -.25, .5, -.5, 1.2]
    ad = [dict(tur="don", yon=math.radians(-a), hedef=None, geri=False) for a in acilar]
    for x in D:
        ad.append(dict(tur="sur", geri=x < 0, hiz=100, hedef=None, mm=abs(x) * 1000))
    o = Ogretmen(M, 0, p, ad)
    asil = o.deger

    def deger(k, tur):
        if ad[k]["tur"] == "sur":
            o.basla[k] = M.t
            o.once = o.poz()
            return ad[k]["mm"]
        return asil(k, tur)
    o.deger = deger
    M.seconds, eski = 60.0, M.seconds
    ogretmen_kos(M, [o], sure=30, dur=True)
    M.seconds = eski
    # dönme merkezi: P1 = c + f*u1, P2 = c + f*u2 (c sabit) -> en küçük kareler; işaret: rc = P + kayma*u
    K = [k for k in range(len(acilar))]
    Y = [o.yer[k] for k in K]
    A = np.concatenate([[[1, 0, math.cos(y[2])], [0, 1, math.sin(y[2])]] for y in Y])
    b = np.concatenate([[y[0], y[1]] for y in Y])
    f = float(np.linalg.lstsq(A, b, rcond=None)[0][2])
    fark = [abs(math.remainder(math.radians(a - b_), 2 * math.pi)) for a, b_ in zip(acilar, [0] + acilar[:-1])]
    S = sorted({round(x, 3): o.bitis[k] - o.basla[k] for k, x in zip(K, fark)}.items())
    U = {}
    for j, x in enumerate(D):
        k = len(acilar) + j
        U.setdefault(abs(x), []).append(o.bitis[k] - o.basla[k])
    U = sorted((x, float(np.mean(t))) for x, t in U.items())
    return dict(kayma=-f, don=([x for x, _ in S], [t for _, t in S]), sur=([x for x, _ in U], [t for _, t in U]))
