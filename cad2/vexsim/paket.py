"""Paylaşım dosyası (.synapse): bir proje ya da eklenmiş bir robot, tek dosyada. İçi zip'tir.

  paket.json            {bicim, tur "proje"|"robot", ad, robotlar [kimlik]}
  proje/                proje.json + kod dosyaları
  robotlar/<kimlik>/    robot.json + *.stl (yalnız takımın eklediği robotlar; hazır robotlar zaten herkeste var)
  olcumler/<kimlik>.json  yalnız istenirse

Dosya başkasından gelebilir. Açarken yalnız beklenen adlar alınır, boyut sınırlanır, robot tanımındaki yazılar ve sayılar denetlenir;
kod dosyaları yalnız simülasyonda, vexcode/guvenlik.py denetiminden geçerek çalışır.
"""
import json
import math
import os
import re
import shutil
import zipfile

from . import olcum
from .proje import ROBOTLAR, Proje
from .robots import kayitli
from .yer import PROJELER

UZANTI, BICIM = ".synapse", 1
EN_COK_DOSYA, EN_COK_BOYUT, EN_COK_KOD = 120, 300 * 2 ** 20, 2 * 2 ** 20
_KIMLIK = re.compile(r"[a-z0-9_]{1,48}")
_KOD = re.compile(r"[\w][\w .()+-]{0,78}\.(cpp|h|py)", re.I)
_STL = re.compile(r"(govde|teker\d{1,2}|grup\d{1,2})\.stl")
_YAZI = re.compile(r"[\w .,:;+()/'%°-]{0,200}")


class PaketHatasi(ValueError):
    pass


# ---------------------------------------------------------------- yazma
def _robot_ekle(z, kimlik, olcumlu):
    d = os.path.join(kayitli.ROBOT_KLASORU, kimlik)
    v = kayitli.oku(kimlik)
    v["kaynak"] = os.path.basename(str(v.get("kaynak") or "").replace("\\", "/"))       # bilgisayardaki klasör yolu paylaşılmasın
    z.writestr(f"robotlar/{kimlik}/robot.json", json.dumps(v, ensure_ascii=False, indent=1))
    for f in sorted(os.listdir(d)):
        if _STL.fullmatch(f):
            z.write(os.path.join(d, f), f"robotlar/{kimlik}/{f}")
    if olcumlu:
        _olcum_ekle(z, kimlik)


def _olcum_ekle(z, kimlik):
    o = olcum.oku(kimlik)
    if o:
        z.writestr(f"olcumler/{kimlik}.json", json.dumps(o, ensure_ascii=False, indent=1))


def _yaz(yol, fn):
    gec = yol + ".tmp"
    try:
        with zipfile.ZipFile(gec, "w", zipfile.ZIP_DEFLATED) as z:
            fn(z)
        os.replace(gec, yol)
    finally:
        if os.path.exists(gec):
            os.remove(gec)


def proje_yaz(yol, klasor, olcumlu=False):
    """Diskteki projeyi robotlarıyla birlikte paketler."""
    pr = Proje.ac(klasor)
    ek = [r for r in dict.fromkeys(r["robot"] for r in pr.robotlar)]

    def fn(z):
        z.writestr("paket.json", json.dumps(dict(bicim=BICIM, tur="proje", ad=pr.ad, robotlar=[r for r in ek if r not in ROBOTLAR]), ensure_ascii=False))
        z.writestr("proje/proje.json", json.dumps({k: v for k, v in pr.veri.items() if k != "disaridan"}, ensure_ascii=False, indent=2))
        for i, r in enumerate(pr.robotlar):
            z.writestr("proje/" + r["kod"], pr.kaynak(i))
        for r in ek:
            if r not in ROBOTLAR:
                _robot_ekle(z, r, olcumlu)
            elif olcumlu:
                _olcum_ekle(z, r)
    _yaz(yol, fn)


