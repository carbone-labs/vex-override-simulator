"""Onaylanan CAD + form -> robotlar/<kimlik>/ (robot.json, govde.stl, teker<i>.stl)."""
import json
import os
import re

import mujoco
import numpy as np

from vexsim.lod import write_stl
from vexsim.robots import kayitli

from .tanima import cerceve, kutular

EN_COK_UCGEN = 190_000            # MuJoCo STL sınırı 200 000


def kimlik_yap(ad):
    t = ad.strip().lower().translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    return re.sub(r"[^a-z0-9]+", "_", t.replace("i̇", "i")).strip("_")[:40]


def denetle(ad, tekerler, surus, kutle):
    """Formdaki sorunlar (boş liste = kaydedilebilir)."""
    h = []
    k = kimlik_yap(ad)
    if not k:
        h.append("Robot adı boş")
    elif k in ("assembly2", "axon"):
        h.append(f"'{ad}' yerleşik bir robotun adı; başka ad verin")
    yan = [t["yan"] for t in tekerler]
    if yan.count("L") < 1 or yan.count("R") < 1 or len(yan) < 3:
        h.append("En az 3 teker işaretli olmalı ve iki yanda da teker bulunmalı")
    if tekerler and max(t["cap"] for t in tekerler) - min(t["cap"] for t in tekerler) > .003:
        h.append("Tekerlerin çapları farklı; bu sürümde hepsi aynı çapta olmalı")
    if (surus["motor"], surus["kartus"]) not in kayitli.MOMENT:
        h.append("5.5W motor yalnız 200 rpm'dir")
    for y, ad_ in (("sol_port", "Sol"), ("sag_port", "Sağ")):
        if len(surus[y]) != surus["adet"]:
            h.append(f"{ad_} yanda {surus['adet']} motor var ama {len(surus[y])} port yazılı")
    P = surus["sol_port"] + surus["sag_port"] + ([surus["imu_port"]] if surus.get("imu_port") else [])
    if len(set(P)) != len(P):
        h.append("Aynı port iki kez kullanılmış")
    if any(not 1 <= p <= 21 for p in P):
        h.append("Portlar 1 ile 21 arasında olmalı")
    if not .5 <= kutle <= 15:
        h.append("Kütle 0,5 ile 15 kg arasında olmalı")
    return h


def teker_bilgisi(cad, R, o, tekerler, duz=()):
    out = []
    for k in tekerler:
        m, _, cap, kal = cad.disk(k)
        p = R @ m * 1e-3 - o
        out.append(dict(parca=int(k), ad=cad.ad[k], pos=[round(float(x), 5) for x in p], yan="R" if p[0] > 0 else "L",
                        cap=round(cap * 1e-3, 5), kalinlik=round(kal * 1e-3, 5), omni=k not in duz))
    return out


def _ag(cad, parcalar, R, o):
    V, F, n = [], [], 0
    for k in parcalar:
        b = cad.bicim[k]
        V.append((cad.v[b] @ cad.T[k][:3, :3].T + cad.T[k][:3, 3]) @ R.T * 1e-3 - o)
        F.append(cad.f[b] + n)
        n += len(cad.v[b])
    return np.concatenate(V), np.concatenate(F)


