"""parts.json + work/*.npz -> hareketli gruplar: assets/*.stl (robot çerçevesi, metre), joints.json
STEP'te eklem bilgisi YOK. Gruplar ve eksenler geometriden çıkarıldı: hangi mil/vida hangi delikten geçiyor (cakisma mm).
Robot çerçevesi: x sağ, y ileri (kıskaç yönü), z yukarı; orijin teker merkezlerinin ortası, z=0 zemin.
Kullanım (trimesh + fast-simplification + scipy kurulu python): python build_groups.py"""
import json, os
import numpy as np
import fast_simplification as fs
import trimesh

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "vexsim", "robots", "assembly2")
OUT = os.path.join(DATA, "meshes")
WHEEL_R = 34.925                                            # 2.75 inç
P = json.load(open(os.path.join(HERE, "parts.json")))
RAW = {p["pd"]: dict(np.load(os.path.join(HERE, "work", f"{p['pd']}.npz"))) for p in P}

# --- 1) gruplar: STEP sırası (parts.json indisi). CAD'de x küçük taraf = robotun SAĞI (kıskaç CAD'de -y'ye bakar)
G = dict(
    alt_kol_sag=[94, 158, 169], alt_kol_sol=[91, 134, 162], alt_cubuk_sol=[68],
    ust_kol_sag=[17, 89, 144], ust_cubuk_sag=[172], ust_kol_sol=[67, 16, 54], ust_cubuk_sol=[157],
    pinyon_sag_alt=[179, 159], pinyon_sag_ust=[178, 146], pinyon_sol_alt=[29, 59], pinyon_sol_ust=[46, 184],
    cene_sag=[33, 128, 123], cene_sol=[24, 49, 61],
    tasiyici=[32, 166, 141, 161, 119, 167, 132, 31, 76, 150, 73, 113, 121],
    orta_kule=[142, 45, 19, 136, 120, 192, 69, 108, 2, 95, 52, 39, 12, 51, 154, 181, 3, 18, 72, 170, 6, 175, 165, 116])
STRAY = [82, 85, 28, 40, 138]                               # montajda orijinde unutulmuş vida/somunlar
AXLES = dict(on=-137.3, on_ara=-99.3, orta=-61.1, arka_ara=-23.1, arka=15.2)
for side, lo in (("sag", True), ("sol", False)):
    for n, y in AXLES.items():
        G[("ara_disli_" if "ara" in n and n != "arka" else "teker_") + f"{n}_{side}"] = []
G["sase"] = []


def world(i):
    T = np.array(P[i]["T"]); v = RAW[P[i]["pd"]]["v"]
    return v @ T[:3, :3].T + T[:3, 3]


used = {i for g in G.values() for i in g} | set(STRAY)
for i, p in enumerate(P):
    if i in used:
        continue
    w = world(i); c = (w.min(0) + w.max(0)) / 2; n = p["name"]
    if any(k in n for k in ("Wheel", "Gear", "Shaft Collar")) or "2.76" in n:
        a = min(AXLES, key=lambda k: abs(AXLES[k] - c[1]))
        G[("ara_disli_" if a in ("on_ara", "arka_ara") else "teker_") + f"{a}_{'sag' if c[0] < 180 else 'sol'}"].append(i)
    elif ("Nut" in n or "Screw" in n) and c[2] > 60 and 30 < c[1] < 65:
        G["orta_kule"].append(i)
    else:
        G["sase"].append(i)
assert sorted([i for g in G.values() for i in g] + STRAY) == list(range(len(P)))

# --- 2) CAD -> robot çerçevesi (z etrafında 180 derece)
wheels = [k for k in G if k.startswith("teker_")]


def axis_of(i):
    """mil/dişli/teker: ekseni yerel sınır kutusu merkezinden geçen doğru (CAD, mm)"""
    v = RAW[P[i]["pd"]]["v"]; T = np.array(P[i]["T"])
    return T[:3, :3] @ ((v.min(0) + v.max(0)) / 2) + T[:3, 3]


def shaft(g):
    return axis_of(next(i for i in G[g] if "Shaft (" in P[i]["name"]))


wc = np.array([axis_of(next(i for i in G[k] if "Wheel" in P[i]["name"])) for k in wheels])
ORG = np.array([wc[:, 0].mean(), wc[:, 1].mean(), wc[:, 2].mean() - WHEEL_R])
R = np.diag([-1.0, -1.0, 1.0])
rob = lambda q: (np.asarray(q, float) - ORG) @ R * 1e-3

# --- 3) kaldırma mafsalları (CAD y, z; mm). Kaynak: deliklerin vida/mil ile çakışması
tower = dict(sag=[-49.4, 243.5], sol=[-55.2, 250.1])        # sabit kule–alt kol: vida 60 ve 155 ekseni
midp = {s: shaft(f"alt_kol_{s}")[1:] for s in ("sag", "sol")}       # alt 60T mili
upp = {s: shaft(f"ust_kol_{s}")[1:] for s in ("sag", "sol")}        # üst 60T mili
upl = dict(sag=axis_of(51)[1:], sol=axis_of(154)[1:])               # üst paralel çubuğun kuledeki mili
lowl = axis_of(181)[1:]                                             # alt paralel çubuğun kuledeki mili
carr = dict(sag=[-130.2, 124.7], sol=[-130.5, 125.1])       # üst kol–taşıyıcı: delik-delik çakışması 1.0/1.2 mm
P3 = lambda yz, x=ORG[0]: rob([x, *yz])
mean = lambda d: np.mean([d["sag"], d["sol"]], axis=0)
xs = {k: float(np.mean([world(i)[:, 0].mean() for i in G[k][:1]])) for k in G if G[k]}

