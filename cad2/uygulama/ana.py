"""VEX Otonom Simülatörü: ana pencere (sol menü + sayfalar) ve Kod sayfası.

Kod düzenle -> Çalıştır -> aynı sahada gerçek fizikle izle. Her robotun kodu ayrı panelde, çalışan satır sarı; zaman akışındaki
her görevin kodu panelde etiketlidir. Öbür sayfalar: sayfalar.py, mac_pencere.py, uretici_pencere.py, takim_pencere.py.
"""
import concurrent.futures as cf
import json
import math
import os
import re
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from PySide6.QtCore import QSettings, QSize, Qt, QTimer                             # noqa: E402
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter                             # noqa: E402
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,  # noqa: E402
                               QFileDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMenu, QMessageBox, QProgressBar, QPushButton, QSizePolicy, QSlider, QSplitter, QStackedWidget, QStatusBar,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from uygulama import dil, isci, tema                                                 # noqa: E402
from uygulama.adlar import okunur                                                    # noqa: E402
from uygulama.akis import ZamanAkisi                                                 # noqa: E402
from uygulama.dil import C, hata, sayi                                               # noqa: E402
from uygulama.editor import CodeEditor                                               # noqa: E402
from uygulama.oynatici import Oynatici                                               # noqa: E402
from uygulama.saha import KAMERALAR, SahaView                                        # noqa: E402
from uygulama.simge import simge                                                     # noqa: E402
from uygulama.skills_ayar import GpsDialog                                             # noqa: E402
from uygulama.skor import GoalListesi, OlayListesi, Tabela                           # noqa: E402
from vexsim.proje import ROBOTLAR, Proje, yerlesim_kontrol                           # noqa: E402
from vexsim.game import AWP_ESIK, tutucu                                             # noqa: E402
from vexsim.arena import robot_class                                                  # noqa: E402
from vexsim.robots import kayitli                                                    # noqa: E402
from vexsim.vexcode.gps import oku as gps_oku                                            # noqa: E402
from vexsim.vexcode.interp import CppError, derle                                           # noqa: E402

ORNEKLER = os.path.join(KOK, "otonom")
PROJELER = os.path.join(KOK, "projeler")
ROBOT_AD = {"assembly2": "Assembly 2", "axon": "AXON", **kayitli.liste()}


def robot_listesi():
    """Yerleşik + kayıtlı robotların kimlikleri (adlar ROBOT_AD'de tazelenir)."""
    k = kayitli.liste()
    ROBOT_AD.update(k)
    return [*ROBOTLAR, *k]


# =============================================================================== robot paneli
class RobotPanel(QFrame):
    """Bir robotun başlığı + başlangıç konumu + o an yaptığı görev + kod düzenleyicisi + robot ekranı çıktısı."""

    def __init__(self, ana, i):
        super().__init__()
        self.ana, self.i = ana, i
        self.setProperty("panel", "1")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 8, 0, 0)
        v.setSpacing(5)
        h = QHBoxLayout()
        h.setContentsMargins(14, 0, 14, 0)
        self.baslik, self.alt = QLabel(), QLabel()
        self.baslik.setFont(tema.baslik(18))
        self.baslik.setStyleSheet(f"color:{tema.BASLIK}")
        self.alt.setStyleSheet(f"color:{tema.SOLUK}")
        self.alt.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)         # uzun yazı paneli genişletmesin
        h.addWidget(self.baslik)
        h.addWidget(self.alt, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(5)
        self.sx, self.sy, self.sa = (QDoubleSpinBox() for _ in range(3))
        for sb, lo, hi, st, suf, dec in ((self.sx, -1.8, 1.8, .005, " m", 3), (self.sy, -1.8, 1.8, .005, " m", 3),
                                         (self.sa, -180, 180, 1, "°", 1)):
            sb.setRange(lo, hi)
            sb.setSingleStep(st)
            sb.setSuffix(suf)
            sb.setDecimals(dec)
            sb.setKeyboardTracking(False)
            sb.setMinimumWidth(78)
            sb.valueChanged.connect(self._konum_degisti)
        for t, sb in ((C("Başlangıç x"), self.sx), ("y", self.sy), (C("yön"), self.sa)):
            x = QLabel(t)
            x.setStyleSheet(f"color:{tema.SOLUK}")
            h.addWidget(x)
            h.addWidget(sb, 1)
        self.b_gps = QPushButton("GPS")
        self.b_gps.setToolTip(C("Robotun GPS sensörü"))
        self.b_gps.clicked.connect(lambda: self.ana.gps_ayarla(self.i))
        h.addWidget(self.b_gps)
        v.addLayout(h)
        self.durum = QLabel()                   # görev ve robotun durumu
        self.durum.setContentsMargins(14, 0, 14, 0)
        self.durum.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)        # her karede değişen yazı yerleşimi oynatmasın
        v.addWidget(self.durum)
        self.ed = CodeEditor(punto=ana.ayar_al("punto", 13, int))
        self.ed.textChanged.connect(lambda: self._sessiz or self.ana.kod_degisti(self.i))
        self.ed.gorev_tiklandi.connect(lambda no: self.ana.gorev_sec(self.i, no))
        self.takip = True                   # çalışan satırı kaydırarak izle (kullanıcı bu panelde yazarken kapalı)
        self._sessiz = True
        v.addWidget(self.ed, 1)
        self.ekran = QListWidget()
        self.ekran.setMaximumHeight(32)
        self.ekran.setStyleSheet("QListWidget::item { padding:2px 14px; border:0; }")
        self.ekran.setFont(tema.kod(12))
        self.ekran.setToolTip(C("Brain.Screen.print çıktısı (robot ekranı)"))
        v.addWidget(self.ekran)

    def yukle(self, pr):
        r = pr.robotlar[self.i]
        self.baslik.setText(ROBOT_AD.get(r["robot"], r["robot"]))
        self.alt.setText(f"{C(r['taraf'])}, {r['kod']}")
        self.alt.setToolTip(r.get("gorev", ""))
        self._sessiz = True
        self.ed.dil_ayarla("py" if r["kod"].lower().endswith(".py") else "cpp")
        self.ed.setPlainText(pr.kaynak(self.i))
        self.ed.document().setModified(False)
        self.konum_goster(*pr.baslangic(self.i))
        self._sessiz = False

    def konum_goster(self, x, y, yaw):
        self._sessiz, eski = True, self._sessiz
        self.sx.setValue(x)
        self.sy.setValue(y)
        self.sa.setValue(math.degrees(math.atan2(math.sin(yaw), math.cos(yaw))))
        self._sessiz = eski

    def _konum_degisti(self):
        if not self._sessiz:
            self.ana.konum_ayarla(self.i, self.sx.value(), self.sy.value(), math.radians(self.sa.value()), bitti=True)


