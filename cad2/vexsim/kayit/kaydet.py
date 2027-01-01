"""Onaylanan CAD + form -> robotlar/<kimlik>/ (robot.json, govde.stl, teker<i>.stl)."""
import collections
import copy
import json
import os
import re

import mujoco
import numpy as np

from vexsim.lod import write_stl
from vexsim.robots import kayitli

from .hareket import TUR_ROL, donusumler, eksik, kol_donusumu, kol_ofseti
from .tanima import cerceve, kutular, yapistir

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
    elif k in ("assembly2", "axon", "ornek_robot"):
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


def _kutle(cad, parcalar, R, o):
    """Hacimle orantılı kütle parçaları: [(ağırlık, merkez, birim atalet)]"""
    M = []
    for k in parcalar:
        lo, hi = cad.olcu[cad.bicim[k]]
        s = (hi - lo) / 2 * 1e-3
        A = R @ cad.T[k][:3, :3]
        M.append((max(cad.hacim[cad.bicim[k]], 1e-3), R @ cad.merkez(k) * 1e-3 - o,
                  A @ np.diag([s[1] ** 2 + s[2] ** 2, s[0] ** 2 + s[2] ** 2, s[0] ** 2 + s[1] ** 2]) @ A.T / 3))
    return M


def _govde_atalet(M, g):
    """-> dict(kutle, com, atalet) (com robot çerçevesinde)"""
    top = sum(m for m, _, _ in M)
    com = sum(m * c for m, c, _ in M) / top
    I = sum(m * g * (i + (c - com) @ (c - com) * np.eye(3) - np.outer(c - com, c - com)) for m, c, i in M)
    I = (I + I.T) / 2 + np.eye(3) * 1e-6
    return dict(kutle=float(top * g), com=com.round(5).tolist(),
                atalet=[float(f"{x:.6g}") for x in (I[0, 0], I[1, 1], I[2, 2], I[0, 1], I[0, 2], I[1, 2])])


def _kutu_json(K):
    kj = []
    for b in K:
        q = np.zeros(4)
        A = b["R"] if np.linalg.det(b["R"]) > 0 else b["R"] * np.array([1, 1, -1])      # aynalı parça: kutu için fark etmez
        mujoco.mju_mat2Quat(q, A.flatten())
        kj.append(dict(parca=b["parca"], pos=b["pos"].round(5).tolist(), quat=q.round(6).tolist(), half=b["half"].round(5).tolist()))
    return kj


def _stl(cad, parcalar, R, o, yol):
    v, f = _ag(cad, parcalar, R, o)
    if len(f) > EN_COK_UCGEN:
        import fast_simplification as fs
        v, f = fs.simplify(v.astype("f4"), f.astype("i4"), target_reduction=1 - EN_COK_UCGEN / len(f), agg=8)
        f = f[:EN_COK_UCGEN]
    write_stl(yol, v, f)


def gruplar(cad, rol, kal, R, o):
    """{(rol, ofset): [parça]}: hareketli gruplar; paralel çubuklar kendi miliyle ayrı grup."""
    G = {}
    for k, r in rol.items():
        if r in ("govde", "teker", "cikan"):
            continue
        z = 0.0
        if r in ("kol", "ust") and (kal["tur"] == "dr4b" or kal.get("duz")):
            a, b = ("P", "E" if kal["tur"] == "tek_kol" else "A") if r == "kol" else ("U", "C")
            z = kol_ofseti(kal["miller"][a], kal["miller"][b], R @ cad.merkez(k) * 1e-3 - o)
            z = next((zz for (rr, zz) in G if rr == r and abs(zz - z) < .012), z)
        G.setdefault((r, z), []).append(k)
    return G


def yuk(kal, kis, M):
    """Kaldırmanın kendi ağırlığı için gereken en büyük tork (N·m) ya da kuvvet (N). M: {(rol, ofset): (kütle, com)}"""
    lo, hi = sorted(kal["aralik"])

    def E(q):
        D = donusumler(kal, kis, q)
        return sum(9.81 * m * (kol_donusumu(kal, D, r, z) @ np.r_[c, 1])[2] for (r, z), (m, c) in M.items())
    Q = np.linspace(lo, hi, 60)
    return float(np.abs(np.gradient([E(q) for q in Q], Q)).max())


