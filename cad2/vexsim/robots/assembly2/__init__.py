"""Assembly 2 (Onshape STEP, 2026-12-20): 6 tekerli tank şasi + DR4B kaldırma + dikey eksenli iki çeneli kıskaç.

STEP'te eklem/mate bilgisi YOK. Eklemler geometriden çıkarıldı (bkz. joints.json "kanit"):
  - Kaldırma: tek bağımsız açı q ("kaldirma"). Alt kollar -q, üst kollar +q döner (60T-60T 1:1 dişli).
    Her yan kolun açısı, pimi kendi deliğini izleyecek biçimde q'ya polinomla bağlı (CAD'de sağ/sol yarım delik farklı).
  - Kıskaç: iki çene dikey milde, 36T-36T dişliyle ters yönde. CAD'de süren parça yok; kullanıcı kararıyla PNÖMATİK
    (iki konumlu silindir, sabit moment) varsayıldı. Silindirin yeri/kolu bilinmiyor: moment ve hız TAHMİN.
Kütleler katı hacim x malzeme yoğunluğu (TAHMİN); fotoğrafta görülen beyin + pil CAD'de yok, ayrı kutu olarak eklenir.

  python -m vexsim.robots.assembly2         # joints.json'u yeniden yazar
"""
import json
import math
import os

import numpy as np

from ..base import DriveParams, Robot

HERE = os.path.dirname(os.path.abspath(__file__))
MESH = os.path.join(HERE, "meshes")
fmt = lambda v: " ".join(f"{x:.6g}" for x in np.atleast_1d(v))

LIFT_RANGE = (-0.22, 1.70)      # rad; tools_scan.py: -0.24 taşıyıcı sürüş motoruna, 1.75 üst çubuk üst kola çarpıyor
CLAW_RANGE = (-0.35, 0.70)      # rad; + açar. tools_scan.py: -0.40 çeneler birbirine, 0.75 kaldırma kollarına
GEAR_LIFT = 5.0                 # 12T -> 60T
# Pnömatik kıskaç (VARSAYIM): VEX silindiri ~10 mm çap, 100 psi (0.69 MPa) -> itme ~54 N, çekme (mil tarafı) ~45 N;
# silindirin menteşeye kol uzunluğu ~25 mm varsayıldı -> çene milinde ~1.3 N.m açma / ~1.1 N.m kapama.
# Söndürme, uçtan uca strokun ~0.15 s sürmesine göre seçildi (VEX silindirleri tipik olarak 0.1-0.2 s).
PNEU_OPEN, PNEU_CLOSE, PNEU_DAMPING = 1.3, 1.1, 0.12
ELECTRONICS = [                 # fotoğrafta var, CAD'de yok: konum fotoğraftan kaba, kütle VEX katalog değerine yakın TAHMİN
    dict(name="beyin", pos=(0.0, -0.06, 0.065), half=(0.07, 0.05, 0.015), mass=0.28),
    dict(name="pil", pos=(0.0, 0.06, 0.045), half=(0.06, 0.03, 0.02), mass=0.36),
]


def rot(v, a):
    """(y, z) vektörünü +x etrafında a kadar döndür."""
    c, s = math.cos(a), math.sin(a)
    return np.array([v[0] * c - v[1] * s, v[0] * s + v[1] * c])


ang = lambda v: math.atan2(v[1], v[0])
wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi


