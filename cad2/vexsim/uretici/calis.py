"""Plan -> simülasyonda ayarlanmış kod. Ayrı süreçlerde çalıştırılabilir (yalnız düz veri alır/verir)."""
import math

from vexsim.game import Match

from . import kod, plan

_mac = {}


def _mac_al(robotlar, yuk, esik):
    k = (tuple(robotlar), tuple(yuk), esik)
    if k not in _mac:
        _mac.clear()
        _mac[k] = Match(list(robotlar), [(-.05, -1.4, math.pi / 2), (-1.4, .9, 0.0)], preload=list(yuk), visual=False, awp=esik)
    return _mac[k]


def baslik(robotlar, taraf, i, pl, sure):
    y = plan.ozet(pl)[i].translate(str.maketrans("çğıöşüÇĞİÖŞÜ→", "cgiosuCGIOSU>")).replace(">", "->")
    return [f"Senaryo uretici: {kod.ROBOT_AD.get(robotlar[i], robotlar[i])} - {'SAG = alt duvar' if taraf == 'sağ' else 'SOL = sol duvar'}",
            f"Gorev     : {y}", f"Son is    : ~{sure:.1f} s (iki robot birlikte)",
            "Yer hesabi: donus jiroskopla, mesafe tekerden; kod sahadaki yerini bilmez"]


def proje_verisi(robotlar, yuk, esik, pl, dil, ad="Üretilen AWP"):
    uz = "cpp" if dil == "cpp" else "py"
    R = []
    for i, r in enumerate(robotlar):
        (x, y), yon = pl["D"][i]["bas"]
        R.append(dict(robot=r, taraf=("sağ", "sol")[i], baslangic=dict(x=round(float(x), 4), y=round(float(y), 4), yon_derece=round(math.degrees(yon), 2)),
                      on_yukleme=bool(yuk[i]), kod=f"{r}{'2' if i and robotlar[0] == r else ''}_main.{uz}", dil=dil, gorev=plan.ozet(pl)[i]))
    return dict(ad=ad, surum=1, oyun="override", sure_s=15, awp=esik, robotlar=R)


def ogret(robotlar, yuk, esik, profiller, pl, dil="cpp", tur=5):
    """Planı sürerek sabitleri bul, kodu yaz, kodun kendisini bir kez koş.
    -> dict(kaynak={0, 1}, awp, puan, neden, son=son işin bittiği an, hata=en büyük kıskaç hatası mm)"""
    from vexsim.vexcode.interp import Runner
    M = _mac_al(robotlar, yuk, esik)
    H = [plan.Harita(profiller[r], t) for r, t in zip(robotlar, ("sağ", "sol"))]
    AD = [plan.adimlar(H[i], pl["D"][i], pl["W"][i]) for i in (0, 1)]
    st = [(float(d["bas"][0][0]), float(d["bas"][0][1]), float(d["bas"][1])) for d in pl["D"]]
    duz, O, en = [None, None], None, None
    for t in range(tur):
        M.reset(st)
        O = [kod.Ogretmen(M, i, profiller[robotlar[i]], AD[i], duz[i]) for i in (0, 1)]
        M.seconds = 19.0                                      # 15 s'yi aşan planın da bütün sabitleri bulunsun
        try:
            kod.ogretmen_kos(M, O, sure=19.0, dur=True)
        finally:
            M.seconds = 15.0
        if any(-1 not in o.yer for o in O):
            return dict(kaynak=None, awp=False, puan=0, neden=["plan 15 saniyeye sığmıyor"], son=19.0, hata=99.0, temas=0.0,
                        olay=[(0, f"r{o.i}: {len(o.ad)} adımın {max(o.yer, default=0)}. adımında kaldı, yer {o.poz()}") for o in O] + M.events)
        for o in O:
            o.carpma = {ad: next((e[0] for e in M.events if e[1].startswith(f"r{o.i} ") and f"{ad} toggle'a çarptı" in e[1]), None) for ad in ("left", "bottom")}
        hata = max(o.hatalar() for o in O)
        duz = [o.duzelt for o in O]
        if t > 0 and (en is None or hata < en[0]):            # bu turun sabitleri bu turun hareketini birebir verir
            en = (hata, [dict(o.sabit) for o in O], max(max(o.bitis.values(), default=0) for o in O))
        if t > 0 and hata < 3:
            break
    hata, sabit, son = en
    K = {i: kod.yaz(robotlar[i], ("sağ", "sol")[i], AD[i], sabit[i], dil, baslik(robotlar, ("sağ", "sol")[i], i, pl, son),
                    profiller[robotlar[i]].kazanc) for i in (0, 1)}
    M.reset(st)
    uz = "cpp" if dil == "cpp" else "py"
    r = Runner(M, [(i, f"r{i}.{uz}", K[i]) for i in (0, 1)]).run()
    son = max([e[0] for e in M.events if "oturdu" in e[1]] or [0])
    return dict(kaynak=K, awp=r["awp"], puan=r["puan"], neden=r["neden"], son=son, hata=round(hata, 1), temas=r["robot_robot_temas_s"],
                olay=[e for e in M.events if any(w in e[1] for w in ("kıskaç", "oturdu", "çarptı", "İHLAL", "DEVR", "CEZA", "HATA", "kavrandı"))])


def dene(robotlar, yuk, esik, pl, kaynak, dil, tohumlar):
    """Hazır kodu başlangıç hatasıyla (uygulamadaki 100 deneme testiyle aynı: ±1 cm, ±1°, duvara yaslıysa yalnız duvar boyunca) dene.
    -> [(tohum, awp, puan, neden)]"""
    import numpy as np

    from uygulama.isci import JITTER
    from vexsim.proje import Proje
    from vexsim.vexcode.interp import Runner
    M = _mac_al(robotlar, yuk, esik)
    P = Proje(".", proje_verisi(robotlar, yuk, esik, pl, dil))
    M.reset(P.baslangiclar())
    duvar = [M.duvar_ekseni(i) for i in (0, 1)]
    out = []
    for t in tohumlar:
        M.reset(P.baslangiclar(JITTER, np.random.default_rng(t), duvar))
        r = Runner(M, [(i, f"r{i}.{'cpp' if dil == 'cpp' else 'py'}", kaynak[i]) for i in (0, 1)]).run()
        out.append((t, bool(r["awp"]), r["puan"], r["neden"]))
    return out


def profil_isi(ad):
    from .profil import olc
    return ad, olc(ad)


def ara_isi(robotlar, yuk, esik, profiller):
    """-> (adaylar, açıklama)"""
    from vexsim.game import AWP_ESIK
    H = [plan.Harita(profiller[r], t) for r, t in zip(robotlar, ("sağ", "sol"))]
    for h, t in zip(H, ("sağ", "sol")):
        if not h.baslangiclar_oz():
            return [], f"{kod.ROBOT_AD.get(h.p.ad, h.p.ad)} için {t} tarafta kurala uygun başlangıç yeri bulunamadı"
    A = plan.ara(H, [i for i in (0, 1) if yuk[i]], AWP_ESIK[esik])
    if A and not A[0]["awp"] and A[0]["tahmin"][2] <= 0:
        A = []
    engel = " ".join(engeller(H, yuk))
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
