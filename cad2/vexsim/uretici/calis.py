"""Plan -> simülasyonda ayarlanmış kod. Ayrı süreçlerde çalıştırılabilir (yalnız düz veri alır/verir)."""
import json
import math

import numpy as np

from vexsim.game import Match

from . import incelt, kod, plan

_mac = {}


def _mac_al(robotlar, yuk, esik, ort=None):
    """ort: otonomu sabit ortak; kodu kendi projesindeki GPS ve sensörlerle koşar."""
    sen = {n: [ort.get(n) if i == ort["i"] else None for i in (0, 1)] for n in ("gps", "sensorler")} if ort else {}
    k = (tuple(robotlar), tuple(yuk), esik, json.dumps(sen, sort_keys=True))
    if k not in _mac:
        _mac.clear()
        _mac[k] = Match(list(robotlar), [(-.05, -1.4, math.pi / 2), (-1.4, .9, 0.0)], preload=list(yuk), visual=False, awp=esik,
                       **(dict(gps=sen["gps"], sensor=sen["sensorler"]) if ort else {}))
    return _mac[k]


def _ort(sart):
    return (sart or {}).get("ortak")


def _dosya(i, dil, ort):
    return f"r{i}.{'cpp' if (ort['dil'] if ort and i == ort['i'] else dil) == 'cpp' else 'py'}"


def haritalar(robotlar, profiller, sart=None):
    H = [plan.Harita(profiller[r], t) for r, t in zip(robotlar, ("sağ", "sol"))]
    for h, b in zip(H, (sart or {}).get("bas") or (None, None)):
        h.istenen = b
    for h, d in zip(H, (sart or {}).get("durus") or (None, None)):
        h.durus = d
    return H


def _serbest(M, pl, ort=None):
    """Kullanıcının bilerek duvardan boşluklu başlattığı robotlar maçta uyarı alır, ceza almaz."""
    M.duvar_serbest = {i for i, x in enumerate(pl.get("duvarsiz") or ()) if x} | ({ort["i"]} if ort and ort.get("duvarsiz") else set())


_profil = {}


def bas_tablosu(ad, taraf, sk=False, durus="arka"):
    """Robotun duvar boyunca 1 cm aralıkla başlayabileceği yerler (arayüz için). -> dict(ayak=(arka, ön, sağ, sol), yer=[(t, x, y, neden ya da None)],
    yon=rad, bosluk={t: duvarla boşluk (m)}: robotun duvara değmeden, toggle'ın önünde durduğu yerler, kapali=[t]): kapali yerler kurala uyar ama robot oradan düz çıkıp dönebileceği bir boşluğa varamaz (yolu program arıyorsa kullanılamaz)"""
    if ad not in _profil:
        from .profil import olc
        _profil[ad] = olc(ad)
    p = _profil[ad]
    if sk:
        from .skills import SkillsHarita, uyarla
        h = SkillsHarita(uyarla(p))
    else:
        h = plan.Harita(p, taraf)
    h.durus = durus
    yer, kapali, bosluk = [], [], {}
    for k in range(-155, 156):
        b, neden = h.bas_dene(k / 100)
        yer.append((k / 100, float(b[2][0]) if b else None, float(b[2][1]) if b else None, neden))
        if b and h.duvarsiz(k / 100):
            bosluk[k / 100] = float(h._bosluk(k / 100, durus)[2])
        if b and not h.yerden(b).cikislar():
            kapali.append(k / 100)
    x0, x1, y0, y1 = p.tum
    return dict(ayak=tuple(map(float, (y0, y1, -x1, -x0))), yer=yer, kapali=kapali, bosluk=bosluk)


