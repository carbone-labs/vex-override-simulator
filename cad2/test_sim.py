"""Fizik testleri + görseller.  python test_sim.py   (çıktı: gorseller/*.png, test_sonuclari.json)
Ölçülenler: denge (devrilme / titreme / gömülme), sürüş (ileri, geri, dönüş), her eklemin tek tek hareketi,
kapalı zincir zorlanması, duvar / parça / iki robot teması. Her iki robot (assembly2, axon) aynı sahada."""
import json
import math
import os
import time

import mujoco
import numpy as np

from vexsim.arena import Arena
from vexsim.render import Shot, grid

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gorseller")
os.makedirs(OUT, exist_ok=True)
RES = {}
OPEN = (1.2, 0.0, math.pi / 2)          # açık alan: en yakın goal/parça 0.6 m


def depth(a, r):
    """robot geom'larının zemine / sahaya en derin girişi (mm, + = gömülme); teker küreleri ayrı."""
    m, d = a.model, a.data
    feet, body = set(r.foot), 0.0
    footd = 0.0
    for i in range(d.ncon):
        c = d.contact[i]
        own = [g for g in (c.geom1, c.geom2) if m.body(m.geom_bodyid[g]).name.startswith(r.p)]
        if not own or len(own) == 2:
            continue
        if own[0] in feet:
            footd = max(footd, -c.dist)
        else:
            body = max(body, -c.dist)
    return 1000 * footd, 1000 * body


def settle(name, extra=None):
    a = Arena([name], pieces=False, starts=[OPEN])
    r = a.robots[0]
    if extra:
        extra(a, r)
    z, w, fd, bd = [], [], [], []
    t0 = time.perf_counter()
    for k in range(1500):                   # 3 s
        a.step()
        if k > 250:
            z.append(a.data.xpos[r.body][2]); w.append(np.linalg.norm(a.data.cvel[r.body]))
            f, b = depth(a, r); fd.append(f); bd.append(b)
    rt = 3.0 / (time.perf_counter() - t0)
    return a, r, dict(dik=round(r.up(), 5), z_oynama_mm=round(1000 * float(np.ptp(z)), 3), hiz_ort=round(float(np.mean(w)), 5),
                      teker_gomulme_mm=round(max(fd), 2), govde_temas_mm=round(max(bd), 2), gercek_zaman_kati=round(rt, 2))


def drive(a, r, left, right, sec, **mech):
    r.set_command(left, right, **mech)
    p0, y0 = r.pose()
    v, wz, upm = [], [], 1.0
    for _ in range(int(sec / a.dt)):
        a.step()
        upm = min(upm, r.up())
        R = a.data.xmat[r.body].reshape(3, 3)
        vel = np.zeros(6); mujoco.mj_objectVelocity(a.model, a.data, mujoco.mjtObj.mjOBJ_BODY, r.body, vel, 0)
        v.append(vel[3:] @ R[:, 1]); wz.append(vel[2])
    p1, y1 = r.pose()
    return dict(v_son=round(float(np.mean(v[-100:])), 3), donus_son=round(float(np.mean(wz[-100:])), 3), yol=round(float(np.linalg.norm(p1[:2] - p0[:2])), 3),
                yaw_degisim=round(math.degrees(math.atan2(math.sin(y1 - y0), math.cos(y1 - y0))), 1), dik_min=round(upm, 4))


def chain_err(a, r):
    """kapalı zincir: bağlı eklemlerin polinomdan sapması (derece)"""
    m, d = a.model, a.data
    q = d.qpos[m.jnt_qposadr[m.joint(r.p + "kaldirma").id]]
    e = [abs(d.qpos[m.jnt_qposadr[m.joint(r.p + n).id]] - fn(q)) for n, fn in r.f.items()]
    return math.degrees(max(e))


LANE = [(0.45, 0.0, 0.0)]    # orta goal x=0, en yakın yan goal (1.2, ±0.6); dönüşte köşeler çarpmaz