# =============================================================================== yeni proje
class YeniProjeDialog(QDialog):
    def __init__(self, parent, skills=False):
        super().__init__(parent)
        self.setWindowTitle(C("Yeni proje"))
        f = QFormLayout(self)
        self.ad = QLineEdit(C("Yeni otonom"))
        f.addRow(C("Proje adı"), self.ad)
        self.dil = QComboBox()
        self.dil.addItems(["VEXcode C++", "VEXcode Python"])
        f.addRow(C("Dil"), self.dil)
        self.mod = QComboBox()
        self.mod.addItem(C("Maç otonomu (15 saniye)"), "")
        self.mod.addItem(C("Skills otonomu (60 saniye, tek robot)"), "skills")
        f.addRow(C("Otonom türü"), self.mod)
        self.awp = QComboBox()
        self.awp.addItem(C("6 yarım, 2 goal (normal etkinlik)"), "6/2")
        self.awp.addItem(C("7 yarım, 3 goal (Dünya Şampiyonası'na doğrudan eleme)"), "7/3")
        f.addRow(C("AWP eşiği"), self.awp)
        self.satirlar, self.robotlar = [], robot_listesi()
        for i, (varsay, taraf) in enumerate((("assembly2", "sağ"), ("axon", "sol"))):
            rb, tb, pb = QComboBox(), QComboBox(), QCheckBox(C("ön yükleme pin'i"))
            rb.addItems([ROBOT_AD[r] for r in self.robotlar] + ([C("(robot yok)")] if i else []))
            rb.setCurrentIndex(ROBOTLAR.index(varsay))
            for t in ("sağ", "sol"):
                tb.addItem(C(t), t)
            tb.setCurrentIndex(tb.findData(taraf))
            rb.currentIndexChanged.connect(lambda _, rb=rb, pb=pb: self._pin(rb, pb))
            self._pin(rb, pb)
            h = QHBoxLayout()
            for w in (rb, tb, pb):
                h.addWidget(w)
            f.addRow(f"Robot r{i}", h)
            self.satirlar.append((rb, tb, pb))
        self.mod.currentIndexChanged.connect(self._mod_degisti)
        if skills:
            self.mod.setCurrentIndex(self.mod.findData("skills"))
        f.addRow(QLabel(C("Taraf: sağ = alt duvar, sol = sol duvar (kırmızı ittifak). Kılavuz (SG1): her çeyrekte bir robot.\n"
                        "Kod şablonu robotun port yapılandırmasıyla gelir (otonom/PORTLAR.md).\n"
                        "Başlangıç konumları kurala uygun varsayılan yere konur; sahada sürükleyerek ayarlayın.")))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _mod_degisti(self):
        """Skills: tek robot, kırmızı istasyonun yanındaki (sol) çeyrekte başlar; AWP yok."""
        sk = self.mod.currentData() == "skills"
        self.awp.setEnabled(not sk)
        rb, tb, pb = self.satirlar[0]
        tb.setCurrentIndex(tb.findData("sol" if sk else "sağ"))
        tb.setEnabled(not sk)
        for w in self.satirlar[1]:
            w.setEnabled(not sk)
        if sk:
            pb.setChecked(pb.isEnabled())             # RSC2.3: Skills'te ön yükleme pin'i kullanılır
        if not sk:
            self._pin(self.satirlar[1][0], self.satirlar[1][2])

    def _pin(self, rb, pb):
        r = self.robotlar[rb.currentIndex()] if rb.currentIndex() < len(self.robotlar) else None
        axon = r is not None and tutucu(r) is not None        # kıskacı olan her robot
        pb.setEnabled(axon)
        pb.setChecked(r == "axon")
        pb.setToolTip("" if axon else C("Bu robotun kıskacı yok"))

    def veri(self):
        # kılavuza uygun (SG1) varsayılan başlangıçlar: sağ = alt duvar, sol = sol duvar (örnek senaryolardaki yerler)
        varsayilan = {("assembly2", "sağ"): (-0.05, -1.631, 90.0), ("assembly2", "sol"): (-1.631, -0.05, 0.0),
                      ("axon", "sağ"): (0.91, -1.59, 90.0), ("axon", "sol"): (-1.59, 0.91, 0.0)}
        robotlar, sayac = [], {}
        uz = "py" if self.dil.currentIndex() == 1 else "cpp"
        sk = self.mod.currentData() == "skills"
        for rb, tb, pb in self.satirlar[:1] if sk else self.satirlar:
            if rb.currentIndex() >= len(self.robotlar):
                continue
            r = self.robotlar[rb.currentIndex()]
            sayac[r] = sayac.get(r, 0) + 1
            x, y, a = varsayilan.get((r, tb.currentData())) or kayitli.baslangic(r, tb.currentData())
            robotlar.append(dict(robot=r, taraf=tb.currentData(), baslangic=dict(x=x, y=y, yon_derece=a),
                                 on_yukleme=pb.isChecked(), kod=f"{r}{'' if sayac[r] == 1 else sayac[r]}_main.{uz}", dil=uz, gorev=""))
        return dict(ad=self.ad.text().strip() or C("Yeni otonom"), surum=1, oyun="override", sure_s=60 if sk else 15,
                    **(dict(mod="skills") if sk else dict(awp=self.awp.currentData())), robotlar=robotlar)


def sablon(robot, taraf):
    """Robotun örnek dosyasındaki port yapılandırması + boş otonom."""
    if robot in ROBOTLAR:
        ornek = os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol", f"{robot}_main.cpp")
        src = open(ornek, encoding="utf8").read()
        i = src.index("// ============================ robot-config")
        j = src.index("// ============================ ayarlar")
        cfg = src[i:j].rstrip()
        pin = "  PinKiskac.set(false);              // on yukleme pin'i kiskacta\n" if robot == "axon" else "  Kiskac.set(false);\n"
        imu = True
    else:
        c = kayitli.oku(robot).get("kiskac")
        pin = f"  Kiskac.set({'false' if c['acik_true'] else 'true'});                 // kiskac kapali\n" if c and c["tur"] == "pnomatik" else ""
        cfg, imu = kayitli.cpp_ayar(robot), bool(kayitli.oku(robot)["surus"]["imu_port"])
    kal = """  Imu.calibrate();
  while (Imu.isCalibrating()) {
    wait(50, msec);
  }
""" if imu else ""
    return f"""/*  {ROBOT_AD[robot]} - otonom ({taraf} taraf)  */
#include "vex.h"

using namespace vex;

{cfg}

// ============================ ayarlar =======================================
const double ILERI_MM = 300;

void pre_auton(void) {{
{kal}{pin}}}

void autonomous(void) {{
  Brain.Timer.clear();
  Surus.setStopping(brake);
  Surus.setTimeout(2, seconds);
  Surus.driveFor(forward, ILERI_MM, mm, 50, velocityUnits::pct);
  Brain.Screen.print("bitti %.1f s", Brain.Timer.time(sec));
}}

void usercontrol(void) {{
  while (true) {{
    wait(20, msec);
  }}
}}

int main() {{
  Competition.autonomous(autonomous);
  Competition.drivercontrol(usercontrol);
  pre_auton();
  while (true) {{
    wait(100, msec);
  }}
}}
"""


def sablon_py(robot, taraf):
    """Robotun Python örneğindeki port yapılandırması + boş otonom."""
    if robot in ROBOTLAR:
        ornek = os.path.join(ORNEKLER, "senaryo_A_python", f"{robot}_main.py")
        src = open(ornek, encoding="utf8").read()
        i = src.index("# ============================ robot-config")
        j = src.index("# ============================ ayarlar")
        cfg = src[i:j].rstrip()
        pin = "pin_kiskac.set(False)             # on yukleme pin'i kiskacta" if robot == "axon" else "kiskac.set(False)"
        imu = True
    else:
        c = kayitli.oku(robot).get("kiskac")
        pin = f"kiskac.set({not c['acik_true']})             # kiskac kapali" if c and c["tur"] == "pnomatik" else ""
        cfg, imu = kayitli.py_ayar(robot), bool(kayitli.oku(robot)["surus"]["imu_port"])
    kal = "imu.calibrate()\nwhile imu.is_calibrating():\n    wait(50, MSEC)\n" if imu else ""
    return f"""# {ROBOT_AD[robot]} - otonom ({taraf} taraf), VEXcode Python
from vex import *

{cfg}

# ============================ ayarlar =====================================
ILERI_MM = 300


def autonomous():
    brain.timer.clear()
    surus.set_stopping(BRAKE)
    surus.set_timeout(2, SECONDS)
    surus.drive_for(FORWARD, ILERI_MM, MM, 50, PERCENT)
    brain.screen.print("bitti", round(brain.timer.time(SECONDS), 1), "s")


def driver_control():
    while True:
        wait(20, MSEC)


# ============================ mac oncesi (pre_auton) ======================
{kal}{pin}

competition = Competition(driver_control, autonomous)
"""


# =============================================================================== test sonuç penceresi
class TestPenceresi(QDialog):
    def __init__(self, ana, pr, sonuclar, oz):
        super().__init__(ana)
        self.ana, self.pr, self.sonuclar = ana, pr, sorted(sonuclar, key=lambda x: x[0])
        self.setWindowTitle(C("100 deneme testi - {ad}", ad=pr.ad))
        self.resize(980, 620)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 20, 24, 20)
        nom = next((r for t, s, r in self.sonuclar if t == 0), None)
        sk = pr.skills
        tam = lambda r: r["puan"] >= nom["puan"] if sk and nom else r["awp"]          # Skills: hatasız koşunun puanına ulaşan deneme
        yuzde = 100 * sum(tam(r) for t, s, r in self.sonuclar if t) / max(1, oz["n"]) if sk else oz["awp_yuzde"]
        renk = tema.IYI if yuzde >= 95 else (tema.UYARI if yuzde >= 80 else tema.HATA)
        bas = QLabel(C("Ortalama {o} puan, tam puan alan deneme: %{n}", o=sayi(oz["puan_ort"], 1), n=f"{yuzde:.0f}") if sk
                     else C("AWP başarısı: %{n}", n=f"{oz['awp_yuzde']:.0f}"))
        bas.setFont(tema.baslik(30))
        bas.setStyleSheet(f"color:{renk}")
        v.addWidget(bas)
        v.addWidget(QLabel(C("{n} deneme, başlangıç hatası ±{cm} cm, ±{a}°", n=oz["n"], cm=f"{isci.JITTER[0] * 100:.0f}", a=f"{math.degrees(isci.JITTER[1]):.0f}") + "\n"
                           + C("Puan: ortalama {o}, en az {a}, en çok {b}", o=sayi(oz["puan_ort"], 1), a=oz["puan_min"], b=oz["puan_max"]) + "\n"
                           + (C("Hatasız çalışma: {p} puan", p=nom["puan"] if nom else "-") if sk else C("Hatasız çalışma: {awp}, {p} puan", awp=C("AWP") if nom and nom["awp"] else C("AWP yok"), p=nom["puan"] if nom else "-"))))
        if oz["nedenler"]:
            v.addWidget(QLabel(C("Başarısızlık nedenleri (bir denemede birden çok olabilir):")))
            for n, k in oz["nedenler"]:
                v.addWidget(QLabel("    " + C("{neden}: {k} deneme", neden=okunur(n, ana.robot_adi, ROBOT_AD), k=k)))
        v.addWidget(QLabel(C("Bir satıra çift tıklayın: o denemeyi aynı başlangıç hatasıyla sahada izleyin.")))
        tb = QTableWidget(len(self.sonuclar), 5)
        tb.setHorizontalHeaderLabels([C(x) for x in ("Deneme", "Orta alan" if sk else "AWP", "Puan", "Yarım / goal", "Neden")])
        tb.verticalHeader().hide()
        tb.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        for row, (t, s, r) in enumerate(self.sonuclar):
            vals = [C("hatasız") if t == 0 else f"#{t}", C("evet") if r.get("ortada" if sk else "awp") else C("HAYIR"), str(r["puan"]),
                    f"{r.get('yarim', '-')} / {r.get('goal', '-')}", "; ".join(okunur(x, ana.robot_adi, ROBOT_AD) for x in (r.get("neden") or []) + (r.get("ayrinti") or []))]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if not tam(r):
                    it.setBackground(QColor(tema.HATA_ARKA))
                tb.setItem(row, c, it)
        tb.cellDoubleClicked.connect(lambda row, _: self._izle(row))
        v.addWidget(tb, 1)

    def _izle(self, row):
        t, starts, r = self.sonuclar[row]
        if self.pr is not self.ana.pr:
            QMessageBox.information(self, C("Başka proje açık"), C("Bu denemeler '{ad}' projesinin. İzlemek için önce o projeyi açıp testi yeniden çalıştırın.", ad=self.pr.ad))
            return
        self.ana.denemeyi_izle(t, starts)


