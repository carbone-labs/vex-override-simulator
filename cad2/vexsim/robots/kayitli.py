"""Kayıt penceresinden eklenen robotlar: robotlar/<kimlik>/robot.json + STL'ler.
Sürüş + gövde + (isteğe bağlı) kaldırma: tek kol/4 bar, DR4B, asansör + kıskaç: pnömatik ya da motorlu.

robot.json (metre, kg; çerçeve: x sağ, y ileri, z yukarı, orijin tekerlerin ortası, z = 0 zemin):
  ad, kaynak, kutle, com, atalet[6], kutular[{pos, quat, half}], tekerler[{pos, yan, cap, omni}],
  gruplar[{rol, ofset, kutle, com, atalet, kutular}] (hareketli parçalar, grup<i>.stl), kaldirma, kiskac (vexsim/kayit/hareket.py),
  surus {motor, kartus, adet, motor_dis, teker_dis, sol_port[], sag_port[], imu_port}
"""
import json
import math
import os

from ..yer import KOK, VERI
from .base import DriveParams, Robot

ROBOT_KLASORU = os.path.join(VERI, "robotlar")
HAZIR = {"ornek_robot": os.path.join(KOK, "vexsim", "robots", "ornek_robot")}          # programla gelen, aynı biçimdeki robotlar
KARTUS = {"100": "ratio36_1", "200": "ratio18_1", "600": "ratio6_1"}
# motor milinde durma momenti (N·m): 11W V5 100/200/600 rpm; 5.5W yalnız 200 rpm
MOMENT = {("11W", "100"): 2.10, ("11W", "200"): 1.05, ("11W", "600"): 0.35, ("5.5W", "200"): 0.50}
RENK = [".72 .76 .80 1", ".55 .62 .75 1"]
GRUP_RENK = dict(kol=".45 .62 .85 1", orta=".60 .66 .74 1", ust=".45 .62 .85 1", tasiyici=".20 .42 .85 1", cene_sag=".13 .28 .62 1", cene_sol=".13 .28 .62 1")
fmt = lambda v: " ".join(f"{float(x):.6g}" for x in v)


def yeri(kimlik):
    return HAZIR.get(kimlik) or os.path.join(ROBOT_KLASORU, kimlik)


def var(kimlik):
    return kimlik in HAZIR or kimlik in liste()


def liste():
    """{kimlik: ad} kullanıcının kaydettiği robotlar."""
    out = {}
    if os.path.isdir(ROBOT_KLASORU):
        for d in sorted(os.listdir(ROBOT_KLASORU)):
            try:
                out[d] = oku(d)["ad"]
            except (OSError, ValueError, KeyError):
                continue
    return out


def oku(kimlik):
    with open(os.path.join(yeri(kimlik), "robot.json"), encoding="utf8") as f:
        return json.load(f)


def surum(kimlik):
    """Robot ya da gerçek ölçümü değişince değişen değer (önbellekler için); ölçümsüz yerleşik robotlarda 0."""
    from ..olcum import damga
    try:
        t = os.stat(os.path.join(yeri(kimlik), "robot.json")).st_mtime_ns
    except OSError:
        t = 0
    o = damga(kimlik)
    return (t, o) if o else t


# Pnömatik kıskaç: Assembly 2 ile aynı varsayım (assembly2/__init__.py)
PNEU_OPEN, PNEU_CLOSE, PNEU_DAMPING = 1.3, 1.1, 0.12


def kaldirma_gucu(k):
    """Motorların kaldırmaya verebildiği en büyük tork (N·m) ya da asansörde kuvvet (N)."""
    n = len(k["sol_port"]) + len(k["sag_port"])
    t = n * MOMENT[(k["motor"], k["kartus"])]
    return t * 2 * math.pi / (k["mm_tur"] / 1000) if k["tur"] == "asansor" else t * k["mek_dis"] / k["motor_dis"]


def birim_derece(k, kademe_mm=None):
    """Motorun 1 derecesi mekanizmayı ne kadar oynatır (rad ya da m)."""
    return k["mm_tur"] / 1000 / 360 if k["tur"] == "asansor" else math.radians(1) * k["motor_dis"] / k["mek_dis"]


def isaret(x):
    """+ yön: kaldırmada yukarı, kıskaçta açma."""
    return 1.0 if x["aralik"][1] >= x["aralik"][0] else -1.0


def aralik(x):
    return tuple(sorted(isaret(x) * a for a in x["aralik"]))


