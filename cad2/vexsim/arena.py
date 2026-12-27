"""VEX Override sahası + seçilen robotlar (tek MuJoCo modeli). Kurallar/ödül yok: yalnız fizik.

    from vexsim.arena import Arena
    a = Arena(["assembly2", "axon"])           # iki robot aynı sahada, birbirine ve sahaya çarpar
    a.robots[0].set_command(left=1, right=1, kaldirma=1)
    a.step(0.1)
"""
import json
import math
import os

import mujoco
import numpy as np

from vex3d.model import ASSETS, Config3D, _field, _pieces
from . import olcum as olcumler
from .robots.base import geom_bits

REGISTRY = {}


def robot_class(name):
    if not REGISTRY:
        from .robots.assembly2 import Assembly2
        from .robots.axon import Axon
        REGISTRY.update(assembly2=Assembly2, axon=Axon)
    if name in REGISTRY:
        return REGISTRY[name]
    from .robots import kayitli                 # kayıt penceresinden eklenen robot
    if name not in kayitli.liste():
        raise ValueError(f"'{name}' adlı robot kayıtlı değil (robotlar klasöründe yok)")
    return lambda **kw: kayitli.KayitliRobot(name)


# pkg ile aynı başlangıç kutusu (kırmızı, alt) ve karşı köşe
STARTS = [(-1.448, -1.372, 0.0), (-1.0, -0.6, math.pi / 2), (1.448, 1.372, math.pi), (1.0, 0.6, -math.pi / 2)]


