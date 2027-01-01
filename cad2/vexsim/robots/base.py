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
    hiz_kat: float = 1.0            # gerçek ölçümden (vexsim/olcum.py): tam güçte ulaşılan hız / boştaki hız
    donus_diren: float = 0.0        # gerçek ölçümden: yerinde dönüşe direnç, N·m/(rad/s)


class Robot:
    name = "robot"
    wheels: list = []
    drive = DriveParams()
    mechanisms: dict = {}
    pil, mu_kat, jiro = 1.0, 1.0, None     # gerçek şart farkları (vexsim/sartlar.py); 1 = yok
    yan_kat = dict(L=1.0, R=1.0)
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
        self._foot_b = [int(model.geom_bodyid[g]) for g in self.foot]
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
                self.goal[k] = min(hi, max(lo, self.goal[k] + s * v["speed"] * dt))
            # servo hedefi, hedefe motorun azami hızıyla yaklaşır (sıçrama yok)
            step = v.get("tavan", v["speed"]) * self.pil * dt          # tavan: gerçek ölçümden gelen en yüksek hız
            self.target[k] += min(step, max(-step, self.goal[k] - self.target[k]))
            d.ctrl[v["act"]] = self.target[k]
        self._drive()
        for s in ("L", "R"):
            self.enc[s] += self.side_v[s] / self.drive.wheel_r * dt

    def foot_normals(self):
        """Her tekerin zemin/parça normal kuvveti (N), liste."""
        N = [0.0] * len(self.foot)
        d = self.d
        n = d.ncon
        if not n:
            return N
        if getattr(self, "_foot_m", None) is not self.m:
            self._foot_m = self.m
            self._foot_idx = np.full(self.m.ngeom, -1)
            self._foot_idx[self.foot] = np.arange(len(self.foot))
        c = d.contact
        i = self._foot_idx[c.geom].max(axis=1)                # (n, 2) -> teker sırası ya da -1
        ks = np.nonzero(i >= 0)[0]
        if len(ks):
            f = d.efc_force
            for t, a, dim in zip(i[ks].tolist(), c.efc_address[ks].tolist(), c.dim[ks].tolist()):
                if a >= 0:                                    # piramit koni: normal = kenar kuvvetlerinin toplamı
                    N[t] += abs(float(f[a]) if dim == 1 else float(f[a:a + 2 * (dim - 1)].sum()))
        return N

    def _drive(self):
        """Teker kuvvetleri. Fizik adımı başına robot başına bir kez çalışır; hız için küçük vektörler düz sayıyla hesaplanır."""
        m, d, P = self.m, self.d, self.drive
        b = self.body
        r = d.xmat[b].tolist()
        fx, fy, rx, ry = r[1], r[4], r[0], r[3]               # ileri (+y) ve sağ (+x) yönlerin yataydaki izi
        fn, rn = math.hypot(fx, fy), math.hypot(rx, ry)
        N = self.foot_normals()
        w0 = P.free_rpm / 60 * 2 * math.pi * P.hiz_kat
        cx, cy, cz = d.subtree_com[m.body_rootid[b]].tolist()
        pos = d.geom_xpos[self.foot].tolist()
        # temas küresi merkezinin hızı (küre ayrı bir teker gövdesinde olabilir): v + w x (p - com)
        V = [(vx + wy * (p[2] - cz) - wz * (p[1] - cy), vy + wz * (p[0] - cx) - wx * (p[2] - cz))
             for p, (wx, wy, wz, vx, vy, vz) in zip(pos, d.cvel[self._foot_b].tolist())]
        if not hasattr(self, "_yan"):
            self._yan = {s: [i for i, w in enumerate(self.wheels) if w["side"] == s] for s in ("L", "R")}
        side_v = {s: sum((V[i][0] * fx + V[i][1] * fy) / max(fn, 1e-9) for i in ids) / len(ids) if ids else 0.0
                  for s, ids in self._yan.items()}
        self.side_v = side_v
        ox, oy, oz = d.xpos[b].tolist()
        FX = FY = TX = TY = TZ = 0.0                          # gövde merkezine toplam kuvvet ve moment (dünya)
        if fn > 1e-3 and rn > 1e-3:
            fx, fy, rx, ry = fx / fn, fy / fn, rx / rn, ry / rn
            F_lat_center, mu = 0.0, P.mu * self.mu_kat
            ts = P.motors_per_side * P.stall_torque
            for s, cmd in (("L", self.cmd["left"]), ("R", self.cmd["right"])):
                kat = self.yan_kat[s]
                w1, t1 = w0 * kat, ts * kat
                cmd = max(-1.0, min(1.0, cmd / (P.hiz_kat * kat)))   # motor denetleyicisi istenen devri tutar; yalnız en yüksek hız düşer
                ids = self._yan[s]
                wv = side_v[s] / P.wheel_r
                tau = 3.0 * t1 * (cmd - wv / w1)
                # motor eğrisi: sürerken moment hızla doğrusal düşer; frenlerken (moment hıza ters) durma momentine kadar
                tmax = t1 * max(0.0, 1 - abs(wv) / w1) if tau * wv > 0 else t1
                tau = max(-tmax, min(tmax, tau))
                if s in self.coast and cmd == 0:
                    tau = 0.0
                F = max(-P.side_force_max, min(P.side_force_max, tau / P.wheel_r))
                Ns = sum(N[i] for i in ids)
                if Ns <= 1e-6:
                    continue
                for i in ids:
                    Ni = N[i]
                    lon = max(-mu * Ni, min(mu * Ni, F * Ni / Ns))
                    mu_s = P.mu_omni_side if self.wheels[i]["omni"] else mu
                    vl = V[i][0] * rx + V[i][1] * ry
                    if P.lateral_center:
                        lat, F_lat_center = 0.0, F_lat_center - P.k_slip * vl
                    else:
                        lat = max(-mu_s * Ni, min(mu_s * Ni, -P.k_slip * vl))
                    gx, gy = lon * fx + lat * rx, lon * fy + lat * ry
                    ax, ay, az = pos[i][0] - ox, pos[i][1] - oy, pos[i][2] - P.wheel_r - oz
                    FX, FY = FX + gx, FY + gy
                    TX, TY, TZ = TX - az * gy, TY + az * gx, TZ + ax * gy - ay * gx
            if P.lateral_center:
                g = mu * sum(N)
                F_lat_center = max(-g, min(g, F_lat_center / max(1, len(self.wheels))))
                gx, gy = F_lat_center * rx, F_lat_center * ry
                FX, FY, TX, TY = FX + gx, FY + gy, TX + oz * gy, TY - oz * gx       # gövde merkezinin altı, z = 0
        if P.donus_diren:
            TZ -= P.donus_diren * float(d.qvel[self.vadr + 5])
        # serbest eklem: kuvvet dünya, moment gövde çerçevesinde
        d.qfrc_applied[self.vadr:self.vadr + 6] = [FX, FY, 0.0, r[0] * TX + r[3] * TY + r[6] * TZ,
                                                   r[1] * TX + r[4] * TY + r[7] * TZ, r[2] * TX + r[5] * TY + r[8] * TZ]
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
