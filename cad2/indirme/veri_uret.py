"""İndirme sitesindeki sahanın verisi: hazır AWP örneğinin simülasyondaki gerçek kaydı -> indirme/veri.js

    .venv\\Scripts\\python indirme\\veri_uret.py
"""
import json
import os
import sys

import numpy as np

BURASI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BURASI))
os.environ["SYNAPSE_AXONSUZ"] = "1"                         # dağıtılan sürümdeki örnek
from uygulama.plan import AYAK, IC, ORTA, TG_BOY, saha      # noqa: E402
from vexsim.game import TOGGLES                             # noqa: E402
from vexsim.proje import Proje                              # noqa: E402
from vexsim.uretici.calis import bas_tablosu                # noqa: E402
from vexsim.yer import ornek_awp                            # noqa: E402

ARA = 5                                                     # her 5 adımda bir (saniyede 20 kare) kaydet


def main():
    p = Proje.ac(ornek_awp())
    m = p.mac(visual=False)
    m.reset(p.baslangiclar())
    k = p.kosucu(m)
    R, P, puan, T = [[] for _ in m.robots], [[] for _ in m.items], [], []
    t0 = None

    def kaydet():
        for i, r in enumerate(m.robots):
            (x, y, _), a = r.pose()
            R[i].append([round(float(x), 3), round(float(y), 3), round(float(a), 3)])
        for i, it in enumerate(m.items):
            c = m.item_center(it)[0]
            P[i].append([round(float(c[0]), 3), round(float(c[1]), 3)])
        puan.append(int(m.points()))
        T.append({n: int(m.toggle_state(n)) for n in TOGGLES})
    kaydet()
    n = 0
    while not k.over:
        k.tick()
        n += 1
        if t0 is None and m.t > 0:
            t0 = m.t
        if n % ARA == 0:
            kaydet()
    kaydet()
    hareketli = [i for i, y in enumerate(P) if np.abs(np.array(y) - y[0]).max() > .03]
    G, pin, bardak = saha()
    bas = [P[i][0] for i in hareketli]

    def duran(L):                                            # taşınan parçalar ayrı çizilir
        return [q for q in L if all(abs(q[0] - b[0]) + abs(q[1] - b[1]) > .02 for b in bas)]
    veri = dict(ic=IC, orta=ORTA, tg=TG_BOY, sure=round(float(m.t), 2), dt=round(ARA * t0, 4), ayak=[AYAK.get(r["robot"]) or bas_tablosu(r["robot"], r["taraf"])["ayak"] for r in p.robotlar],
                goal=[list(g) for g in G], pin=[[round(float(x), 3), round(float(y), 3), list(h), [round(float(v), 2) for v in e]] for x, y, h, e in duran(pin)],
                bardak=[[round(float(v), 3) for v in b] for b in duran(bardak)], robot=R, parca=[P[i] for i in hareketli],
                parca_tur=["pin" if m.items[i] in m.pre.values() else "yigin" for i in hareketli], puan=puan, toggle=T, sonuc=m.result["puan"], awp=bool(m.result["awp"]))
    with open(os.path.join(BURASI, "veri.js"), "w", encoding="utf8", newline="\n") as f:
        f.write("const VERI=" + json.dumps(veri, ensure_ascii=False, separators=(",", ":")) + ";\n")
    print(len(puan), "kare", veri["dt"], "s", veri["parca_tur"], veri["sonuc"], sorted(set(puan)), T[0], T[-1])


if __name__ == "__main__":
    main()
