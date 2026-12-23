"""Robot tabanı: her robot kendi MJCF'ini üretir, Arena onu önekle sahaya takar.

Sözleşme (yeni robot eklemek için):
  xml()        -> tek robotluk MJCF; kök gövde adı "base", serbest eklem adı "root", z=0 zemin.
                  Varsayılan sınıf kullanma (attach sırasında kaybolabilir); çarpışan geom'lara contype="1" conaffinity="6",
                  görsel geom'lara contype="0" conaffinity="0" yaz. Teker temas küreleri "foot<i>" adını taşır.
  wheels       -> [dict(pos=(x, y), side="L"/"R", omni=bool, joint=None|"görsel teker eklemi", sign=+1/-1)]
  drive        -> DriveParams
  mechanisms   -> {ad: dict(actuator=..., joint=..., range=(lo, hi), speed=rad/s veya m/s)}
                  kind="pnomatik": iki konumlu silindir; eyleyici motor tipi (ctrl -1 kapat / +1 aç), "shots" valf değişim sayısı
Robot çerçevesi: x sağ, y ileri, z yukarı, metre.
"""
import math
from dataclasses import dataclass, field

import mujoco
import numpy as np


@dataclass
class DriveParams:
    wheel_r: float = 0.034925
    free_rpm: float = 200.0         # tekerde boşta devir
    stall_torque: float = 1.05      # N·m, tek motorun teker milindeki durma momenti (dişli dahil)
    motors_per_side: int = 2
    side_force_max: float = 1e9     # N; taraf başına üst sınır (AXON Studio uyumu için)
    mu: float = 0.7                 # lastik-zemin sürtünmesi (karo köpük, VARSAYIM)
    mu_omni_side: float = 0.05      # omni makaralarının yanal direnci
    lateral_center: bool = False    # True: yanal tutuş gövde merkezinde (pkg/AXON modeli)
    k_slip: float = 400.0           # N/(m/s), kayma -> kuvvet eğimi