def ortak_isi(robotlar, esik, profiller, ort):
    """Sabit ortağın kodunu tek başına oynat: nereden ne zaman geçiyor, neyi yapıyor? -> ort + iz, pin {goal: an}, koy {yığın: goal}, al, tg, hata,
    ister {goal: (yığın, an)}: ortağın, benim robotumun o ana kadar pin koymasını beklediği goal'ler"""
    from vexsim.vexcode.interp import Runner
    p = profiller[ort["robot"]]
    M = Match([ort["robot"]], [tuple(ort["bas"])], preload=[ort["yuk"]], visual=False, awp=esik, gps=[ort.get("gps")], sensor=[ort.get("sensorler")])
    M.duvar_serbest = {0} if ort.get("duvarsiz") else set()
    R = Runner(M, [(0, _dosya(ort["i"], "cpp", ort), ort["kaynak"])])

    def yer():
        (x, y, _), a = M.robots[0].pose()
        return np.array([x, y]) + p.kayma * np.array([math.cos(a), math.sin(a)]), float(a)
    iz, once, t0 = [], yer(), 0.0
    try:
        while not R.over:
            R.tick()
            if M.t - t0 >= .1 - 1e-6:
                y = yer()
                iz.append((t0, float(M.t), *once, *y))
                once, t0 = y, float(M.t)
    finally:
        R.kapat()
    pin, koy, al, tg, ister = {}, {}, [], [], {}
    for t, e, *_ in M.events:
        if " kavrandı" in e:
            al.append(e.split(": ", 1)[1].split(" kavrandı")[0])
        elif " goal'üne oturdu" in e:
            n, g = e.split(": ", 1)[1].split(" goal'üne oturdu")[0].rsplit(" ", 1)
            if al and al[-1].startswith("stack"):
                koy[al[-1]] = g
            else:
                pin[g] = float(t)
        elif " OTURMADI" in e and "'de pin yok" in e and al:          # bu goal'e önce senin robotunun pin koymasını bekliyor
            ister.setdefault(e.split("'de pin yok")[0].rsplit("(", 1)[1].split("; ")[-1], (al[-1], float(t)))
    tg = [t for t in ("left", "bottom") if t in (M.result.get("toggle") or {})] if M.result else []
    return dict(ort, iz=iz, pin=pin, koy=koy, al=al, tg=tg, ister=ister, hata=next((str(q.error) for q in R.progs if q and q.error), ""))


def baslik(robotlar, taraf, i, pl, sure):
    y = plan.ozet(pl)[i].translate(str.maketrans("çğıöşüÇĞİÖŞÜ→", "cgiosuCGIOSU>")).replace(">", "->")
    return [f"Senaryo uretici: {kod.ROBOT_AD.get(robotlar[i], robotlar[i])} - {'SAG = alt duvar' if taraf == 'sağ' else 'SOL = sol duvar'}",
            f"Gorev     : {y}", f"Son is    : ~{sure:.1f} s (iki robot birlikte)",
            "Yer hesabi: donus jiroskopla, mesafe tekerden; kod sahadaki yerini bilmez"]


def proje_verisi(robotlar, yuk, esik, pl, dil, ad="Üretilen AWP", sart=None):
    ort = _ort(sart)
    uz = "cpp" if dil == "cpp" else "py"
    R = []
    for i, r in enumerate(robotlar):
        (x, y), yon = pl["D"][i]["bas"]
        if ort and i == ort["i"]:
            R.append(dict(robot=r, taraf=("sağ", "sol")[i], baslangic=dict(x=round(float(x), 4), y=round(float(y), 4), yon_derece=round(math.degrees(yon), 2)),
                          on_yukleme=bool(ort["yuk"]), kod=f"{r}{'2' if i and robotlar[0] == r else ''}_main.{'cpp' if ort['dil'] == 'cpp' else 'py'}", dil=ort["dil"],
                          gorev=ort.get("gorev") or "", **{k: ort[k] for k in ("gps", "sensorler", "duvarsiz") if ort.get(k)}))
            continue
        R.append(dict(robot=r, taraf=("sağ", "sol")[i], baslangic=dict(x=round(float(x), 4), y=round(float(y), 4), yon_derece=round(math.degrees(yon), 2)),
                      on_yukleme=bool(yuk[i]), kod=f"{r}{'2' if i and robotlar[0] == r else ''}_main.{uz}", dil=dil, gorev=plan.ozet(pl)[i], **(dict(duvarsiz=True) if (pl.get("duvarsiz") or (0, 0))[i] else {})))
    return dict(ad=ad, surum=1, oyun="override", sure_s=15, awp=esik, robotlar=R)