def kinematics(G):
    """q -> her yan eklemin açısı. Dönüş: dict(ad -> fonksiyon), referans noktalar."""
    pv = {k: {s: np.array(v[s]) for s in v} for k, v in G["pivots"].items()}
    yz = lambda p: np.asarray(p)[1:]
    mean = lambda d: np.mean([d["sag"], d["sol"]], axis=0)
    K, A, U, C = mean(pv["kule"]), mean(pv["alt60"]), mean(pv["ust60"]), mean(pv["tasiyici"])
    L, V = yz(A - K), yz(C - U)
    d_mid = lambda q: rot(L, -q) - L                    # orta kule ötelemesi
    d_car = lambda q: d_mid(q) + rot(V, q) - V          # taşıyıcı ötelemesi
    f = {}
    for s in ("sag", "sol"):
        k, a, u, c = (yz(pv[n][s]) for n in ("kule", "alt60", "ust60", "tasiyici"))
        f[f"alt_kol_{s}"] = lambda q, k=k, a=a: wrap(ang(a + d_mid(q) - k) - ang(a - k))
        f[f"ust_kol_{s}"] = lambda q, u=u, c=c: wrap(ang(c + d_car(q) - u - d_mid(q)) - ang(c - u))
    f["ust_cubuk_sag"], f["ust_cubuk_sol"] = f["ust_kol_sag"], f["ust_kol_sol"]
    f["alt_cubuk_sol"] = f["alt_kol_sol"]               # paralelkenar VARSAYIMI
    for s in ("sag", "sol"):                            # 12T pinyon 60T'nin tersine, 5 kat
        f[f"pinyon_{s}_alt"] = lambda q, g=f[f"alt_kol_{s}"]: -GEAR_LIFT * g(q)
        f[f"pinyon_{s}_ust"] = lambda q, g=f[f"ust_kol_{s}"]: -GEAR_LIFT * g(q)
    # iki yanın uyumsuzluğu: aynı q'da sağ ve sol taşıyıcı pimlerinin kol uzunluğuyla çelişmesi (mm)
    def mismatch(q):
        e = []
        for s in ("sag", "sol"):
            k, a, u, c = (yz(pv[n][s]) for n in ("kule", "alt60", "ust60", "tasiyici"))
            e.append(abs(np.linalg.norm(a + d_mid(q) - k) - np.linalg.norm(a - k)))
            e.append(abs(np.linalg.norm(c + d_car(q) - u - d_mid(q)) - np.linalg.norm(c - u)))
        return 1000 * max(e)
    return f, dict(K=K, A=A, U=U, C=C, d_mid=d_mid, d_car=d_car, mismatch=mismatch, pv=pv)


def polyfit(fn, lo, hi):
    q = np.linspace(lo, hi, 81)
    y = np.array([fn(x) for x in q])
    c = np.polynomial.polynomial.polyfit(q, y, 4)
    c[0] = 0.0 if abs(fn(0.0)) < 1e-9 else c[0]
    err = float(np.abs(np.polynomial.polynomial.polyval(q, c) - y).max())
    return c, err


