"""Takım kaydı: yalnız bu bilgisayarda, takım başına takimlar/<no>.json (internet ve hesap yok; kişi adı tutulmaz).

  surum, no ("1234A"), ad, okul, sehir, robotlar [robot kimliği],
  otonomlar {"sağ": null | {proje: cad2'ye göre klasör, sira: projedeki robot sırası}, "sol": ...},
  maclar [{tarih, renk, taraf, ortak, rakipler, puan, rakip_puan, bonus, awp, sonuc}]
Otonom bir kopya değil, projeye bağlantıdır: projede kod değişince takımın otonomu da değişir.
"""
import json
import os
import re

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KLASOR = os.path.join(KOK, "takimlar")
PROJE_YERLERI = ("projeler", "otonom")
TARAFLAR = ("sağ", "sol")
SURUM = 1
SONUCLAR = ("kazandı", "berabere", "kaybetti", "bonus yok")
_YASAK = re.compile(r"(CON|PRN|AUX|NUL|COM\d|LPT\d)")          # Windows'un dosya adı olarak kabul etmediği adlar


def no_duzelt(no):
    """Takım numarasını büyük harfe çevirip denetler; uygun değilse ValueError."""
    no = str(no or "").strip().replace("ı", "I").upper()
    if not re.fullmatch(r"[A-Z0-9]{1,8}", no) or _YASAK.fullmatch(no):
        raise ValueError("Takım numarası yalnız harf ve rakamdan oluşmalı, en çok 8 karakter (örnek: 1234A).")
    return no


def _yol(no):
    return os.path.join(KLASOR, no_duzelt(no) + ".json")


def var(no):
    return os.path.exists(_yol(no))


class Takim:
    def __init__(self, no, ad="", okul="", sehir="", robotlar=(), otonomlar=None, maclar=()):
        self.no, self.ad, self.okul, self.sehir = no_duzelt(no), ad, okul, sehir
        self.robotlar = list(robotlar)
        self.otonomlar = {t: (otonomlar or {}).get(t) for t in TARAFLAR}
        self.maclar = list(maclar)

    def kaydet(self, yeni=False, eski_no=None):
        """yeni: aynı numara kayıtlıysa ValueError. eski_no: numara değiştiyse eski kaydın yerine geçer (geçmiş korunur)."""
        self.no = no_duzelt(self.no)
        eski_no = no_duzelt(eski_no) if eski_no else None
        if (yeni or (eski_no and eski_no != self.no)) and var(self.no):
            raise ValueError(f"{self.no} numaralı takım zaten kayıtlı.")
        os.makedirs(KLASOR, exist_ok=True)
        yol = _yol(self.no)
        gecici = yol + ".tmp"
        with open(gecici, "w", encoding="utf8") as f:
            json.dump(dict(surum=SURUM, no=self.no, ad=self.ad, okul=self.okul, sehir=self.sehir, robotlar=self.robotlar,
                           otonomlar=self.otonomlar, maclar=self.maclar), f, ensure_ascii=False, indent=2)
        os.replace(gecici, yol)                          # yarım yazılmış kayıt kalmasın
        if eski_no and eski_no != self.no:
            sil(eski_no)

    # ------------------------------------------------------------ maç
    def uye(self, taraf, ittifak):
        """Karsilasma kadrosundaki üye sözlüğü. Otonom yoksa ya da bağlantısı koptuysa ne yapılacağını söyleyen ValueError."""
        from .proje import Karsilasma, Proje
        b = self.otonomlar.get(taraf)
        coz = "Takımlar penceresinden yeniden seçin."
        if not b:
            raise ValueError(f"{self.no}: {taraf} taraf için otonom seçilmemiş. Takımlar penceresinden bir otonom seçin.")
        try:
            pr = Proje.ac(os.path.join(KOK, b["proje"]))
            i = int(b["sira"])
            r = pr.robotlar[i] if i >= 0 else None
            robot, yan = r["robot"], r["taraf"]
        except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
            raise ValueError(f"{self.no}: {taraf} otonomunun projesi açılamıyor ({_ad(b)}). {coz}") from e
        if yan != taraf:
            raise ValueError(f"{self.no}: '{pr.ad}' projesindeki robot artık {yan} tarafta, {taraf} tarafta değil. {coz}")
        if robot not in self.robotlar:
            raise ValueError(f"{self.no}: '{pr.ad}' projesindeki robot ({robot}) takımın robotları arasında yok. {coz}")
        try:
            return Karsilasma.uye(pr, i, ittifak, takim=self.no)
        except OSError as e:
            raise ValueError(f"{self.no}: {taraf} otonomunun kod dosyası okunamıyor ({pr.yol(i)}). {coz}") from e

    def ozet(self):
        n = len(self.maclar)
        say = lambda s: sum(m.get("sonuc") == s for m in self.maclar)
        return dict(oynadigi=n, galibiyet=say("kazandı"), beraberlik=say("berabere"), maglubiyet=say("kaybetti"), bonus_yok=say("bonus yok"),
                    awp=sum(bool(m.get("awp")) for m in self.maclar),
                    ortalama_puan=sum(m.get("puan") or 0 for m in self.maclar) / n if n else 0.0)