def tutucu(kimlik):
    """game.py HOLDERS ile aynı biçimde kıskaç noktası; kıskaç yoksa None."""
    v = oku(kimlik)
    k = v.get("kiskac")
    if not k:
        return None
    o = tasiyici_yeri(v)
    return dict(body="tasiyici", pos=[a - b for a, b in zip(k["tutma"], o)], quat=[1.0, 0, 0, 0], pitch=False, held_geom=None,
                tol=k["tol_mm"] / 1000, muaf=("cene_sag", "cene_sol"), dik=True, motorlu=k["tur"] == "motorlu")


def tasiyici_yeri(v):
    """Taşıyıcı gövdesinin CAD duruşundaki başlangıç noktası."""
    k = v.get("kaldirma") or dict(tur="yok")
    m = k.get("miller") or {}
    return m["C"] if k["tur"] == "dr4b" else m["E"] if k["tur"] == "tek_kol" and k.get("duz") else m["P"] if k["tur"] == "tek_kol" else [0.0, 0.0, 0.0]


def oran(s):
    """Motor turu / teker turu."""
    return float(s["teker_dis"]) / float(s["motor_dis"])


def donanim(kimlik):
    """hardware.py ile aynı biçimde port tablosu."""
    s = oku(kimlik)["surus"]
    M = {}
    for yan, side, sign, ad in (("sol_port", "L", 1, "Sol"), ("sag_port", "R", -1, "Sağ")):
        for p in s[yan]:
            M[int(p)] = dict(kind="drive", side=side, sign=sign,
                             cart=KARTUS[s["kartus"]], ad=f"{ad} sürüş ({s['motor']}, {s['kartus']} rpm)")
    v, uc = oku(kimlik), {}
    k, c = v.get("kaldirma"), v.get("kiskac")
    if k and k["tur"] != "yok":
        for yan, sign, ad in (("sol_port", 1, "sol"), ("sag_port", -1, "sağ")):
            for p in k[yan]:
                M[int(p)] = dict(kind="mech", mech="kaldirma", sign=sign, cart=KARTUS[k["kartus"]], per_deg=birim_derece(k), ad=f"Kaldırma {ad}")
    if c and c["tur"] == "motorlu":
        M[int(c["port"])] = dict(kind="mech", mech="kiskac", sign=1, cart=KARTUS[c["kartus"]], per_deg=birim_derece(c), ad="Kıskaç motoru (+ açar)")
    elif c:
        uc[c["port"]] = dict(kind="pneu", mech="kiskac", open_when=bool(c["acik_true"]), ad="Kıskaç pistonu")
    return dict(motors=M, imu={int(s["imu_port"]): "Inertial"} if s.get("imu_port") else {}, three_wire=uc, gear=oran(s))