class Arena:
    def __init__(self, robots=("assembly2",), pieces=True, visual=True, dt=0.002, starts=None, extra_bodies=(), spec_hook=None, tum_saha=False, bos_goal=False, yukleyici=None, olcum=True, **robot_kw):
        self.dt = dt
        cfg = Config3D(visual=visual)
        lay = json.load(open(os.path.join(ASSETS, "layout.json")))
        if bos_goal:                         # Skills (RSC4): bütün goal'ler boş başlar
            lay["items"] = [i for i in lay["items"] if not (i["kind"] == "pin" and any(math.hypot(x - i["pos"][0], y - i["pos"][1]) < .02 for x, y, _ in lay["goals"]))]
        W, B, A = _field(lay, visual), [], []
        if pieces:
            if tum_saha:                     # 2'ye 2 maç: mavi yarıdaki parçalar da serbest
                from .parcalar import tum_parcalar
                tum_parcalar(cfg, lay, W, B)
            else:
                _pieces(cfg, lay, W, B)
            B = [b for b in B if 'name="pinpreload"' not in b]       # AXON'a özel ön yükleme parçası
        if yukleyici is not None:            # Skills: katı yükleyiciler; yukleyici = kalkık duran kırmızılar
            from . import yukleyici as Y
            W += Y.govdeler(yukleyici, visual)
            if visual:
                ya, yw = Y.mesh_xml(yukleyici)
                A.append(ya)
                W.append(yw)
        if visual:
            for f in sorted(os.listdir(ASSETS)):
                if yukleyici is not None and f == Y.MESH:
                    continue
                if f.startswith("field_") and f.endswith(".stl") and f != "field_ffca11.stl":
                    rgb = [int(f[-10:-4][i:i + 2], 16) / 255 for i in (0, 2, 4)]
                    A.append(f'<mesh name="{f[:-4]}" file="{f}" inertia="shell"/>')
                    W.append(f'<geom type="mesh" mesh="{f[:-4]}" rgba="{" ".join(f"{x:.3f}" for x in rgb)} {.16 if "clear" in f else 1}" class="vis"/>')
            A += [f'<mesh name="half_{k}" file="half_{k}.stl" inertia="shell"/>' for k in ("B", "R", "Y", "clear", "dark")]
        xml = f'''<mujoco model="vex_arena"><compiler angle="radian" meshdir="{ASSETS.replace(os.sep, "/")}" autolimits="true"/>
        <option timestep="{dt}" integrator="implicitfast" cone="pyramidal" iterations="30" ls_iterations="12"/>
        <visual><headlight ambient=".45 .45 .45" diffuse=".5 .5 .5"/><map znear=".01"/><global offwidth="1600" offheight="1000"/></visual>
        <default><default class="vis"><geom contype="0" conaffinity="0" group="1" mass="0"/></default>
          <default class="fix"><geom contype="4" conaffinity="3" friction=".4" solref="{2 * dt} 1"/></default>
          <default class="rob"><geom contype="1" conaffinity="6" friction=".3" mass="0"/></default>
          <default class="obj"><geom contype="2" conaffinity="{7 | sum(8 << k for k in range(6))}" friction=".5 .005 .0005" condim="4" solref="{2 * dt} 1"/></default></default>
        <asset><texture type="skybox" builtin="gradient" rgb1=".16 .18 .21" rgb2=".05 .055 .065" width="64" height="256"/>{"".join(A)}</asset>
        <worldbody><light pos="0 0 4" dir="0 0 -1" diffuse=".4 .4 .4"/>
          <geom name="floor" type="plane" size="2 2 .1" rgba="0.3 0.31 0.33 {0 if visual else 1}" contype="4" conaffinity="{3 | sum(8 << k for k in range(6))}" friction=".5"/>
          {"".join(W)}{"".join(B)}{"".join(extra_bodies)}</worldbody></mujoco>'''
        # saha geom'ları (fix) robot bitlerine de açık olsun
        xml = xml.replace('<default class="fix"><geom contype="4" conaffinity="3"',
                          f'<default class="fix"><geom contype="4" conaffinity="{3 | sum(8 << k for k in range(6))}"')
        spec = mujoco.MjSpec.from_string(xml)
        self.robots, self.prefix = [], []
        starts = starts or STARTS
        for i, name in enumerate(robots):
            r = robot_class(name)(**robot_kw.get(name, {}))
            child = mujoco.MjSpec.from_string(r.xml())
            frame = spec.worldbody.add_frame()
            body = frame.attach_body(child.body("base"), f"r{i}_", "")
            geom_bits(body, i)
            self.robots.append(r)
            self.prefix.append(f"r{i}_")
        if spec_hook:                       # robotlar takıldıktan sonra ek kısıt (ör. ön yükleme kaynağı)
            spec_hook(spec, self.prefix)
        self.spec = spec
        self.model = spec.compile()
        if visual:                          # görüntü mesh'lerini hafiflet (fizik aynı kalmalı; değilse özgün model)
            from . import lod
            if lod.apply(spec, self.model, ASSETS):
                m2 = spec.compile()
                prim = self.model.geom_type != mujoco.mjtGeom.mjGEOM_MESH       # mesh geom boyutu yalnız görüntü sınırı
                same = all(np.array_equal(getattr(self.model, k), getattr(m2, k)) for k in
                           ("body_mass", "body_inertia", "body_ipos", "body_pos", "geom_contype", "geom_conaffinity")) \
                    and np.array_equal(self.model.geom_size[prim], m2.geom_size[prim])
                if same:
                    self.model = m2
        self.data = mujoco.MjData(self.model)
        for i, r in enumerate(self.robots):
            r.bind(self.model, self.data, self.prefix[i])
            if olcum and (ayar := olcumler.ayar(robots[i])):         # gerçek robot ölçümü varsa ve açıksa
                olcumler.uygula(r, ayar)
        self.starts = starts
        self.reset(starts)

    def reset(self, starts=None):
        mujoco.mj_resetData(self.model, self.data)
        for r, s in zip(self.robots, starts or STARTS):
            r.bind(self.model, self.data, r.p)
            r.place(*s)
        mujoco.mj_forward(self.model, self.data)
        self.t = 0.0

    def step(self, seconds=None):
        n = max(1, int(round((seconds or self.dt) / self.dt)))
        for _ in range(n):
            for r in self.robots:
                r.apply(self.dt)
            mujoco.mj_step(self.model, self.data)
            self.t += self.dt
