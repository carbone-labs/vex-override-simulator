"""Gerçek şart farkları: denemelerde pil, motor, zemin, yön sensörü ve parça yerleri de oynatılır.

cek(tohum, n) aynı tohum için hep aynı şartları verir; tohum 0 (hatasız koşu) None döner ve simülasyon eskisi gibi çalışır.
Sınırlar varsayımdır, robotta ölçülmedi; değiştirmek için yalnız SINIR'a bakın.
"""
import math

import numpy as np

JITTER = (0.01, math.radians(1.0))      # başlangıç yerleştirme hatası: ±1 cm, ±1°
SINIR = dict(
    pil=.07,                            # dolu pile göre en çok hız ve güç kaybı (robotun bütün motorları)
    motor=.02,                          # sol ve sağ tarafın güç farkı, ±
    surtunme=.12,                       # karo zeminin sürtünmesi, ±
    jiro=.0025,                         # yön sensörünün ölçek hatası, ± (360 derecede yaklaşık 1 derece): ölçeği ayarlanmış sensör.
                                        # Ayarsız V5 sensöründe takımlar bir turda 3-5 derece eksik okuma bildiriyor; koddaki JIRO ayarı bunu düzeltir
    kayma=.04,                          # yön sensörünün kendiliğinden kayması, ± derece/s
    parca=.008,                         # yerdeki parçaların yeri, ± m
)


def cek(tohum, n):
    """n robot için şartlar: dict(surtunme, parca=tohum, robot=[dict(pil, L, R, jiro, kayma)]) ya da None."""
    if not tohum:
        return None
    rng, S = np.random.default_rng([int(tohum), 7919]), SINIR
    pm = lambda k: float(rng.uniform(-1, 1)) * S[k]
    robot = [dict(pil=1 - float(rng.uniform(0, 1)) * S["pil"], L=1 - abs(x := pm("motor")) * (x < 0), R=1 - abs(x) * (x >= 0),
                  jiro=pm("jiro"), kayma=pm("kayma")) for _ in range(n)]
    return dict(surtunme=1 + pm("surtunme"), robot=robot, parca=int(tohum))


def uygula(mac, sart):
    """Match.reset içinden, yerler konduktan sonra çağrılır. sart None: bütün katsayılar 1, parçalar yerinde."""
    for i, r in enumerate(mac.robots):
        s = sart["robot"][i] if sart else None
        r.pil = s["pil"] if s else 1.0
        r.yan_kat = dict(L=s["pil"] * s["L"], R=s["pil"] * s["R"]) if s else dict(L=1.0, R=1.0)
        r.mu_kat = sart["surtunme"] if sart else 1.0
        r.jiro = (s["jiro"], s["kayma"]) if s else None
    if sart:
        _parcalar(mac, np.random.default_rng([sart["parca"], 104729]))


def _parcalar(mac, rng):
    """Yerdeki parçaları öbek öbek kaydır: birbirine değen parçalar (yıldız kümesi) birlikte gider, içe geçmez."""
    from .game import WALL_FACE
    m, d = mac.model, mac.data
    yuk = {it["name"] for it in mac.items if it.get("yukleyici")}
    K = []
    for j in range(m.njnt):
        ad = m.body(m.jnt_bodyid[j]).name
        if m.jnt_type[j] != 0 or not ad.startswith(("pin", "cup", "stack")) or ad in yuk:
            continue
        q = m.jnt_qposadr[j]
        xy = d.qpos[q:q + 2]
        if np.abs(xy).max() > WALL_FACE - .1 or min(float(np.hypot(*(g["pos"] - xy))) for g in mac.goals) < .1:
            continue                                    # goal'deki ve duvar dibindeki parçanın yerini saha belirler
        K.append((q, xy.copy()))
    kalan = list(range(len(K)))
    while kalan:
        obek, sira = [], [kalan.pop(0)]
        while sira:
            a = sira.pop()
            obek.append(a)
            yakin = [b for b in kalan if float(np.hypot(*(K[a][1] - K[b][1]))) < .17]
            kalan = [b for b in kalan if b not in yakin]
            sira += yakin
        k = rng.uniform(-1, 1, 2) * SINIR["parca"]
        for a in obek:
            d.qpos[K[a][0]:K[a][0] + 2] += k