class KayitliRobot(Robot):
    spawn_z = 0.003

    def __init__(self, kimlik):
        self.name, self.v = kimlik, oku(kimlik)
        self.klasor = yeri(kimlik)
        s = self.v["surus"]
        k = oran(s)
        self.drive = DriveParams(wheel_r=max(t["cap"] for t in self.v["tekerler"]) / 2, free_rpm=float(s["kartus"]) / k,
                                 stall_torque=MOMENT[(s["motor"], s["kartus"])] * k, motors_per_side=int(s["adet"]))
        self.wheels = [dict(pos=t["pos"][:2], side=t["yan"], omni=t["omni"], joint=f"teker{i}", sign=1)
                       for i, t in enumerate(self.v["tekerler"])]
        self.mechanisms = {}
        k, c = self.v.get("kaldirma"), self.v.get("kiskac")
        if k and k["tur"] != "yok":
            self.mechanisms["kaldirma"] = dict(actuator="kaldirma", joint="kaldirma", range=aralik(k),
                                               speed=float(k["kartus"]) * 6 * birim_derece(k))
        if c:
            m = dict(actuator="kiskac", joint="kiskac", range=aralik(c), speed=0.0)
            if c["tur"] == "motorlu":
                m["speed"] = float(c["kartus"]) * 6 * birim_derece(c)
            else:
                m["kind"] = "pnomatik"
            self.mechanisms["kiskac"] = m
        self.bagli = []                 # (eklem, ana eklem, katsayı): reset sırasında aynı duruşa getirilir

    # ------------------------------------------------------------ duruş
    def place(self, x, y, yaw):
        """Maç CAD'deki duruşla başlar (işaretlenen aralığın dışındaysa en yakın ucuyla); kıskaç kapalı."""
        super().place(x, y, yaw)
        q0 = {k: min(max(0.0, v["range"][0]), v["range"][1]) if k == "kaldirma" else v["range"][0] for k, v in self.mechanisms.items()}
        for k, q in q0.items():
            self.d.qpos[self.mech[k]["q"]] = q
            self.target[k] = self.goal[k] = q
        for e, ana, kat in self.bagli:
            self.d.qpos[self.m.jnt_qposadr[self.m.joint(self.p + e).id]] = kat * q0[ana]

    # ------------------------------------------------------------ MJCF
    def _yol(self, n):
        return os.path.join(self.klasor, n).replace(os.sep, "/")

    def _kutular(self, ad, kutular, o):
        return "".join(f'<geom name="{ad}_k{i}" type="box" size="{fmt(b["half"])}" pos="{fmt([p - q for p, q in zip(b["pos"], o)])}" '
                       f'quat="{fmt(b["quat"])}" contype="1" conaffinity="6" friction=".3" mass="0" group="3" rgba=".9 .3 .3 .25"/>'
                       for i, b in enumerate(kutular))

    def _icerik(self, rol, o, ofset=None):
        """Bir rolün gruplarından gövde içeriği: atalet + görüntü + çarpışma. o: gövdenin CAD duruşundaki yeri."""
        out, M = "", []
        for i, g in enumerate(self.v.get("gruplar", [])):
            if g["rol"] != rol or (ofset is not None and g["ofset"] != ofset):
                continue
            self.varlik += f'<mesh name="grup{i}" file="{self._yol(f"grup{i}.stl")}" inertia="shell"/>'
            out += (f'<geom type="mesh" mesh="grup{i}" pos="{fmt([-x for x in o])}" rgba="{GRUP_RENK.get(rol, RENK[1])}" contype="0" conaffinity="0" '
                    f'group="1" mass="0"/>' + self._kutular(f"g{i}", g["kutular"], o))
            M.append(g)
        if M:
            g = M[0]                                       # rol + ofset başına tek grup var
            return (f'<inertial pos="{fmt([a - b for a, b in zip(g["com"], o)])}" mass="{max(g["kutle"], .002):.5f}" fullinertia="{fmt(g["atalet"])}"/>' + out)
        return '<inertial pos="0 0 0" mass="0.002" diaginertia="1e-6 1e-6 1e-6"/>'

    def _mekanizma(self):
        """Hareketli gövdeler. -> (base içine giren MJCF, equality, actuator)"""
        v = self.v
        k, c = v.get("kaldirma") or dict(tur="yok"), v.get("kiskac")
        esit, eyl = "", ""
        self.bagli = []
        fark = lambda a, b: fmt([x - y for x, y in zip(a, b)])
        tur = k["tur"]
        if tur != "yok":
            s, (lo, hi) = isaret(k), aralik(k)
            guc = kaldirma_gucu(k)
            kp = guc / (.004 if tur == "asansor" else .025)
        sinir = 'limited="true" solreflimit=".004 1" solimplimit=".95 .99 .001"'

        def mentese(ad, yon, ana=False):
            if ana:
                return f'<joint name="{ad}" type="hinge" axis="{yon * s} 0 0" range="{lo:.5f} {hi:.5f}" {sinir} damping=".3" armature=".004"/>'
            nonlocal esit
            esit += f'<joint joint1="{ad}" joint2="kaldirma" polycoef="0 1 0 0 0" solref=".004 1"/>'
            self.bagli.append((ad, "kaldirma", 1.0))
            return f'<joint name="{ad}" type="hinge" axis="{yon * s} 0 0" limited="false" damping=".02" armature=".0005"/>'

        def paralel(rol, mil, ust_o, yon):
            """Ofsetli çubuklar: kendi milinde ana kolla aynı açıda döner."""
            out = ""
            for j, z in enumerate(sorted({g["ofset"] for g in v.get("gruplar", []) if g["rol"] == rol and g["ofset"]})):
                p = [mil[0], mil[1], mil[2] + z]
                out += f'<body name="{rol}_p{j}" pos="{fark(p, ust_o)}">{mentese(f"{rol}_p{j}", yon)}{self._icerik(rol, p, z)}</body>'
            return out

        # çeneler taşıyıcıya bağlı
        T = tasiyici_yeri(v)
        cene = ""
        if c:
            cs, (clo, chi) = isaret(c), aralik(c)
            ana = "sag" if c["miller"].get("sag") else "sol"
            for y, yon in (("sag", 1), ("sol", -1)):
                m = c["miller"].get(y)
                o = m or T
                e = ""
                if m:
                    ad = "kiskac" if y == ana else "kiskac_2"
                    e = (f'<joint name="{ad}" type="hinge" axis="{fmt([yon * cs * a for a in c["eksen"][y]])}" '
                         + (f'range="{clo:.5f} {chi:.5f}" {sinir} ' if y == ana else 'limited="false" ') + f'damping="{PNEU_DAMPING / 2}" armature="1e-4"/>')
                    if y != ana:
                        esit += '<joint joint1="kiskac_2" joint2="kiskac" polycoef="0 1 0 0 0" solref=".004 1" solimp=".95 .99 .001"/>'
                        self.bagli.append(("kiskac_2", "kiskac", 1.0))
                cene += f'<body name="cene_{y}" pos="{fark(o, T)}">{e}{self._icerik("cene_" + y, o)}</body>'
            if c["tur"] == "motorlu":
                t = MOMENT[(c["motor"], c["kartus"])] * c["mek_dis"] / c["motor_dis"]
                eyl += f'<position name="kiskac" joint="kiskac" kp="{t / .05:.4g}" kv="{t / .05 * .03:.4g}" forcerange="{-t:.4g} {t:.4g}"/>'
            else:
                eyl += (f'<general name="kiskac" joint="kiskac" ctrlrange="-1 1" gainprm="{(PNEU_OPEN + PNEU_CLOSE) / 2}" '
                        f'biasprm="{(PNEU_OPEN - PNEU_CLOSE) / 2} 0 0" biastype="affine" dyntype="filter" dynprm=".03"/>')
        O = [0.0, 0.0, 0.0]
        if tur == "yok":
            return (f'<body name="tasiyici" pos="0 0 0">{self._icerik("tasiyici", O)}{cene}</body>' if c else ""), esit, eyl
        m = k["miller"]
        if tur == "tek_kol":
            duz = mentese("tasiyici", -1) if k.get("duz") else ""
            P = m["P"]
            govde = (f'<body name="kol" pos="{fmt(P)}">{mentese("kaldirma", 1, True)}{self._icerik("kol", P, 0.0)}'
                     f'<body name="tasiyici" pos="{fark(T, P)}">{duz}{self._icerik("tasiyici", T)}{cene}</body></body>' + paralel("kol", P, O, 1))
        elif tur == "dr4b":
            P, A, U, C = (m[x] for x in "PAUC")
            tas = f'<body name="tasiyici" pos="{fark(C, U)}">{mentese("tasiyici", 1)}{self._icerik("tasiyici", C)}{cene}</body>'
            ust = f'<body name="ust" pos="{fark(U, A)}">{mentese("ust", -1)}{self._icerik("ust", U, 0.0)}{tas}</body>'
            orta = f'<body name="orta" pos="{fark(A, P)}">{mentese("orta", -1)}{self._icerik("orta", A)}{ust}{paralel("ust", U, A, -1)}</body>'
            govde = f'<body name="kol" pos="{fmt(P)}">{mentese("kaldirma", 1, True)}{self._icerik("kol", P, 0.0)}{orta}</body>' + paralel("kol", P, O, 1)
        else:
            govde = ""
            if any(g["rol"] == "orta" for g in v["gruplar"]):
                esit += '<joint joint1="orta" joint2="kaldirma" polycoef="0 .5 0 0 0" solref=".004 1"/>'
                self.bagli.append(("orta", "kaldirma", .5))
                govde = f'<body name="orta" pos="0 0 0"><joint name="orta" type="slide" axis="0 0 {s}" limited="false" damping="1"/>{self._icerik("orta", O)}</body>'
            govde += (f'<body name="tasiyici" pos="0 0 0"><joint name="kaldirma" type="slide" axis="0 0 {s}" range="{lo:.5f} {hi:.5f}" {sinir} damping="5" armature=".3"/>'
                      f'{self._icerik("tasiyici", O)}{cene}</body>')
        eyl = f'<position name="kaldirma" joint="kaldirma" kp="{kp:.4g}" kv="{kp * .03:.4g}" forcerange="{-guc:.4g} {guc:.4g}"/>' + eyl
        return govde, esit, eyl

    def xml(self):
        v = self.v
        self.varlik = f'<mesh name="govde" file="{self._yol("govde.stl")}" inertia="shell"/>'
        geom = f'<geom type="mesh" mesh="govde" rgba="{RENK[0]}" contype="0" conaffinity="0" group="1" mass="0"/>' + self._kutular("kutu", v["kutular"], [0, 0, 0])
        r = self.drive.wheel_r
        for i, t in enumerate(v["tekerler"]):
            self.varlik += f'<mesh name="teker{i}" file="{self._yol(f"teker{i}.stl")}" inertia="shell"/>'
            p = [t["pos"][0], t["pos"][1], r]
            geom += (f'<body name="teker{i}" pos="{fmt(p)}"><joint name="teker{i}" type="hinge" axis="-1 0 0" limited="false" damping="0"/>'
                     f'<inertial pos="0 0 0" mass="0.05" diaginertia="3e-5 3e-5 3e-5"/>'
                     f'<geom type="mesh" mesh="teker{i}" rgba="{".20 .21 .24 1" if t["omni"] else ".45 .45 .48 1"}" contype="0" conaffinity="0" group="1" mass="0"/>'
                     f'<geom name="foot{i}" type="sphere" size="{r}" friction="0.001" condim="1" contype="1" conaffinity="4" '
                     f'priority="1" mass="0" group="3" rgba="0 0 0 .3"/></body>')
        g = v.get("govde") or dict(kutle=max(.1, v["kutle"] - .05 * len(v["tekerler"])), com=v["com"], atalet=v["atalet"])      # surum 1 dosyaları
        mek, esit, eyl = self._mekanizma()
        return (f'<mujoco model="kayitli"><compiler angle="radian" autolimits="true"/><asset>{self.varlik}</asset><worldbody>'
                f'<body name="base" pos="0 0 0"><freejoint name="root"/><inertial pos="{fmt(g["com"])}" mass="{g["kutle"]:.5f}" fullinertia="{fmt(g["atalet"])}"/>'
                f'{geom}{mek}</body></worldbody><equality>{esit}</equality><actuator>{eyl}</actuator></mujoco>')


