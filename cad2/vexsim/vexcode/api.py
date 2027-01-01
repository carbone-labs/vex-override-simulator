"""VEXcode V5 C++ API'sinin simülasyondaki karşılığı (otonomda kullanılan alt küme).

Her cihaz, robotun fiziksel kablolamasına (hardware.py) bağlanır. Kontrol döngüsü 10 ms (V5 motorlarıyla aynı);
fizik 2 ms adımla ilerler. Motorlar hız modunda çalışır (V5 motorunun iç hız denetleyicisi gibi); konum
komutları (spinFor, driveFor...) hızlanma sınırlı bir profille hedefe gider ve fren moduyla durur.
"""
import re
import math

import numpy as np

from .gps import Alici
from .sensorler import CIZGI_UZAK, Sensor, renk_adi
from .hardware import CART_RPM

TICK = 0.01

# ----------------------------------------------------------------------------- birimler / sabitler
forward, reverse = "forward", "reverse"
fwd, rev = forward, reverse
right, left = "right", "left"
percent, pct, rpm, dps, volt = "percent", "percent", "rpm", "dps", "volt"
degrees, deg, turns = "degrees", "degrees", "turns"
mm, inches, cm = "mm", "inches", "cm"
msec, seconds, sec = "msec", "seconds", "seconds"
brake, coast, hold = "brake", "coast", "hold"
ratio36_1, ratio18_1, ratio6_1 = "ratio36_1", "ratio18_1", "ratio6_1"
primary, partner = "primary", "partner"
xaxis, yaxis, zaxis, roll, pitch, yaw = "xaxis", "yaxis", "zaxis", "roll", "pitch", "yaw"
PORTS = {f"PORT{i}": i for i in range(1, 22)}


class VexError(Exception):
    pass


def _sgn(direction):
    if isinstance(direction, bool) or not isinstance(direction, str):
        raise VexError(f"yön bekleniyordu (forward/reverse/left/right), {direction!r} verildi")
    if direction in (forward, right):
        return 1.0
    if direction in (reverse, left):
        return -1.0
    raise VexError(f"yön anlaşılmadı: {direction}")


def _ms(t, units=msec):
    return t / 1000.0 if units == msec else float(t)


def _deg(v, units=degrees):
    return v * 360.0 if units == turns else float(v)


def _mm(v, units=mm):
    return {mm: 1.0, inches: 25.4, cm: 10.0}[units] * v


class Blocker:
    """Komut bitene dek programı bekleten nesne (yorumlayıcı her 10 ms'de done() sorar)."""

    def __init__(self, done, desc=""):
        self.done, self.desc = done, desc


# ----------------------------------------------------------------------------- bağlam
class Ctx:
    """Bir robotun beyni: cihazlar, saat, kayıt."""

    def __init__(self, match, idx, hw):
        self.match, self.idx, self.hw = match, idx, hw
        self.robot = match.robots[idx]
        self.devices, self.screen, self.warnings = [], [], []
        self.t0 = match.t
        self.enabled = True
        self._yaw_prev = self.robot.pose()[1]
        self.yaw_unwrapped = 0.0           # başlangıçtan bu yana saat yönü tersi (rad)
        self.gps = Alici(self, match.gps[idx]) if match.gps[idx] else None
        self.q0 = {k: float(match.data.qpos[v["q"]]) for k, v in self.robot.mech.items()}
        self.sensorler = {a["port"]: Sensor(self, a, n) for n, a in enumerate(match.sensor[idx])}

    def now(self):
        return self.match.t - self.t0

    def warn(self, text):
        if text not in self.warnings:
            self.warnings.append(text)
            self.match.log(f"r{self.idx} UYARI: {text}")

    def update(self, dt=TICK):
        """Her 10 ms: jiroskop takibi, motor denetleyicileri -> robot komutları."""
        yaw = self.robot.pose()[1]
        self.yaw_unwrapped += (yaw - self._yaw_prev + math.pi) % (2 * math.pi) - math.pi
        self._yaw_prev = yaw
        if self.gps:
            self.gps.guncelle()
        for s in self.sensorler.values():
            s.guncelle(dt)
        for dv in sorted(self.devices, key=lambda d: isinstance(d, Motor)):     # önce sürüş görevleri, sonra motorlar
            dv.control(dt)
        r = self.robot
        ort = lambda xs: float(sum(xs)) / len(xs)              # her tikte çok çağrılır: numpy'siz
        motors = [d for d in self.devices if isinstance(d, Motor) and d.hwp]
        if self.idx in self.match.rulo:
            v = [d.phys_out for d in self.devices if isinstance(d, Motor) and d.rulo]
            self.match.rulo[self.idx] = ort(v) if v and self.enabled else 0.0
        cmd = {}
        for s in ("L", "R"):
            ms = [m for m in motors if m.hwp["kind"] == "drive" and m.hwp["side"] == s]
            cmd[s] = min(1.0, max(-1.0, ort([m.phys_out * m.hwp["sign"] for m in ms]))) if ms and self.enabled else 0.0
            if ms and all(m.mode == "stop" and m.stopping == coast for m in ms) or not self.enabled:
                r.coast.add(s)
            else:
                r.coast.discard(s)
        r.cmd["left"], r.cmd["right"] = cmd["L"], cmd["R"]
        for k, v in r.mech.items():
            if v.get("kind") == "pnomatik":
                continue
            ms = [m for m in motors if m.hwp["kind"] == "mech" and m.hwp["mech"] == k]
            if not ms or not self.enabled:
                continue
            f = ort([m.phys_out * m.hwp["sign"] for m in ms])
            lo, hi = v["range"]
            pos = [m for m in ms if m.mode == "pos"]
            if pos:                                   # konum komutu: servo hedefi motor hedefini geçmez
                tq, step = float(np.mean([m.mech_target() for m in pos])), abs(f) * v["speed"] * dt
                r.goal[k] = float(np.clip(r.goal[k] + np.clip(tq - r.goal[k], -step, step), lo, hi))
            else:
                r.goal[k] = float(np.clip(r.goal[k] + f * v["speed"] * dt, lo, hi))

    def disable(self):
        """Otonom bitti: VEX tüm motorları bırakır (boşta), pnömatik olduğu gibi kalır."""
        self.enabled = False
        r = self.robot
        r.cmd["left"] = r.cmd["right"] = 0.0
        r.coast.update(("L", "R"))
        for k, v in r.mech.items():
            if v.get("kind") != "pnomatik":
                r.goal[k] = float(self.match.data.qpos[v["q"]])