# =============================================================================== ana pencere
SAYFALAR = (("ana", "Ana sayfa"), ("kod", "Kod"), ("mac", "Maç"), ("sk", "Skills"), ("ur", "Otonom üretici"), ("rob", "Robotlar"), ("tak", "Takımlar"),
            ("ger", "Gerçek maçlar"))
ALT_SAYFALAR = (("kil", "Kılavuz"), ("ay", "Ayarlar"))


class Kisalan(QLabel):
    """Sığmayan metni sonuna üç nokta koyarak gösteren etiket."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(QColor(tema.BASLIK))
        p.drawText(self.rect(), int(Qt.AlignLeft | Qt.AlignVCenter), self.fontMetrics().elidedText(self.text(), Qt.ElideRight, self.width()))


class Ana(Oynatici, QMainWindow):
    def __init__(self, klasor=None, devir=None, sayfa=None):
        """devir: (proje, maç) dil ya da görünüm değişince eski pencereden alınır, saha yeniden kurulmaz."""
        super().__init__()
        self.ayar = QSettings("VEXSim", "OtonomSimulator")
        self.setWindowTitle(C("VEX Otonom Simülatörü"))
        self.pr = self.mac = self.kos = None
        self.kimlikler = ROBOT_AD
        self._devredildi = False
        self.paneller = []
        self.calisiyor = False
        self.tek_satir = False
        self.saat = None
        self.son_satirlar = None
        self.izlenen = None                 # izlenen test denemesinin numarası
        self.gecici_baslangic = None        # test denemesini izlerken projeyi değiştirmeyen başlangıçlar
        self.kod_eski = False               # kod, çalışan programdan farklı
        self.havuz = None
        self.isler = []
        self._json_degisti = False
        self.n_olay = 0
        self.canli_hata = {}                # robot -> (satır, ileti): yazılan kod derlenmiyor, eski kod oynuyor
        self._kur()
        self.oynatici_kur()
        if devir is not None:
            self.pr, self.mac = devir
            self.saha.mac_ayarla(self.mac)
        self.zam = QTimer(self, interval=15, timeout=self._dongu)
        self.zam.start()
        self.canli_zam = QTimer(self, singleShot=True, interval=700, timeout=self._canli_oynat)    # yazma durunca derle + oynat
        klasor = klasor or self.ayar.value("son_proje") or os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        if not os.path.exists(os.path.join(klasor, "proje.json")):
            klasor = os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        ornek = os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        if not self.proje_ac(klasor) and not self.proje_ac(ornek):      # son proje açılmıyorsa uygulama örnekle açılsın
            sys.exit(1)
        self.sayfa(sayfa or ("ana" if self.ayar_al("acilis", "ana") == "ana" else "kod"))

    def ayar_al(self, ad, varsay, tur=str):
        """Kayıtlı ayar; tur bool ise "1"/"0" olarak saklanır."""
        v = self.ayar.value(ad)
        if v is None:
            return varsay
        return str(v) == "1" if tur is bool else tur(v)

    def ayar_yaz(self, ad, v):
        self.ayar.setValue(ad, ("1" if v else "0") if isinstance(v, bool) else v)

    # ------------------------------------------------------------------ arayüz
    def _kur(self):
        self.a = {}

        def act(ad, text, kisayol, fn, tip=""):
            a = self.a[ad] = QAction(C(text), self)
            if kisayol:
                a.setShortcut(QKeySequence(kisayol))
            tip = C(tip or text)
            a.setToolTip(f"{tip} ({kisayol})" if kisayol else tip)
            a.triggered.connect(lambda *_: fn())
            self.addAction(a)
            return a
        act("yeni", "Yeni proje", "Ctrl+N", self.yeni_proje)
        act("ac", "Aç", "Ctrl+O", self.proje_sec, "Proje klasörü aç")
        act("kaydet", "Kaydet", "Ctrl+S", self.kaydet)
        act("farkli", "Farklı kaydet", "Ctrl+Shift+S", self.farkli_kaydet)
        act("robot", "Robot ekle (CAD'den)...", "Ctrl+Shift+N", self.robot_ekle)
        act("uret", "AWP kodu üret...", "Ctrl+G", self.awp_uret)
        act("mac", "2'ye 2 maç...", "Ctrl+M", self.mac_ac)
        act("skills", "Skills...", "Ctrl+K", lambda: self.sayfa("sk"))
        act("takim", "Takımlar...", "Ctrl+T", self.takimlar)
        act("kilavuz", "Kılavuz", "F1", lambda: self.sayfa("kil"))
        self.a_calis = act("calis", "Çalıştır", "F5", lambda: self._kisayol("calistir"), "Kodu derle, baştan başlat")
        self.a_dur = act("dur", "Duraklat", "F6", lambda: self._kisayol("duraklat_devam"), "Duraklat / devam")
        self.a_satir = act("satir", "Bir satır", "F10", self.bir_satir, "Bir sonraki kod satırına kadar ilerle")
        self.a_bastan = act("bastan", "Baştan", "Ctrl+R", self.bastan, "0. saniyeye dön (duraklatılmış)")
        self.a_yer = act("yer", "Yerleşim", "", self.yerlesim_modu, "Robotları sahada sürükleyerek yerleştir")
        self.a_yer.setCheckable(True)
        self.a_test = act("test", "100 deneme", "", lambda: self.test_baslat(100), "Başlangıç hatasıyla 100 kez çalıştır, AWP yüzdesini ver")
        self.a_video = act("video", "Video kaydet", "", self.video_kaydet, "Saha + kod videosu (mp4)")
        self.a_awp = {}
        for a_, t in (("6/2", "6 yarım, 2 goal (normal etkinlik)"), ("7/3", "7 yarım, 3 goal (Dünya Şampiyonası'na doğrudan eleme)")):
            a = self.a_awp[a_] = QAction(C(t), self)
            a.setCheckable(True)
            a.triggered.connect(lambda _, a_=a_: self.awp_ayarla(a_))

        kok = QWidget()
        h = QHBoxLayout(kok)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        h.addWidget(self._menu_kur())
        self.yigin = QStackedWidget()
        h.addWidget(self.yigin, 1)
        self.setCentralWidget(kok)
        self.sayfalar = {"kod": self._kod_sayfasi()}
        self.yigin.addWidget(self.sayfalar["kod"])
        self.sb = QStatusBar()
        self.sb.setSizeGripEnabled(False)
        self.setStatusBar(self.sb)
        self.ilerleme = QProgressBar()
        self.ilerleme.setFixedWidth(260)
        self.ilerleme.hide()
        self.sb.addPermanentWidget(self.ilerleme)

    def _menu_kur(self):
        m = QFrame()
        m.setProperty("panel", "1")
        m.setFixedWidth(176)
        v = QVBoxLayout(m)
        v.setContentsMargins(0, 18, 0, 6)
        v.setSpacing(0)
        for t, px, renk in ((C("VEX Otonom"), 18, tema.BASLIK), (C("Simülatörü"), 13, tema.SOLUK)):
            x = QLabel(t)
            x.setFont(tema.baslik(px, px > 14))
            x.setStyleSheet(f"color:{renk}; padding-left:18px")
            v.addWidget(x)
        v.addSpacing(18)
        self.menu = {}
        g = QButtonGroup(self)
        for L in (SAYFALAR, ALT_SAYFALAR):
            if L is ALT_SAYFALAR:
                v.addStretch()
                c = QFrame()
                c.setFixedHeight(1)
                c.setStyleSheet(f"background:{tema.CIZGI}")
                v.addWidget(c)
                v.addSpacing(6)
            for ad, t in L:
                b = self.menu[ad] = QPushButton("  " + C(t))
                b.setProperty("menu", "1")
                b.setCheckable(True)
                b.setIcon(simge(ad))
                b.setIconSize(QSize(22, 22))
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _, ad=ad: self.sayfa(ad))
                g.addButton(b)
                v.addWidget(b)
        return m

    def dugme(self, a, ana=False, menu=None):
        """QAction'a bağlı düğme (yazısı ve açık/kapalı durumu eylemle birlikte değişir)."""
        b = QToolButton()
        b.setToolButtonStyle(Qt.ToolButtonTextOnly)
        if menu is not None:
            b.setText(a)
            b.setMenu(menu)
            b.setPopupMode(QToolButton.InstantPopup)
        else:
            b.setDefaultAction(a)
        if ana:
            b.setProperty("ana", "1")
        return b

    @staticmethod
    def cubuk(yuk=50):
        w = QFrame()
        w.setProperty("panel", "1")
        w.setFixedHeight(yuk)
        h = QHBoxLayout(w)
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(6)
        return w, h

    def ornek_menusu(self):
        m = QMenu(self)
        for d in sorted(os.listdir(ORNEKLER)):
            if os.path.exists(os.path.join(ORNEKLER, d, "proje.json")):
                m.addAction(d).triggered.connect(lambda _=False, d=d: self.proje_ac(os.path.join(ORNEKLER, d)) and self.sayfa("kod"))
        return m

    def _kod_sayfasi(self):
        s = QWidget()
        v = QVBoxLayout(s)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(1)
        w, h = self.cubuk(52)
        self.proje_adi, self.proje_durum = Kisalan(), QLabel()
        self.proje_adi.setFont(tema.baslik(18))
        self.proje_adi.setStyleSheet(f"color:{tema.BASLIK}")
        self.proje_adi.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.proje_durum.setStyleSheet(f"color:{tema.SOLUK}")
        h.addWidget(self.proje_adi, 1)
        h.addWidget(self.proje_durum)
        h.addSpacing(8)
        for k in ("ac", "kaydet", "farkli", "yeni"):
            h.addWidget(self.dugme(self.a[k]))
        m = QMenu(self)
        for a in self.a_awp.values():
            m.addAction(a)
        self.b_awp = self.dugme(C("AWP eşiği"), menu=m)
        self.b_ornek = self.dugme(C("Örnekler"), menu=self.ornek_menusu())
        h.addWidget(self.b_ornek)
        h.addWidget(self.b_awp)
        h.addSpacing(14)
        for k in ("yer", "video", "test"):
            h.addWidget(self.dugme(self.a[k]))
        v.addWidget(w)

        self.orta = orta = QSplitter(Qt.Horizontal)
        orta.setHandleWidth(3)
        sol_w = QWidget()
        sv = QVBoxLayout(sol_w)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(0)
        self.skor = Tabela(False)
        sv.addWidget(self.skor)
        self.sol = sol = QSplitter(Qt.Vertical)
        sol.setHandleWidth(3)
        self.saha = SahaView()
        self.saha.kamera_adi = self.ayar_al("kamera", "Genel")
        self.saha.kamera_sifirla()
        self.saha.adlar_acik = self.ayar_al("adlar", True, bool)
        self.saha.golge = self.ayar_al("golge", False, bool)
        self.saha.etiketler = self._etiketler
        self.saha.robot_tasindi.connect(lambda i, x, y, a: self.konum_ayarla(i, x, y, a))
        self.saha.tasima_bitti.connect(self._tasima_bitti)
        sol.addWidget(self.saha)
        alt = QWidget()
        av = QVBoxLayout(alt)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(1)
        w, h = self.cubuk(48)
        h.addWidget(self.dugme(self.a_calis, True))
        for a in (self.a_dur, self.a_bastan, self.a_satir):
            h.addWidget(self.dugme(a))
        h.addSpacing(8)
        self.hiz = QSlider(Qt.Horizontal)
        self.hiz.setRange(1, 40)
        self.hiz.setMinimumWidth(60)
        self.hiz.setMaximumWidth(120)
        self.hiz_lbl = QLabel()
        self.hiz_lbl.setMinimumWidth(38)
        self.hiz.valueChanged.connect(self._hiz_degisti)
        self.hiz.setToolTip(C("Oynatma hızı (0,1x - 4x)"))
        h.addWidget(self.hiz, 1)
        h.addWidget(self.hiz_lbl)
        self.hiz.setValue(self.ayar_al("hiz", 10, int))
        self._hiz_degisti()
        self.her_satir = QCheckBox(C("Her satırda dur"))
        self.her_satir.setChecked(self.ayar_al("her_satir", False, bool))
        h.addWidget(self.her_satir)
        self.canli = QCheckBox(C("Anlık oynat"))
        self.canli.setToolTip(C("Kod değişince (yazma durunca) kendiliğinden derle ve maçı baştan oynat.\n"
                                "Kod derlenmiyorsa hatalı satır işaretlenir, son çalışan kod oynamaya devam eder."))
        self.canli.setChecked(self.ayar_al("canli", True, bool))
        self.canli.toggled.connect(self._canli_degisti)
        h.addWidget(self.canli)
        h.addStretch(1)
        m = QMenu(self)
        for ad in KAMERALAR:
            m.addAction(C(ad)).triggered.connect(lambda _=False, ad=ad: self.saha.kamera(ad))
        m.addSeparator()
        self.a_golge = m.addAction(C("Gölgeler"))
        self.a_golge.setCheckable(True)
        self.a_golge.setChecked(self.saha.golge)
        self.a_golge.toggled.connect(self._golge)
        h.addWidget(self.dugme(C("Kamera"), menu=m))
        av.addWidget(w)
        w, h = self.cubuk(42)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        self.alt_yigin = QStackedWidget()
        g = QButtonGroup(self)
        self.akis, self.olaylar, self.goaller = ZamanAkisi(), OlayListesi(), GoalListesi()
        for k, (t, x) in enumerate((("Zaman akışı", self.akis), ("Olaylar", self.olaylar), ("Goal'ler", self.goaller))):
            b = QPushButton(C(t))
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.setChecked(k == 0)
            b.clicked.connect(lambda _, k=k: self.alt_yigin.setCurrentIndex(k))
            g.addButton(b)
            h.addWidget(b)
            self.alt_yigin.addWidget(x)
        h.addStretch()
        x = QLabel(C("Göreve tıkla: kodu işaretlenir. Zamana tıkla: maç o ana sarılır."))
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px; padding-right:14px")
        x.setMinimumWidth(10)
        h.addWidget(x)
        av.addWidget(w)
        av.addWidget(self.alt_yigin, 1)
        sol.addWidget(alt)
        sol.setStretchFactor(0, 4)
        sol.setStretchFactor(1, 1)
        sv.addWidget(sol, 1)
        orta.addWidget(sol_w)
        self.kod_alani = QSplitter(Qt.Vertical)          # robot kodları sağda, alt alta
        self.kod_alani.setHandleWidth(3)
        self.kod_alani.setChildrenCollapsible(False)
        orta.addWidget(self.kod_alani)
        orta.setStretchFactor(0, 64)
        orta.setStretchFactor(1, 36)
        v.addWidget(orta, 1)
        return s

    # ------------------------------------------------------------------ sayfalar
    def sayfa(self, ad):
        """Menüdeki sayfaya geç. Kaydedilmemiş takım formu varsa önce sorulur."""
        su = getattr(self, "acik_sayfa", None)
        if su == ad:
            self.menu[ad].setChecked(True)
            return True
        if su == "tak" and not self.sayfalar["tak"].birak():
            self.menu[su].setChecked(True)
            return False
        if self.calisiyor:
            self.duraklat_devam()
        if su in ("mac", "sk"):
            self.sayfalar[su].oynatmayi_durdur()
        if ad not in self.sayfalar:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                w = self.sayfalar[ad] = self._sayfa_kur(ad)
            finally:
                QApplication.restoreOverrideCursor()
            self.yigin.addWidget(w)
        self.acik_sayfa = ad
        self.menu[ad].setChecked(True)
        w = self.sayfalar[ad]
        for ad_ in ("tazele", "secenekleri_doldur"):
            if ad != "kod" and hasattr(w, ad_):
                getattr(w, ad_)()
        self.yigin.setCurrentWidget(w)
        self._baslik()
        return True

    def _sayfa_kur(self, ad):
        R = robot_listesi()
        if ad == "mac":
            from uygulama.mac_pencere import MacPenceresi
            self._mac_p = MacPenceresi(self, R, ROBOT_AD)
            return self._mac_p
        if ad == "sk":
            from uygulama.skills_pencere import SkillsPenceresi
            self._skills_p = SkillsPenceresi(self, R, ROBOT_AD)
            return self._skills_p
        if ad == "ur":
            from uygulama.uretici_pencere import UreticiPenceresi
            self._uretici = UreticiPenceresi(self, R, ROBOT_AD, tutucu, PROJELER)
            return self._uretici
        if ad == "tak":
            from uygulama.takim_pencere import TakimPenceresi
            return TakimPenceresi(self, R, ROBOT_AD)
        if ad == "ger":
            from uygulama.gercek_pencere import GercekMaclar
            self._gercek = GercekMaclar(self)
            return self._gercek
        from uygulama import sayfalar
        return dict(ana=sayfalar.AnaSayfa, rob=sayfalar.Robotlar, kil=sayfalar.Kilavuz, ay=sayfalar.Ayarlar)[ad](self)

    def mac_sayfalari(self):
        """Açılmış Maç ve Skills sayfaları."""
        return [w for w in (getattr(self, "_mac_p", None), getattr(self, "_skills_p", None)) if w is not None]

    def _kisayol(self, ad):
        """F5 ve F6 açık sayfanın maçına uygulanır."""
        if self.acik_sayfa in ("mac", "sk"):
            getattr(self.sayfalar[self.acik_sayfa], dict(calistir="basla").get(ad, ad))()
        else:
            if self.acik_sayfa != "kod":
                self.sayfa("kod")
            getattr(self, ad)()

    def yeniden_kur(self):
        """Dil ya da görünüm değişti: pencereyi aynı proje ve sahayla yeniden kur. False: vazgeçildi ya da iş sürüyor."""
        u = getattr(self, "_uretici", None)
        if self.mesgul() or u is not None and u.suruyor() or any(w.isler for w in self.mac_sayfalari()):
            QMessageBox.information(self, C("Meşgul"), C("Bir arka plan işi sürüyor. Bitince ya da durdurunca yeniden deneyin."))
            return False
        if not self._kayit_sor() or "tak" in self.sayfalar and not self.sayfalar["tak"].birak():
            return False
        self.calisiyor = False
        self.zam.stop()
        self.canli_zam.stop()
        gorunum_ayarla(self.ayar)
        y = Ana(self.pr.klasor, devir=(self.pr, self.mac), sayfa="ay")
        QApplication.instance().pencere = y
        y.setAttribute(Qt.WA_DontShowOnScreen, self.testAttribute(Qt.WA_DontShowOnScreen))
        y.resize(self.size())
        y.move(self.pos())
        y.showMaximized() if self.isMaximized() else y.show()
        self._devredildi = True
        self.close()
        return True

    def tur_baslat(self):
        from uygulama.tur import Tur
        self._tur = Tur(self)

    def _golge(self, on):
        self.saha.golge = on
        self.saha._yeni_renderer()

    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_ilk_gosterim", False):
            self._ilk_gosterim = True
            QTimer.singleShot(150, self.yerlesimi_ayarla)

    def yerlesimi_ayarla(self):
        w = self.orta.width()
        self.orta.setSizes([int(w * 0.64), int(w * 0.36)])
        y = self.sol.height()
        self.sol.setSizes([max(200, y - 270), 270])

    def _hiz_degisti(self):
        self.hiz_lbl.setText(sayi(self.hiz.value() / 10, 1) + "x")
        self.saat = None

    def _etiketler(self):
        """Sahada robotların üstüne yazılan adlar."""
        if self.mac is None or self.pr is None or len(self.mac.robots) != len(self.pr.robotlar):
            return []
        return [((p[0], p[1], .50), self.robot_adi(i), self.ittifak_renk(i)) for i in range(len(self.mac.robots)) for p in (self.saha.poz(i)[0],)]

    def _robot_adi(self, i):
        return self.robot_adi(i)

    _serit_adi = _robot_adi

    def _toggle_gruplari(self):
        if self.pr.skills:
            return [(C("Toggle'lar"), ("left", "bottom", "right", "top"))]
        return [(C("Alt toggle"), ("bottom",)), (C("Sol toggle"), ("left",))]

    # ------------------------------------------------------------------ proje
    def proje_ac(self, klasor):
        """Projeyi aç. Dosyalar ve robotlar önce denetlenir; açılamazsa ileti gösterilir ve eldeki proje olduğu gibi kalır."""
        if not self._kayit_sor():
            return False
        eski, mac = self.pr, None
        try:
            pr = Proje.ac(klasor)
            for i in range(len(pr.robotlar)):
                pr.kaynak(i)
                robot_class(pr.robotlar[i]["robot"])
                pr.robotlar[i]["taraf"]
            pr.baslangiclar()
            AWP_ESIK[pr.awp]
            for r in pr.robotlar:
                gps_oku(r.get("gps"))
            robot_ayni = eski is not None and [(r["robot"], bool(r.get("on_yukleme"))) for r in eski.robotlar] == \
                [(r["robot"], bool(r.get("on_yukleme"))) for r in pr.robotlar] and (eski.sure, eski.skills, eski.veri.get("yukleyiciler")) == (pr.sure, pr.skills, pr.veri.get("yukleyiciler")) and not getattr(self, "model_eski", False)
            if not robot_ayni:
                self.sb.showMessage(C("Saha ve robotlar kuruluyor..."))
                QApplication.processEvents()
                mac = pr.mac(visual=True)
        except Exception as e:
            self.sb.clearMessage()
            QMessageBox.critical(self, C("Proje açılamadı"), f"{klasor}\n\n{acilmama_nedeni(e)}")
            return False
        self.pr = pr
        self.model_eski = False
        self._json_degisti = False
        self.gecici_baslangic = self.izlenen = None
        for a_, eylem in self.a_awp.items():
            eylem.setChecked(a_ == pr.awp)
        self.b_awp.setText(C("AWP eşiği") + " " + pr.awp)
        self.b_awp.setVisible(not pr.skills)
        for eylem in self.a_awp.values():
            eylem.setEnabled(not pr.skills)
        if mac is not None:
            self.mac = mac
            self.saha.mac_ayarla(self.mac)
        for p in self.paneller:
            p.setParent(None)
            p.deleteLater()
        self.paneller = []
        for i in range(len(pr.robotlar)):
            p = RobotPanel(self, i)
            p.yukle(pr)
            self.kod_alani.addWidget(p)
            self.paneller.append(p)
        self.ayar.setValue("son_proje", klasor)
        self.mac.cfg.awp_halves, self.mac.cfg.awp_goals = AWP_ESIK[pr.awp]
        self.mac.gps = [gps_oku(r.get("gps")) for r in pr.robotlar]
        self._baslik()
        self.bastan()
        self.son_projeye_yaz()
        self.sb.showMessage(C("Açıldı: {yol}", yol=klasor), 5000)
        return True

    def _baslik(self):
        if self.pr is None:
            return
        deg = any(p.ed.document().isModified() for p in self.paneller) or getattr(self, "_json_degisti", False)
        izle = "" if self.izlenen is None else "  [" + C("deneme #{n} izleniyor", n=self.izlenen) + "]"
        self.setWindowTitle(f"{'* ' if deg else ''}{C(self.pr.ad)}{izle} - {C('VEX Otonom Simülatörü')}")
        self.proje_adi.setText(C(self.pr.ad))
        self.proje_adi.setToolTip(f"{C(self.pr.ad)}\n{self.pr.klasor}")
        self.proje_durum.setText(izle.strip() or (C("kaydedilmedi") if deg else C("örnek proje") if self._ornek_mi() else C("kaydedildi")))

    def son_projeler(self):
        """[{klasor, ad, robotlar, sonuc}] en yeni üstte; silinmiş klasörler düşer."""
        try:
            L = json.loads(self.ayar.value("son_projeler") or "[]")
        except ValueError:
            L = []
        return [x for x in L if isinstance(x, dict) and os.path.exists(os.path.join(str(x.get("klasor")), "proje.json"))]

    def son_projeye_yaz(self, sonuc=None):
        k = os.path.abspath(self.pr.klasor)
        L = self.son_projeler()
        eski = next((x for x in L if os.path.normcase(x["klasor"]) == os.path.normcase(k)), {})
        x = dict(klasor=k, ad=self.pr.ad, robotlar=[r["robot"] for r in self.pr.robotlar], sonuc=sonuc or eski.get("sonuc"))
        self.ayar.setValue("son_projeler", json.dumps([x] + [y for y in L if y is not eski][:7], ensure_ascii=False))

    def _kayit_sor(self):
        if self.pr is None:
            return True
        if not (any(p.ed.document().isModified() for p in self.paneller) or getattr(self, "_json_degisti", False)):
            return True
        c = QMessageBox.question(self, C("Kaydedilmemiş değişiklik"), C("'{ad}' projesindeki değişiklikler kaydedilsin mi?", ad=self.pr.ad),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if c == QMessageBox.Cancel:
            return False
        if c == QMessageBox.Save:
            return self.kaydet()
        return True

    def _ornek_mi(self):
        return os.path.normcase(os.path.abspath(self.pr.klasor)).startswith(os.path.normcase(os.path.abspath(ORNEKLER)))

    def kaydet(self):
        if self._ornek_mi():
            QMessageBox.information(self, C("Örnek proje"), C("Örnek projeler değiştirilmez. Değişiklikleri yeni bir klasöre kaydedin."))
            return self.farkli_kaydet()
        self.pr.kaydet(self.kaynaklar())
        for p in self.paneller:
            p.ed.document().setModified(False)
        self._json_degisti = False
        self._baslik()
        self.sb.showMessage(C("Kaydedildi: {yol}", yol=self.pr.klasor), 4000)
        return True

    def farkli_kaydet(self):
        os.makedirs(PROJELER, exist_ok=True)
        d = QFileDialog.getExistingDirectory(self, C("Projeyi kaydetmek için boş bir klasör seçin"), PROJELER)
        if not d:
            return False
        if os.listdir(d) and not os.path.exists(os.path.join(d, "proje.json")):
            QMessageBox.warning(self, C("Klasör dolu"), C("Lütfen boş bir klasör seçin (ya da bir proje klasörü)."))
            return False
        self.pr.kaydet(self.kaynaklar(), klasor=d)
        for p in self.paneller:
            p.ed.document().setModified(False)
        self._json_degisti = False
        self.ayar.setValue("son_proje", d)
        self._baslik()
        self.sb.showMessage(C("Kaydedildi: {yol}", yol=d), 4000)
        return True

    def proje_sec(self):
        d = QFileDialog.getExistingDirectory(self, C("Proje klasörü (içinde proje.json olan)"), PROJELER if os.path.isdir(PROJELER) else ORNEKLER)
        if d:
            if not os.path.exists(os.path.join(d, "proje.json")):
                QMessageBox.warning(self, C("Proje değil"), C("Bu klasörde proje.json yok."))
                return
            if self.proje_ac(d):
                self.sayfa("kod")

    def yeni_proje(self, skills=False):
        dlg = YeniProjeDialog(self, skills)
        if dlg.exec() != QDialog.Accepted:
            return
        veri = dlg.veri()
        os.makedirs(PROJELER, exist_ok=True)
        d = QFileDialog.getExistingDirectory(self, C("Yeni proje için boş bir klasör seçin (ya da oluşturun)"), PROJELER)
        if not d:
            return
        if os.listdir(d):
            QMessageBox.warning(self, C("Klasör dolu"), C("Lütfen boş bir klasör seçin."))
            return
        with open(os.path.join(d, "proje.json"), "w", encoding="utf8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        for r in veri["robotlar"]:
            with open(os.path.join(d, r["kod"]), "w", encoding="utf8", newline="\n") as f:
                f.write(sablon_py(r["robot"], r["taraf"]) if r["kod"].endswith(".py") else sablon(r["robot"], r["taraf"]))
        if self.proje_ac(d):
            self.sayfa("kod")

    def awp_ayarla(self, esik):
        """Projenin AWP eşiği (SC8). Kaydedilince proje.json'a yazılır."""
        for a_, eylem in self.a_awp.items():
            eylem.setChecked(a_ == esik)
        if esik == self.pr.awp:
            return
        self.pr.veri["awp"] = esik
        self._json_degisti = True
        self.b_awp.setText(C("AWP eşiği") + " " + esik)
        self.mac.cfg.awp_halves, self.mac.cfg.awp_goals = AWP_ESIK[esik]
        self._baslik()
        self.bastan()

    def robot_ekle(self):
        """Robot kaydı penceresi; kaydedilince robot tek başına bir deneme projesinde açılır."""
        from uygulama.robot_kayit import RobotKayitDialog
        if self.calisiyor:
            self.duraklat_devam()
        dlg = RobotKayitDialog(self)
        ok = dlg.exec() == QDialog.Accepted
        self.saha.ciz()
        if not ok:
            return
        robot_listesi()
        for ad in ("mac", "sk", "ur", "tak", "rob"):                     # yeni robot bu sayfaların listelerinde de görünsün
            w = self.sayfalar.get(ad)
            if w is not None and hasattr(w, "robotlari_tazele"):
                w.robotlari_tazele(robot_listesi())
        self.deneme_projesi(dlg.kimlik)

    def awp_uret(self):
        self.sayfa("ur")

    def mac_ac(self):
        self.sayfa("mac")

    def takimlar(self):
        self.sayfa("tak")

    def mac_oncesi(self):
        """Maç kodları diskten okur: ana pencerede kaydedilmemiş değişiklik varsa sor. False: vazgeçildi."""
        if self.calisiyor:
            self.duraklat_devam()
        return self._kayit_sor()

    def mesgul(self):
        return any(not f.done() for f, *_ in self.isler)

    def havuz_sifirla(self):
        """Çöken işçi süreçlerinden sonra havuz yeniden kurulabilsin."""
        if self.havuz is not None:
            self.havuz.shutdown(wait=False, cancel_futures=True)
            self.havuz = None

    def olcum_ac(self, r):
        """Gerçek robot ölçümü penceresi. Kaydedilince açık projede bu robot varsa saha yeniden kurulur; kod ve kaydedilmemiş değişiklikler kalır."""
        from uygulama.olcum_pencere import OlcumDialog
        if self.calisiyor:
            self.duraklat_devam()
        if OlcumDialog(self, r, ROBOT_AD[r]).exec() != QDialog.Accepted:
            return False
        if any(x["robot"] == r for x in self.pr.robotlar):
            self.sb.showMessage(C("Saha ve robotlar kuruluyor..."))
            QApplication.processEvents()
            self.mac = self.pr.mac(visual=True)
            self.saha.mac_ayarla(self.mac)
            self.gecici_baslangic = self.izlenen = None
            self.bastan()
            self.sb.clearMessage()
        return True

    def deneme_projesi(self, r):
        """projeler/<robot>_deneme: robot tek başına, boş otonom şablonuyla. Varsa kodu korunur."""
        d = os.path.join(PROJELER, r + "_deneme")
        yeni = not os.path.exists(os.path.join(d, "proje.json"))
        if yeni:
            os.makedirs(d, exist_ok=True)
            x, y, a = kayitli.baslangic(r, "sağ")
            veri = dict(ad=f"{ROBOT_AD[r]} sürüş denemesi", surum=1, oyun="override", sure_s=15,
                        robotlar=[dict(robot=r, taraf="sağ", baslangic=dict(x=x, y=y, yon_derece=a), on_yukleme=tutucu(r) is not None, kod=f"{r}_main.cpp",
                                       dil="cpp", gorev="sürüş denemesi")])
            with open(os.path.join(d, f"{r}_main.cpp"), "w", encoding="utf8", newline="\n") as f:
                f.write(sablon(r, "sağ"))
            with open(os.path.join(d, "proje.json"), "w", encoding="utf8") as f:
                json.dump(veri, f, ensure_ascii=False, indent=2)
        self.model_eski = True
        if self.proje_ac(d):
            self.sayfa("kod")

    def gps_ayarla(self, i):
        r = self.pr.robotlar[i]
        d = GpsDialog(self, r.get("gps"), ROBOT_AD.get(r["robot"], r["robot"]))
        if d.exec() != QDialog.Accepted or d.deger() == r.get("gps"):
            return
        r.pop("gps", None)
        if d.deger():
            r["gps"] = d.deger()
        self.mac.gps[i] = gps_oku(r.get("gps"))
        self._json_degisti = True
        self._baslik()
        self.bastan()

    def kaynaklar(self):
        return {i: p.ed.toPlainText() for i, p in enumerate(self.paneller)}

    def kod_degisti(self, i):
        self.kod_eski = True
        self.paneller[i].takip = False
        for p in self.paneller:
            p.ed.etiketle([])                              # satırlar kaydı: etiketler yeni koşuda yenilenir
        self._baslik()
        if self.canli.isChecked():
            self.canli_zam.start()

    # ------------------------------------------------------------------ anlık oynatma
    def _canli_degisti(self, on):
        self.ayar_yaz("canli", on)
        if on and self.kod_eski:
            self.canli_zam.start()
        elif not on:
            self.canli_zam.stop()

    def _canli_oynat(self):
        """Yazma durdu: kod derleniyorsa maçı yeni kodla baştan oynat; derlenmiyorsa hatayı göster, eskisi oynamaya devam etsin."""
        if self.pr is None or not self.kod_eski or self.saha.yerlesim:
            return
        self.canli_hata = {}
        for i, src in self.kaynaklar().items():
            try:
                derle(self.pr.yol(i), self.mac, i, src)
            except CppError as e:
                self.canli_hata[i] = (e.line, str(e))
        for i, p in enumerate(self.paneller):
            p.ed.set_marks(p.ed.run_line, self.canli_hata.get(i, (None,))[0], follow=False)
        if self.canli_hata:
            i, (_, ileti) = next(iter(self.canli_hata.items()))
            self.sb.showMessage(C("Kod henüz derlenmiyor, son çalışan kod oynuyor") + f"  |  {self.robot_adi(i)}: {hata(ileti)}")
            return
        self.sb.showMessage(C("Kod derlendi, maç yeni kodla baştan oynuyor"), 4000)
        self._baslat()

    # ------------------------------------------------------------------ yerleşim
    def yerlesim_modu(self):
        self.saha.yerlesim = self.a_yer.isChecked()
        if self.saha.yerlesim and (self.mac.t > 0 or self.gecici_baslangic):
            self.bastan()
        self.saha.update()

    def konum_ayarla(self, i, x, y, yaw, bitti=False):
        if self.calisiyor:
            self.duraklat_devam()
        self.pr.baslangic_ayarla(i, x, y, yaw)
        self._json_degisti = True
        self.gecici_baslangic = self.izlenen = None
        self.mac.reset(self.pr.baslangiclar())
        self.paneller[i].konum_goster(*self.pr.baslangic(i))
        self._uyari_guncelle()
        self.saha.ciz()
        if bitti:
            self._tasima_bitti()

    def _tasima_bitti(self):
        self._baslik()
        self.bastan()

    def _uyari_guncelle(self):
        u = yerlesim_kontrol(self.mac)
        self.saha.uyarilar = [f"{self.robot_adi(i)}: {okunur(t, self.robot_adi, ROBOT_AD)}" for i, t in u]
        self.saha.update()

    # ------------------------------------------------------------------ çalıştırma
    def _hazirla(self):
        """Maçı t=0'a al, programları editördeki metinden kur. Hata varsa satırı işaretle."""
        self.calisiyor = False
        self.mac.reset(self.gecici_baslangic or self.pr.baslangiclar())
        self.olaylar.clear()
        for p in self.paneller:
            p.ekran.clear()
            p.ed.set_marks(None, None, follow=False)
        if self.kos is not None:
            self.kos.kapat()                  # eski programlar (Python iş parçacıkları) dursun
        self.kos = self.izleyici = self.bak_t = self.sabit = None
        self.saha.gecmis = self.saha.son_olay = None
        self.hata_yazisi = {}
        try:
            self.kos = self.pr.kosucu(self.mac, self.kaynaklar())
            self.izlemeye_basla(self.kaynaklar())
        except CppError as e:
            i = e.robot or 0
            self.paneller[i].ed.set_marks(None, e.line)
            self.hata_yazisi[i] = hata(e)
            self.olaylar.yaz(f"{self.robot_adi(i)} {C('DERLEME HATASI')}: {hata(e)}", "kotu")
            self.sb.showMessage(f"{self.robot_adi(i)}: {hata(e)}", 10000)
        except Exception as e:
            self.olaylar.yaz(f"{C('HATA')}: {type(e).__name__}: {e}", "kotu")
        self.kod_eski = False
        self.canli_hata = {}
        self.canli_zam.stop()
        self.n_olay = 0
        self.son_satirlar = None
        self._uyari_guncelle()
        self._guncelle()
        self.saha.ciz()
        return self.kos is not None

    def _denemeyi_birak(self):
        """İzlenen test denemesinden çık: robotlar yine projedeki yerlerinden başlar."""
        self.gecici_baslangic = self.izlenen = None
        self._baslik()

    def bastan(self):
        self._denemeyi_birak()
        self._hazirla()
        self.a_dur.setText(C("Duraklat"))

    def calistir(self):
        if self.saha.yerlesim:
            self.a_yer.setChecked(False)
            self.saha.yerlesim = False
        self._denemeyi_birak()
        self._izleyerek_baslat()

    def _izleyerek_baslat(self):
        for p in self.paneller:
            p.takip = True
        self.sb.clearMessage()
        self._baslat()

    def _baslat(self):
        if self._hazirla():
            self.calisiyor, self.saat = True, None
            self.a_dur.setText(C("Duraklat"))

    def duraklat_devam(self):
        if self.kos is None:
            return
        if self.kod_eski and not self.calisiyor and self.mac.t == 0:
            self._hazirla()
        self.calisiyor = not self.calisiyor and (not self.kos.over or self.bak_t is not None)
        if self.calisiyor:
            self.sabit = None
        self.saat = None
        self.a_dur.setText(C("Duraklat") if self.calisiyor else C("Devam"))
        self._guncelle()
        self.saha.update()

    def oynatmayi_durdur(self):
        if self.calisiyor:
            self.duraklat_devam()
        self.a_dur.setText(C("Devam"))

    def oynatmayi_surdur(self):
        if not self.calisiyor:
            self.duraklat_devam()

    def bir_satir(self):
        if self.acik_sayfa != "kod" or self.kos is None or self.kos.over:
            return
        if self.bak_t is not None:
            self._bak(self.mac.t)
        self.tek_satir, self.calisiyor, self.saat = True, True, None

    def denemeyi_izle(self, tohum, starts):
        """Denemeyi kendi başlangıç hatasıyla oynat. Çalıştır, Baştan, Yerleşim ya da proje açmak projenin kendi yerine döndürür."""
        if self.saha.yerlesim:
            self.a_yer.setChecked(False)
            self.saha.yerlesim = False
        self.gecici_baslangic, self.izlenen = [tuple(s) for s in starts], tohum
        self._baslik()
        self.sayfa("kod")
        self._izleyerek_baslat()
        self.sb.showMessage(C("Test denemesi #{n} izleniyor (başlangıç hatasıyla; proje değişmedi). Çalıştır ya da Baştan projenin kendi başlangıcına döner.", n=tohum), 10000)

    def _dongu(self):
        if not (self.calisiyor and self.kos is not None):
            return
        now = time.perf_counter()
        if self.saat is None:
            self.saat = (now, self.mac.t)
            self.olcum = (now, self.mac.t)
            self.son_an = now
        if self.bak_t is not None:                          # geri sarılmış: kayıttan oynat, sonuna gelince canlı sürer
            bitti = self.kayittan_oynat((now - self.son_an) * self.hiz.value() / 10)
            self.son_an = now
            if bitti:
                self.saat = None
                if self.kos.over and self.mac.t >= self.mac.seconds + 1.0:
                    self.calisiyor = False
            if bitti or now - getattr(self, "son_cizim", 0) > .05:
                self.son_cizim = now
                self.saha.ciz()
                self._guncelle()
            return
        w0, t0 = self.saat
        hedef = t0 + (now - w0) * self.hiz.value() / 10
        dur = False
        while self.mac.t < hedef - 1e-9 and time.perf_counter() - now < 0.035:   # arayüz donmasın: 35 ms bütçe
            self.kos.tick()
            self.izleyici.adim()
            satirlar = [p.current_line if p else None for p in self.kos.progs]
            if satirlar != self.son_satirlar:
                degisen = self.son_satirlar is not None
                self.son_satirlar = satirlar
                if degisen and (self.tek_satir or self.her_satir.isChecked()):
                    dur = True
                    break
            if self.kos.over and self.mac.t >= self.mac.seconds + 1.0:
                dur = True
                break
        k = self.hiz.value() / 10
        if self.mac.t < hedef - 0.2 * k:         # yetişemiyor: biriken açığı unut ama ~0,1 s ileriyi hedeflemeye devam et
            self.saat = (now, self.mac.t + 0.1 * k)
        w1, s1 = self.olcum
        if now - w1 > 1.0:
            self.gercek_hiz = (self.mac.t - s1) / (now - w1)
            self.olcum = (now, self.mac.t)
        if dur and self.kos.over:
            self.kosu_bitti()
            if self.izlenen is None and not self.kod_eski:
                r = self.mac.result
                self.son_projeye_yaz(dict(puan=r["puan"], awp=bool(r["awp"])))
        if dur:
            self.calisiyor, self.tek_satir = False, False
            self.a_dur.setText(C("Devam") if not self.kos.over else C("Duraklat"))
        aralik = 0.05 if k <= 1 else 0.12                         # hızlı oynatmada daha seyrek çiz, fiziğe zaman kalsın
        if dur or now - getattr(self, "son_cizim", 0) > aralik:   # en çok ~20 kare/s; arada yalnız fizik ilerler
            self.son_cizim = now
            self.saha.ciz()
            self._guncelle()

    def robot_adi(self, i):
        """Olaylarda robotun adı; iki robot da aynıysa tarafıyla."""
        rs = self.pr.robotlar
        if i >= len(rs):
            return f"r{i}"
        ad = ROBOT_AD.get(rs[i]["robot"], rs[i]["robot"])
        return ad if sum(r["robot"] == rs[i]["robot"] for r in rs) == 1 else f"{ad} ({rs[i]['taraf']})"

    def _guncelle(self):
        m, k = self.mac, self.kos
        skor, satirlar, durumlar, n_olay = self.goruntu()
        r = skor["sonuc"]
        self.skor.guncelle(skor, "; ".join(okunur(x, self.robot_adi, ROBOT_AD) for x in r["neden"]) if r and not r["awp"] else "")
        self.goaller.guncelle(skor)
        hz = getattr(self, "gercek_hiz", None)
        if self.bak_t is not None:
            y = C("Kayıttan")
        elif self.calisiyor:
            y = C("Canlı") + (f"  {sayi(hz, 1)}x" if hz else "")
        else:
            y = C("Bitti") if k and k.over else C("Duraklatıldı") if m.t > 0 else C("Hazır")
        self.saha.ust_yazi = y
        self.olaylari_yaz(n_olay)
        self.akisi_ciz()
        if k is None:
            for i, p in enumerate(self.paneller):
                e = getattr(self, "hata_yazisi", {}).get(i)
                p.durum.setText(e or "")
                p.durum.setStyleSheet(f"color:{tema.HATA if e else tema.SOLUK}")
            return
        t = self.goruntu_t()
        for i, p in enumerate(self.paneller):
            prog = k.progs[i]
            if prog is None:
                continue
            err = None
            if prog.error:
                mm = re.match(r"satır (\d+)", prog.error)
                err = int(mm[1]) if mm else None
            if i in self.canli_hata:
                err = self.canli_hata[i][0]
            G = [] if self.kod_eski else self.etiket_gorevleri(i)
            no = self.etkin_gorev(i, t) if m.t > 0 or self.sabit else None
            p.ed.etiketle(G, no, goster=self.sabit is not None and self.sabit[0] == i)
            p.ed.set_marks(None if self.sabit is not None else satirlar[i], err, follow=p.takip)
            g = next((g for g in (*self.gorevler[i], *G) if g.no == no), None)
            pos, yaw = self.saha.poz(i)
            yer = f"({sayi(pos[0], 2, True)}, {sayi(pos[1], 2, True)}) m, {math.degrees(yaw):.0f}°"
            if prog.error or i in self.canli_hata:
                yazi = hata(prog.error or self.canli_hata[i][1])
            elif g is not None and g.tur not in ("suruyor", "son"):
                yazi = f"{C('Görev')} {g.no}: {g.ad}, {g.satir_yazisi()}   {yer}"
            else:
                yazi = f"{hata(durumlar[i])[:60] if m.t > 0 else C('Hazır')}   {yer}"
            p.durum.setText(yazi)
            p.durum.setToolTip(yazi)
            p.durum.setStyleSheet(f"color:{tema.HATA if prog.error or i in self.canli_hata else tema.SOLUK}")
            scr = k.ctx[i].screen
            if p.ekran.count() != len(scr):
                p.ekran.clear()
                p.ekran.addItems(scr)
                p.ekran.scrollToBottom()

    # ------------------------------------------------------------------ arka plan işleri
    def _havuz(self):
        if self.havuz is None:
            self.havuz = cf.ProcessPoolExecutor(max_workers=max(1, min(3, (os.cpu_count() or 2) - 1)))
        return self.havuz

    def test_baslat(self, n=100):
        if any(not f.done() for f, *_ in self.isler):
            QMessageBox.information(self, C("Meşgul"), C("Bir arka plan işi zaten sürüyor."))
            return
        try:
            self.pr.kosucu(self.mac, self.kaynaklar()).kapat()
        except CppError as e:
            QMessageBox.warning(self, C("Kod hatası"), C("Önce derleme hatasını düzeltin:") + f"\n{hata(e)}")
            self.bastan()
            return
        finally:
            self.mac.reset(self.gecici_baslangic or self.pr.baslangiclar())
        tohumlar = list(range(0, n + 1))           # 0 = nominal
        parca = [tohumlar[i:i + 4] for i in range(0, len(tohumlar), 4)]
        args = (self.pr.klasor, json.loads(json.dumps(self.pr.veri)), self.kaynaklar())
        fs = [self._havuz().submit(isci.deneme, *args, p) for p in parca if p]
        self.isler = [(f, "test") for f in fs]
        self.test_sonuc, self.test_toplam = [], len(tohumlar)
        self.test_pr = self.pr
        self.ilerleme.setRange(0, len(fs))
        self.ilerleme.setValue(0)
        self.ilerleme.setFormat(C("{n} deneme", n=n) + ": %p%")
        self.ilerleme.show()
        self.a_test.setEnabled(False)
        self.t_test = time.time()
        QTimer.singleShot(300, self._is_kontrol)

    def video_kaydet(self):
        if any(not f.done() for f, *_ in self.isler):
            QMessageBox.information(self, C("Meşgul"), C("Bir arka plan işi zaten sürüyor."))
            return
        yol, _ = QFileDialog.getSaveFileName(self, C("Video kaydet"), os.path.join(self.pr.klasor, "otonom.mp4"), "MP4 video (*.mp4)")
        if not yol:
            return
        if not yazilabilir(yol):
            QMessageBox.warning(self, C("Video kaydedilemiyor"), C("Bu yere yazılamıyor:\n{yol}\n\nKlasör korumalı olabilir ya da dosya başka bir programda açıktır. "
                                                                       "Başka bir yer ya da ad seçin.", yol=yol))
            return
        f = self._havuz().submit(isci.video, self.pr.klasor, json.loads(json.dumps(self.pr.veri)), self.kaynaklar(), yol,
                                 self.gecici_baslangic)
        self.isler = [(f, "video", yol)]
        self.ilerleme.setRange(0, 0)
        self.ilerleme.setFormat("video")
        self.ilerleme.show()
        self.a_video.setEnabled(False)
        QTimer.singleShot(500, self._is_kontrol)

    def _is_kontrol(self):
        if not self.isler:
            return
        tur = self.isler[0][1]
        bitti = [f for f, *_ in self.isler if f.done()]
        if tur == "test":
            self.ilerleme.setValue(len(bitti))
        if len(bitti) < len(self.isler):
            QTimer.singleShot(300, self._is_kontrol)
            return
        self.ilerleme.hide()
        isler, self.isler = self.isler, []
        try:
            if tur == "test":
                self.a_test.setEnabled(True)
                sonuclar = [x for f, *_ in isler for x in f.result()]
                oz = isci.ozet(sonuclar)
                gecen = f"{time.time() - self.t_test:.0f}"
                self.sb.showMessage(C("100 deneme bitti ({s} s): ortalama {p} puan", s=gecen, p=sayi(oz["puan_ort"], 1)) if self.test_pr.skills
                                    else C("100 deneme bitti ({s} s): AWP %{n}", s=gecen, n=f"{oz['awp_yuzde']:.0f}"), 15000)
                self._test_penceresi = TestPenceresi(self, self.test_pr, sonuclar, oz)
                self._test_penceresi.show()
            else:
                self.a_video.setEnabled(True)
                res = isler[0][0].result()
                QMessageBox.information(self, C("Video hazır"), f"{isler[0][2]}\n\n" + (C("Sonuç: {p} puan", p=res.get("puan")) if res.get("skills") else C("Sonuç: {awp}, {p} puan", awp=C("AWP") if res.get("awp") else C("AWP yok"), p=res.get("puan"))))
        except Exception as e:
            self.a_test.setEnabled(True)
            self.a_video.setEnabled(True)
            ilk = (str(e).strip().splitlines() or [""])[0][:200]
            QMessageBox.critical(self, C("Arka plan işi başarısız"), f"{C('Video kaydedilemedi') if tur == 'video' else C('Deneme testi yapılamadı')}.\n{type(e).__name__}: {ilk}")

    def closeEvent(self, e):
        if not self._devredildi and (not self._kayit_sor() or "tak" in self.sayfalar and not self.sayfalar["tak"].birak()):
            e.ignore()
            return
        self.zam.stop()
        self.canli_zam.stop()
        for w in (getattr(self, "_uretici", None), getattr(self, "_gercek", None), *self.mac_sayfalari()):
            if w is not None:
                w.kapat()
        if self.kos is not None:
            self.kos.kapat()
        self.saha.kapat()
        if self.havuz is not None:
            self.havuz.shutdown(wait=False, cancel_futures=True)
        if self._devredildi:
            self.deleteLater()
        e.accept()


def acilmama_nedeni(e):
    """Proje açma hatası -> kullanıcıya Türkçe açıklama."""
    if isinstance(e, FileNotFoundError) and e.filename:
        return C("Projenin bir dosyası eksik: {ad}", ad=os.path.basename(e.filename))
    if isinstance(e, json.JSONDecodeError):
        return C("proje.json bozuk (satır {n}).", n=e.lineno)
    if isinstance(e, UnicodeDecodeError):
        return C("Projedeki bir dosya UTF-8 metin değil.")
    if isinstance(e, KeyError):
        return C("proje.json içindeki bilgi eksik ya da geçersiz: {x}", x=e)
    if isinstance(e, OSError):
        return C("Dosya okunamadı: {ad} ({x})", ad=os.path.basename(e.filename or ""), x=e.strerror)
    return hata(e) or type(e).__name__


def yazilabilir(yol):
    """Dosya buraya yazılabiliyor mu? Var olan dosyanın içeriğine dokunmaz, deneme için açtığı boş dosyayı geri siler."""
    var = os.path.exists(yol)
    try:
        with open(yol, "ab"):
            pass
        if not var:
            os.remove(yol)
        return True
    except OSError:
        return False


def gorunum_ayarla(ayar):
    """Kayıtlı dil ve temayı uygula (pencereler kurulmadan önce)."""
    from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
    app = QApplication.instance()
    dil.ayarla(ayar.value("dil") or "tr")
    QLocale.setDefault(QLocale(QLocale.English if dil.DIL == "en" else QLocale.Turkish))      # ondalık ayırıcı
    tema.ayarla(ayar.value("tema") or "koyu")
    tema.uygula(app)
    if getattr(app, "qt_ceviri", None) is not None:
        app.removeTranslator(app.qt_ceviri)
    app.qt_ceviri = QTranslator()                        # Kaydet / Vazgeç gibi hazır düğmeler
    if dil.DIL == "tr" and app.qt_ceviri.load("qtbase_tr", QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
        app.installTranslator(app.qt_ceviri)


def uygulama_kur():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("VEX Otonom Simülatörü")
    gorunum_ayarla(QSettings("VEXSim", "OtonomSimulator"))
    return app


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("proje", nargs="?", help="proje klasörü (içinde proje.json)")
    a = ap.parse_args()
    app = uygulama_kur()
    w = app.pencere = Ana(os.path.abspath(a.proje) if a.proje else None, sayfa="kod" if a.proje else None)
    w.resize(1600, 900)
    w.showMaximized()
    del w                                                # dil değişince yerine yenisi geçer (app.pencere)
    if not app.pencere.ayar_al("tur_goruldu", False, bool):
        QTimer.singleShot(400, lambda: app.pencere.tur_baslat())
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
