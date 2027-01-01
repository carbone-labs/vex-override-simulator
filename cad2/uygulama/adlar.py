"""Simülasyonun kısa adlarını ekranda okunur metne (Türkçe ya da İngilizce) çevirir. Yalnız gösterim içindir; vexsim'deki olay metinleri değişmez."""
import re

from uygulama import dil
from uygulama.dil import C

YER = {"left": "sol", "right": "sağ", "top": "üst", "bottom": "alt"}
RENK = {"red": "kırmızı", "blue": "mavi", "neu": "nötr"}
KOTU = ("HATA", "İHLAL", "DEVRİLDİ", "CEZA", "AWP YOK")
UYARI = ("OTURMADI", "KAVRANAMADI", "UYARI", "NÖTR sayıldı", "rulodan düştü", "henüz kıskaca ulaşmamıştı", "ama kıskaç kapalı")
IYI = ("oturdu", "kavrandı", "AWP KAZANILDI")


def goal_adi(n):
    """red_left -> kırmızı sol, center -> orta"""
    if n == "center":
        return C("orta")
    r, y = n.split("_")
    return f"{C(RENK[r])} {C(YER[y])}"


def YER_AD(n):
    """left -> sol"""
    return C(YER[n])


def RENK_AD(s):
    """1 / -1 / 0 -> kırmızı / mavi / nötr"""
    return C({1: "kırmızı", -1: "mavi"}.get(s, "nötr"))


def okunur(x, robot=str, kimlikler=None):
    return dil.birim(_okunur(x, robot, kimlikler))


def _okunur(x, robot=str, kimlikler=None):
    """Olay ya da neden metni -> okunur metin. robot(i): i. robotun ekrandaki adı; kimlikler: {robot kimliği: adı}."""
    if dil.DIL == "en":
        from uygulama.ceviri_en import olay
        return olay(x, robot, kimlikler)
    x = re.sub(r"temas: r(\d)_\w+", lambda m: f"temas: {robot(int(m[1]))}", x)
    x = re.sub(r"\br(\d) \(\w+\)", lambda m: robot(int(m[1])), x)
    x = re.sub(r"\br(\d)\b", lambda m: robot(int(m[1])), x)
    x = re.sub(r": (left|right|top|bottom) toggle'a çarptı \([^)]*\) -> arkaya dönüyor, (\S+) yüz sahaya gelecek",
               lambda m: f": {YER[m[1]]} toggle'a çarptı, {dict(KIRMIZI='kırmızıya', MAVİ='maviye').get(m[2], m[2])} dönüyor", x)
    x = re.sub(r"\b(left|right|top|bottom) toggle (KIRMIZI|MAVİ) konuma oturdu",
               lambda m: f"{YER[m[1]]} toggle {'kırmızı' if m[2] == 'KIRMIZI' else 'mavi'} oldu", x)
    x = re.sub(r"\b(left|right|top|bottom)(?= toggle)", lambda m: YER[m[1]], x)
    x = re.sub(r"\btg_(left|right|top|bottom)\b", lambda m: f"{YER[m[1]]} toggle", x)
    x = re.sub(r"\b((?:red|blue|neu)_(?:left|right|top|bottom)|center) goal'üne", lambda m: f"{goal_adi(m[1])} goal'e", x)
    x = re.sub(r"\b(?:red|blue|neu)_(?:left|right|top|bottom)\b(?: goal\b)?", lambda m: f"{goal_adi(m[0].split()[0])} goal", x)
    x = re.sub(r"yukleyici_(kırmızı|mavi)_(alt|ust)\w*", lambda m: f"{m[1]} {dict(alt='alt', ust='üst')[m[2]]} yükleyici", x)
    x = re.sub(r"\bust yükleyici(?=ye|deki)", "üst yükleyici", x)
    x = x.replace("sabit saha parçası (goal tabanı/duvar küpası)", "goal tabanı ya da duvar küpası")
    x = x.replace(", alttaki pin'in üst yarımı bardağın koyu yarısında kaldı", "")
    x = re.sub(r"\bstack(\d+)\b", r"yığın \1", x)
    x = re.sub(r"\bpin(\d+)\b", r"pin \1", x)
    for k, ad in (kimlikler or {}).items():
        x = re.sub(rf"\b{re.escape(k)}\b", lambda m, ad=ad: ad, x)
    return re.sub(r"^goal (\d/\d)$", r"dolu goal \1", x)


def bas_buyuk(x):
    if dil.DIL == "en":
        return x[:1].upper() + x[1:]
    return {"i": "İ"}.get(x[:1], x[:1].upper()) + x[1:]


def tur(x):
    """Ham olay metninin türü: kotu, uyari, iyi, soluk (yalnız temas) ya da boş."""
    for ad, k in (("kotu", KOTU), ("uyari", UYARI), ("iyi", IYI)):
        if any(s in x for s in k):
            return ad
    return "soluk" if any(k in x for k in (" temas: ", " ruloya girdi", " kıskaca ulaştı")) else ""