# ----------------------------------------------------------------------------- motor
class Motor:
    def __init__(self, ctx, port, *args):
        self.ctx, self.port = ctx, port
        cart, rev_ = ratio18_1, False
        for a in args:
            if isinstance(a, bool):
                rev_ = a
            elif isinstance(a, str) and a.startswith("ratio"):
                cart = a
        self.eff = -1.0 if rev_ else 1.0
        self.hwp = ctx.hw["motors"].get(port)
        if self.hwp is None:
            ctx.warn(f"PORT{port}: bu portta motor yok (kodda tanımlı)")
        elif self.hwp["cart"] != cart:
            ctx.warn(f"PORT{port}: kodda {cart}, robotta {self.hwp['cart']} kartuş")
        self.rulo = bool(self.hwp and self.hwp["kind"] == "rulo")      # arka rulo: konumu izlenmez, komutu maça iletilir
        if self.hwp and self.hwp["kind"] in ("none", "rulo"):
            self.hwp = None
        self.max_dps = CART_RPM[self.hwp["cart"] if self.hwp else cart] * 6.0
        self.vel_pct, self.stopping = 50.0, coast
        self.mode, self.out, self.phys_out = "stop", 0.0, 0.0
        self.target, self.hold_at, self.offset = 0.0, None, 0.0
        self.timeout, self.t_start = None, 0.0
        self.offset = self._raw()
        ctx.devices.append(self)

    # --- fiziksel okuma
    def _raw(self):
        """Motor milinin fiziksel açısı (derece, motorun kendi ileri yönünde)."""
        h, r = self.hwp, self.ctx.robot
        if h is None:
            return 0.0
        if h["kind"] == "drive":
            return math.degrees(r.enc[h["side"]]) * self.ctx.hw["gear"] * h["sign"]
        q = float(self.ctx.match.data.qpos[r.mech[h["mech"]]["q"]]) - self.ctx.q0[h["mech"]]
        return q / h["per_deg"] * h["sign"]

    def _raw_dps(self):
        h, r = self.hwp, self.ctx.robot
        if h is None:
            return 0.0
        if h["kind"] == "drive":
            return math.degrees(r.side_v[h["side"]] / r.drive.wheel_r) * self.ctx.hw["gear"] * h["sign"]
        mj = r.mech[h["mech"]]
        jid = r.m.jnt_dofadr[r.m.joint(r.p + mj["joint"]).id]
        return float(self.ctx.match.data.qvel[jid]) / h["per_deg"] * h["sign"]

    def _accel(self):
        h = self.hwp
        if h and h["kind"] == "drive":                     # ~2.5 m/s² teker ivmesine karşılık
            return math.degrees(2.5 / self.ctx.robot.drive.wheel_r) * self.ctx.hw["gear"]
        return self.max_dps * 8

    def mech_target(self):
        h = self.hwp
        return self.ctx.q0[h["mech"]] + (self.target * self.eff + self.offset) * h["per_deg"] * h["sign"]

    # --- API
    def position(self, units=degrees):
        p = (self._raw() - self.offset) * self.eff
        return p / 360.0 if units == turns else p

    def velocity(self, units=percent):
        v = self._raw_dps() * self.eff
        return {percent: v / self.max_dps * 100, rpm: v / 6.0, dps: v}[units]

    def setPosition(self, value, units=degrees):
        self.offset = self._raw() - _deg(value, units) * self.eff

    def resetPosition(self):
        self.setPosition(0)

    def setVelocity(self, value, units=percent):
        self.vel_pct = self._pct(value, units)

    def setStopping(self, mode):
        self.stopping = mode

    def setBrake(self, mode):
        self.stopping = mode

    def setTimeout(self, t, units=msec):
        self.timeout = _ms(t, units)

    def setMaxTorque(self, value, units=percent):
        self.ctx.warn("setMaxTorque simülasyonda yok sayılıyor")

    def setReversed(self, value):
        self.eff = -1.0 if value else 1.0

    def _pct(self, v, units):
        if units == percent:
            return v
        if units == rpm:
            return v * 6.0 / self.max_dps * 100
        if units == volt:
            return v / 12.0 * 100
        if units == dps:
            return v / self.max_dps * 100
        raise VexError(f"hız birimi anlaşılmadı: {units}")

    # ölçümler (yaklaşık: simülasyonda akım/sıcaklık modeli yok)
    def temperature(self, units="celsius"):
        return 30.0

    def current(self, units="amp"):
        return abs(self.phys_out) * 2.5

    def voltage(self, units=volt):
        return self.phys_out * 12.0

    def torque(self, units="Nm"):
        return 0.0

    def power(self, units="watt"):
        return 0.0

    def efficiency(self, units=percent):
        return 0.0

    def installed(self):
        return self.hwp is not None

    def _vel_args(self, rest):
        vel, wait_ = self.vel_pct, True
        rest = list(rest)
        if rest and isinstance(rest[-1], bool):
            wait_ = rest.pop()
        if len(rest) >= 2:
            vel = self._pct(rest[0], rest[1])
        elif len(rest) == 1:
            vel = rest[0]
        return vel, wait_

    def spin(self, direction, *rest):
        vel, _ = self._vel_args(rest) if rest else (self.vel_pct, True)
        self.mode, self.out = "vel", _sgn(direction) * vel / 100.0
        return None

    def spinFor(self, direction, amount=None, units=degrees, *rest):
        if not isinstance(direction, str):              # spinFor(90, degrees, ...) yönsüz yazım
            direction, amount, units, rest = forward, direction, amount if amount is not None else degrees, ((units,) + rest if units != degrees or rest else ())
            if amount < 0:
                direction, amount = reverse, -amount
        if units in (msec, seconds):
            self.spin(direction, *rest[:2])
            end = self.ctx.now() + _ms(amount, units)
            b = Blocker(lambda: self.ctx.now() >= end - 1e-9, "spinFor (süre)")
            return b if (not rest or rest[-1] is not False) else None
        vel, wait_ = self._vel_args(rest)
        return self._goto(self.position() + _sgn(direction) * _deg(amount, units), vel, wait_)

    def spinToPosition(self, value, units=degrees, *rest):
        vel, wait_ = self._vel_args(rest)
        return self._goto(_deg(value, units), vel, wait_)

    def _goto(self, target, vel, wait_):
        self.mode, self.target, self.goto_vel, self.still = "pos", target, abs(vel), 0.0
        self.t_start = self.ctx.now()
        b = Blocker(self.isDone, f"hedef {target:.0f}°")
        return b if wait_ else None

    def stop(self, mode=None):
        self.mode, self.out = "stop", 0.0
        if mode:
            self.stopping = mode
        self.hold_at = self.position()

    def isDone(self):
        return self.mode != "pos"

    def isSpinning(self):
        return self.mode != "stop"

    def control(self, dt):
        if self.mode == "pos":
            err = self.target - self.position()
            vmax = self.goto_vel / 100.0 * self.max_dps
            v = math.copysign(min(vmax, math.sqrt(2 * self._accel() * abs(err)), 8 * abs(err) + 20), err)
            self.out = v / self.max_dps
            timed_out = self.timeout and self.ctx.now() - self.t_start > self.timeout
            # mekanizma: servo hedefi motor hedefine ulaştı ve mekanizma durduysa motor "bitti" sayar
            # (gerçek motorun integral terimi ağırlık sarkmasını kapatır; servo modelinde kalan birkaç derece)
            settled = False
            if self.hwp and self.hwp["kind"] == "mech":
                k = self.hwp["mech"]
                at_goal = abs(self.ctx.robot.goal[k] - self.mech_target()) < 1e-6 or self.ctx.robot.goal[k] in self.ctx.robot.mech[k]["range"]
                self.still = self.still + dt if at_goal and abs(self.velocity(dps)) < 20 else 0.0
                settled = self.still >= .1
            if abs(err) < 4 or timed_out or settled:
                self.stop()
        if self.mode == "stop":
            if self.stopping == hold and self.hold_at is not None:
                self.out = float(np.clip((self.hold_at - self.position()) * .02, -1, 1))
            else:
                self.out = 0.0
        self.phys_out = float(np.clip(self.out, -1, 1)) * self.eff


