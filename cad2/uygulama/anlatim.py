"""Maç anlatımı: gerçek sonuçlardan cümle kurar, istenirse Windows'un konuşma sesiyle okur.

Servis maç sürerken bilgi vermez; anlatım sonuç gelince o maçın ve etkinliğin verisinden yazılır, uydurma pozisyon anlatmaz.
"""
import re

from uygulama import dil
from uygulama.dil import C
from uygulama.jenerik import kazanan
from vexsim import gercek as R

ELEME = (6, 3, 4, 5)
SONRAKI = {6: "çeyrek finale", 3: "yarı finale", 4: "finale"}


def ad(v, n, sesli=False):
    """Takım yazısı: "22532V ORION"; seslendirmede yalnız adı (yoksa numarası)."""
    a = (v.get("adlar") or {}).get(n, "")
    if sesli:                                                # tamamı büyük adı ses harf harf okuyabiliyor
        return (a.title() if a.isupper() else a) or n
    return f"{n} {a}".strip()


def _ittifak(v, L, sesli):
    A = list(dict.fromkeys(ad(v, n, sesli) for n in L))
    return C("{a} ve {b}", a=", ".join(A[:-1]), b=A[-1]) if len(A) > 1 else "".join(A)


def seri(L, n):
    """Takımın son maçlarındaki art arda galibiyet sayısı."""
    s = 0
    for m in reversed([m for m in L if m["oynandi"] and m["tur"] != 1 and n in m["kirmizi"] + m["mavi"]]):
        if kazanan(m) != ("kirmizi" if n in m["kirmizi"] else "mavi"):
            break
        s += 1
    return s


def sonuc(v, m, tur_adi, sesli=False):
    """Biten maçın iki üç cümlelik anlatımı."""
    k = kazanan(m)
    if k is None:
        return []
    L = [x for x in v["maclar"] if x["etkinlik"] == m["etkinlik"]]
    oncesi = [x for x in L if x["oynandi"] and (R.tarih(x["saat"]) is None or R.tarih(m["saat"]) is None or R.tarih(x["saat"]) <= R.tarih(m["saat"]))]
    if k == "berabere":
        return [C("{m} berabere bitti.", m=tur_adi), C("Kırmızıda {a}, mavide {b}: iki ittifak da {p} puanda kaldı.", a=_ittifak(v, m["kirmizi"], sesli), b=_ittifak(v, m["mavi"], sesli), p=m["pk"])]
    kz, ky = (m["kirmizi"], m["mavi"]) if k == "kirmizi" else (m["mavi"], m["kirmizi"])
    ust, alt = max(m["pk"], m["pm"]), min(m["pk"], m["pm"])
    f = ust - alt
    T = [C("{m} kırmızı ittifakın!", m=tur_adi) if k == "kirmizi" else C("{m} mavi ittifakın!", m=tur_adi)]
    kim = _ittifak(v, kz, sesli)
    if f <= 5:
        T.append(C("Son ana kadar başa baş: {a}, {u} - {l} ile yalnız {f} puan farkla kazandı.", a=kim, u=ust, l=alt, f=f))
    elif alt == 0:
        T.append(C("{a} rakibine puan vermedi: {u} - 0.", a=kim, u=ust))
    elif f >= 60:
        T.append(C("{a} sahaya hükmetti: {u} - {l}.", a=kim, u=ust, l=alt))
    else:
        T.append(C("{a} maçı {u} - {l} kazandı.", a=kim, u=ust, l=alt))
    if m["tur"] in ELEME:
        if R.eleme(L)[m["tur"]][m["seri"]]["kazanan"] == k:
            T.append(C("Şampiyon belli oldu!") if m["tur"] == 5 else C("Kazanan ittifak {t} çıkıyor, {b} turnuvaya veda ediyor.", t=C(SONRAKI[m["tur"]]), b=_ittifak(v, ky, sesli)))
        return T
    if "no" in v:                                            # tek takımın kaydı: etkinliğin tümü bilinmez
        return T
    sira = {r["takim"]: r["sira"] for r in v.get("siralama") or [] if r["sira"]}
    cok = R.one_cikan(v["maclar"])[0]
    s, n = max((seri(oncesi, n), n) for n in kz)
    ort = lambda L: sum(sira[n] for n in L) / len(L) if L and all(n in sira for n in L) else None
    if cok and cok["id"] == m["id"]:
        T.append(C("Bu, etkinliğin en yüksek puanı!"))
    elif ort(kz) and ort(ky) and ort(kz) - ort(ky) >= 10:
        T.append(C("Sıralamada geride olan ittifaktan sürpriz galibiyet."))
    elif s >= 3:
        T.append(C("{a} art arda {n}. galibiyetini aldı.", a=ad(v, n, sesli), n=s))
    return T


def karsilasma(v, m, tur_adi, sesli=False):
    T = [C("Sırada {m} var.", m=tur_adi), C("Kırmızıda {a}, mavide {b}.", a=_ittifak(v, m["kirmizi"], sesli), b=_ittifak(v, m["mavi"], sesli))]
    if m["tur"] in SONRAKI:
        T.append(C("Kazanan {t} çıkacak, kaybeden elenecek.", t=C(SONRAKI[m["tur"]])))
    elif m["tur"] == 5:
        T.append(C("Kupa bu finalde sahibini bulacak!"))
    return T


class Anlatici:
    """Windows konuşma sesi; uygulama dilinde ses yoksa var() False döner."""

    def __init__(self):
        self.k, self.bakildi = None, False

    def _kur(self):
        if self.bakildi:
            return self.k
        self.bakildi = True
        try:
            from PySide6.QtTextToSpeech import QTextToSpeech
            for motor in ("winrt", "sapi"):
                if motor in QTextToSpeech.availableEngines():
                    k = QTextToSpeech(motor)
                    y = next((x for x in k.availableLocales() if x.name().startswith(dil.DIL)), None)
                    if y is not None:
                        k.setLocale(y)
                        k.setRate(.12)
                        self.k = k
                        break
        except (ImportError, RuntimeError):
            pass
        return self.k

    def var(self):
        return self._kur() is not None

    def soyle(self, cumleler):
        k = self._kur()
        if k is not None and cumleler:
            k.enqueue(re.sub(r"(\d+) - (\d+)", r"\1, \2", " ".join(cumleler)))

    def dur(self):
        if self.k is not None:
            self.k.stop()