def ogret(robotlar, yuk, esik, profiller, pl, dil="cpp", tur=5, sart=None):
    """Planı sürerek sabitleri bul, kodu yaz, kodun kendisini bir kez koş.
    -> dict(kaynak={0, 1}, awp, puan, neden, son=son işin bittiği an, hata=en büyük kıskaç hatası mm)"""
    from vexsim.vexcode.interp import Runner
    ort = _ort(sart)
    M = _mac_al(robotlar, yuk, esik, ort)
    _serbest(M, pl, ort)
    H = [plan.Harita(profiller[r], t) for r, t in zip(robotlar, ("sağ", "sol"))]
    ayar = pl.get("ayar") or {}
    B = [i for i in (0, 1) if not ort or i != ort["i"]]
    ek = [(ort["i"], _dosya(ort["i"], dil, ort), ort["kaynak"])] if ort else []
    AD = {i: incelt.uygula(plan.adimlar(H[i], pl["D"][i], pl["W"][i]), ayar) for i in B}
    for a in (a for L in AD.values() for a in L if a["tur"] == "sur"):
        a["tut"] = True                                        # düz giderken yönü sensörle tut (sensörü olan robotta)
    st = [(float(d["bas"][0][0]), float(d["bas"][0][1]), float(d["bas"][1])) for d in pl["D"]]
    duz, O, en = [None, None], None, None
    for t in range(tur):
        M.reset(st)
        O = [kod.Ogretmen(M, i, profiller[robotlar[i]], AD[i], duz[i]) for i in B]
        M.seconds = 19.0                                      # 15 s'yi aşan planın da bütün sabitleri bulunsun
        try:
            kod.ogretmen_kos(M, O, sure=19.0, dur=True, ek=ek)
        finally:
            M.seconds = 15.0
        if any(-1 not in o.yer for o in O):
            return dict(kaynak=None, awp=False, puan=0, neden=["plan 15 saniyeye sığmıyor"], son=19.0, hata=99.0, temas=0.0,
                        olay=[(0, f"r{o.i}: {len(o.ad)} adımın {max(o.yer, default=0)}. adımında kaldı, yer {o.poz()}") for o in O] + M.events)
        for o in O:
            o.carpma = {ad: next((e[0] for e in M.events if e[1].startswith(f"r{o.i} ") and f"{ad} toggle'a çarptı" in e[1]), None) for ad in ("left", "bottom")}
        hata = max(o.hatalar() for o in O)
        for o in O:
            duz[o.i] = o.duzelt
        if t > 0 and (en is None or hata < en[0]):            # bu turun sabitleri bu turun hareketini birebir verir
            en = (hata, {o.i: dict(o.sabit) for o in O}, max(max(o.bitis.values(), default=0) for o in O))
            T = [[], []]
            for o in O:
                T[o.i] = [round(min((t_ for j, t_ in o.basla.items() if j >= k), default=en[2]), 2) for k, a in enumerate(o.ad) if a["tur"] == "yazi"]
        if t > 0 and hata < 3:
            break
    hata, sabit, son = en
    K = {i: kod.yaz(robotlar[i], ("sağ", "sol")[i], AD[i], sabit[i], dil, baslik(robotlar, ("sağ", "sol")[i], i, pl, son),
                    profiller[robotlar[i]].kazanc) for i in B}
    if ort:
        K[ort["i"]] = ort["kaynak"]
    M.reset(st)
    r = Runner(M, [(i, _dosya(i, dil, ort), K[i]) for i in (0, 1)]).run()
    son = max([e[0] for e in M.events if "oturdu" in e[1]] or [0])
    return dict(kaynak=K, awp=r["awp"], puan=r["puan"], neden=r["neden"], son=son, hata=round(hata, 1), gorev=T, takilan=takilan(M, pl, r), temas=r["robot_robot_temas_s"],
                olay=[e for e in M.events if any(w in e[1] for w in ("kıskaç", "oturdu", "çarptı", "İHLAL", "DEVR", "CEZA", "HATA", "kavrandı"))])


