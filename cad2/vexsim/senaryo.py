"""Otonom senaryoları: hangi robot nerede başlar, hangi C++ dosyasını çalıştırır.

Asıl değerler otonom/<klasör>/proje.json içinde (uygulama oradan okur/yazar); aşağıdaki tablo açıklama ve ilk kurulum içindir.

Başlangıç pozları VARSAYIMDIR (oyunun başlangıç kutuları elimizde yok; pkg'deki köşe pozlarına Assembly 2
sığmıyor: köşe ceplerinin çıkışları 436 mm, Assembly 2 426 mm geniş). Sağ = y < 0, sol = y > 0
(kırmızı sürücü kutusundan bakınca). Yön: +x sahaya doğru = 0 rad.
"""
import math
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OTONOM = os.path.join(ROOT, "otonom")

SCENARIOS = {
    "A": dict(
        ad="Senaryo A: Assembly 2 SAĞDA, AXON SOLDA",
        klasor="senaryo_A_assembly2_sag_axon_sol",
        robotlar=[
            dict(robot="assembly2", taraf="sağ", baslangic=(-1.530, -0.285, 0.0), on_yukleme=False, kod="assembly2_main.cpp",
                 gorev="alt toggle"),
            dict(robot="axon", taraf="sol", baslangic=(-1.500, 0.150, 0.0), on_yukleme=True, kod="axon_main.cpp",
                 gorev="sol toggle + pin -> kırmızı sol goal"),
        ]),
    "B": dict(
        ad="Senaryo B: Assembly 2 SOLDA, AXON SAĞDA",
        klasor="senaryo_B_assembly2_sol_axon_sag",
        robotlar=[
            dict(robot="assembly2", taraf="sol", baslangic=(-1.550, 0.240, 0.0), on_yukleme=False, kod="assembly2_main.cpp",
                 gorev="sol toggle + alt toggle"),
            dict(robot="axon", taraf="sağ", baslangic=(-1.485, -1.150, math.pi / 2), on_yukleme=True, kod="axon_main.cpp",
                 gorev="pin -> kırmızı sol goal"),
        ]),
}


def build(key, visual=True, jitter=None, rng=None):
    """(Match, Runner) kur. jitter=(xy m, yaw rad): başlangıç yerleştirme hatası. Değerler otonom/<klasör>/proje.json'dan."""
    from .proje import Proje
    pr = Proje.ac(os.path.join(OTONOM, SCENARIOS[key]["klasor"]))
    m = pr.mac(visual=visual, jitter=jitter, rng=rng)
    return m, pr.kosucu(m)