class MotorGroup:
    def __init__(self, ctx, *motors):
        self.ctx, self.motors = ctx, list(motors)

    def __getattr__(self, name):
        first = self.motors[0]
        if name in ("position", "velocity", "isDone", "isSpinning"):
            if name == "isDone":
                return lambda: all(m.isDone() for m in self.motors)
            if name == "isSpinning":
                return lambda: any(m.isSpinning() for m in self.motors)
            return getattr(first, name)

        def call(*a):
            res = [getattr(m, name)(*a) for m in self.motors]
            bl = [r for r in res if isinstance(r, Blocker)]
            if bl:
                return Blocker(lambda: all(b.done() for b in bl), bl[0].desc)
            return None
        return call


# ----------------------------------------------------------------------------- jiroskop
class Inertial:
    def __init__(self, ctx, port):
        self.ctx, self.port = ctx, port
        if port not in ctx.hw["imu"]:
            ctx.warn(f"PORT{port}: bu portta inertial sensör yok")
        self.h_off = 0.0
        self.r_off = 0.0

    def _cw(self):
        a, j = -math.degrees(self.ctx.yaw_unwrapped), self.ctx.robot.jiro
        return a if j is None else a * (1 + j[0]) + j[1] * self.ctx.now()

    def heading(self, units=degrees):
        return (self._cw() + self.h_off) % 360.0

    def rotation(self, units=degrees):
        return self._cw() + self.r_off

    def setHeading(self, value, units=degrees):
        self.h_off = value - self._cw()

    def setRotation(self, value, units=degrees):
        self.r_off = value - self._cw()

    def resetHeading(self):
        self.setHeading(0)

    def resetRotation(self):
        self.setRotation(0)

    def calibrate(self):
        return None

    def startCalibration(self):
        return None

    def isCalibrating(self):
        return False

    def installed(self):
        return self.port in self.ctx.hw["imu"]