def dene(robotlar, yuk, esik, pl, kaynak, dil, tohumlar, sart=None):
    """Hazır kodu başlangıç hatasıyla (uygulamadaki 100 deneme testiyle aynı: ±1 cm, ±1°, duvara yaslıysa yalnız duvar boyunca) dene.
    -> [(tohum, başarılı mı, puan, neden, takılan işler [(robot, iş no)])]. Başarı: AWP; kullanıcının çizdiği yolda bütün işler ve cezasız bitiş."""
    from vexsim.sartlar import JITTER, cek
    from vexsim.proje import Proje
    from vexsim.vexcode.interp import Runner
    ort = _ort(sart)
    M = _mac_al(robotlar, yuk, esik, ort)
    _serbest(M, pl, ort)
    P = Proje(".", proje_verisi(robotlar, yuk, esik, pl, dil, sart=sart))
    M.reset(P.baslangiclar())
    duvar = [M.duvar_ekseni(i) for i in (0, 1)]
    out = []
    for t in tohumlar:
        M.reset(P.baslangiclar(JITTER, np.random.default_rng(t), duvar), cek(t, 2))
        r = Runner(M, [(i, _dosya(i, dil, ort), kaynak[i]) for i in (0, 1)]).run()
        tk = takilan(M, pl, r)
        out.append((t, not tk if pl.get("cizim") else bool(r["awp"]), r["puan"], r["neden"], tk))
    return out


def takilan(M, pl, r):
    """Yapılamayan işler: [(robot, iş no)]; ceza varsa (robot ya da 0, -1)."""
    out, E = [], [e[1] for e in M.events]
    for i, d in enumerate(pl["D"]):
        k = 0
        for j, a in enumerate(d["adim"]):
            tur, ad = a[0]
            if tur == "gec":
                continue
            if tur == "tg":
                tamam = ad in (r.get("toggle") or {})
            else:
                ara = (lambda x: x.startswith(f"r{i}: {ad} kavrandı")) if tur == "al" else (lambda x: x.startswith(f"r{i}: ") and f"{ad} goal'üne oturdu" in x)
                n = next((n for n in range(k, len(E)) if ara(E[n])), None)
                tamam, k = n is not None, k if n is None else n + 1
            if not tamam:
                out.append((i, j))
    if M.violation or M.tipped or any(str(n).startswith("CEZA") for n in r["neden"]):
        out.append(((M.violation or M.tipped or (0, 0))[1], -1))
    return out


def cizim_isi(robotlar, yuk, esik, profiller, cizim, sart=None):
    """Kullanıcının çizdiği yol -> (tek adaylık liste, mesaj)"""
    from .cizim import planla
    pl, uyari = planla([plan.Harita(profiller[r], t) for r, t in zip(robotlar, ("sağ", "sol"))], yuk, cizim, _ort(sart))
    return [pl] if pl else [], "; ".join(uyari) or "Çizilen yol"


def profil_isi(ad):
    from .profil import olc
    return ad, olc(ad)