def drive_suite(name, lift, high):
    a = Arena([name], pieces=False, starts=LANE); r = a.robots[0]
    out, ims, S = {}, [], Shot(a)
    view = lambda t: S([1.0, 0, .1], 2.0, 90, -60, t)

    def fresh():
        a.reset(LANE); a.step(0.3)
    fresh(); ims.append(view("basla (x=0.45)"))
    out["ileri"] = drive(a, r, 1, 1, 1.2); ims.append(view(f"ileri 1.2 s: v={out['ileri']['v_son']} m/s"))
    out["ileri_fren"] = drive(a, r, 0, 0, 0.5)
    fresh(); drive(a, r, 1, 1, 0.8); out["geri"] = drive(a, r, -1, -1, 1.0); ims.append(view(f"once ileri sonra geri: v={out['geri']['v_son']}"))
    fresh(); out["yerinde_donus_sol"] = drive(a, r, -1, 1, 0.5); ims.append(view(f"sola don 0.5 s: {out['yerinde_donus_sol']['yaw_degisim']} derece"))
    fresh(); out["yerinde_donus_sag"] = drive(a, r, 1, -1, 0.5)
    fresh(); out["kavis_sag"] = drive(a, r, 1, .4, 1.0)
    fresh(); r.set_target(**{lift: high}); a.step(2.0)
    out["kol_yukari_ileri"] = drive(a, r, 1, 1, 1.0); out["kol_yukari_ani_fren"] = drive(a, r, 0, 0, 0.6)
    ims.append(view(f"kol yukari ileri + ani fren: dik={out['kol_yukari_ani_fren']['dik_min']}"))
    grid(ims, 3).save(os.path.join(OUT, f"{name}_surus.png"))
    return out


def grip_test():
    """Kıskaç önüne sabit (dünyaya bağlı) 76 mm çaplı silindir: kapanınca çeneler ona dayanıp durmalı, sabit moment basmalı."""
    import mujoco as mj
    a = Arena(["assembly2"], pieces=False, starts=[OPEN])
    m, d = a.model, a.data
    r = a.robots[0]
    r.set_command(kiskac=+1); r.set_target(kaldirma=0.0); a.step(0.6)
    # çenelerin ortası, menteşeden 70 mm ileride
    car = d.xpos[m.body(r.p + "tasiyici").id]; R = d.xmat[r.body].reshape(3, 3)
    c = 0.5 * (d.xpos[m.body(r.p + "cene_sag").id] + d.xpos[m.body(r.p + "cene_sol").id]) + R[:, 1] * 0.07
    spec = a.spec
    g = spec.worldbody.add_geom()
    g.name, g.type, g.size, g.pos = "deneme_pin", mj.mjtGeom.mjGEOM_CYLINDER, [0.038, 0.06, 0], [c[0], c[1], c[2] + 0.03]
    g.contype, g.conaffinity, g.rgba = 4, 3 | sum(8 << k for k in range(6)), [1, .8, .1, 1]
    q, v = d.qpos.copy(), d.qvel.copy()
    a.model = m = spec.compile(); a.data = d = mj.MjData(m)
    d.qpos[:], d.qvel[:] = q, v
    r.bind(m, d, r.p); mj.mj_forward(m, d)
    r.set_command(kiskac=+1); a.step(0.2)
    r.set_command(kiskac=-1); a.step(0.8)
    jq = lambda n: float(d.qpos[m.jnt_qposadr[m.joint(r.p + n).id]])
    pen, F = 0.0, 0.0
    gid = m.geom("deneme_pin").id
    f6 = np.zeros(6)
    for i in range(d.ncon):
        cc = d.contact[i]
        if gid in (cc.geom1, cc.geom2):
            pen = max(pen, -cc.dist); mj.mj_contactForce(m, d, i, f6); F += abs(f6[0])
    S = Shot(a)
    im = S(r.pose()[0] + [0, .05, .42], .55, 90, -70, f"76 mm silindiri sikma: aci {jq('kiskac'):+.2f}, kuvvet {F:.0f} N")
    return dict(aci=round(jq("kiskac"), 3), alt_sinir=r.mechanisms["kiskac"]["range"][0], temas_kuvveti_N=round(F, 1),
                girisim_mm=round(1000 * pen, 2), _im=im)