def baslangic(kimlik, taraf):
    """Kılavuza uygun (SG1) başlangıç: arka yüz duvara 1 mm, toggle ile duvar küpaları arasındaki boşluğun ötesinde."""
    import mujoco
    import numpy as np
    from vexsim.game import WALL_FACE
    P = []
    v = oku(kimlik)
    for b in v["kutular"] + [b for g in v.get("gruplar", []) for b in g["kutular"]]:
        R = np.zeros(9)
        mujoco.mju_quat2Mat(R, np.array(b["quat"], float))
        P.append(np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]) * b["half"] @ R.reshape(3, 3).T + b["pos"])
    P = np.concatenate(P)
    y = -(WALL_FACE - .001 + P[:, 1].min())
    x = .735 + max(abs(P[:, 0]))
    x, y = round(float(x), 3), round(float(y), 3)
    return (x, y, 90.0) if taraf == "sağ" else (y, x, 0.0)


def cpp_ayar(kimlik):
    """VEXcode C++ robot-config bölümü."""
    v = oku(kimlik)
    s, T = v["surus"], v["tekerler"]
    kart = KARTUS[s["kartus"]]
    sat = ["// ============================ robot-config ==================================",
           "brain Brain;", "competition Competition;", "controller Controller1 = controller(primary);", ""]
    for yan, ad, ters in (("sol_port", "Sol", "false"), ("sag_port", "Sag", "true")):
        adlar = [f"{ad}{i + 1}" for i in range(len(s[yan]))]
        sat += [f"motor {a} = motor(PORT{p}, {kart}, {ters});" for a, p in zip(adlar, s[yan])]
        sat.append(f"motor_group {ad}Surus = motor_group({', '.join(adlar)});")
    iz, din = olcu(v)
    if s.get("imu_port"):
        sat.append(f"inertial Imu = inertial(PORT{s['imu_port']});")
    sat.append(f"smartdrive Surus = smartdrive(SolSurus, SagSurus, Imu, {math.pi * T[0]['cap'] * 1000:.2f}, {iz:.0f}, {din:.0f}, mm, {oran(s):.4f});"
               if s.get("imu_port") else
               f"drivetrain Surus = drivetrain(SolSurus, SagSurus, {math.pi * T[0]['cap'] * 1000:.2f}, {iz:.0f}, {din:.0f}, mm, {oran(s):.4f});")
    k, c = v.get("kaldirma"), v.get("kiskac")
    if k and k["tur"] != "yok":
        kk, adlar = KARTUS[k["kartus"]], []
        sat.append("")
        for yan, ad, ters in (("sol_port", "KaldirSol", "false"), ("sag_port", "KaldirSag", "true")):
            for i, p in enumerate(k[yan]):
                adlar.append(f"{ad}{i + 1}")
                sat.append(f"motor {adlar[-1]} = motor(PORT{p}, {kk}, {ters});")
        sat.append(f"motor_group Kaldirma = motor_group({', '.join(adlar)});   // {kaldirma_notu(k)}")
    if c:
        sat.append(f"motor Kiskac = motor(PORT{c['port']}, {KARTUS[c['kartus']]}, false);   // {kiskac_notu(c)}" if c["tur"] == "motorlu" else
                   f"digital_out Kiskac = digital_out(Brain.ThreeWirePort.{c['port']});   // {'true = ACIK, false = kapali' if c['acik_true'] else 'true = KAPALI, false = acik'}")
    return "\n".join(sat)