# ----------------------------------------------------------------------------- GPS
class Gps:
    """gps(port, açı = 0, yön = right) ya da gps(port, ox, oy, birim = mm, açı = 0, yön = right). Smartdrive'a jiroskop olarak da verilebilir."""

    def __init__(self, ctx, port, *args):
        self.ctx, self.port = ctx, port
        g = ctx.gps
        self.g = g if g and g.a["port"] == port else None
        if self.g is None:
            ctx.warn(f"PORT{port}: bu portta GPS sensörü yok" + ("" if g else " (projede bu robotun GPS'i kapalı)"))
        self.yon = -1.0 if left in args else 1.0
        birim = next((a for a in args if a in (mm, inches, cm)), mm)
        s = [float(a) for a in args if not isinstance(a, str)]
        self.ox, self.oy = (_mm(s[0], birim), _mm(s[1], birim)) if len(s) >= 2 else (0.0, 0.0)
        self.aci = s[2] if len(s) >= 3 else s[0] if len(s) == 1 else 0.0
        self.h_off = self.r_off = 0.0
        self._son, self._acik = None, 0.0

    def _cw(self):
        """Robotun sahadaki yönü, kesintisiz (360'ı geçince sıfırlanmaz)."""
        if self.g is None:
            return 0.0
        a = self.g.cw - self.aci
        if self._son is None:
            self._acik = a % 360.0
        else:
            self._acik += math.remainder(a - self._son, 360.0)
        self._son = a
        return self._acik

    def _konum(self):
        if self.g is None:
            return 0.0, 0.0
        a = math.radians(self.g.cw - self.aci)                      # referans noktası = sensör - (sağa ox, ileri oy)
        return (self.g.konum[0] - self.ox * math.cos(a) - self.oy * math.sin(a), self.g.konum[1] + self.ox * math.sin(a) - self.oy * math.cos(a))

    def xPosition(self, units=mm):
        return self._konum()[0] / _mm(1.0, units)

    def yPosition(self, units=mm):
        return self._konum()[1] / _mm(1.0, units)

    def heading(self, units=degrees):
        return (self.yon * self._cw() + self.h_off) % 360.0 / _deg(1.0, units)

    def rotation(self, units=degrees):
        return (self.yon * self._cw() + self.r_off) / _deg(1.0, units)

    def setHeading(self, value, units=degrees):
        self.h_off = _deg(value, units) - self.yon * self._cw()

    def setRotation(self, value, units=degrees):
        self.r_off = _deg(value, units) - self.yon * self._cw()

    def quality(self):
        return self.g.kalite if self.g else 0

    def orientation(self, axis, units=degrees):
        if axis == "yaw":
            return math.remainder(self.yon * self._cw(), 360.0) / _deg(1.0, units)
        return 0.0                                                  # yere paralel takılı sensör

    def gyroRate(self, axis, units=dps):
        if axis != "zaxis" or self.g is None:
            return 0.0
        r = self.ctx.robot
        w = -self.yon * math.degrees(float(self.ctx.match.data.qvel[r.vadr + 5]))
        return w / 6.0 if units == rpm else w

    def setOrigin(self, x=None, y=None, units=mm):
        if x is None or y is None:
            raise VexError("setOrigin() değersiz kullanılamaz: sensörün robottaki yerini verin, setOrigin(x, y, mm)")
        self.ox, self.oy = _mm(x, units), _mm(y, units)

    def setLocation(self, x, y, *rest):
        birim = next((a for a in rest if a in (mm, inches, cm)), mm)
        tur = turns in rest
        s = [float(a) for a in rest if not isinstance(a, str)]
        cw = (_deg(s[0], turns) if tur else s[0]) if s else 0.0
        a = math.radians(cw)
        x, y = _mm(x, birim), _mm(y, birim)
        if self.g and self.g.kalite < 100:
            self.g.yerlestir((x + self.ox * math.cos(a) + self.oy * math.sin(a), y - self.ox * math.sin(a) + self.oy * math.cos(a)), cw + self.aci)
            self._son = None

    def calibrate(self):
        return None

    startCalibration = calibrate

    def isCalibrating(self):
        return False

    def installed(self):
        return self.g is not None