def kaydet(cad, ad, yukari, on, tekerler, cikan, duz, surus, kutle, kaynak, cap=None):
    """-> (kimlik, uyarılar). tekerler/cikan/duz: parça numaraları (duz = omni olmayan tekerler). cap: teker çapı (m), ölçülenin yerine."""
    R, o = cerceve(cad, yukari, on, tekerler)
    W = teker_bilgisi(cad, R, o, tekerler, duz)
    if cap:
        fark = cap / 2 - max(w["cap"] for w in W) / 2         # farklı çap: tekerin altı yine zeminde olsun
        o = o - np.array([0, 0, fark])
        W = [dict(w, cap=cap) for w in teker_bilgisi(cad, R, o, tekerler, duz)]
    hata = denetle(ad, W, surus, kutle)
    if hata:
        raise ValueError("\n".join(hata))
    govde = [k for k in range(cad.n) if k not in set(tekerler) and k not in set(cikan)]
    if not govde:
        raise ValueError("Gövde parçası kalmadı")
    K, alt = kutular(cad, R, o, govde)
    if not K:
        raise ValueError("Gövdede çarpışma için yeterince büyük parça yok")
    # kütle dağılımı: parça hacmiyle orantılı (malzeme ayrımı yok), toplam formdaki değer
    M = []
    for k in govde:
        lo, hi = cad.olcu[cad.bicim[k]]
        s = (hi - lo) / 2 * 1e-3
        A = R @ cad.T[k][:3, :3]
        M.append((max(cad.hacim[cad.bicim[k]], 1e-3), R @ cad.merkez(k) * 1e-3 - o,
                  A @ np.diag([s[1] ** 2 + s[2] ** 2, s[0] ** 2 + s[2] ** 2, s[0] ** 2 + s[1] ** 2]) @ A.T / 3))
    top = sum(m for m, _, _ in M)
    g = (kutle - .05 * len(W)) / top
    com = sum(m * c for m, c, _ in M) / top
    I = sum(m * g * (i + (c - com) @ (c - com) * np.eye(3) - np.outer(c - com, c - com)) for m, c, i in M)
    I = (I + I.T) / 2 + np.eye(3) * 1e-6
    kimlik = kimlik_yap(ad)
    d = os.path.join(kayitli.ROBOT_KLASORU, kimlik)
    os.makedirs(d, exist_ok=True)
    v, f = _ag(cad, govde, R, o)
    if len(f) > EN_COK_UCGEN:
        import fast_simplification as fs
        v, f = fs.simplify(v.astype("f4"), f.astype("i4"), target_reduction=1 - EN_COK_UCGEN / len(f), agg=8)
        f = f[:EN_COK_UCGEN]
    write_stl(os.path.join(d, "govde.stl"), v, f)
    for i, w in enumerate(W):
        v, f = _ag(cad, [w["parca"]], R, o + np.array(w["pos"]))
        write_stl(os.path.join(d, f"teker{i}.stl"), v, f)
    kj = []
    for b in K:
        q = np.zeros(4)
        A = b["R"] if np.linalg.det(b["R"]) > 0 else b["R"] * np.array([1, 1, -1])      # aynalı parça: kutu için fark etmez
        mujoco.mju_mat2Quat(q, A.flatten())
        kj.append(dict(parca=b["parca"], pos=b["pos"].round(5).tolist(), quat=q.round(6).tolist(), half=b["half"].round(5).tolist()))
    veri = dict(surum=1, ad=ad.strip(), kaynak=kaynak, kutle=float(kutle), com=com.round(5).tolist(),
                atalet=[float(f"{x:.6g}") for x in (I[0, 0], I[1, 1], I[2, 2], I[0, 1], I[0, 2], I[1, 2])],
                kutular=kj, tekerler=W, surus=surus, cad=dict(yukari=yukari, on=on))
    gec = os.path.join(d, "robot.json.tmp")
    with open(gec, "w", encoding="utf8") as h:
        json.dump(veri, h, ensure_ascii=False, indent=1)
    os.replace(gec, os.path.join(d, "robot.json"))
    kose = np.concatenate([np.array([[i, j, m] for i in (-1, 1) for j in (-1, 1) for m in (-1, 1)]) * b["half"] @ b["R"].T + b["pos"] for b in K])
    boy = np.ptp(kose, axis=0) / .0254
    uy = []
    if (boy > 18.05).any():
        uy.append(f"Robot {boy[0]:.1f} x {boy[1]:.1f} x {boy[2]:.1f} inç; başlangıç sınırı 18 inç")
    if alt:
        uy.append(f"{len(alt)} parça zemine değiyor ya da altında; çarpışmaya katılmadı: " + ", ".join(sorted(set(alt))[:4]))
    return kimlik, uy