def ara_isi(robotlar, yuk, esik, profiller, sart=None):
    """-> (adaylar, açıklama)"""
    from vexsim.game import AWP_ESIK
    H, ort = haritalar(robotlar, profiller, sart), _ort(sart)
    for i, (h, t) in enumerate(zip(H, ("sağ", "sol"))):
        if ort and i == ort["i"]:
            continue
        if h.istenen is not None and not h.baslangiclar_oz():
            return [], f"{kod.ROBOT_AD.get(h.p.ad, h.p.ad)} seçilen yerde başlayamaz: {h.bas_dene(h.istenen)[1]}"
        if not h.baslangiclar_oz():
            return [], f"{kod.ROBOT_AD.get(h.p.ad, h.p.ad)} için {t} tarafta kurala uygun başlangıç yeri bulunamadı"
    A = plan.ara(H, [i for i in (0, 1) if yuk[i]], AWP_ESIK[esik], sart=sart)
    for a in A if any(h.durus for h in H) else ():
        a["duvarsiz"] = [not (ort and i == ort["i"]) and h.duvarsiz_mi(d["bas"]) for i, (h, d) in enumerate(zip(H, a["D"]))]
    if A and not A[0]["awp"] and A[0]["tahmin"][2] <= 0:
        A = []
    engel = " ".join(engeller(H, yuk))
    if not A and sart and (sart.get("mutlaka") or sart.get("dokunma") or sart.get("durus") or any(b is not None for b in sart.get("bas") or ())):
        return [], "Seçtiğin başlangıç ve görev şartlarına uyan, 15 saniyeye sığan bir plan yok. Şartlardan birini kaldırıp yeniden dene."
    if not A:
        return [], ("Puan getiren bir plan yok. " + engel) if engel else "15 saniyeye sığan bir plan bulunamadı"
    if A[0]["awp"]:
        return A, f"{len(A)} AWP planı bulundu"
    y, g, p = A[0]["tahmin"]
    return A, (f"Bu iki robotla {esik} eşiğine ulaşan plan yok; en yüksek puanlı planlar deneniyor (yaklaşık {y} yarım, {g} dolu goal). " + engel).strip()


def engeller(H, yuk):
    """Robotların yapamadığı işlerin nedenleri (kullanıcıya)."""
    out = []
    for i, h in enumerate(H):
        p, ad = h.p, kod.ROBOT_AD.get(h.p.ad) or kod.kayitli.liste().get(h.p.ad, h.p.ad)
        if not p.yuzler:
            out.append(f"{ad} toggle'ı çeviremez: 336 mm yükseklikte ön ya da arka yüzünün en dışına çıkan bir parçası yok.")
        elif not h.yanasmalar(("tg", "left")) and not h.yanasmalar(("tg", "bottom")):
            out.append(f"{ad} hiçbir toggle'ın önüne sığmıyor.")
        if not p.kiskac:
            out.append(f"{ad} robotunun kıskacı yok.")
        elif p.al is None:
            out.append(f"{ad} yığın alamaz: kıskacı yığındaki pin'in yüksekliğine (yaklaşık 10-25 cm) dik inmiyor.")
        elif not any(h.yanasmalar(("al", y)) for y in h.Y):
            out.append(f"{ad} yığına yanaşamıyor: gövdesi kıskacından önce çarpıyor.")
        elif not any(k in p.koy for k in ("red", "neu")):
            out.append(f"{ad} yığını goal'deki pin'in üstüne kaldıramıyor.")
        elif not any(h.yanasmalar(("koy", g)) for g in plan.KENDI):
            out.append(f"{ad} yığını goal'e koyamaz: kaldırma kalkınca kıskaç geri çekiliyor, gövde goal'e önce çarpıyor.")
        if p.kiskac and yuk[i] and p.koy.get("pin") and not any(h.yanasmalar(("pin", g)) for g in ("red_left", "red_bottom")):
            out.append(f"{ad} pin'i kırmızı goal'lere koyamaz: gövdesi goal'e kıskacından önce çarpıyor.")
    return out