# ----------------------------------------------------------------------------- sürüş (smartdrive)
class SmartDrive:
    def __init__(self, ctx, lg, rg, gyro=None, wheel_travel=319.19, track=320, base=40, units=mm, ratio=1.0):
        self.ctx, self.L, self.R, self.gyro = ctx, lg, rg, gyro
        self.travel, self.track, self.ratio = _mm(wheel_travel, units), _mm(track, units), float(ratio)
        self.drive_vel, self.turn_vel = 50.0, 50.0
        self.stopping, self.timeout = brake, None
        self.turn_thr, self.turn_k = 1.0, 1.0
        self.task = None
        self.rot0 = 0.0
        ctx.devices.append(self)
        if abs(ctx.hw["gear"] - self.ratio) > .02:
            ctx.warn(f"smartdrive dişli oranı kodda {self.ratio:.3f}, robotta {ctx.hw['gear']:.3f}")

    def _groups(self):
        return (self.L, self.R)

    def setDriveVelocity(self, v, units=percent):
        self.drive_vel = v

    def setTurnVelocity(self, v, units=percent):
        self.turn_vel = v

    def setStopping(self, mode):
        self.stopping = mode
        for g in self._groups():
            g.setStopping(mode)

    def setTimeout(self, t, units=msec):
        self.timeout = _ms(t, units)

    def setTurnThreshold(self, t):
        self.turn_thr = t

    def setTurnConstant(self, k):
        self.turn_k = k

    def setHeading(self, v, units=degrees):
        if self.gyro is None:
            self.rot0 += _deg(v, units) - self.heading()
            return
        self.gyro.setHeading(v, units)

    def setRotation(self, v, units=degrees):
        if self.gyro is None:
            self.rot0 += _deg(v, units) - self.rotation()
            return
        self.gyro.setRotation(v, units)

    def heading(self, units=degrees):
        if self.gyro is None:
            return self.rotation() % 360.0
        return self.gyro.heading(units)

    def rotation(self, units=degrees):
        if self.gyro is None:                           # jiroskopsuz drivetrain: tekerlerden (kayma hesaba katılmaz)
            dl = sum(m.position() for m in self.L.motors) / len(self.L.motors)
            dr = sum(m.position() for m in self.R.motors) / len(self.R.motors)
            return (dl - dr) / 360.0 * self.travel / self.ratio / self.track * 180.0 / math.pi + self.rot0
        return self.gyro.rotation(units)

    def velocity(self, units=percent):
        return (self.L.velocity(units) + self.R.velocity(units)) / 2

    def _vel(self, rest, default):
        rest = list(rest)
        wait_ = rest.pop() if rest and isinstance(rest[-1], bool) else True
        vel = rest[0] if rest else default
        return vel, wait_

    def drive(self, direction, *rest):
        vel, _ = self._vel(rest, self.drive_vel)
        self.task = None
        for g in self._groups():
            g.spin(direction, vel, percent)

    def turn(self, direction, *rest):
        vel, _ = self._vel(rest, self.turn_vel)
        self.task = None
        s = _sgn(direction)
        self.L.spin(forward, s * vel, percent)
        self.R.spin(forward, -s * vel, percent)

    def stop(self, mode=None):
        self.task = None
        for g in self._groups():
            g.stop(mode or self.stopping)

    def driveFor(self, direction, dist=None, units=mm, *rest):
        if not isinstance(direction, str):              # driveFor(300, mm, ...) yönsüz yazım
            rest = ((units,) + rest) if (units != mm or rest) else ()
            direction, dist, units = forward, direction, dist if dist is not None else mm
            if dist < 0:
                direction, dist = reverse, -dist
        vel, wait_ = self._vel(rest, self.drive_vel)
        d = _sgn(direction) * _mm(dist, units) / self.travel * 360.0 * self.ratio
        t0 = self.ctx.now()
        for g in self._groups():
            g.setStopping(self.stopping)
            for m in g.motors:
                m.timeout = None
                m._goto(m.position() + d, vel, False)
        self.task = ("drive", t0)
        b = Blocker(self.isDone, f"driveFor {_mm(dist, units):.0f} mm")
        return b if wait_ else None

    def turnFor(self, direction, angle=None, units=degrees, *rest):
        if not isinstance(direction, str):              # turnFor(90, degrees, ...) yönsüz yazım
            rest = ((units,) + rest) if (units != degrees or rest) else ()
            direction, angle, units = right, direction, angle if angle is not None else degrees
        return self.turnToRotation(self.rotation() + _sgn(direction) * _deg(angle, units), degrees, *rest)

    def turnToHeading(self, angle, units=degrees, *rest):
        err = (_deg(angle, units) - self.heading() + 180) % 360 - 180
        return self.turnToRotation(self.rotation() + err, degrees, *rest)

    def turnToRotation(self, angle, units=degrees, *rest):
        vel, wait_ = self._vel(rest, self.turn_vel)
        self.task = ("turn", self.ctx.now(), _deg(angle, units), vel)
        b = Blocker(self.isDone, f"dönüş -> {_deg(angle, units):.0f}°")
        return b if wait_ else None

    def isDone(self):
        return self.task is None

    def isMoving(self):
        return self.task is not None or any(g.isSpinning() for g in self._groups())

    def control(self, dt):
        if not self.task:
            return
        kind, t0 = self.task[:2]
        timed_out = self.timeout and self.ctx.now() - t0 > self.timeout
        if kind == "drive":
            if timed_out:
                self.stop()
            elif all(g.isDone() for g in self._groups()):
                self.task = None
            return
        target, vel = self.task[2:]
        err = target - self.rotation()
        if abs(err) < self.turn_thr or timed_out:
            self.stop()
            return
        u = math.copysign(min(vel, max(2.0, self.turn_k * abs(err))), err)
        self.L.spin(forward, u, percent)
        self.R.spin(forward, -u, percent)