def robot_yaz(yol, kimlik, olcumlu=False):
    def fn(z):
        z.writestr("paket.json", json.dumps(dict(bicim=BICIM, tur="robot", ad=kayitli.oku(kimlik)["ad"], robotlar=[kimlik]), ensure_ascii=False))
        _robot_ekle(z, kimlik, olcumlu)
    _yaz(yol, fn)


# ---------------------------------------------------------------- okuma
def _denetle(v, yol="", derin=0):
    """JSON içindeki her yazı düz, her sayı sonlu olmalı (tanım simülasyonun saha dosyasına yazılır)."""
    if derin > 12:
        raise PaketHatasi("Dosya bozuk: robot tanımı çok iç içe.")
    if isinstance(v, dict):
        for k, x in v.items():
            _denetle(str(k), yol, derin + 1)
            _denetle(x, f"{yol}.{k}", derin + 1)
    elif isinstance(v, list):
        if len(v) > 5000:
            raise PaketHatasi("Dosya bozuk: robot tanımı çok uzun.")
        for x in v:
            _denetle(x, yol, derin + 1)
    elif isinstance(v, str):
        if not _YAZI.fullmatch(v):
            raise PaketHatasi(f"Dosya bozuk: robot tanımında izin verilmeyen karakter ({yol.strip('.') or v[:20]}).")
    elif isinstance(v, (int, float)) and not isinstance(v, bool):
        if not math.isfinite(v) or abs(v) > 1e9:
            raise PaketHatasi(f"Dosya bozuk: geçersiz sayı ({yol.strip('.')}).")


def _duz(x):
    """Ekranda görünen ad: < ve > olmadan (pencereler biçimli yazı sanıp dosya ya da ağ adresi açmasın)."""
    return "".join(c for c in str(x) if c.isprintable() and c not in "<>")[:80].strip()


def _stl_uygun(b):
    """İkili STL: başlıktaki üçgen sayısı dosya boyuyla uyuşmalı."""
    return len(b) >= 84 and 84 + 50 * int.from_bytes(b[80:84], "little") == len(b)


def _oku(yol):
    """Paketin denetlenmiş içeriği: (künye, {ad: bayt})."""
    try:
        with zipfile.ZipFile(yol) as z:
            L = [i for i in z.infolist() if not i.is_dir()]
            if len(L) > EN_COK_DOSYA or sum(i.file_size for i in L) > EN_COK_BOYUT:
                raise PaketHatasi("Dosya çok büyük; Synapse paylaşım dosyası gibi görünmüyor.")
            D, kalan = {}, EN_COK_BOYUT
            for i in L:
                p = i.filename.split("/")
                uygun = i.filename == "paket.json" or len(p) == 2 and (p[0] == "proje" and (p[1] == "proje.json" or _KOD.fullmatch(p[1])) or
                                                                      p[0] == "olcumler" and p[1].endswith(".json") and _KIMLIK.fullmatch(p[1][:-5])) or \
                    len(p) == 3 and p[0] == "robotlar" and _KIMLIK.fullmatch(p[1]) and (p[2] == "robot.json" or _STL.fullmatch(p[2]))
                if not uygun:
                    raise PaketHatasi(f"Dosyada beklenmeyen bir içerik var ({i.filename[:60]}); açılmadı.")
                sinir = min(kalan, EN_COK_BOYUT if p[-1].endswith(".stl") else EN_COK_KOD)
                with z.open(i) as f:                       # bildirilen boyuta güvenme: sınırdan fazlasını okuma
                    b = f.read(sinir + 1)
                if len(b) > sinir:
                    raise PaketHatasi("Dosya çok büyük; Synapse paylaşım dosyası gibi görünmüyor.")
                kalan -= len(b)
                D[i.filename] = b
        k = json.loads(D["paket.json"])
        if not isinstance(k, dict) or k.get("tur") not in ("proje", "robot"):
            raise KeyError("tur")
    except (zipfile.BadZipFile, KeyError, ValueError, RuntimeError, NotImplementedError, EOFError) as e:
        if isinstance(e, PaketHatasi):
            raise
        raise PaketHatasi("Bu dosya bir Synapse paylaşım dosyası değil ya da bozuk.") from e
    if k.get("bicim") != BICIM:
        raise PaketHatasi("Bu dosya Synapse'in daha yeni bir sürümüyle hazırlanmış. Programı güncelleyin.")
    return k, D