def test_assembly2():
    out = {}
    a, r, out["denge_kol_asagi"] = settle("assembly2")
    S = Shot(a)
    look = lambda: r.pose()[0] + [0, 0, .25]
    # --- eklemler tek tek
    m, d = a.model, a.data
    jq = lambda n: float(d.qpos[m.jnt_qposadr[m.joint(r.p + n).id]])
    ims, rows = [], []
    for tgt in (-0.22, 0.5, 1.0, 1.70):
        r.set_target(kaldirma=tgt)
        t, err = 0.0, 0.0
        while t < 3.0:
            a.step(); t += a.dt
            err = max(err, chain_err(a, r))
            if abs(jq("kaldirma") - tgt) < 0.01 and t > .3:
                break
        a.step(0.4)
        car = d.xpos[m.body(r.p + "tasiyici").id]
        rows.append(dict(hedef=tgt, ulasilan=round(jq("kaldirma"), 3), sure_s=round(t, 2), tasiyici_z=round(float(car[2]), 3),
                         zincir_sapma_derece=round(err, 3), dik=round(r.up(), 4)))
        ims.append(S(look(), 1.2, 0, -5, f"kaldirma q={jq('kaldirma'):+.2f} rad, tasiyici z={car[2]:.2f} m"))
    out["kaldirma"] = rows
    grid(ims, 4).save(os.path.join(OUT, "a2_kaldirma.png"))
    ims, rows = [], []
    r.set_target(kaldirma=0.6); a.step(1.0)
    lo, hi = r.mechanisms["kiskac"]["range"]

    def stroke(cmd, end):
        """pnömatik valfi çevir; uçtan uca %90 strok süresi"""
        r.set_command(kiskac=cmd)
        start, t = jq("kiskac"), 0.0
        while t < 1.0:
            a.step(); t += a.dt
            if abs(jq("kiskac") - start) >= 0.9 * abs(end - start):
                break
        r.set_command(); a.step(0.3)
        return round(t, 3)
    rows.append(dict(durum="kapali (baslangic)", aci=round(jq("kiskac"), 3)))
    ims.append(S(r.pose()[0] + [0, .05, .42], .55, 90, -70, f"pnomatik KAPALI {jq('kiskac'):+.2f} rad (ust gorunum)"))
    t_open = stroke(+1, hi)
    rows.append(dict(durum="acildi", aci=round(jq("kiskac"), 3), sol_cene=round(jq("kiskac_sol"), 3), strok_s=t_open))
    ims.append(S(r.pose()[0] + [0, .05, .42], .55, 90, -70, f"pnomatik ACIK {jq('kiskac'):+.2f} rad, strok {t_open:.2f} s"))
    t_close = stroke(-1, lo)
    rows.append(dict(durum="kapandi", aci=round(jq("kiskac"), 3), strok_s=t_close, atis=r.mech["kiskac"]["shots"]))
    # sabit moment testi: çenelerin önüne pin çapında (76 mm) bir silindir koy, kapat: çene silindirde durmalı
    out["kiskac"] = rows
    out["kiskac_sikma"] = grip_test()
    ims.append(out["kiskac_sikma"].pop("_im"))
    grid(ims, 3).save(os.path.join(OUT, "a2_kiskac.png"))
    # --- kol en yukarıda denge (ağırlık merkezi yüksek)
    _, _, out["denge_kol_yukari"] = settle("assembly2", lambda a2, r2: (r2.set_target(kaldirma=1.7), a2.step(1.5)))
    # --- sürüş: y=0 şeridi goal'siz (en yakın goal 0.6 m yanda); her deneme aynı noktadan
    out.update(drive_suite("assembly2", "kaldirma", 1.7))
    return out