# ----------------------------------------------------------------------------- 3 telli port
class DigitalOut:
    def __init__(self, ctx, port):
        self.ctx, self.port, self.v = ctx, port, False
        self.hwp = ctx.hw["three_wire"].get(port)
        if self.hwp is None:
            ctx.warn(f"3 telli {port}: bu portta piston yok")
        self.set(False)

    def set(self, value):
        self.v = bool(value)
        h = self.hwp
        if h is None or not self.ctx.enabled:
            return None
        is_open = self.v == h["open_when"]
        if h["kind"] == "pneu":
            r = self.ctx.robot
            lo, hi = r.mech[h["mech"]]["range"]
            r.goal[h["mech"]] = hi if is_open else lo
            self.ctx.match.claw_command(self.ctx.idx, is_open)      # kavrama / bırakma kuralları (maç katmanı)
        elif h["kind"] == "pinclaw":
            self.ctx.match.claw_command(self.ctx.idx, is_open)
        return None

    def value(self):
        return int(self.v)

    def control(self, dt):
        pass


class Pneumatics(DigitalOut):
    def open(self):
        return self.set(True)

    def close(self):
        return self.set(False)


# ----------------------------------------------------------------------------- isteğe bağlı sensörler (projede tanımlanır)
class _Bos:
    """V5 sensörü. Projede bu portta tanımlıysa (sensorler.py) gerçekten ölçer; değilse kod yine derlenir ve çalışır, sensör hep aynı
    değeri okur ve olay listesine bir uyarı yazılır."""
    AD, DEGER, TUR = "sensör", "0", None

    def __init__(self, ctx, port, *a):
        self.ctx = ctx
        s = ctx.sensorler.get(port)
        self.s = s if s and s.a["tur"] == self.TUR else None
        if self.s is None:
            ctx.warn((f"PORT{port}" if isinstance(port, int) else f"3 telli {port}") + f": simülasyondaki robotta {self.AD} yok, hep {self.DEGER} okunur")

    def installed(self):
        return self.s is not None

    def _yok(self, *a, **k):
        return None

    def _sifir(self, *a, **k):
        return 0.0

    def _olay(self, *a, **k):
        if self.s:
            self.ctx.warn(f"{self.AD}: olaya fonksiyon bağlama simülasyonda çalışmaz; değeri döngüde okuyun")


