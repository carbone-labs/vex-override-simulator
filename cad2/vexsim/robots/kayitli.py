"""Kayıt penceresinden eklenen robotlar: robotlar/<kimlik>/robot.json + STL'ler. Şimdilik yalnız sürüş + gövde.

robot.json (metre, kg; çerçeve: x sağ, y ileri, z yukarı, orijin tekerlerin ortası, z = 0 zemin):
  ad, kaynak, kutle, com, atalet[6], kutular[{pos, quat, half}], tekerler[{pos, yan, cap, omni}],
  surus {motor, kartus, adet, motor_dis, teker_dis, sol_port[], sag_port[], imu_port}
"""
import json
import math
import os

from .base import DriveParams, Robot

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ROBOT_KLASORU = os.path.join(KOK, "robotlar")
KARTUS = {"100": "ratio36_1", "200": "ratio18_1", "600": "ratio6_1"}
# motor milinde durma momenti (N·m): 11W V5 100/200/600 rpm; 5.5W yalnız 200 rpm
MOMENT = {("11W", "100"): 2.10, ("11W", "200"): 1.05, ("11W", "600"): 0.35, ("5.5W", "200"): 0.50}
RENK = [".72 .76 .80 1", ".55 .62 .75 1"]
fmt = lambda v: " ".join(f"{float(x):.6g}" for x in v)


def liste():
    """{kimlik: ad} kayıtlı robotlar."""
    out = {}
    if os.path.isdir(ROBOT_KLASORU):
        for d in sorted(os.listdir(ROBOT_KLASORU)):
            try:
                out[d] = oku(d)["ad"]
            except (OSError, ValueError, KeyError):
                continue
    return out


def oku(kimlik):
    with open(os.path.join(ROBOT_KLASORU, kimlik, "robot.json"), encoding="utf8") as f:
        return json.load(f)


def surum(kimlik):
    """Robot değişince değişen değer (önbellekler için); yerleşik robotlarda 0."""
    try:
        return os.stat(os.path.join(ROBOT_KLASORU, kimlik, "robot.json")).st_mtime_ns
    except OSError:
        return 0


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
    return dict(motors=M, imu={int(s["imu_port"]): "Inertial"} if s.get("imu_port") else {}, three_wire={}, gear=oran(s))


class KayitliRobot(Robot):
    spawn_z = 0.003

    def __init__(self, kimlik):
        self.name, self.v = kimlik, oku(kimlik)
        self.klasor = os.path.join(ROBOT_KLASORU, kimlik)
        s = self.v["surus"]
        k = oran(s)
        self.drive = DriveParams(wheel_r=max(t["cap"] for t in self.v["tekerler"]) / 2, free_rpm=float(s["kartus"]) / k,
                                 stall_torque=MOMENT[(s["motor"], s["kartus"])] * k, motors_per_side=int(s["adet"]))
        self.wheels = [dict(pos=t["pos"][:2], side=t["yan"], omni=t["omni"], joint=f"teker{i}", sign=1)
                       for i, t in enumerate(self.v["tekerler"])]
        self.mechanisms = {}

    def xml(self):
        v = self.v
        yol = lambda n: os.path.join(self.klasor, n).replace(os.sep, "/")
        varlik = f'<mesh name="govde" file="{yol("govde.stl")}" inertia="shell"/>'
        geom = f'<geom type="mesh" mesh="govde" rgba="{RENK[0]}" contype="0" conaffinity="0" group="1" mass="0"/>'
        for i, b in enumerate(v["kutular"]):
            geom += (f'<geom name="kutu{i}" type="box" size="{fmt(b["half"])}" pos="{fmt(b["pos"])}" quat="{fmt(b["quat"])}" '
                     f'contype="1" conaffinity="6" friction=".3" mass="0" group="3" rgba=".9 .3 .3 .25"/>')
        r = self.drive.wheel_r
        for i, t in enumerate(v["tekerler"]):
            varlik += f'<mesh name="teker{i}" file="{yol(f"teker{i}.stl")}" inertia="shell"/>'
            p = [t["pos"][0], t["pos"][1], r]
            geom += (f'<body name="teker{i}" pos="{fmt(p)}"><joint name="teker{i}" type="hinge" axis="-1 0 0" limited="false" damping="0"/>'
                     f'<inertial pos="0 0 0" mass="0.05" diaginertia="3e-5 3e-5 3e-5"/>'
                     f'<geom type="mesh" mesh="teker{i}" rgba="{".15 .55 .25 1" if t["omni"] else ".45 .45 .48 1"}" contype="0" conaffinity="0" group="1" mass="0"/>'
                     f'<geom name="foot{i}" type="sphere" size="{r}" friction="0.001" condim="1" contype="1" conaffinity="4" '
                     f'priority="1" mass="0" group="3" rgba="0 0 0 .3"/></body>')
        m = max(.1, v["kutle"] - .05 * len(v["tekerler"]))
        return (f'<mujoco model="kayitli"><compiler angle="radian" autolimits="true"/><asset>{varlik}</asset><worldbody>'
                f'<body name="base" pos="0 0 0"><freejoint name="root"/><inertial pos="{fmt(v["com"])}" mass="{m:.5f}" fullinertia="{fmt(v["atalet"])}"/>'
                f'{geom}</body></worldbody></mujoco>')


def baslangic(kimlik, taraf):
    """Kılavuza uygun (SG1) başlangıç: arka yüz duvara 1 mm, toggle ile duvar küpaları arasındaki boşluğun ötesinde."""
    import mujoco
    import numpy as np
    from vexsim.game import WALL_FACE
    P = []
    for b in oku(kimlik)["kutular"]:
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
    return "\n".join(sat)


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
    return "\n".join(sat)


def olcu(v):
    """(iz, dingil) mm."""
    X = {y: [t["pos"][0] for t in v["tekerler"] if t["yan"] == y] for y in "LR"}
    Y = [t["pos"][1] for t in v["tekerler"]]
    return (sum(X["R"]) / len(X["R"]) - sum(X["L"]) / len(X["L"])) * 1000, (max(Y) - min(Y)) * 1000
