"""İnce ayar: işlerin sırasını ve türünü değiştirmeden kodu gerçek şart farklarına dayanıklı yapar.

  son_hiz : kıskaçla işe yanaşma hızı en çok bu yüzde          hiz   : bütün sürüş ve dönüşlerin hızı en çok bu yüzde
  bekle   : kıskaçtan önce durulma süresi (ms)                  yaslan: toggle'a çarpınca yaslanma süresine eklenen ms
  don_esik: kıskaçla yanaşmadan önceki dönüş bu kadar dereceye kadar sürer
"""
HEDEF = .9
# Ölçüm (Assembly 2 + AXON): en büyük kayıp tam hızda sürmekten. Pil azalınca ya da bir yan zayıfsa o yan istenen hıza yetişemez, robot yana kayar.
# %88'de iki yan da istenen hızı tutar. Yalnız kıskaçla yanaşmayı yavaşlatmak (son_hiz) aynı planda sonucu iyileştirmedi.
AYARLAR = (dict(hiz=88, don_esik=.4), dict(hiz=80, don_esik=.4, yaslan=100), dict(hiz=70, don_esik=.4, bekle=200, yaslan=150))


def uygula(adimlar, ayar):
    if not ayar:
        return adimlar
    out, once = [], None
    for a in adimlar:
        a = dict(a)
        if a["tur"] in ("sur", "carp"):
            h = min(a["hiz"], ayar.get("hiz", 100), ayar.get("son_hiz", 100) if a.get("son") else 100)
            if h < a["hiz"] and a.get("ms"):
                a["ms"] = int(round(a["ms"] * (a["hiz"] / h) ** .8 + 100, -1))
            a["hiz"] = h
        elif a["tur"] == "don" and ayar.get("hiz"):
            a["hiz"] = ayar["hiz"]
        elif a["tur"] == "bekle" and once and once.get("son"):
            a["ms"] = max(a["ms"], ayar.get("bekle", 0))
        once = a
        out.append(a)
    if ayar.get("don_esik"):
        for k, a in enumerate(out):
            s = next((b for b in out[k + 1:] if b["tur"] in ("don", "sur", "carp")), {})
            if a["tur"] == "don" and s.get("son"):
                a["esik"] = ayar["don_esik"]
    if ayar.get("yaslan"):
        for a in out:
            if a["tur"] == "carp":
                a["ek_ms"] = ayar["yaslan"]
    return out


def anlat(ayar):
    """Kullanıcıya: bu ayarda ne değişti? [Türkçe metin]"""
    out = []
    if ayar.get("don_esik"):
        out.append("kıskaçtan önceki dönüşler daha hassas")
    if ayar.get("son_hiz"):
        out.append(f"yanaşma hızı en çok %{ayar['son_hiz']}")
    if ayar.get("hiz"):
        out.append(f"sürüş ve dönüş hızı en çok %{ayar['hiz']}")
    if ayar.get("bekle"):
        out.append(f"kıskaçtan önce {ayar['bekle']} ms durulma")
    if ayar.get("yaslan"):
        out.append(f"toggle'a {ayar['yaslan']} ms daha uzun yaslanma")
    return out