class Rotation(_Bos):
    AD, TUR = "dönüş sensörü (rotation)", "donus"

    def __init__(self, ctx, port, *a):
        super().__init__(ctx, port)
        self.yon = -1.0 if True in a else 1.0
        self.konum = 0.0                            # setPosition kayması (derece)

    def _d(self):
        return self.yon * self.s.derece() if self.s else 0.0

    def position(self, units=degrees):
        d = self._d() + self.konum
        return d / 360.0 if units == turns else d

    def angle(self, units=degrees):
        d = (self._d() + self.konum) % 360.0
        return d / 360.0 if units == turns else d

    def setPosition(self, value, units=degrees):
        self.konum = _deg(value, units) - self._d()

    def resetPosition(self):
        self.setPosition(0.0)

    def velocity(self, units=rpm):
        d = self.yon * self.s.dps() if self.s else 0.0
        return d if units == dps else d / 6.0

    def setReversed(self, ters=True):
        self.yon = -1.0 if ters else 1.0

    datarate = _Bos._yok
    changed = _Bos._olay


class Encoder(Rotation):
    AD = "optik enkoder"
    setRotation = Rotation.setPosition
    resetRotation = clear = Rotation.resetPosition

    def rotation(self, units=degrees):
        return self.position(units)

    def value(self):
        return self.position()


class Distance(_Bos):
    AD, DEGER, TUR = "mesafe sensörü", "9999 mm (cisim yok)", "mesafe"

    def _mm(self):
        return self.s.mesafe() if self.s else None

    def objectDistance(self, units=mm):
        d = self._mm()
        return (9999.0 if d is None else float(round(d))) / _mm(1, units)

    distance = objectDistance

    def isObjectDetected(self):
        return self._mm() is not None

    def objectVelocity(self, *a):
        self._mm()
        return float(self.s.hiz or 0.0) if self.s else 0.0

    def objectSize(self):
        if self.s:
            self.ctx.warn("mesafe sensörü: cismin boyu (objectSize) simülasyonda ölçülmez, hep 0")
        return 0.0

    objectRawSize = objectSize
    changed = _Bos._olay


class Optical(_Bos):
    AD, TUR = "renk sensörü (optical)", "renk"

    def _r(self):
        return self.s.renk() if self.s else None

    def hue(self):
        r = self._r()
        return float(r[0]) if r else 0.0

    def brightness(self, raw=False):
        r = self._r()
        return float(r[2]) if r else 0.0

    def isNearObject(self):
        return self._r() is not None

    def color(self):
        return renk_adi(self._r())

    setLight = setLightPower = integrationTime = gestureEnable = gestureDisable = _Bos._yok
    objectDetected = objectLost = _Bos._olay


class Limit(_Bos):
    AD, DEGER, TUR = "basma düğmesi (limit / bumper)", "basılı değil", "dugme"

    def pressing(self):
        return self.s.basili() if self.s else False

    def value(self):
        return int(self.pressing())

    pressed = released = _Bos._olay


class Potentiometer(_Bos):
    AD = "potansiyometre"
    angle = value = _Bos._sifir


class Line(_Bos):
    AD, TUR = "çizgi sensörü", "cizgi"

    def reflectivity(self, units=percent):
        r = self.s.renk(CIZGI_UZAK) if self.s else None
        return float(r[2]) if r else 0.0

    def value(self, units=percent):
        """Yansıma (%); beyaz çizgide yüksek, karoda düşük."""
        return self.reflectivity(units)


class Mutex:
    """Görevler sırayla çalıştığı için kilit yalnız sahiplik tutar."""

    def __init__(self, ctx):
        self.kilitli = False

    def lock(self):
        alindi = []

        def al():
            if not alindi and not self.kilitli:
                self.kilitli = True
                alindi.append(1)
            return bool(alindi)
        return Blocker(al, "mutex bekleniyor")

    def try_lock(self):
        serbest, self.kilitli = not self.kilitli, True
        return serbest

    def unlock(self):
        self.kilitli = False