def _json(D, ad):
    try:
        v = json.loads(D[ad])
    except (KeyError, ValueError) as e:
        raise PaketHatasi(f"Dosya bozuk: {ad} okunamıyor.") from e
    if not isinstance(v, dict):
        raise PaketHatasi(f"Dosya bozuk: {ad} okunamıyor.")
    return v


def _proje_denetle(D, robotlar):
    v = _json(D, "proje/proje.json")
    try:
        R = v["robotlar"]
        if not 1 <= len(R) <= 2 or v.get("awp", "6/2") not in ("6/2", "7/3") or not 1 <= float(v.get("sure_s", 15)) <= 120:
            raise ValueError("robotlar")
        for r in R:
            _denetle({k: x for k, x in r.items() if k != "gorev"})
            if not _KOD.fullmatch(r["kod"]) or "proje/" + r["kod"] not in D or r["taraf"] not in ("sağ", "sol"):
                raise ValueError("kod")
            if not all(abs(float(r["baslangic"][k])) <= 1000 for k in ("x", "y", "yon_derece")):
                raise ValueError("baslangic")
            if r["robot"] not in ROBOTLAR and r["robot"] not in robotlar:
                raise PaketHatasi(f"Dosyada '{r['robot']}' robotunun tanımı yok; gönderenden yeniden istemek gerekir.")
            D["proje/" + r["kod"]].decode("utf8")
            r["gorev"] = _duz(r.get("gorev", ""))
        v["ad"] = _duz(v.get("ad") or "") or "Paylaşılan proje"
    except PaketHatasi:
        raise
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        raise PaketHatasi("Dosya bozuk: proje tanımı eksik ya da hatalı.") from e
    return v


def _bos_ad(kok, ad):
    d, n = ad, 1
    while os.path.exists(os.path.join(kok, d)):
        n += 1
        d = f"{ad}_{n}"
    return d


def _ayni(kimlik, v, D):
    """Bu bilgisayardaki aynı kimlikli robot, gelenle birebir aynı mı?"""
    try:
        e = kayitli.oku(kimlik)
        if {k: x for k, x in e.items() if k != "kaynak"} != {k: x for k, x in v.items() if k != "kaynak"}:
            return False
        for ad, b in D.items():
            p = ad.split("/")
            if p[0] == "robotlar" and p[1] == kimlik and p[2].endswith(".stl"):
                with open(os.path.join(kayitli.ROBOT_KLASORU, kimlik, p[2]), "rb") as f:
                    if f.read() != b:
                        return False
        return True
    except (OSError, ValueError):
        return False


