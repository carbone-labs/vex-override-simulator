"""Web sitesi için sahneyi (CAD mesh'leri) ve modellerin gerçek simülasyon koşularını paketler -> ../site/scene.json|bin, runs.bin"""
import json
import os
import sys

import mujoco
import numpy as np

from vex3d.env3d import Config3D, Vex3DEnv
from vex3d.scripted import TwoPin3D

OUT = sys.argv[1] if len(sys.argv) > 1 else "../site"
SEEDS = (777, 12, 34)
LIST = [(f"p{k}", f"runs/v3_bastan/stages/stage_{k:03d}.zip") for k in range(10, 101, 10)] + \
       [("awp", "runs/v2_sifir_kl/stages/stage_010.zip"), ("two", "runs/v6_garanti/stages/stage_010.zip"), ("ref", None)]


def main():
    e = Vex3DEnv(Config3D(visual=True))
    m = e.model
    mov = [b for b in range(1, m.nbody) if m.body_weldid[b] and (m.body_dofnum[b] > 0)]
    blob, geoms, meshes = bytearray(), [], {}
    for g in range(m.ngeom):
        t, name = m.geom_type[g], ""
        if m.geom_group[g] != 1 or m.geom_rgba[g][3] == 0:
            continue
        if t == mujoco.mjtGeom.mjGEOM_MESH:
            k = m.geom_dataid[g]
            name = m.mesh(k).name
            if name.startswith(("field_tile", "field_f6f6ef", "field_ffffff")):
                continue
            if name not in meshes:
                v = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
                f = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
                s = float(np.abs(v).max()) / 32767
                q, inv = np.unique(np.round(v / s).astype(np.int16), axis=0, return_inverse=True)
                f = inv.reshape(-1)[f]
                f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
                w = np.uint16 if len(q) < 65536 else np.uint32
                while len(blob) % 4:
                    blob.append(0)
                a = len(blob)
                blob.extend(q.tobytes())
                while len(blob) % 4:
                    blob.append(0)
                meshes[name] = dict(s=s, v=[a, len(q)], f=[len(blob), len(f) * 3, 16 if w is np.uint16 else 32])
                blob.extend(f.astype(w).tobytes())
        b = m.geom_bodyid[g]
        p, q = m.geom_pos[g].copy(), m.geom_quat[g].copy()
        while b and b not in mov:              # sabit alt cisimleri hareketli ataya indir
            np_, nq = np.zeros(3), np.zeros(4)
            mujoco.mju_rotVecQuat(np_, p, m.body_quat[b])
            mujoco.mju_mulQuat(nq, m.body_quat[b], q)
            p, q, b = np_ + m.body_pos[b], nq, m.body_parentid[b]
        root = m.body_rootid[m.geom_bodyid[g]] == e.rb
        tog = next((n for n, i in e.tg_geom.items() if i == g), None)
        geoms.append(dict(t=int(t), m=name, b=mov.index(b) if b in mov else -1, p=p.round(5).tolist(), q=q.round(5).tolist(),
                          z=m.geom_size[g].round(4).tolist(), c=m.geom_rgba[g].round(3).tolist(), r=int(root), g=tog))
    e = Vex3DEnv(Config3D())
    m2, mov2 = e.model, None
    names = [m.body(b).name for b in mov]
    mov2 = [m2.body(n).id for n in names]
    runs, rb = [], bytearray()
    e.rec_every = 10                           # 20 kare/sn
    for key, path in LIST:
        if path:
            import torch
            from policy import Policy
            pol = Policy(path)
        for s in SEEDS:
            if path:
                torch.manual_seed(s)
            obs, _ = e.reset(seed=s)
            act, done, e.rec, F, S, info = pol if path else TwoPin3D(e).act, False, [], [], [], {}
            d = mujoco.MjData(m2)
            while not done:
                obs, _, done, _, info = e.step(act(obs))
                for q in e.rec:
                    d.qpos[:] = q
                    mujoco.mj_kinematics(m2, d)
                    F.append(np.concatenate([np.c_[d.xpos[mov2] / 4, d.xquat[mov2]].ravel() * 32000]))
                    S.append([e.points(), *(e.toggles[n] + 1 for n in ("left", "bottom", "right", "top"))])
                e.rec.clear()
            e.rec = None
            F = np.array(F).round().clip(-32767, 32767).astype("<i2")
            runs.append(dict(k=key, seed=s, o=len(rb), n=len(F), awp=bool(info["awp"]), pts=int(info["points"]),
                             pins=info["agent_pins_scored"], tog=info["toggles"], s=np.array(S).tolist()[::10]))
            rb.extend(F.tobytes())
            print(key, s, info["awp"], info["points"], flush=True)
    os.makedirs(OUT, exist_ok=True)
    size = len(blob) + len(rb)
    json.dump(dict(size=size, bodies=names, fps=20, geoms=geoms, meshes=meshes, runs=runs), open(os.path.join(OUT, "scene.json"), "w"), separators=(",", ":"))
    open(os.path.join(OUT, "mesh.bin"), "wb").write(blob)
    open(os.path.join(OUT, "runs.bin"), "wb").write(rb)


if __name__ == "__main__":
    main()