RENKLER = ("black", "white", "red", "green", "blue", "yellow", "orange", "purple", "cyan", "transparent")
YAZI_TIPLERI = ("mono12", "mono15", "mono20", "mono30", "mono40", "mono60", "prop20", "prop30", "prop40", "prop60", "monoXS", "monoS", "monoM", "monoL", "monoXL",
                "monoXXL", "propS", "propM", "propL", "propXL", "propXXL")


# ----------------------------------------------------------------------------- beyin, saat, ekran
class _Ports:
    def __getattr__(self, n):
        if n in "ABCDEFGH" and len(n) == 1:
            return n
        raise AttributeError(n)


class _Screen:
    def __init__(self, ctx):
        self.ctx = ctx

    def print(self, fmt_, *args):
        f = re.sub(r"%([-+ #0]*\d*(?:\.\d+)?)(?:hh|h|ll|l|z|j|t|L)?([diouxXeEfgGcs%])", r"%\1\2", str(fmt_)) if isinstance(fmt_, str) else fmt_
        try:
            text = f % args if args else str(fmt_)
        except Exception:
            text = " ".join(map(str, (fmt_,) + args))
        self.ctx.screen.append(text)

    def printAt(self, x, y, *args):
        if args and isinstance(args[0], bool):          # printAt(x, y, opak, fmt, ...)
            args = args[1:]
        if args:
            self.print(*args)

    def newLine(self):
        pass

    def _yok(self, *a, **k):
        return None

    setFont = setPenColor = setFillColor = setPenWidth = drawRectangle = drawCircle = drawLine = drawPixel = render = setOrigin = \
        drawImageFromFile = setClipRegion = pressed = released = _yok

    def pressing(self):
        return False

    def xPosition(self):
        return 0

    yPosition = xPosition

    def row(self):
        return len(self.ctx.screen)

    def column(self):
        return 1

    nextRow = newLine

    def clearScreen(self, *a):
        self.ctx.screen.clear()

    def setCursor(self, *a):
        pass

    def clearLine(self, *a):
        pass


class _Timer:
    def __init__(self, ctx):
        self.ctx, self.t0 = ctx, 0.0

    def time(self, units=msec):
        t = self.ctx.now() - self.t0
        return t * 1000 if units == msec else t

    def clear(self):
        self.t0 = self.ctx.now()

    def reset(self):
        self.clear()

    def value(self):
        return self.ctx.now() - self.t0

    def system(self):
        return self.ctx.now() * 1000

    def __call__(self, units=msec):
        return self.time(units)


class Brain:
    def __init__(self, ctx):
        self.ThreeWirePort = _Ports()
        self.Screen = _Screen(ctx)
        self.Timer = _Timer(ctx)
        self.timer = self.Timer.time


class _Stub:
    """Otonomda etkisi olmayan nesneler (competition, controller)."""

    def __init__(self, *a):
        pass

    def __getattr__(self, n):
        return lambda *a, **k: None


def namespace(ctx):
    """C++ kodunun gördüğü adlar."""
    ns = {k: v for k, v in globals().items() if isinstance(v, str) and not k.startswith("_")}
    ns.update({k: k for k in RENKLER + YAZI_TIPLERI})
    ns.update(PORTS)
    ns.update(
        motor=lambda port, *a: Motor(ctx, port, *a),
        motor_group=lambda *m: MotorGroup(ctx, *m),
        inertial=lambda port, *a: Inertial(ctx, port),
        gps=lambda port, *a: Gps(ctx, port, *a),
        smartdrive=lambda *a: SmartDrive(ctx, *a),
        digital_out=lambda port: DigitalOut(ctx, port),
        pneumatics=lambda port: Pneumatics(ctx, port),
        **{ad: (lambda c: lambda port=None, *a: c(ctx, port, *a))(c) for ad, c in dict(rotation=Rotation, distance=Distance, optical=Optical, limit=Limit, bumper=Limit, encoder=Encoder,
                                                                               potV2=Potentiometer, pot=Potentiometer, line=Line).items()},
        mutex=lambda: Mutex(ctx),
        brain=lambda: Brain(ctx), competition=_Stub, controller=_Stub,
        wait=lambda t, units=msec: Blocker((lambda end: lambda: ctx.now() >= end - 1e-9)(ctx.now() + _ms(t, units)), f"wait {t} {units}"),
        vexcodeInit=lambda: None, printf=lambda *a: ctx.screen.append(str(a[0]) if a else ""),
        fabs=abs, sqrt=math.sqrt, sin=math.sin, cos=math.cos, atan2=math.atan2, M_PI=math.pi,
    )
    return ns
