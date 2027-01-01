"""Dosya yerleri. KOK: programla gelen, değişmeyen dosyalar (örnekler, saha, hazır robotlar).
VERI: kullanıcının projeleri, robotları, takımları, ölçümleri ve VEX Events anahtarı.

Kaynak koddan çalışırken ikisi aynı klasördür (cad2). Kurulu programda VERI = Belgeler\\Synapse: güncelleme ya da kaldırma oraya dokunmaz.
SYNAPSE_VERI ortam değişkeni verilirse VERI orasıdır (sınamalar için).
"""
import json
import os
import sys

PAKET = bool(getattr(sys, "frozen", False))
KOK = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _belgeler():
    """Belgeler klasörü (OneDrive'a taşınmışsa oradaki)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            d = os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0])
        if os.path.isdir(d):
            return d
    except (OSError, ImportError):
        pass
    return os.path.join(os.path.expanduser("~"), "Documents")


VERI = os.environ.get("SYNAPSE_VERI") or (os.path.join(_belgeler(), "Synapse") if PAKET else KOK)
os.environ["SYNAPSE_VERI"] = VERI                     # alt süreçler aynı yeri kullansın
ORNEKLER = os.path.join(KOK, "otonom")
PROJELER = os.path.join(VERI, "projeler")
# AXON'un modeli dağıtılan pakette ve depoda yoktur; dosyaları olan bilgisayarda robot listede görünür. SYNAPSE_AXONSUZ=1: yokmuş gibi (sınama).
AXON_VAR = os.path.exists(os.path.join(KOK, "vex3d", "assets", "chassis.stl")) and os.environ.get("SYNAPSE_AXONSUZ") != "1"
ROBOTLAR = ("assembly2", *(("axon",) if AXON_VAR else ()), "ornek_robot")          # programla gelen robotlar


def proje_yolu(goreli):
    """Takım kaydındaki 'projeler/ad' ya da 'otonom/ad' -> tam yol."""
    ust, _, ad = str(goreli).replace("\\", "/").partition("/")
    if ust == "otonom":
        return os.path.join(ORNEKLER, ad)
    return os.path.join(PROJELER, ad) if ust == "projeler" else os.path.join(VERI, goreli)


def ust_klasor(ust):
    return ORNEKLER if ust == "otonom" else PROJELER


def ornek_mi(klasor):
    """Klasör programla gelen örneklerden biri mi?"""
    a, b = (os.path.normcase(os.path.abspath(x)) for x in (klasor, ORNEKLER))
    return a == b or a.startswith(b + os.sep)


def isci_bagla():
    """Havuz işçisinin başlangıcı: uygulama aniden kapanırsa işçi de kapansın. (İşçi kuyruğun iki ucunu da açık tuttuğu için bunu kendiliğinden fark etmez.)"""
    import multiprocessing
    import threading
    ust = multiprocessing.parent_process()

    def bekle():
        ust.join()
        os._exit(0)
    if ust is not None:
        threading.Thread(target=bekle, daemon=True).start()


def ornek_awp():
    """İlk açılan örnek AWP projesi: bu bilgisayarda AXON yoksa örnek robotlu olan."""
    return os.path.join(ORNEKLER, "senaryo_AWP_assembly2_sag_" + ("axon_sol" if AXON_VAR else "ornek_robot_sol"))


def proje_adlari(ust):
    """'projeler' ya da 'otonom' altındaki klasörler; örneklerden robotu eksik olanlar çıkmaz."""
    if ust == "otonom":
        return ornekler()
    return sorted(os.listdir(PROJELER)) if os.path.isdir(PROJELER) else []


def ornekler():
    """Robotlarının hepsi bu bilgisayarda olan hazır projelerin klasör adları."""
    out = []
    for d in sorted(os.listdir(ORNEKLER)) if os.path.isdir(ORNEKLER) else ():
        try:
            with open(os.path.join(ORNEKLER, d, "proje.json"), encoding="utf8") as f:
                if all(r["robot"] in ROBOTLAR for r in json.load(f)["robotlar"]):
                    out.append(d)
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out
