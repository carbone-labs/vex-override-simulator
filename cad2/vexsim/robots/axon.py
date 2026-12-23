"""AXON (eski robot): pkg/vex3d/model.py'deki robotun aynısı, cad2/vex3d kopyasından üretilir.
Yalnız fizik: rulo intake, kavrama ve goal'e oturma kuralları (env3d.py) burada YOK."""
import json
import os
import re

from vex3d.model import ASSETS, WHEELS, Z0, Config3D, _robot
from .base import DriveParams, Robot

CLASSES = {'class="vis"': 'contype="0" conaffinity="0" group="1" mass="0"',
           'class="rob"': 'contype="1" conaffinity="6" friction=".3" mass="0"'}


class Axon(Robot):
    name = "axon"
    spawn_z = Z0

    def __init__(self):
        c = self.cfg = Config3D(visual=True)
        # pkg: 200 rpm, 36:48, taraf başına 14 N sınır, yanal tutuş gövde merkezinde
        self.drive = DriveParams(wheel_r=c.wheel_r, free_rpm=c.rpm * c.gear, stall_torque=2.1 * 48 / 36, motors_per_side=2,
                                 side_force_max=c.side_force, mu=c.traction, lateral_center=True)
        self.wheels = [dict(pos=(x, y), side="R" if x > 0 else "L", omni=True) for x, y in WHEELS]
        self.mechanisms = dict(lift=dict(actuator="lift", joint="lift", range=(0, c.lift_max), speed=c.lift_speed),
                               pitch=dict(actuator="pitch", joint="pitch", range=(0, 1.5708), speed=c.pitch_speed))

    def xml(self):
        lay = json.load(open(os.path.join(ASSETS, "layout.json")))
        body = _robot(self.cfg, lay)
        for k, v in CLASSES.items():
            body = body.replace(k, v)
        body = re.sub(r'group="1" mass="0"([^>]*)group="4"', r'mass="0"\1group="4"', body)   # düşük çözünürlüklü kopya: tek group
        body = body.replace('<body name="robot"', '<body name="base"').replace('<freejoint name="robot"/>', '<freejoint name="root"/>')
        n = iter(range(10))
        body = re.sub(r'<geom type="sphere" size="([\d.]+)"', lambda m: f'<geom name="foot{next(n)}" type="sphere" size="{m[1]}"', body)
        used = sorted(set(re.findall(r'mesh="([\w]+)"', body)))
        meshes = "".join(f'<mesh name="{u}" file="{ASSETS.replace(os.sep, "/")}/{u[3:] if u.startswith("lo_") else u}.stl" inertia="shell"/>'
                         .replace(f'/{u[3:]}.stl', f'/lo/{u[3:]}.stl') if u.startswith("lo_") else
                         f'<mesh name="{u}" file="{ASSETS.replace(os.sep, "/")}/{u}.stl" inertia="shell"/>' for u in used)
        return (f'<mujoco model="axon"><compiler angle="radian" autolimits="true"/><asset>{meshes}</asset><worldbody>{body}</worldbody>'
                f'<contact><exclude body1="base" body2="head"/><exclude body1="base" body2="carriage"/></contact>'
                f'<equality><joint joint1="mid" joint2="lift" polycoef="0 .5 0 0 0"/></equality>'
                f'<actuator><position name="lift" joint="lift" kp="1500" kv="80" forcerange="-60 60"/>'
                f'<position name="pitch" joint="pitch" kp="40" kv="2" forcerange="-6 6"/></actuator></mujoco>')