# --- 4) kütle: STEP'te yoğunluk yok. Katı hacim x malzeme yoğunluğu; motor/teker bilinen tartı değerine yakın TAHMİN
FIX = {"Smart Motor (18:1)": .155, "Smart Motor (5.5W)": .110, "Omni": .110, "Anti-Static Wheel": .100}
RHO = {"CHANNEL": 2.70, "Channel": 2.70, "Angle": 2.70, "Gear": 1.35, "Bearing": 1.35}      # g/cm3; gerisi çelik 7.85


def mass(i):
    n = P[i]["name"]
    for k, v in FIX.items():
        if k in n:
            return v
    return float(RAW[P[i]["pd"]]["vol"]) * 1e-6 * next((v for k, v in RHO.items() if k in n), 7.85)


def low(pd, name):
    d = RAW[pd]; m = trimesh.Trimesh(d["v"], d["f"], process=True)
    lim = (5000 if "Motor" in name else 9000 if "Wheel" in name else 5000 if "Gear" in name else
           400 if any(k in name for k in ("Nut", "Screw", "Collar", "Bearing")) else 10 ** 9)
    if len(m.faces) <= lim:
        return np.asarray(m.vertices), np.asarray(m.faces)
    v, f = np.asarray(m.vertices, "f4"), np.asarray(m.faces, "i4")
    for agg in (5, 8, 10):                                  # çok gövdeli parçalarda (omni) sadeleştirme erken duruyor
        if len(f) > lim * 1.2:
            v, f = fs.simplify(v, f, target_reduction=1 - lim / len(f), agg=agg)
    return v, f


def main():
    os.makedirs(OUT, exist_ok=True)
    LOW = {p["pd"]: low(p["pd"], p["name"]) for p in P}
    groups = {}
    for g, idx in G.items():
        V, F, n, M, boxes = [], [], 0, [], []
        for i in idx:
            T = np.array(P[i]["T"]); v, f = LOW[P[i]["pd"]]
            V.append(rob(v @ T[:3, :3].T + T[:3, 3])); F.append(f + n); n += len(v)
            raw = RAW[P[i]["pd"]]["v"]; l, h = raw.min(0), raw.max(0)
            c, s, m, A = rob(T[:3, :3] @ ((l + h) / 2) + T[:3, 3]), (h - l) * .5e-3, mass(i), R @ T[:3, :3]
            I = A @ np.diag(m / 3 * np.array([s[1]**2 + s[2]**2, s[0]**2 + s[2]**2, s[0]**2 + s[1]**2])) @ A.T
            M.append((m, c, I))
            if any(k in P[i]["name"] for k in ("CHANNEL", "Channel", "Angle (", "Motor", "Gear", "Wheel")):
                boxes.append(dict(part=P[i]["name"], i=i, pos=c.round(5).tolist(), half=s.round(5).tolist(), R=A.round(6).tolist()))
        m = sum(x[0] for x in M); c = sum(x[0] * x[1] for x in M) / m
        I = sum(x[2] + x[0] * ((x[1] - c) @ (x[1] - c) * np.eye(3) - np.outer(x[1] - c, x[1] - c)) for x in M)
        mesh = trimesh.Trimesh(np.concatenate(V), np.concatenate(F), process=False)
        mesh.export(os.path.join(OUT, f"{g}.stl"))
        groups[g] = dict(parts=len(idx), tri=len(mesh.faces), mass_kg=round(m, 4), com=c.round(5).tolist(),
                         inertia=I.round(8).tolist(), boxes=boxes,
                         icerik=sorted({P[i]["name"] for i in idx}))
        print(f"{g:22s} parca {len(idx):3d} ucgen {len(mesh.faces):6d} kutle {m:.3f} kg")
    piv = dict(kule={s: P3(tower[s], xs[f"alt_kol_{s}"]).round(5).tolist() for s in tower},
               alt60={s: rob(shaft(f"alt_kol_{s}")).round(5).tolist() for s in tower},
               ust60={s: rob(shaft(f"ust_kol_{s}")).round(5).tolist() for s in tower},
               ust_cubuk=dict(sag=rob(axis_of(51)).round(5).tolist(), sol=rob(axis_of(154)).round(5).tolist()),
               alt_cubuk=dict(sol=rob(axis_of(181)).round(5).tolist()),
               tasiyici={s: P3(carr[s], xs[f"ust_kol_{s}"]).round(5).tolist() for s in tower})
    ax = {g: rob(shaft(g)).round(5).tolist() for g in G if g.split("_")[0] in ("teker", "ara", "pinyon", "cene")}
    json.dump(dict(groups=groups, pivots=piv, axes=ax, stray=[P[i]["inst"] for i in STRAY], origin_cad_mm=ORG.tolist(),
                   total_mass=round(sum(g["mass_kg"] for g in groups.values()), 3)),
              open(os.path.join(DATA, "groups.json"), "w", encoding="utf8"), indent=1, ensure_ascii=False)
    print("toplam", sum(g["mass_kg"] for g in groups.values())); print(json.dumps(piv, indent=0)); print(ax)


if __name__ == "__main__":
    main()