def test_contacts():
    out = {}
    # duvara sür: robot duvardan geçmemeli
    a = Arena(["assembly2"], pieces=False, starts=[(1.2, 0.0, 0.0)]); r = a.robots[0]
    a.step(0.3); drive(a, r, 1, 1, 3.0)
    p, _ = r.pose()
    out["duvar"] = dict(x=round(float(p[0]), 3), duvar_ic_yuz=1.788, dik=round(r.up(), 4), govde_temas_mm=depth(a, r)[1])
    S = Shot(a); im1 = S(p + [0, 0, .2], 1.2, 200, -30, f"duvara sur: x={p[0]:.3f} (duvar 1.788)")
    # iki robot kafa kafaya
    a = Arena(["assembly2", "axon"], pieces=False, starts=[(0.35, -0.85, math.pi), (-0.4, -0.85, 0.0)])
    r0, r1 = a.robots
    a.step(0.3)
    S = Shot(a); ims = [im1, S([0, -.85, .2], 1.8, 90, -30, "iki robot: assembly2 (sag) <-> axon (sol)")]
    r0.set_command(1, 1); r1.set_command(1, 1)
    pen = 0.0
    for k in range(1500):
        a.step()
        for i in range(a.data.ncon):
            c = a.data.contact[i]
            n1, n2 = (a.model.body(a.model.geom_bodyid[g]).name[:3] for g in (c.geom1, c.geom2))
            if {n1, n2} == {"r0_", "r1_"}:
                pen = max(pen, -c.dist)
    ims.append(S([0, -.85, .2], 1.8, 90, -30, "3 s itisme sonrasi"))
    out["iki_robot"] = dict(a2_x=round(float(r0.pose()[0][0]), 3), axon_x=round(float(r1.pose()[0][0]), 3), en_derin_girisim_mm=round(1000 * pen, 2),
                            a2_dik=round(r0.up(), 4), axon_dik=round(r1.up(), 4))
    # saha parçasını it
    a = Arena(["assembly2"], pieces=True, starts=[(-0.6, -0.95, math.pi / 2)]); r = a.robots[0]
    free = [b for b in range(a.model.nbody) if a.model.body_dofnum[b] == 6 and not a.model.body(b).name.startswith("r0_")]
    p0 = a.data.xpos[free].copy()
    S = Shot(a); ims.append(S([-0.6, -0.75, .1], 1.4, 200, -35, "parca itme: once"))
    a.step(0.3); drive(a, r, 0.6, 0.6, 2.0)
    moved = np.linalg.norm(a.data.xpos[free][:, :2] - p0[:, :2], axis=1)
    ims.append(S([-0.6, -0.55, .1], 1.4, 200, -35, "parca itme: 2 s sonra"))
    out["parca_itme"] = dict(hareket_eden_parca=int((moved > 0.02).sum()), en_cok_m=round(float(moved.max()), 3), dik=round(r.up(), 4))
    grid(ims, 3).save(os.path.join(OUT, "temas.png"))
    return out


def test_axon():
    out = {}
    a, r, out["denge"] = settle("axon")
    out.update(drive_suite("axon", "lift", 0.303))
    r.set_target(lift=0.3, pitch=1.5); a.step(1.5)
    out["mekanizma"] = dict(lift=round(float(a.data.qpos[r.mech["lift"]["q"]]), 3), pitch=round(float(a.data.qpos[r.mech["pitch"]["q"]]), 3), dik=round(r.up(), 4))
    S = Shot(a); S(r.pose()[0] + [0, 0, .25], 1.3, 150, -15, "AXON ayni sahada (lift 0.3, pitch 1.5)").save(os.path.join(OUT, "axon.png"))
    return out


if __name__ == "__main__":
    t = time.time()
    RES["assembly2"] = test_assembly2(); print("assembly2 tamam", round(time.time() - t))
    RES["temas"] = test_contacts(); print("temas tamam", round(time.time() - t))
    RES["axon"] = test_axon(); print("axon tamam", round(time.time() - t))
    json.dump(RES, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_sonuclari.json"), "w", encoding="utf8"),
              indent=1, ensure_ascii=False, default=float)
    print(json.dumps(RES, indent=1, ensure_ascii=False, default=float))
