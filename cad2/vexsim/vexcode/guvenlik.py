"""Robot kodunun bilgisayara dokunmasını önler. Kod başkasından gelen bir paylaşım dosyasından da çıkabilir.

Üç katman:
  1. derle(): çalıştırmadan önce ağaç denetimi. Python'un iç kapılarına giden adlar (çift alt çizgi, çerçeve nesneleri, simülasyonun kendisi) reddedilir.
  2. yerlesikler() ve modul(): kod yalnız burada sayılan yerleşikleri ve math / random'un açık adlarını görür.
  3. koru(): robotun iş parçacığında dosya, süreç, ağ ve modül yükleme çağrıları Python'un denetim kancasıyla durdurulur.
     İlk iki katmanda gözden kaçan bir yol olsa bile diske yazamaz, program açamaz.
"""
import ast
import builtins
import math
import random
import sys
import threading
import types

MODULLER = ("math", "random")
# kendi sınıfında tanımlanabilen özel yöntemler
_YONTEM = {f"__{a}__" for a in ("init str repr len bool int float index iter next contains getitem setitem delitem call enter exit eq ne lt le gt ge hash add radd "
                                "iadd sub rsub isub mul rmul imul truediv rtruediv itruediv floordiv rfloordiv mod rmod pow neg pos abs round").split()}
_YASAK = {"ctx", "gi_frame", "gi_code", "gi_yieldfrom", "cr_frame", "cr_code", "cr_await", "ag_frame", "ag_code", "f_back", "f_globals", "f_builtins", "f_locals",
          "f_code", "tb_frame", "tb_next", "mro", "tofile", "with_traceback"}
_ACIK = ("abs all any bin bool bytearray bytes callable chr classmethod complex dict divmod enumerate filter float format frozenset hash hex id int isinstance "
         "issubclass iter len list map max min next object oct ord pow property range repr reversed round set slice sorted staticmethod str sum super tuple zip "
         "None True False Ellipsis NotImplemented __build_class__").split()
_KESIK = ("open", "os.", "subprocess.", "socket.", "ctypes.", "shutil.", "winreg.", "_winapi.", "import", "marshal.", "pickle.", "mmap.", "msvcrt.", "glob.", "tempfile.",
          "urllib.", "http.", "ftplib.", "smtplib.", "webbrowser.", "code.", "gc.", "sys._getframe", "sys.addaudithook", "sys.setprofile", "sqlite3.", "cpython.")
_robot = set()                                             # robot kodu çalıştıran iş parçacıklarının kimlikleri
_kanca = False


class GuvenlikHatasi(Exception):
    def __init__(self, satir, ad):
        super().__init__(f"'{ad}' robot kodunda kullanılamaz (robotta böyle bir şey yok)")
        self.satir = satir


def ad_uygun(ad, ek=""):
    """ek: çevirmenin kendi adlarının öneki ("__v_")."""
    return ad not in _YASAK and ("__" not in ad or bool(ek) and ad.startswith(ek))


def derle(kaynak, dosya, ek="", kip="exec"):
    """Denetle ve derle. Yasak bir ad varsa GuvenlikHatasi (satırıyla)."""
    agac = ast.parse(kaynak, dosya, kip)
    yontem = {id(f) for s in ast.walk(agac) if isinstance(s, ast.ClassDef) for f in s.body if isinstance(f, ast.FunctionDef) and f.name in _YONTEM}
    ust = 1
    for n in ast.walk(agac):
        ust = getattr(n, "lineno", ust)
        if isinstance(n, (ast.Match, ast.AsyncFunctionDef, ast.Await, ast.AsyncFor, ast.AsyncWith)):
            raise GuvenlikHatasi(ust, "match" if isinstance(n, ast.Match) else "async")
        if id(n) in yontem:
            continue
        if isinstance(n, ast.Attribute):
            if n.attr == "__init__" and isinstance(n.value, (ast.Call, ast.Name)):          # super().__init__(...), Ust.__init__(self)
                continue
            adlar = [n.attr]
        else:
            adlar = [getattr(n, a, None) for a in ("id", "name", "asname", "arg", "module", "rest")] + list(getattr(n, "names", ()) if isinstance(n, (ast.Global, ast.Nonlocal)) else ())
        for ad in adlar:
            if isinstance(ad, str) and ad != "__name__" and not ad_uygun(ad, ek):
                raise GuvenlikHatasi(ust, ad)
    return compile(agac, dosya, kip)


def _adli(f):
    def g(o, ad, *a):
        if not isinstance(ad, str) or not ad_uygun(str(ad)):
            raise AttributeError(f"'{ad}' robot kodunda kullanılamaz")
        return f(o, str(ad), *a)
    return g


def _tur(*a):
    if len(a) != 1 or isinstance(a[0], type):
        raise TypeError("type() burada yalnız bir değerin türünü sormak için kullanılabilir")
    return type(a[0])


def yerlesikler():
    b = {a: getattr(builtins, a) for a in _ACIK}
    b.update({a: x for a, x in vars(builtins).items() if isinstance(x, type) and issubclass(x, BaseException)})
    b.update(getattr=_adli(getattr), hasattr=_adli(hasattr), setattr=_adli(setattr), type=_tur)
    return b


def modul(ad):
    """math ya da random'un yalnız belgelenmiş adları (random._os gibi iç modüller görünmez)."""
    m = types.ModuleType(ad)
    k = {"math": math, "random": random}[ad]
    m.__dict__.update({a: getattr(k, a) for a in (dir(math) if k is math else k.__all__) if not a.startswith("_") and a != "SystemRandom"})
    return m


def sade(x):
    """API'den koda dönen değer: yalnız düz Python değeri (numpy sayısı dosyaya yazabilen yöntemler taşır)."""
    if x is None or type(x) in (bool, int, float, str):
        return x
    if isinstance(x, (list, tuple)):
        return type(x)(sade(y) for y in x) if type(x) in (list, tuple) else tuple(sade(y) for y in x)
    if hasattr(x, "item"):
        return x.item()
    return None


def _qt_cagrisi(olay, veri):
    """PySide6 yerleşik import'u kendi işleviyle değiştirir; o işlev, yüklü bir modülü isteyen her C çağrısında (re.sub gibi) çağıran çerçeveye bakar.
    Çerçeveyi isteyen yalnız o dosya ise zararsızdır: robot kodunun dosya adı her zaman farklıdır ve çerçeve koda dönmez."""
    return olay == "sys._getframe" and bool(veri) and veri[0].f_code.co_filename.replace("\\", "/").startswith("shibokensupport/")


def _denetim(olay, veri):
    if _robot and threading.get_ident() in _robot and olay.startswith(_KESIK) and not _qt_cagrisi(olay, veri):
        raise PermissionError("robot kodu bilgisayardaki dosyalara, programlara ve ağa erişemez")


class koru:
    """with koru(): bu iş parçacığında robot kodu çalışıyor."""

    def __enter__(self):
        global _kanca
        if not _kanca:
            sys.addaudithook(_denetim)
            _kanca = True
        self.kim = threading.get_ident()
        _robot.add(self.kim)

    def __exit__(self, *a):
        _robot.discard(self.kim)
