"""Assembly 2 hareket sınırı taraması: kaldırma (q) ve kıskaç açısında grup çarpışma kutularının iç içe girmesi.
Başlangıç duruşunda zaten temas eden kutu çiftleri (CAD'de bitişik parçalar) sayılmaz.  python tools_scan.py"""
import mujoco
import numpy as np

from vexsim.arena import Arena

a = Arena(["assembly2"], pieces=False, visual=False, starts=[(1.2, 0.0, np.pi / 2)])
m, d, r = a.model, a.data, a.robots[0]
BIT = 1 << 30
rob = [g for g in range(m.ngeom) if m.geom_bodyid[g] and m.body(m.geom_bodyid[g]).name.startswith("r0_")
       and m.geom_contype[g] not in (0, 1)]
for g in rob:
    m.geom_contype[g] = m.geom_conaffinity[g] = BIT
    m.body_contype[m.geom_bodyid[g]] |= BIT                 # ön eleme gövde maskesini kullanır
    m.body_conaffinity[m.geom_bodyid[g]] |= BIT
m.geom_conaffinity[m.geom("floor").id] |= BIT
m.geom_contype[m.geom("floor").id] |= BIT
m.body_contype[0] |= BIT
m.body_conaffinity[0] |= BIT
m.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_FILTERPARENT
qa = lambda n: m.jnt_qposadr[m.joint("r0_" + n).id]


def pose(q, c=0.0):
    d.qpos[qa("root"):qa("root") + 7] = [1.2, 0, 0.0, 1, 0, 0, 0]
    for n in ("kaldirma", "orta", "ust_ref", "tasiyici"):
        d.qpos[qa(n)] = q
    for n, fn in r.f.items():
        d.qpos[qa(n)] = fn(q)
    d.qpos[qa("kiskac")] = d.qpos[qa("kiskac_sol")] = c
    mujoco.mj_forward(m, d)
    out = {}
    for i in range(d.ncon):
        k = d.contact[i]
        b1, b2 = ((m.body(m.geom_bodyid[g]).name[3:] or "zemin") if m.geom_bodyid[g] else "zemin" for g in (k.geom1, k.geom2))
        if b1 == b2:
            continue
        key = tuple(sorted([(b1, k.geom1), (b2, k.geom2)]))
        out[key] = min(out.get(key, 0), k.dist)
    return out


def scan(vals, fn, label):
    base = set(fn(0.0))
    ok = []
    for v in vals:
        hits = {k: dd for k, dd in fn(v).items() if k not in base and dd < -0.005}   # <5 mm: C profil kutusunun kenar payı
        ok.append(not hits)
        if hits:
            k = min(hits, key=hits.get)
            print(f"{label} {v:+.2f}: {len(hits)} cakisma, en derin {k[0][0]} <-> {k[1][0]} {1000 * hits[k]:.0f} mm")
    return ok


qs = np.round(np.arange(0, 1.71, 0.05), 3)
print("kaldirma yukari:"); up = scan(qs, lambda q: pose(q), "q")
qn = -np.round(np.arange(0, 0.23, 0.02), 3)
print("kaldirma asagi:"); dn = scan(qn, lambda q: pose(q), "q")
cs = np.round(np.arange(-0.35, 0.71, 0.05), 3)
print("kiskac (kaldirma 0):"); cl = scan(cs, lambda c: pose(0.0, c), "c")
first_bad = lambda vals, ok: next((v for v, o in zip(vals, ok) if not o), None)
print("SONUC ilk cakisma: yukari", first_bad(qs, up), "asagi", first_bad(qn, dn),
      "kiskac -", first_bad(cs[cs < 0][::-1], np.array(cl)[cs < 0][::-1]), "+", first_bad(cs[cs > 0], np.array(cl)[cs > 0]))
print("sag/sol uyumsuzluk mm:", [round(r.k["mismatch"](q), 1) for q in (0, .5, 1.0, 1.5)])
for q in (0, 0.5, 1.0, 1.5, 2.0):
    pose(q)
    car = d.xpos[m.body("r0_tasiyici").id]
    print(f"q={q:.1f} tasiyici z={car[2]:.3f} y={car[1]:.3f}  cene ucu z={d.xpos[m.body('r0_cene_sag').id][2]:.3f}")