class Assembly2(Robot):
    name = "assembly2"
    drive = DriveParams(wheel_r=0.034925, free_rpm=200.0, stall_torque=1.05, motors_per_side=2)
    spawn_z = 0.003

    def __init__(self, electronics=True, lift_range=None, claw_range=None):
        self.G = json.load(open(os.path.join(HERE, "groups.json"), encoding="utf8"))
        self.electronics = electronics
        self.lift_range = lift_range or LIFT_RANGE
        self.claw_range = claw_range or CLAW_RANGE
        self.f, self.k = kinematics(self.G)
        ax = self.G["axes"]
        self.wheels = []
        for n in sorted(k for k in ax if k.startswith("teker_")):
            self.wheels.append(dict(name=n, pos=ax[n][:2], side="R" if n.endswith("_sag") else "L",
                                    omni="orta" not in n, joint=n, sign=1))
        self.mechanisms = dict(
            kaldirma=dict(actuator="kaldirma", joint="kaldirma", range=self.lift_range, speed=200 / 60 * 2 * math.pi / GEAR_LIFT),
            kiskac=dict(actuator="kiskac", joint="kiskac", range=self.claw_range, speed=0.0, kind="pnomatik"))

    # ------------------------------------------------------------ MJCF parçaları
    def _mesh(self, g, origin, rgba):
        return f'<geom type="mesh" mesh="{g}" pos="{fmt(-np.asarray(origin))}" rgba="{rgba}" contype="0" conaffinity="0" group="1" mass="0"/>'

    def _boxes(self, g, origin, skip=("Wheel",)):
        out = ""
        for b in self.G["groups"][g]["boxes"]:
            if any(s in b["part"] for s in skip):
                continue
            q = np.zeros(4)
            import mujoco
            R = np.array(b["R"])
            mujoco.mju_mat2Quat(q, R.flatten())
            out += (f'<geom name="k{b["i"]}_{g}" type="box" size="{fmt(np.maximum(b["half"], 1e-3))}" pos="{fmt(np.array(b["pos"]) - origin)}" quat="{fmt(q)}" '
                    f'contype="1" conaffinity="6" friction=".3" mass="0" group="3" rgba=".9 .3 .3 .25"/>')
        return out

    def _inertial(self, groups, origin, extra=()):
        M = [(self.G["groups"][g]["mass_kg"], np.array(self.G["groups"][g]["com"]), np.array(self.G["groups"][g]["inertia"])) for g in groups]
        M += list(extra)
        m = sum(x[0] for x in M)
        c = sum(x[0] * x[1] for x in M) / m
        I = sum(x[2] + x[0] * ((x[1] - c) @ (x[1] - c) * np.eye(3) - np.outer(x[1] - c, x[1] - c)) for x in M)
        I = (I + I.T) / 2 + np.eye(3) * 1e-7
        return (f'<inertial pos="{fmt(c - origin)}" mass="{m:.5f}" '
                f'fullinertia="{fmt([I[0, 0], I[1, 1], I[2, 2], I[0, 1], I[0, 2], I[1, 2]])}"/>')

    def body(self, name, groups, origin, rgba, joint="", inner="", extra=(), boxes=True):
        geoms = "".join(self._mesh(g, origin, rgba) for g in groups)
        if boxes:
            geoms += "".join(self._boxes(g, origin) for g in groups)
        return f'<body name="{name}" pos="{{POS}}">{joint}{self._inertial(groups, origin, extra)}{geoms}{inner}</body>'

    def xml(self):
        G, f, k = self.G, self.f, self.k
        pv = k["pv"]
        lo, hi = self.lift_range
        P = lambda p: np.array([0.0, *np.asarray(p)[1:]])
        alu, dark, red = ".72 .76 .80 1", ".12 .12 .13 1", ".85 .12 .12 1"
        eqs, joints_info = [], []

        def hinge(name, pos, axis, rng=None, damping=0.02, armature=1e-4):
            # sert sınır: sabit momentli pnömatik / servo sınırın ötesine taşımasın (silindirin mekanik dayanağı)
            r = f' range="{fmt(rng)}" limited="true" solreflimit=".004 1" solimplimit=".95 .99 .001"' if rng else ' limited="false"'
            return f'<joint name="{name}" type="hinge" pos="{fmt(pos)}" axis="{fmt(axis)}"{r} damping="{damping}" armature="{armature}"/>'

        def coupled(name, fn):
            c, err = polyfit(fn, lo, hi)
            eqs.append(f'<joint joint1="{name}" joint2="kaldirma" polycoef="{fmt(c)}" solref=".004 1"/>')
            return err

        # --- teker ve ara dişliler (görsel dönüş; zemin kuvveti base.py'de)
        wheel_bodies = ""
        for g in sorted(x for x in G["axes"] if x.startswith(("teker_", "ara_disli_"))):
            o = np.array(G["axes"][g])
            foot = ""
            if g.startswith("teker_"):
                i = [w["name"] for w in self.wheels].index(g)
                foot = (f'<geom name="foot{i}" type="sphere" size="{self.drive.wheel_r}" friction="0.001" condim="1" '
                        f'contype="1" conaffinity="4" priority="1" mass="0" group="3" rgba="0 0 0 .3"/>')
            wheel_bodies += self.body(g, [g], o, ".15 .55 .25 1" if "teker" in g and "orta" not in g else ".5 .5 .52 1" if "teker" in g else red,
                                      hinge(g, [0, 0, 0], [-1 if "teker" in g else 1, 0, 0], damping=0, armature=0), foot, boxes=False).replace("{POS}", fmt(o))

        # --- kaldırma ağacı: base -> kol_ref(q) -> orta(-q, düz kalır) -> ust_ref(+q) -> tasiyici(-q, düz kalır)
        K, A, U, C = P(k["K"]), P(k["A"]), P(k["U"]), P(k["C"])
        side_err = {}
        lower = ""
        for s in ("sag", "sol"):
            o = np.array(pv["kule"][s])
            side_err[f"alt_kol_{s}"] = coupled(f"alt_kol_{s}", f[f"alt_kol_{s}"])
            lower += self.body(f"alt_kol_{s}", [f"alt_kol_{s}"], o, alu, hinge(f"alt_kol_{s}", [0, 0, 0], [1, 0, 0])).replace("{POS}", fmt(o))
        mid_children = ""
        for g, pivot in (("ust_kol_sag", pv["ust60"]["sag"]), ("ust_kol_sol", pv["ust60"]["sol"]),
                         ("ust_cubuk_sag", pv["ust_cubuk"]["sag"]), ("ust_cubuk_sol", pv["ust_cubuk"]["sol"]),
                         ("alt_cubuk_sol", pv["alt_cubuk"]["sol"]), ("pinyon_sag_alt", G["axes"]["pinyon_sag_alt"]),
                         ("pinyon_sag_ust", G["axes"]["pinyon_sag_ust"]), ("pinyon_sol_alt", G["axes"]["pinyon_sol_alt"]),
                         ("pinyon_sol_ust", G["axes"]["pinyon_sol_ust"])):
            o = np.array(pivot)
            side_err[g] = coupled(g, f[g])
            mid_children += self.body(g, [g], o, red if "pinyon" in g else alu, hinge(g, [0, 0, 0], [1, 0, 0]),
                                      boxes="pinyon" not in g).replace("{POS}", fmt(o - A))
        claws = ""
        for s, sign in (("sag", -1), ("sol", 1)):
            o = np.array(G["axes"][f"cene_{s}"])
            jn = "kiskac" if s == "sag" else "kiskac_sol"
            claws += self.body(f"cene_{s}", [f"cene_{s}"], o, ".95 .78 .2 1",
                               hinge(jn, [0, 0, 0], [0, 0, sign], self.claw_range if s == "sag" else None, damping=PNEU_DAMPING / 2)).replace("{POS}", fmt(o - C))
        eqs.append('<joint joint1="kiskac_sol" joint2="kiskac" polycoef="0 1 0 0 0" solref=".004 1" solimp=".95 .99 .001"/>')
        eqs.append('<joint joint1="orta" joint2="kaldirma" polycoef="0 1 0 0 0" solref=".004 1"/>')
        eqs.append('<joint joint1="ust_ref" joint2="kaldirma" polycoef="0 1 0 0 0" solref=".004 1"/>')
        eqs.append('<joint joint1="tasiyici" joint2="kaldirma" polycoef="0 1 0 0 0" solref=".004 1"/>')
        tiny = '<inertial pos="0 0 0" mass="0.002" diaginertia="1e-7 1e-7 1e-7"/>'
        carriage = self.body("tasiyici", ["tasiyici"], C, ".95 .6 .15 1", hinge("tasiyici", [0, 0, 0], [-1, 0, 0]), claws).replace("{POS}", fmt(C - U))
        ust_ref = f'<body name="ust_ref" pos="{fmt(U - A)}">{hinge("ust_ref", [0, 0, 0], [1, 0, 0])}{tiny}{carriage}</body>'
        mid = self.body("orta", ["orta_kule"], A, alu, hinge("orta", [0, 0, 0], [1, 0, 0]), mid_children + ust_ref).replace("{POS}", fmt(A - K))
        lift = (f'<body name="kol_ref" pos="{fmt(K)}">{hinge("kaldirma", [0, 0, 0], [-1, 0, 0], self.lift_range, damping=.3, armature=.002)}'
                f'{tiny}{mid}</body>')
        extra, ebox = [], ""
        if self.electronics:
            for e in ELECTRONICS:
                h = np.array(e["half"])
                extra.append((e["mass"], np.array(e["pos"]), e["mass"] / 3 * np.diag([h[1]**2 + h[2]**2, h[0]**2 + h[2]**2, h[0]**2 + h[1]**2])))
                ebox += (f'<geom name="{e["name"]}" type="box" size="{fmt(h)}" pos="{fmt(e["pos"])}" contype="1" conaffinity="6" mass="0" '
                         f'rgba=".15 .3 .6 1"/>')
        base = self.body("base", ["sase"], np.zeros(3), alu, '<freejoint name="root"/>', ebox + wheel_bodies + lower + lift, extra).replace("{POS}", "0 0 0")
        meshes = "".join(f'<mesh name="{g}" file="{os.path.join(MESH, g + ".stl").replace(os.sep, "/")}" inertia="shell"/>' for g in G["groups"])
        self.coupling_err = side_err
        return (f'<mujoco model="{self.name}"><compiler angle="radian" autolimits="true"/><asset>{meshes}</asset>'
                f'<worldbody>{base}</worldbody><equality>{"".join(eqs)}</equality>'
                f'<actuator><position name="kaldirma" joint="kaldirma" kp="400" kv="12" forcerange="-10 10"/>'
                f'<general name="kiskac" joint="kiskac" ctrlrange="-1 1" gainprm="{(PNEU_OPEN + PNEU_CLOSE) / 2}" biasprm="{(PNEU_OPEN - PNEU_CLOSE) / 2} 0 0" '
                f'biastype="affine" dyntype="filter" dynprm=".03"/></actuator></mujoco>')

    # ------------------------------------------------------------ joints.json
    def joints_doc(self):
        G, pv, ax = self.G, self.k["pv"], self.G["axes"]
        lo, hi = self.lift_range
        mm = max(self.k["mismatch"](q) for q in np.linspace(lo, hi, 41))
        J = [dict(ad="root", tur="serbest", ebeveyn="dunya", cocuk="base (sase grubu)", guven="-")]
        for g in sorted(x for x in ax if x.startswith(("teker_", "ara_disli_"))):
            J.append(dict(ad=g, tur="doner", ebeveyn="sase", cocuk=g, eksen=[-1, 0, 0] if "teker" in g else [1, 0, 0], nokta=ax[g],
                          aralik="sinirsiz", surus="taraf hizi (36T aktarma 1:1)", guven="yuksek",
                          kanit="2.76 inc mil ekseni teker/36T disli ve sase deliklerinden geciyor (cakisma <0.5 mm)"))
        J.append(dict(ad="kaldirma", tur="doner (bagimsiz)", ebeveyn="sase", cocuk="kol_ref", eksen=[-1, 0, 0], nokta=np.round(np.r_[0, self.k["K"]], 5).tolist(),
                      aralik=list(self.lift_range), eyleyici="4x V5 5.5W, 12T->60T 5:1, en fazla 10 N.m (TAHMIN)", guven="yuksek",
                      kanit="kule-alt kol vidalari (60, 155) ve 60T milleri kol deliklerinden geciyor; kol boylari 127 / 203.2 / 209.6 mm (10, 16, 16.5 delik)",
                      not_=f"sag/sol kollar yarim delik farkli takilmis: ayni q'da en fazla {mm:.1f} mm zorlanma"))
        for g in ("alt_kol_sag", "alt_kol_sol", "ust_kol_sag", "ust_kol_sol", "ust_cubuk_sag", "ust_cubuk_sol", "alt_cubuk_sol",
                  "pinyon_sag_alt", "pinyon_sag_ust", "pinyon_sol_alt", "pinyon_sol_ust"):
            piv = (pv["kule"][g[-3:]] if g.startswith("alt_kol") else pv["ust60"][g[-3:]] if g.startswith("ust_kol")
                   else pv["ust_cubuk"][g[-3:]] if g.startswith("ust_cubuk") else pv["alt_cubuk"]["sol"] if g == "alt_cubuk_sol" else ax[g])
            J.append(dict(ad=g, tur="doner (q'ya bagli)", ebeveyn="sase" if g.startswith("alt_kol") else "orta", cocuk=g, eksen=[1, 0, 0], nokta=piv,
                          bag=f"q'nun 4. derece polinomu, uyum hatasi {self.coupling_err.get(g, 0):.1e} rad",
                          guven="dusuk" if g == "alt_cubuk_sol" else "orta" if g.startswith("ust_cubuk") else "yuksek",
                          kanit={"alt_cubuk_sol": "orta kuledeki ucu mile oturuyor (1.1 mm), kule ucu hicbir delige oturmuyor; paralelkenar varsayildi. Sol karsiligi CAD'de yok.",
                                 }.get(g, "mil/vida ekseni kol deliklerinden geciyor")))
        J.append(dict(ad="orta / ust_ref / tasiyici", tur="doner (q'ya bagli, gercekte oteleme)", ebeveyn="kol_ref", eksen=[1, 0, 0],
                      bag="orta ve tasiyici yere gore hep dik kalir (DR4B)", guven="yuksek"))
        for s, sign in (("sag", -1), ("sol", 1)):
            J.append(dict(ad="kiskac" if s == "sag" else "kiskac_sol", tur="doner", ebeveyn="tasiyici", cocuk=f"cene_{s}", eksen=[0, 0, sign],
                          nokta=ax[f"cene_{s}"], aralik=list(self.claw_range), bag=None if s == "sag" else "kiskac ile ayni (36T-36T ters yon)",
                          eyleyici=(f"PNOMATIK silindir VARSAYIMI (CAD'de yok): iki konumlu, acma {PNEU_OPEN} / kapama {PNEU_CLOSE} N.m sabit moment, "
                                    "valf gecikmesi 0.03 s, uctan uca ~0.15 s") if s == "sag" else "kiskac ile birlikte", guven="orta",
                          kanit="4.25 inc dikey miller tasiyici ve cene deliklerinden geciyor; 36T disliler 38.1 mm araliklarla esli"))
        return dict(kaynak="C:/Users/Dell/Downloads/Assembly 2.step (Onshape, HOOPS 2026.8, mm)",
                    uyari="STEP'te eklem/mate bilgisi yok: tum eklemler geometriden TAHMIN",
                    cerceve="robot: x sag, y ileri (kiskac), z yukari, metre; orijin teker merkezlerinin ortasi, z=0 zemin",
                    eklemler=[{("not" if k == "not_" else k): v for k, v in j.items()} for j in J],
                    kutle_kg=dict(cad=G["total_mass"], elektronik=sum(e["mass"] for e in ELECTRONICS) if self.electronics else 0,
                                  not_="hacim x yogunluk (Al 2.70, celik 7.85, disli 1.35); motor 0.155/0.110, teker 0.10-0.11 TAHMIN"))