def kaydet(cad, ad, yukari, on, tekerler, cikan, duz, surus, kutle, kaynak, cap=None, rol=None, kaldirma=None, kiskac=None):
    """-> (kimlik, uyarılar). tekerler/cikan/duz: parça numaraları (duz = omni olmayan tekerler). cap: teker çapı (m), ölçülenin yerine.
    rol: {parça: hareketli rol}; kaldirma/kiskac: hareket.py tanımı + motor/port bilgisi (miller robot çerçevesinde, cap düzeltmesi öncesi)."""
    R, o = cerceve(cad, yukari, on, tekerler)
    W = teker_bilgisi(cad, R, o, tekerler, duz)
    kal, kis = copy.deepcopy(kaldirma or dict(tur="yok", miller={})), copy.deepcopy(kiskac)
    if cap:
        fark = cap / 2 - max(w["cap"] for w in W) / 2         # farklı çap: tekerin altı yine zeminde olsun
        o = o - np.array([0, 0, fark])
        W = [dict(w, cap=cap) for w in teker_bilgisi(cad, R, o, tekerler, duz)]
        for d in ([kal["miller"]] + ([kis["miller"]] if kis else [])):
            for k, v in d.items():
                if v:
                    d[k] = [v[0], v[1], v[2] + fark]
        if kis:
            kis["tutma"][2] += fark
    tam = yapistir(cad, {**{k: "teker" for k in tekerler}, **{k: "cikan" for k in cikan},
                         **{k: r for k, r in (rol or {}).items() if k not in set(tekerler) | set(cikan)}})
    say = collections.Counter(tam.values())
    kullan = set(TUR_ROL[kal["tur"]]) | ({"cene_sag", "cene_sol"} if kis else set())
    tam = {k: (r if r in kullan or r in ("teker", "cikan") else "govde") for k, r in tam.items()}
    hata = denetle(ad, W, surus, kutle) + eksik(kal, kis, say) + port_denetle(surus, kal, kis)
    if hata:
        raise ValueError("\n".join(hata))
    govde = [k for k, r in tam.items() if r == "govde"]
    if not govde:
        raise ValueError("Gövde parçası kalmadı")
    K, alt = kutular(cad, R, o, govde)
    if not K:
        raise ValueError("Gövdede çarpışma için yeterince büyük parça yok")
    # kütle dağılımı: parça hacmiyle orantılı (malzeme ayrımı yok), toplam formdaki değer
    G = gruplar(cad, tam, kal, R, o)
    MG, MH = _kutle(cad, govde, R, o), {g: _kutle(cad, ps, R, o) for g, ps in G.items()}
    g = (kutle - .05 * len(W)) / (sum(m for m, _, _ in MG) + sum(m for M in MH.values() for m, _, _ in M))
    kimlik = kimlik_yap(ad)
    d = os.path.join(kayitli.ROBOT_KLASORU, kimlik)
    os.makedirs(d, exist_ok=True)
    _stl(cad, govde, R, o, os.path.join(d, "govde.stl"))
    for i, w in enumerate(W):
        _stl(cad, [w["parca"]], R, o + np.array(w["pos"]), os.path.join(d, f"teker{i}.stl"))
    gj, TK = [], list(K)
    for i, ((r, z), ps) in enumerate(sorted(G.items())):
        k2, a2 = kutular(cad, R, o, ps, en_cok=30)
        alt += a2
        TK += k2
        _stl(cad, ps, R, o, os.path.join(d, f"grup{i}.stl"))
        gj.append(dict(rol=r, ofset=z, parca=len(ps), kutular=_kutu_json(k2), **_govde_atalet(MH[(r, z)], g)))
    uy = []
    if kal["tur"] != "yok":
        gerek, var = yuk(kal, kis, {(x["rol"], x["ofset"]): (x["kutle"], x["com"]) for x in gj}), kayitli.kaldirma_gucu(kal)
        if gerek > .8 * var:
            uy.append(f"Kaldırma kendi ağırlığını {'kaldıramaz' if gerek > var else 'zor kaldırır'}: gereken {gerek:.1f}, motorların verdiği en çok "
                      f"{var:.1f} {'N' if kal['tur'] == 'asansor' else 'N·m'}. Oranı ve motorları kontrol edin (lastik/yay desteği modelde yok)")
    veri = dict(surum=2, ad=ad.strip(), kaynak=kaynak, kutle=float(kutle), govde=_govde_atalet(MG, g),
                kutular=_kutu_json(K), tekerler=W, surus=surus, gruplar=gj, kaldirma=kal, kiskac=kis, cad=dict(yukari=yukari, on=on))
    gec = os.path.join(d, "robot.json.tmp")
    with open(gec, "w", encoding="utf8") as h:
        json.dump(veri, h, ensure_ascii=False, indent=1)
    os.replace(gec, os.path.join(d, "robot.json"))
    kose = np.concatenate([np.array([[i, j, m] for i in (-1, 1) for j in (-1, 1) for m in (-1, 1)]) * b["half"] @ b["R"].T + b["pos"] for b in TK])
    boy = np.ptp(kose, axis=0) / .0254
    for n in os.listdir(d):                                  # önceki kayıttan artan parça dosyaları
        if re.fullmatch(r"(teker|grup)\d+\.stl", n) and int(re.sub(r"\D", "", n)) >= (len(W) if n[0] == "t" else len(G)):
            os.remove(os.path.join(d, n))
    if (boy > 18.05).any():
        uy.append(f"Robot {boy[0]:.1f} x {boy[1]:.1f} x {boy[2]:.1f} inç; başlangıç sınırı 18 inç")
    if alt:
        uy.append(f"{len(alt)} parça zemine değiyor ya da altında; çarpışmaya katılmadı: " + ", ".join(sorted(set(alt))[:4]))
    return kimlik, uy


def port_denetle(surus, kal, kis):
    """Sürüş dışındaki motor/port sorunları."""
    h = []
    P = surus["sol_port"] + surus["sag_port"] + ([surus["imu_port"]] if surus.get("imu_port") else [])
    yeni = []
    if kal["tur"] != "yok":
        yeni += kal["sol_port"] + kal["sag_port"]
        if not yeni:
            h.append("Kaldırma: en az bir motor portu yazın")
        if (kal["motor"], kal["kartus"]) not in kayitli.MOMENT:
            h.append("Kaldırma: 5.5W motor yalnız 200 rpm'dir")
    if kis and kis["tur"] == "motorlu":
        yeni.append(kis["port"])
        if (kis["motor"], kis["kartus"]) not in kayitli.MOMENT:
            h.append("Kıskaç: 5.5W motor yalnız 200 rpm'dir")
    if len(set(P + yeni)) != len(P + yeni) and len(set(P)) == len(P):
        h.append("Kaldırma/kıskaç portu başka bir şeyle aynı")
    if any(not 1 <= p <= 21 for p in yeni):
        h.append("Kaldırma/kıskaç portları 1 ile 21 arasında olmalı")
    return h
