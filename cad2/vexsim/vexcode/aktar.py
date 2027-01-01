"""VEXcode projesini tek kaynak metnine çevirir.

oku(yol): .cpp / .py dosyası, .v5cpp / .v5python proje dosyası. C++ projesinin include/ ve src/ dosyaları tek metinde birleşir:
başlıklar ilk geçtikleri yere, öbür .cpp dosyaları main'den önceye konur. vex.h gibi projede bulunmayan başlıklar olduğu gibi kalır.
"""
import json
import os
import re

SINIR = 2_000_000                                     # bayt; bir otonom projesi bunu aşmaz
_INC = re.compile(r'^[ \t]*#[ \t]*include[ \t]*["<]([^">\n]+)[">].*$', re.M)
_PRAGMA = re.compile(r"^[ \t]*#[ \t]*pragma[ \t]+once.*\n?", re.M)


class AktarHatasi(ValueError):
    pass


def _metin(yol):
    if os.path.getsize(yol) > SINIR:
        raise AktarHatasi("Dosya çok büyük.")
    with open(yol, "rb") as f:
        b = f.read()
    for k in ("utf-8-sig", "cp1254"):
        try:
            return b.decode(k).replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            pass
    raise AktarHatasi("Dosya okunamadı: metin değil.")


def _kok(yol):
    """main.cpp'nin proje klasörü (src'nin üstü)."""
    d = os.path.dirname(os.path.abspath(yol))
    return os.path.dirname(d) if os.path.basename(d).lower() == "src" else d


def _birlestir(ana):
    """main.cpp + projenin başlıkları ve öbür kaynakları -> (metin, birleşen dosya adları)"""
    kok, girdi, adlar = _kok(ana), set(), []

    def bul(ad, yer):
        for d in (yer, os.path.join(kok, "include"), os.path.join(kok, "src"), kok):
            p = os.path.abspath(os.path.join(d, ad))
            if os.path.isfile(p) and os.path.commonpath([p, kok]) == kok:            # proje dışındaki dosya okunmaz
                return p
        return None

    def ac(yol):
        anahtar = os.path.normcase(yol)
        if anahtar in girdi:
            return ""
        girdi.add(anahtar)
        adlar.append(os.path.basename(yol))

        def degis(m):
            p = None if os.path.basename(m[1]).lower() in ("vex.h", "v5.h", "v5_vcs.h") else bul(m[1], os.path.dirname(yol))
            if p is None:
                return m[0]
            ic = ac(p)
            return f"// ---- {os.path.basename(p)}\n{ic.rstrip()}\n// ---- {os.path.basename(yol)}" if ic.strip() else ""
        return _INC.sub(degis, _PRAGMA.sub("", _metin(yol)))

    src = os.path.join(kok, "src")
    obur = []
    if os.path.normcase(os.path.dirname(os.path.abspath(ana))) == os.path.normcase(src):          # yalnız VEXcode düzeninde: src/ altındaki her .cpp
        obur = [os.path.join(src, d) for d in sorted(os.listdir(src)) if d.lower().endswith((".cpp", ".cc")) and os.path.normcase(os.path.join(src, d)) != os.path.normcase(os.path.abspath(ana))]
        obur.sort(key=lambda p: "robot-config" not in p.lower())
    girdi.add(os.path.normcase(os.path.abspath(ana)))
    parca = [(os.path.basename(p), ac(p)) for p in obur]
    girdi.discard(os.path.normcase(os.path.abspath(ana)))
    ana_metin = ac(os.path.abspath(ana))
    if not parca:
        return ana_metin, adlar
    return "".join(f"// ==== {a}\n{t.rstrip()}\n\n" for a, t in parca if t.strip()) + f"// ==== {os.path.basename(ana)}\n" + ana_metin, adlar


def _main_bul(kok):
    for d in (os.path.join(kok, "src"), kok):
        for a in ("main.cpp", "main.cc"):
            if os.path.isfile(os.path.join(d, a)):
                return os.path.join(d, a)
    return None


def oku(yol):
    """-> dict(dil="cpp"|"py", metin, dosyalar)"""
    uz = os.path.splitext(yol)[1].lower()
    if uz in (".cpp", ".cc", ".h", ".hpp"):
        t, L = _birlestir(yol)
        return dict(dil="cpp", metin=t, dosyalar=L)
    if uz == ".py":
        return dict(dil="py", metin=_metin(yol), dosyalar=[os.path.basename(yol)])
    if uz in (".v5cpp", ".v5python", ".v5code"):
        try:
            v = json.loads(_metin(yol))
        except ValueError:
            v = None
        t = v.get("textContent") if isinstance(v, dict) else None
        if isinstance(v, dict) and (v.get("mode") == "Blocks" and not t):
            raise AktarHatasi("Bu bir blok projesi. VEXcode'da metne çevirip (Convert to Text) yeniden dene.")
        if isinstance(t, str) and t.strip():
            dil = "py" if uz == ".v5python" or str(v.get("textLanguage", "")).lower().startswith("py") else "cpp"
            return dict(dil=dil, metin=t.replace("\r\n", "\n"), dosyalar=[os.path.basename(yol)])
        kok = os.path.dirname(os.path.abspath(yol))
        m = _main_bul(kok)
        if m:
            sonuc = oku(m)
            return sonuc
        p = os.path.join(kok, "src", "main.py")
        if os.path.isfile(p):
            return oku(p)
        raise AktarHatasi("Bu proje dosyasının içinde kod bulunamadı. VEXcode'da kodu .cpp ya da .py olarak kaydedip onu seç.")
    raise AktarHatasi("Bu dosya türü desteklenmiyor. .cpp, .py, .v5cpp ya da .v5python seç.")
