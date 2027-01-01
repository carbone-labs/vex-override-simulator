"""Kullanıcının çizdiği yol -> üreticinin plan biçimi (plan.py "dizi"si).

cizim: [sağ, sol]; her biri dict(bas=(x, y) ya da None, durus=duvara bakan yüz (plan.Harita.durus; yoksa "arka"), durak=[durak]):
  dict(tur="gec", x, y, geri)        ara nokta: robot düz gider (geri=True: geri geri)
  dict(tur="al", ad=yığın)           yığını kıskaçla al
  dict(tur="koy", ad=goal)           eldeki parçayı (ön yükleme pin'i ya da yığın) goal'e koy
  dict(tur="tg", ad=toggle)          toggle'ı çevir
  her durakta bekle=ms: durağa gitmeden önce bekle
Yanaşma, kullanıcının geldiği yönden düzdür; yönü değiştirmek için araya nokta konur.
Önü ya da yanı duvara dönük robot önce duvardan çıkar: çizimde bu çıkış yoksa ilk durağın başına eklenir.
"""
import math

import numpy as np

from .plan import AD_TR, KENDI, durus_bul, ortak_dizi


def bas_sec(H, xy):
    """Kurala uygun başlangıçlardan istenen yere en yakını: (merkez, yön, gövde orijini) ya da None."""
    if xy is not None:
        b = H.bas_dene(xy[0] if H.taraf == "sağ" else xy[1])[0]
        if b is not None:
            return b
    L = H.baslangiclar_oz()
    if not L:
        return None
    return min(L, key=lambda b: float(np.hypot(*(np.array(b[2]) - xy)))) if xy is not None else L[len(L) // 2]


def ad(n):
    return f"yığın {n[5:]}" if str(n).startswith("stack") else AD_TR.get(n, str(n)).replace("kirmizi", "kırmızı").replace("notr", "nötr")


def _cikiyor(s, m, yon):
    """İlk durak robotu duvardan kendiliğinden ayırıyor mu: düz ileri, düz geri ya da (yandaysa) sahaya doğru yaklaşık dik"""
    if s["tur"] != "gec":
        return False
    a = math.degrees(math.remainder(math.atan2(s["y"] - m[1], s["x"] - m[0]) - yon, 2 * math.pi))
    return abs(a) > 177 if s.get("geri") else abs(a) < 3 or 75 < abs(a) < 105


def planla(H, yuk, cizim, ortak=None):
    """-> (plan ya da None, [uyarı]). Uyarılar engel değildir; plan None ise ilk uyarı nedeni söyler."""
    D, W, uyari = [], [], []
    pinli = {g for g in KENDI if g.startswith("neu")} | set(ortak["pin"] if ortak else ())
    for i, (h, c) in enumerate(zip(H, cizim)):
        p, yan_ = h.p, ("Sağ", "Sol")[i]
        if ortak and i == ortak["i"]:
            D.append(ortak_dizi(ortak))
            W.append({})
            continue
        h.durus = c.get("durus")
        b = bas_sec(h, c.get("bas"))
        if b is None:
            return None, [f"{yan_} robot için kurala uygun başlangıç yeri bulunamadı"]
        m, yon, org = np.array(b[0], float), b[1], b[2]
        if c.get("bas"):
            k = 0 if h.taraf == "sağ" else 1
            if abs(org[k] - c["bas"][k]) > .03:
                uyari.append(f"{yan_} robot çizilen yerde başlayamaz ({h.bas_dene(c['bas'][k])[1]}); {abs(org[k] - c['bas'][k]) * 100:.0f} cm öteden başlatıldı")
        cik = None
        if h.durus in ("on", "sag", "sol") and c["durak"] and not _cikiyor(c["durak"][0], m, yon):
            C_ = h.yerden(b).cikislar()
            if not C_:
                return None, [f"{yan_} robot bu duruştan duvardan ayrılıp dönemiyor; başka bir yer ya da yön seçin"]
            s = c["durak"][0]
            hdf = np.array([s["x"], s["y"]] if s["tur"] == "gec" else h.Y[s["ad"]] if s["tur"] == "al" else h.G[s["ad"]] if s["tur"] == "koy" else m, float)
            x = min(C_, key=lambda x: x[1] + float(np.hypot(*(hdf - x[2]))) + (0 if h.duz(x[2], hdf, (s.get("ad"),)) else 1.0))
            cik = (x[2], x[4])
            m = np.array(x[2], float)
        el, adim, w, bitis, t, alinan = "pin" if yuk[i] and p.kiskac else None, [], {}, {}, 0.0, set()
        for j, s in enumerate(c["durak"]):
            no = f"{yan_} robot, {j + 1}. durak"
            if s.get("bekle"):
                w[j] = s["bekle"] / 1000
                t += w[j]
            tur = s["tur"]
            if tur == "gec":
                n = np.array([s["x"], s["y"]], float)
                if float(np.hypot(*(n - m))) < .005:
                    return None, [f"{no}: önceki noktayla aynı yerde"]
                if not h.duz(m, n, tuple(alinan)):
                    uyari.append(f"{no}: bu yolda robot bir parçaya ya da goal'e değebilir")
                is_, yol, yan = ("gec", j), [(n, bool(s.get("geri")))], None
                t, m = t + p.sur(float(np.hypot(*(n - m)))), n
            elif tur == "tg":
                Y = h.yanasmalar(("tg", s["ad"]))
                if not Y:
                    return None, [f"{no}: bu robot {ad(s['ad'])} önüne sığmıyor ya da onu çeviremiyor"]
                yan = min(Y, key=lambda y: float(np.hypot(*(np.array(y["on"]) - m))) + (0 if h.duz(m, y["on"], tuple(alinan)) else 1.0))
                on = np.array(yan["on"])
                if not h.duz(m, on, tuple(alinan)):
                    uyari.append(f"{no}: bu yolda robot bir parçaya ya da goal'e değebilir")
                a = math.atan2(*(on - m)[::-1])
                is_, yol = ("tg", s["ad"]), [(on, abs(math.remainder(a - yan["yon"], 2 * math.pi)) > math.pi / 2)]
                t, m = t + p.sur(float(np.hypot(*(on - m)))) + 2 * p.sur(yan["L"]) + .3, on
            else:
                if not p.kiskac or p.al is None:
                    return None, [f"{no}: bu robotun kıskacı yığına uygun değil ya da yok"]
                if tur == "al":
                    if el:
                        return None, [f"{no}: robotun elinde parça var; yeni yığın almadan önce onu bir goal'e koyun"]
                    hedef, uz, is_ = h.Y[s["ad"]], p.al["uzan"], ("al", s["ad"])
                    el = "yigin"
                else:
                    if not el:
                        return None, [f"{no}: robotun elinde parça yok; önce bir yığın alın"]
                    k = "pin" if el == "pin" else "neu" if s["ad"].startswith("neu") else "red"
                    if k not in p.koy or p.koy[k] is None:
                        return None, [f"{no}: robot parçayı {ad(s['ad'])} yüksekliğine kaldıramıyor"]
                    hedef, uz = h.G[s["ad"]], p.koy[k]["uzan"]
                    is_ = ("pin" if el == "pin" else "koy", s["ad"])
                    if el == "pin":
                        if s["ad"] in pinli:
                            uyari.append(f"{no}: {ad(s['ad'])} üzerinde zaten pin var")
                        pinli.add(s["ad"])
                    el = None
                v = np.array(hedef, float) - m
                u = v / max(float(np.hypot(*v)), 1e-6)
                L = float(np.hypot(*v)) - (uz - p.kayma)
                if L < .03:
                    return None, [f"{no}: robot hedefe çok yakın; araya biraz daha uzakta bir nokta koyun"]
                uc = m + L * u
                hedef_ad = (s["ad"],) + tuple(alinan)
                if not h.duz(m, uc, hedef_ad):
                    uyari.append(f"{no}: bu yolda robot bir parçaya ya da goal'e değebilir")
                geri = next((x for x in np.arange(.04, L, .02) if h.bos(uc - x * u, tuple(alinan), is_[0] != "pin")[0]), L)
                on = uc - geri * u
                yol = [(on, False)] if L - geri > .02 else []
                yan = dict(on=on if yol else m, uc=uc, yon=math.atan2(u[1], u[0]), geri=False, L=geri if yol else L)
                t += p.sur(L - geri) + 2 * p.sur(geri) + .35
                m = np.array(yan["on"])
                if tur == "al":
                    alinan.add(s["ad"])
            if cik:
                yol, cik = [cik] + yol, None
            bitis[is_] = t
            adim.append((is_, yan, yol, None))
        D.append(dict(bas=(org, yon), adim=adim, bitis=bitis, sure=t))
        W.append(w)
    if not any(d["adim"] for d in D):
        return None, ["Önce sahaya en az bir durak koyun"]
    for i, c in enumerate(cizim):
        for j, a in enumerate(D[i]["adim"]):
            if a[0][0] == "koy" and a[0][1] not in pinli:
                uyari.append(f"{('Sağ', 'Sol')[i]} robot, {j + 1}. durak: bu goal'de pin yok, yığın oturmaz; önce oraya bir pin koyun")
    return dict(D=D, W=W, sure=max(d["sure"] for d in D), tahmin=(0, 0, 0), awp=False, cizim=True,
                duvarsiz=[not (ortak and i == ortak["i"]) and h.duvarsiz_mi(d["bas"]) for i, (h, d) in enumerate(zip(H, D))]), uyari


def cizimden(D, W):
    """Bulunan planı düzenlenebilir çizime çevirir: [dict(bas, durak)]. Ara noktalar planın dönüş yerleridir."""
    out = []
    for i, (d, w) in enumerate(zip(D, W)):
        L, m = [], None
        for j, (is_, yan, yol, _) in enumerate(d["adim"]):
            k = len(L)
            for n, geri in yol:
                n = (round(float(n[0]), 3), round(float(n[1]), 3))
                if m is not None and math.hypot(n[0] - m[0], n[1] - m[1]) < .01:
                    continue
                L.append(dict(tur="gec", x=n[0], y=n[1], **(dict(geri=True) if geri else {})))
                m = n
            if is_[0] != "gec":
                L.append(dict(tur="koy" if is_[0] == "pin" else is_[0], ad=is_[1]))
                m = (float(yan["on"][0]), float(yan["on"][1]))
            if w.get(j) and k < len(L):
                L[k]["bekle"] = int(round(w[j] * 1000, -1))
        out.append(dict(bas=(round(float(d["bas"][0][0]), 3), round(float(d["bas"][0][1]), 3)), durus=durus_bul(d["bas"][1], i), durak=L))
    return out
