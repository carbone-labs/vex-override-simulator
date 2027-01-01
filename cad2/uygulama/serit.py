"""Sayfanın üstünde duran bildirim şeridi, kurtarma kopyası ve beklenmeyen hataların günlüğü."""
import json
import os
import platform
import sys
import time
import traceback

from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton

from uygulama import tema
from uygulama.dil import C
from vexsim.yer import PAKET, VERI

GUNLUK = os.path.join(VERI, "gunluk", "hata.txt")
KURTARMA = os.path.join(VERI, "gunluk", "kurtarma.json")


class Serit(QFrame):
    """Tek bildirim gösterir: göster(tür, yazı, [(düğme, işlev)])."""

    def __init__(self):
        super().__init__()
        self.setObjectName("serit")
        self.tur = None
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(16, 6, 8, 6)
        self.yazi = QLabel()
        self.yazi.setWordWrap(True)
        self.h.addWidget(self.yazi, 1)
        self.dugmeler = []
        self.hide()

    def goster(self, tur, yazi, dugmeler=(), kapat=True, ad=""):
        for b in self.dugmeler:
            b.hide()
            b.deleteLater()
        self.dugmeler, self.tur = [], ad or tur
        renk = dict(hata=tema.HATA, uyari=tema.UYARI).get(tur, tema.BILGI)
        self.setStyleSheet(f"#serit {{ background:{tema.PANEL}; border:0; border-left:4px solid {renk}; }}")
        self.yazi.setText(yazi)
        for t, fn in [*dugmeler, *([(C("Kapat"), None)] if kapat else [])]:
            b = QPushButton(t)
            b.clicked.connect(lambda _=False, fn=fn: (self.gizle(), fn and fn()))
            self.h.addWidget(b)
            self.dugmeler.append(b)
        self.show()

    def gizle(self, ad=None):
        """ad verilirse yalnız o bildirim açıksa kapanır."""
        if ad is None or self.tur == ad:
            self.tur = None
            self.hide()


def gunluge_yaz(tur, deger, iz):
    """Hatayı dosyaya ekler, rapor metnini döndürür."""
    from uygulama.ana import UYGULAMA
    metin = (f"{UYGULAMA} {time.strftime('%Y-%m-%d %H:%M:%S')}  Python {platform.python_version()}  {platform.platform()}  {'kurulu' if PAKET else 'kaynak'}\n"
             + "".join(traceback.format_exception(tur, deger, iz))).replace(os.path.expanduser("~"), "~")
    try:
        os.makedirs(os.path.dirname(GUNLUK), exist_ok=True)
        if os.path.exists(GUNLUK) and os.path.getsize(GUNLUK) > 500_000:
            os.replace(GUNLUK, GUNLUK + ".eski")
        with open(GUNLUK, "a", encoding="utf8") as f:
            f.write(metin + "\n")
    except OSError:
        pass
    return metin


def beklenmeyen(ana, tur, deger, iz):
    """Yakalanmamış hata: günlüğe yaz, şeritte göster."""
    metin = gunluge_yaz(tur, deger, iz)
    if sys.stderr is not None:
        print(metin, file=sys.stderr)
    if ana is not None:
        ana.serit.goster("hata", C("Beklenmeyen bir hata oldu: {neden}. Çalışmanı kaydedip programı yeniden açman iyi olur.", neden=f"{tur.__name__}: {str(deger)[:160]}"),
                         [(C("Hata raporunu kopyala"), lambda: QApplication.clipboard().setText(metin))])


# ---------------------------------------------------------------- kurtarma kopyası
def kurtarma_yaz(veri):
    try:
        os.makedirs(os.path.dirname(KURTARMA), exist_ok=True)
        with open(KURTARMA + ".tmp", "w", encoding="utf8") as f:
            json.dump(veri, f, ensure_ascii=False)
        os.replace(KURTARMA + ".tmp", KURTARMA)
    except OSError:
        pass


def kurtarma_oku():
    try:
        with open(KURTARMA, encoding="utf8") as f:
            v = json.load(f)
        return v if isinstance(v, dict) and {"klasor", "kodlar", "veri"} <= set(v) else None
    except (OSError, ValueError):
        return None


def kurtarma_sil():
    try:
        os.remove(KURTARMA)
    except OSError:
        pass