def _bas(k):
    return min(max(0.0, aralik(k)[0]), aralik(k)[1])


def kaldirma_notu(k):
    """Motor derecesi olarak hareket sınırları (baslangic = 0)."""
    b, (lo, hi) = birim_derece(k), aralik(k)
    return f"baslangic 0, en alcak {(lo - _bas(k)) / b:.0f}, en yuksek {(hi - _bas(k)) / b:.0f} derece"


def kiskac_notu(c):
    lo, hi = aralik(c)
    return f"kapali 0, acik {(hi - lo) / birim_derece(c):.0f} derece"


def py_ayar(kimlik):
    """VEXcode Python robot-config bölümü."""
    v = oku(kimlik)
    s, T = v["surus"], v["tekerler"]
    kart = {"ratio36_1": "RATIO_36_1", "ratio18_1": "RATIO_18_1", "ratio6_1": "RATIO_6_1"}[KARTUS[s["kartus"]]]
    sat = ["# ============================ robot-config ================================", "brain = Brain()"]
    for yan, ad, ters in (("sol_port", "sol", False), ("sag_port", "sag", True)):
        adlar = [f"{ad}{i + 1}" for i in range(len(s[yan]))]
        sat += [f"{a} = Motor(Ports.PORT{p}, GearSetting.{kart}, {ters})" for a, p in zip(adlar, s[yan])]
        sat.append(f"{ad}_surus = MotorGroup({', '.join(adlar)})")
    iz, din = olcu(v)
    olc = f"{math.pi * T[0]['cap'] * 1000:.2f}, {iz:.0f}, {din:.0f}, MM, {oran(s):.4f}"
    if s.get("imu_port"):
        sat += [f"imu = Inertial(Ports.PORT{s['imu_port']})", f"surus = SmartDrive(sol_surus, sag_surus, imu, {olc})"]
    else:
        sat.append(f"surus = DriveTrain(sol_surus, sag_surus, {olc})")
    k, c = v.get("kaldirma"), v.get("kiskac")
    kr = lambda x: {"100": "RATIO_36_1", "200": "RATIO_18_1", "600": "RATIO_6_1"}[x["kartus"]]
    if k and k["tur"] != "yok":
        adlar = []
        for yan, ad, ters in (("sol_port", "kaldir_sol", False), ("sag_port", "kaldir_sag", True)):
            for i, p in enumerate(k[yan]):
                adlar.append(f"{ad}{i + 1}")
                sat.append(f"{adlar[-1]} = Motor(Ports.PORT{p}, GearSetting.{kr(k)}, {ters})")
        sat.append(f"kaldirma = MotorGroup({', '.join(adlar)})   # {kaldirma_notu(k)}")
    if c:
        sat.append(f"kiskac = Motor(Ports.PORT{c['port']}, GearSetting.{kr(c)}, False)   # {kiskac_notu(c)}" if c["tur"] == "motorlu" else
                   f"kiskac = DigitalOut(brain.three_wire_port.{c['port'].lower()})   # {'True = acik, False = kapali' if c['acik_true'] else 'True = kapali, False = acik'}")
    return "\n".join(sat)


def olcu(v):
    """(iz, dingil) mm."""
    X = {y: [t["pos"][0] for t in v["tekerler"] if t["yan"] == y] for y in "LR"}
    Y = [t["pos"][1] for t in v["tekerler"]]
    return (sum(X["R"]) / len(X["R"]) - sum(X["L"]) / len(X["L"])) * 1000, (max(Y) - min(Y)) * 1000