class Robot:
    name = "robot"
    wheels: list = []
    drive = DriveParams()
    mechanisms: dict = {}
    spawn_z = 0.0                   # kök gövdenin zeminden yüksekliği (xml'deki base pos z)

    def xml(self) -> str:
        raise NotImplementedError

    # ------------------------------------------------------------ çalışma zamanı
    def bind(self, model, data, prefix):
        self.m, self.d, self.p = model, data, prefix
        self.body = model.body(prefix + "base").id
        j = model.joint(prefix + "root")
        self.qadr, self.vadr = model.jnt_qposadr[j.id], model.jnt_dofadr[j.id]
        self.foot = [model.geom(f"{prefix}foot{i}").id for i in range(len(self.wheels))]
        self.wjoint = [model.jnt_dofadr[model.joint(prefix + w["joint"]).id] if w.get("joint") else None for w in self.wheels]
        self.mech = {}
        for k, v in self.mechanisms.items():
            jid = model.joint(prefix + v["joint"]).id
            self.mech[k] = dict(v, act=model.actuator(prefix + v["actuator"]).id, q=model.jnt_qposadr[jid])
        self.target = {k: float(data.qpos[v["q"]]) for k, v in self.mech.items()}
        self.goal = dict(self.target)
        self.mass = float(model.body_subtreemass[self.body])
        self.cmd = dict(left=0.0, right=0.0)
        self.coast = set()                     # bu taraflarda motor boşta (sıfır akım); yoksa komut 0 = fren
        self.enc = dict(L=0.0, R=0.0)          # taraf teker açısı (rad), zemin hızından tümlenir (enkoder)
        self.side_v = dict(L=0.0, R=0.0)

    def place(self, x, y, yaw):
        """yaw: robotun ileri yönünün +x saha ekseniyle açısı (radyan)."""
        a = yaw - math.pi / 2                  # robot +y'si ileri
        self.d.qpos[self.qadr:self.qadr + 7] = [x, y, self.spawn_z, math.cos(a / 2), 0, 0, math.sin(a / 2)]
        self.d.qvel[self.vadr:self.vadr + 6] = 0

    def pose(self):
        q = self.d.qpos[self.qadr:self.qadr + 7]
        yaw = math.atan2(2 * (q[3] * q[6] + q[4] * q[5]), 1 - 2 * (q[5] ** 2 + q[6] ** 2)) + math.pi / 2
        return q[:3].copy(), math.atan2(math.sin(yaw), math.cos(yaw))

    def up(self):
        return float(self.d.xmat[self.body][8])

    def set_command(self, left=0.0, right=0.0, **mech_speed):
        """left/right: -1..1 taraf hız komutu. mech_speed: mekanizma adı -> -1..1 hız komutu (hedef rampası)."""
        self.cmd = dict(left=float(np.clip(left, -1, 1)), right=float(np.clip(right, -1, 1)), **mech_speed)

    def set_target(self, **targets):
        """Mekanizma hedefini doğrudan ver (eklem birimi)."""
        for k, v in targets.items():
            lo, hi = self.mech[k]["range"]
            self.goal[k] = float(np.clip(v, lo, hi))

    # ------------------------------------------------------------ her fizik adımında
    def apply(self, dt):
        m, d = self.m, self.d
        for k, v in self.mech.items():
            s = self.cmd.get(k, 0.0)
            lo, hi = v["range"]
            if v.get("kind") == "pnomatik":
                # iki konumlu silindir: komut > 0 aç, < 0 kapat; valf değişince sabit momentle sonuna kadar iter
                if s:
                    self.goal[k] = hi if s > 0 else lo
                is_open = self.goal[k] > (lo + hi) / 2
                if is_open != v.get("_open"):
                    self.mech[k]["_open"] = is_open
                    self.mech[k]["shots"] = v.get("shots", -1) + 1      # ilk durum sayılmaz
                d.ctrl[v["act"]] = 1.0 if is_open else -1.0
                continue
            if s:
                self.goal[k] = float(np.clip(self.goal[k] + s * v["speed"] * dt, lo, hi))
            # servo hedefi, hedefe motorun azami hızıyla yaklaşır (sıçrama yok)
            step = v["speed"] * dt
            self.target[k] += float(np.clip(self.goal[k] - self.target[k], -step, step))
            d.ctrl[v["act"]] = self.target[k]
        self._drive()
        for s in ("L", "R"):
            self.enc[s] += self.side_v[s] / self.drive.wheel_r * dt

    def foot_normals(self):
        N = np.zeros(len(self.foot))
        n = self.d.ncon
        if not n:
            return N
        c = self.d.contact
        g1, g2 = c.geom1[:n], c.geom2[:n]
        if not hasattr(self, "_foot_idx"):
            self._foot_idx = np.full(self.m.ngeom, -1)
            self._foot_idx[self.foot] = np.arange(len(self.foot))
        i1, i2 = self._foot_idx[g1], self._foot_idx[g2]
        f6 = np.zeros(6)
        for k in np.nonzero((i1 >= 0) | (i2 >= 0))[0]:
            mujoco.mj_contactForce(self.m, self.d, int(k), f6)
            N[max(i1[k], i2[k])] += abs(f6[0])
        return N

    def _drive(self):
        m, d, P = self.m, self.d, self.drive
        b, out = self.body, np.zeros(m.nv)
        R = d.xmat[b].reshape(3, 3)
        fwd, right = R[:, 1].copy(), R[:, 0].copy()
        fwd[2] = right[2] = 0
        fn, rn = math.hypot(fwd[0], fwd[1]), math.hypot(right[0], right[1])
        N = self.foot_normals()
        vel6 = np.zeros(6)
        w0 = P.free_rpm / 60 * 2 * math.pi
        V = []                                            # her tekerin temas noktası hızı
        for i in range(len(self.wheels)):
            mujoco.mj_objectVelocity(m, d, mujoco.mjtObj.mjOBJ_GEOM, self.foot[i], vel6, 0)
            V.append(vel6[3:].copy())
        side_v = {}
        for s in ("L", "R"):
            vs = [float(V[i] @ fwd) / max(fn, 1e-9) for i, w in enumerate(self.wheels) if w["side"] == s]
            side_v[s] = sum(vs) / len(vs) if vs else 0.0
        self.side_v = side_v
        F_lat_center = 0.0
        if fn > 1e-3 and rn > 1e-3:
            fwd, right = fwd / fn, right / rn
            ts = P.motors_per_side * P.stall_torque
            for s, cmd in (("L", self.cmd["left"]), ("R", self.cmd["right"])):
                ids = [i for i, w in enumerate(self.wheels) if w["side"] == s]
                wv = side_v[s] / P.wheel_r
                tau = 3.0 * ts * (cmd - wv / w0)
                # motor eğrisi: sürerken moment hızla doğrusal düşer; frenlerken (moment hıza ters) durma momentine kadar
                tmax = ts * max(0.0, 1 - abs(wv) / w0) if tau * wv > 0 else ts
                tau = max(-tmax, min(tmax, tau))
                if s in self.coast and cmd == 0:
                    tau = 0.0
                F = max(-P.side_force_max, min(P.side_force_max, tau / P.wheel_r))
                Ns = float(N[ids].sum())
                if Ns <= 1e-6:
                    continue
                for i in ids:
                    w, Ni = self.wheels[i], float(N[i])
                    p = d.geom_xpos[self.foot[i]].copy()
                    lon = max(-P.mu * Ni, min(P.mu * Ni, F * Ni / Ns))
                    mu_s = P.mu_omni_side if w["omni"] else P.mu
                    vl = float(V[i] @ right)
                    if P.lateral_center:
                        lat, F_lat_center = 0.0, F_lat_center - P.k_slip * vl
                    else:
                        lat = max(-mu_s * Ni, min(mu_s * Ni, -P.k_slip * vl))
                    p[2] -= P.wheel_r
                    mujoco.mj_applyFT(m, d, lon * fwd + lat * right, np.zeros(3), p, b, out)
            if P.lateral_center:
                g = P.mu * float(N.sum())
                F_lat_center = max(-g, min(g, F_lat_center / max(1, len(self.wheels))))
                p = d.xpos[b].copy(); p[2] = 0
                mujoco.mj_applyFT(m, d, F_lat_center * right, np.zeros(3), p, b, out)
        d.qfrc_applied[self.vadr:self.vadr + 6] = out[self.vadr:self.vadr + 6]
        for w, dof in zip(self.wheels, self.wjoint):     # tekerleri görsel olarak zemin hızında döndür
            if dof is not None:
                d.qvel[dof] = w.get("sign", 1) * side_v[w["side"]] / P.wheel_r


def geom_bits(spec_body, robot_index):
    """Robotun çarpışan geom'larına kendi bitini ver: robot kendi kendine çarpmaz, başka robota/sahaya/parçalara çarpar."""
    bit = 8 << robot_index
    others = sum(8 << k for k in range(6)) & ~bit

    def walk(b):
        for g in b.geoms:
            if g.contype == 1 and g.conaffinity == 6:
                g.contype, g.conaffinity = bit, 2 | 4 | others
                g.solref = [0.004, 1.0]             # sert temas (dt=0.002 için en küçük güvenli zaman sabiti)
        for c in b.bodies:
            walk(c)
    walk(spec_body)