def ac(yol):
    """Paketi bu bilgisayara ekler. Dönen: dict(tur, ad, klasor (proje) | None, robotlar {eski kimlik: yeni kimlik}, yeni [yeni eklenen kimlikler]).
    Hiçbir kayıt ezilmez; bir şey ters giderse eklenen her şey geri alınır."""
    k, D = _oku(yol)
    gelen = {}
    for ad in D:
        p = ad.split("/")
        if p[0] == "robotlar" and p[2] == "robot.json":
            v = gelen[p[1]] = _json(D, ad)
            _denetle({a: x for a, x in v.items() if a not in ("ad", "kaynak")})
            for a in ("ad", "kaynak"):                         # yalnız ekranda görünen yazılar
                v[a] = _duz(v.get(a) or p[1])
    for ad, b in D.items():
        p = ad.split("/")
        if p[0] == "robotlar" and (p[1] not in gelen or p[2].endswith(".stl") and not _stl_uygun(b)):
            raise PaketHatasi("Dosya bozuk: robotun 3B modeli okunamıyor.")
    veri = _proje_denetle(D, gelen) if k["tur"] == "proje" else None
    if k["tur"] == "robot" and not gelen:
        raise PaketHatasi("Dosya bozuk: içinde robot yok.")
    esle, yeni, eklenen = {}, [], []
    try:
        os.makedirs(kayitli.ROBOT_KLASORU, exist_ok=True)
        for kimlik, v in gelen.items():
            if _ayni(kimlik, v, D):
                esle[kimlik] = kimlik
                continue
            y = kimlik if kimlik not in ROBOTLAR and not os.path.exists(os.path.join(kayitli.ROBOT_KLASORU, kimlik)) else _bos_ad(kayitli.ROBOT_KLASORU, kimlik + "_2")
            d = os.path.join(kayitli.ROBOT_KLASORU, y)
            os.makedirs(d)
            eklenen.append(d)
            for ad, b in D.items():
                p = ad.split("/")
                if p[0] == "robotlar" and p[1] == kimlik:
                    with open(os.path.join(d, p[2]), "wb") as f:
                        f.write(b)
            if y != kimlik:                                    # aynı adlı iki robot listede ayırt edilsin
                with open(os.path.join(d, "robot.json"), "w", encoding="utf8") as f:
                    json.dump(dict(v, ad=f"{v.get('ad', kimlik)} ({y.rsplit('_', 1)[-1]})"), f, ensure_ascii=False, indent=1)
            _sina(y)
            esle[kimlik] = y
            yeni.append(y)
            o = f"olcumler/{kimlik}.json"
            if o in D:                                         # ölçüm yalnız yeni eklenen robota yazılır; kendi ölçümün değişmez
                m = _json(D, o)
                _denetle(m)
                if isinstance(m.get("ayar"), dict):
                    olcum.kaydet(y, m.get("olcu") or {}, m["ayar"], m.get("sonuc") or {}, bool(m.get("acik")))
        klasor = None
        if veri is not None:
            for r in veri["robotlar"]:
                r["robot"] = esle.get(r["robot"], r["robot"])
            veri["disaridan"] = True                           # kodu, kullanıcı izin verene kadar hiçbir sayfada çalışmaz
            os.makedirs(PROJELER, exist_ok=True)
            taban = re.sub(r"[^\w-]+", "_", str(veri.get("ad") or "paylasilan"))[:40].strip("_").lower() or "paylasilan"
            klasor = os.path.join(PROJELER, _bos_ad(PROJELER, taban))
            os.makedirs(klasor)
            eklenen.append(klasor)
            with open(os.path.join(klasor, "proje.json"), "w", encoding="utf8") as f:
                json.dump(veri, f, ensure_ascii=False, indent=2)
            for r in veri["robotlar"]:
                with open(os.path.join(klasor, r["kod"]), "wb") as f:
                    f.write(D["proje/" + r["kod"]])
    except BaseException as e:
        for d in eklenen:
            shutil.rmtree(d, ignore_errors=True)
        for y in yeni:
            olcum.sil(y)
        if isinstance(e, PaketHatasi) or not isinstance(e, Exception):
            raise
        raise PaketHatasi(f"Dosya açılamadı: {e}") from e
    return dict(tur=k["tur"], ad=_duz(k.get("ad") or ""), klasor=klasor, robotlar=esle, yeni=yeni)


def _sina(kimlik):
    """Gelen robot simülasyonda kurulabiliyor mu?"""
    from .arena import Arena
    try:
        Arena([kimlik], pieces=False, visual=False, olcum=False)
    except Exception as e:
        raise PaketHatasi(f"Dosyadaki robot simülasyonda kurulamadı: {e}") from e