def _ad(b):
    return b.get("proje", "?") if isinstance(b, dict) else "?"


def oku(no):
    """Kayıtlı takım. Dosya yoksa ya da bozuksa ValueError."""
    try:
        with open(_yol(no), encoding="utf8") as f:
            v = json.load(f)
        return Takim(no, str(v.get("ad") or ""), str(v.get("okul") or ""), str(v.get("sehir") or ""),
                     [str(r) for r in v.get("robotlar") or []], v.get("otonomlar"),
                     [m for m in v.get("maclar") or [] if isinstance(m, dict)])
    except FileNotFoundError as e:
        raise ValueError(f"{no} numaralı takım kayıtlı değil.") from e
    except (OSError, ValueError, AttributeError, TypeError) as e:
        raise ValueError(f"{no} takımının kaydı okunamıyor: {e}") from e


def _sira(no):
    m = re.match(r"\d+", no)
    return (int(m[0]) if m else 10 ** 9, no)


def tara():
    """(okunan takımlar, okunamayan dosya adları). Bozuk dosya listeyi düşürmez, silinmez."""
    ok, bozuk = [], []
    for f in os.listdir(KLASOR) if os.path.isdir(KLASOR) else ():
        if f.lower().endswith(".json"):
            try:
                ok.append(oku(f[:-5]))
            except ValueError:
                bozuk.append(f)
    return sorted(ok, key=lambda t: _sira(t.no)), sorted(bozuk)


def liste():
    return tara()[0]


def sil(no):
    if var(no):
        os.remove(_yol(no))


def otonom_adaylari(robotlar, taraf):
    """projeler/ ve otonom/ altındaki projelerde robotu bu listede ve tarafı uyan otonomlar: [(etiket, {proje, sira})]"""
    out = []
    for yer in PROJE_YERLERI:
        kok = os.path.join(KOK, yer)
        for d in sorted(os.listdir(kok)) if os.path.isdir(kok) else ():
            try:
                with open(os.path.join(kok, d, "proje.json"), encoding="utf8") as f:
                    v = json.load(f)
                if v.get("mod") == "skills":             # Skills tek robotla oynanır, maça girmez
                    continue
                for i, r in enumerate(v["robotlar"]):
                    if r["taraf"] == taraf and r["robot"] in robotlar:
                        out.append((f"{v.get('ad') or d}  [{d} / {r['kod']}]", dict(proje=f"{yer}/{d}", sira=i)))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                continue                                 # proje değil ya da bozuk
    return out


def mac_ekle(kayitlar):
    """Biten maçı takımların geçmişine yazar. kayitlar: {takım no: maç kaydı}.
    Önce bütün takımlar okunur; biri okunamazsa hiçbirine yazılmaz (ValueError)."""
    takimlar = [(oku(no), dict(k)) for no, k in kayitlar.items()]
    for t, k in takimlar:
        t.maclar.append(k)
    for t, _ in takimlar:
        t.kaydet()
