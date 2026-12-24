"""VEX Otonom Simülatörü: ana pencere.

Kod düzenle -> Çalıştır -> aynı sahada gerçek fizikle izle. Her robotun kodu ayrı panelde, çalışan satır sarı.
"""
import concurrent.futures as cf
import json
import math
import os
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from PySide6.QtCore import QSettings, Qt, QTimer                                    # noqa: E402
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence                      # noqa: E402
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,  # noqa: E402
                               QFileDialog, QFormLayout, QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QMainWindow, QMessageBox, QProgressBar, QPushButton, QSlider,
                               QSizePolicy, QSplitter, QStatusBar, QTableWidget, QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)

from uygulama.editor import CodeEditor                                               # noqa: E402
from uygulama.saha import SahaView                                                   # noqa: E402
from uygulama import isci, tema                                                      # noqa: E402
from vexsim.proje import ROBOTLAR, Proje, yerlesim_kontrol                           # noqa: E402
from vexsim.game import AWP_ESIK, tutucu                                             # noqa: E402
from vexsim.arena import robot_class                                                  # noqa: E402
from vexsim.robots import kayitli                                                    # noqa: E402
from vexsim.vexcode.interp import CppError, derle                                           # noqa: E402

ORNEKLER = os.path.join(KOK, "otonom")
PROJELER = os.path.join(KOK, "projeler")
RENK = tema.ROBOT
ROBOT_AD = {"assembly2": "Assembly 2", "axon": "AXON", **kayitli.liste()}


def robot_listesi():
    """Yerleşik + kayıtlı robotların kimlikleri (adlar ROBOT_AD'de tazelenir)."""
    k = kayitli.liste()
    ROBOT_AD.update(k)
    return [*ROBOTLAR, *k]


# =============================================================================== robot paneli
class RobotPanel(QFrame):
    """Bir robotun başlığı + kod düzenleyicisi + başlangıç konumu + robot ekranı çıktısı."""

    def __init__(self, ana, i):
        super().__init__()
        self.ana, self.i = ana, i
        self.setFrameShape(QFrame.StyledPanel)
        v = QVBoxLayout(self)
        v.setContentsMargins(3, 3, 3, 3)
        v.setSpacing(2)
        self.baslik = QLabel()
        self.baslik.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.baslik.setStyleSheet(f"color:{RENK[i % 4]}")
        self.baslik.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)      # uzun yazı paneli genişletmesin
        v.addWidget(self.baslik)
        h = QHBoxLayout()
        h.setSpacing(4)
        self.sx, self.sy, self.sa = (QDoubleSpinBox() for _ in range(3))
        for sb, lo, hi, st, suf, dec in ((self.sx, -1.8, 1.8, .005, " m", 3), (self.sy, -1.8, 1.8, .005, " m", 3),
                                         (self.sa, -180, 180, 1, "°", 1)):
            sb.setRange(lo, hi)
            sb.setSingleStep(st)
            sb.setSuffix(suf)
            sb.setDecimals(dec)
            sb.setKeyboardTracking(False)
            sb.valueChanged.connect(self._konum_degisti)
        h.addWidget(QLabel("Başlangıç x"))
        h.addWidget(self.sx)
        h.addWidget(QLabel("y"))
        h.addWidget(self.sy)
        h.addWidget(QLabel("yön"))
        h.addWidget(self.sa)
        h.addStretch()
        v.addLayout(h)
        self.durum = QLabel()
        self.durum.setStyleSheet(f"color:{tema.SOLUK}; font-family:Consolas")
        self.durum.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)        # her karede değişen yazı yerleşimi oynatmasın
        v.addWidget(self.durum)
        self.ed = CodeEditor()
        self.ed.textChanged.connect(lambda: self._sessiz or self.ana.kod_degisti(self.i))
        self.takip = True                   # çalışan satırı kaydırarak izle (kullanıcı bu panelde yazarken kapalı)
        self._sessiz = True
        v.addWidget(self.ed, 1)
        self.ekran = QListWidget()
        self.ekran.setMaximumHeight(48)
        self.ekran.setFont(QFont("Consolas", 9))
        self.ekran.setToolTip("Brain.Screen.print çıktısı (robot ekranı)")
        v.addWidget(self.ekran)

    def yukle(self, pr):
        r = pr.robotlar[self.i]
        self.baslik.setText(f"r{self.i}  {ROBOT_AD.get(r['robot'], r['robot'])}  ({r['taraf']})  -  {r.get('gorev', '')}   [{r['kod']}]")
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
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Yeni proje")
        f = QFormLayout(self)
        self.ad = QLineEdit("Yeni otonom")
        f.addRow("Proje adı", self.ad)
        self.dil = QComboBox()
        self.dil.addItems(["VEXcode C++", "VEXcode Python"])
        f.addRow("Dil", self.dil)
        self.awp = QComboBox()
        self.awp.addItem("6 yarım, 2 goal (normal etkinlik)", "6/2")
        self.awp.addItem("7 yarım, 3 goal (Dünya Şampiyonası'na doğrudan eleme)", "7/3")
        f.addRow("AWP eşiği", self.awp)
        self.satirlar, self.robotlar = [], robot_listesi()
        for i, (varsay, taraf) in enumerate((("assembly2", "sağ"), ("axon", "sol"))):
            rb, tb, pb = QComboBox(), QComboBox(), QCheckBox("ön yükleme pin'i")
            rb.addItems([ROBOT_AD[r] for r in self.robotlar] + (["(robot yok)"] if i else []))
            rb.setCurrentIndex(ROBOTLAR.index(varsay))
            tb.addItems(["sağ", "sol"])
            tb.setCurrentText(taraf)
            rb.currentIndexChanged.connect(lambda _, rb=rb, pb=pb: self._pin(rb, pb))
            self._pin(rb, pb)
            h = QHBoxLayout()
            for w in (rb, tb, pb):
                h.addWidget(w)
            f.addRow(f"Robot r{i}", h)
            self.satirlar.append((rb, tb, pb))
        f.addRow(QLabel("Taraf: sağ = alt duvar, sol = sol duvar (kırmızı ittifak). Kılavuz (SG1): her çeyrekte bir robot.\n"
                        "Kod şablonu robotun port yapılandırmasıyla gelir (otonom/PORTLAR.md).\n"
                        "Başlangıç konumları kurala uygun varsayılan yere konur; sahada sürükleyerek ayarlayın."))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def _pin(self, rb, pb):
        r = self.robotlar[rb.currentIndex()] if rb.currentIndex() < len(self.robotlar) else None
        axon = r is not None and tutucu(r) is not None        # kıskacı olan her robot
        pb.setEnabled(axon)
        pb.setChecked(r == "axon")
        pb.setToolTip("" if axon else "Bu robotun kıskacı yok")

    def veri(self):
        # kılavuza uygun (SG1) varsayılan başlangıçlar: sağ = alt duvar, sol = sol duvar (örnek senaryolardaki yerler)
        varsayilan = {("assembly2", "sağ"): (-0.05, -1.631, 90.0), ("assembly2", "sol"): (-1.631, -0.05, 0.0),
                      ("axon", "sağ"): (0.91, -1.59, 90.0), ("axon", "sol"): (-1.59, 0.91, 0.0)}
        robotlar, sayac = [], {}
        uz = "py" if self.dil.currentIndex() == 1 else "cpp"
        for rb, tb, pb in self.satirlar:
            if rb.currentIndex() >= len(self.robotlar):
                continue
            r = self.robotlar[rb.currentIndex()]
            sayac[r] = sayac.get(r, 0) + 1
            x, y, a = varsayilan.get((r, tb.currentText())) or kayitli.baslangic(r, tb.currentText())
            robotlar.append(dict(robot=r, taraf=tb.currentText(), baslangic=dict(x=x, y=y, yon_derece=a),
                                 on_yukleme=pb.isChecked(), kod=f"{r}{'' if sayac[r] == 1 else sayac[r]}_main.{uz}", dil=uz, gorev=""))
        return dict(ad=self.ad.text().strip() or "Yeni otonom", surum=1, oyun="override", sure_s=15, awp=self.awp.currentData(), robotlar=robotlar)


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
        self.setWindowTitle(f"100 deneme testi - {pr.ad}")
        self.resize(900, 600)
        v = QVBoxLayout(self)
        nom = next((r for t, s, r in self.sonuclar if t == 0), None)
        renk = tema.IYI if oz["awp_yuzde"] >= 95 else ("#e0b050" if oz["awp_yuzde"] >= 80 else tema.HATA)
        bas = QLabel(f"<b style='font-size:16pt;color:{renk}'>AWP başarısı: %{oz['awp_yuzde']:.0f}</b>"
                     f"&nbsp;&nbsp; ({oz['n']} deneme, başlangıç hatası ±{isci.JITTER[0] * 100:.0f} cm, ±{math.degrees(isci.JITTER[1]):.0f}°)<br>"
                     f"Puan: ortalama {oz['puan_ort']:.1f}, en az {oz['puan_min']}, en çok {oz['puan_max']}<br>"
                     f"Nominal (hatasız) çalışma: {'AWP' if nom and nom['awp'] else 'AWP YOK'}, {nom['puan'] if nom else '-'} puan")
        bas.setTextFormat(Qt.RichText)
        v.addWidget(bas)
        if oz["nedenler"]:
            v.addWidget(QLabel("<b>Başarısızlık nedenleri</b> (bir denemede birden çok olabilir):"))
            for n, k in oz["nedenler"]:
                v.addWidget(QLabel(f"  • {n}: {k} deneme"))
        v.addWidget(QLabel("Bir satıra çift tıklayın: o denemeyi aynı başlangıç hatasıyla sahada izleyin."))
        tb = QTableWidget(len(self.sonuclar), 5)
        tb.setHorizontalHeaderLabels(["Deneme", "AWP", "Puan", "Yarım / goal", "Neden"])
        tb.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        for row, (t, s, r) in enumerate(self.sonuclar):
            vals = ["nominal" if t == 0 else f"#{t}", "evet" if r["awp"] else "HAYIR", str(r["puan"]),
                    f"{r.get('yarim', '-')} / {r.get('goal', '-')}", "; ".join((r.get("neden") or []) + (r.get("ayrinti") or []))]
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                if not r["awp"]:
                    it.setBackground(QColor(tema.HATA_ARKA))
                tb.setItem(row, c, it)
        tb.cellDoubleClicked.connect(lambda row, _: self._izle(row))
        v.addWidget(tb, 1)

    def _izle(self, row):
        t, starts, r = self.sonuclar[row]
        if self.pr is not self.ana.pr:
            QMessageBox.information(self, "Başka proje açık", f"Bu denemeler '{self.pr.ad}' projesinin. İzlemek için önce o projeyi açıp testi yeniden çalıştırın.")
            return
        self.ana.denemeyi_izle(t, starts)


# =============================================================================== ana pencere
class Ana(QMainWindow):
    def __init__(self, klasor=None):
        super().__init__()
        self.ayar = QSettings("VEXSim", "OtonomSimulator")
        self.setWindowTitle("VEX Otonom Simülatörü")
        self.pr = self.mac = self.kos = None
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
        self.zam = QTimer(self, interval=15, timeout=self._dongu)
        self.zam.start()
        self.canli_zam = QTimer(self, singleShot=True, interval=700, timeout=self._canli_oynat)    # yazma durunca derle + oynat
        klasor = klasor or self.ayar.value("son_proje") or os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        if not os.path.exists(os.path.join(klasor, "proje.json")):
            klasor = os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        ornek = os.path.join(ORNEKLER, "senaryo_A_assembly2_sag_axon_sol")
        if not self.proje_ac(klasor) and not self.proje_ac(ornek):      # son proje açılmıyorsa uygulama örnekle açılsın
            sys.exit(1)

    # ------------------------------------------------------------------ arayüz
    def _kur(self):
        tb = QToolBar("Araçlar")
        tb.setMovable(False)
        self.addToolBar(tb)

        def act(text, kisayol, fn, tip=""):
            a = QAction(text, self)
            if kisayol:
                a.setShortcut(QKeySequence(kisayol))
            a.setToolTip(f"{tip or text} ({kisayol})" if kisayol else (tip or text))
            a.triggered.connect(fn)
            tb.addAction(a)
            return a

        menu = self.menuBar().addMenu("&Proje")
        for text, kis, fn in (("Yeni proje...", "Ctrl+N", self.yeni_proje), ("Aç...", "Ctrl+O", self.proje_sec),
                              ("Kaydet", "Ctrl+S", self.kaydet), ("Farklı kaydet...", "Ctrl+Shift+S", self.farkli_kaydet)):
            a = QAction(text, self)
            a.setShortcut(QKeySequence(kis))
            a.triggered.connect(fn)
            menu.addAction(a)
        esik, self.a_awp = menu.addMenu("AWP eşiği"), {}
        for a_, t in (("6/2", "6 yarım, 2 goal (normal etkinlik)"), ("7/3", "7 yarım, 3 goal (Dünya Şampiyonası'na doğrudan eleme)")):
            a = QAction(t, self)
            a.setCheckable(True)
            a.triggered.connect(lambda _, a_=a_: self.awp_ayarla(a_))
            esik.addAction(a)
            self.a_awp[a_] = a
        robot = self.menuBar().addMenu("&Robot")
        a = QAction("Robot ekle (CAD'den)...", self)
        a.setShortcut(QKeySequence("Ctrl+Shift+N"))
        a.triggered.connect(self.robot_ekle)
        robot.addAction(a)
        a = QAction("AWP kodu üret...", self)
        a.setShortcut(QKeySequence("Ctrl+G"))
        a.triggered.connect(self.awp_uret)
        robot.addAction(a)
        macm = self.menuBar().addMenu("&Maç")
        for text, kis, fn in (("2'ye 2 maç...", "Ctrl+M", self.mac_ac), ("Takımlar...", "Ctrl+T", self.takimlar)):
            a = QAction(text, self)
            a.setShortcut(QKeySequence(kis))
            a.triggered.connect(fn)
            macm.addAction(a)
        ornek = menu.addMenu("Örnek projeler")
        for d in sorted(os.listdir(ORNEKLER)):
            if os.path.exists(os.path.join(ORNEKLER, d, "proje.json")):
                a = QAction(d, self)
                a.triggered.connect(lambda _, d=d: self.proje_ac(os.path.join(ORNEKLER, d)))
                ornek.addAction(a)

        self.a_calis = act("▶ Çalıştır", "F5", self.calistir, "Kodu derle, baştan başlat")
        self.a_dur = act("❚❚ Duraklat", "F6", self.duraklat_devam, "Duraklat / devam")
        self.a_satir = act("↓ Bir satır", "F10", self.bir_satir, "Bir sonraki kod satırına kadar ilerle")
        self.a_bastan = act("⟲ Baştan", "Ctrl+R", self.bastan, "t = 0'a dön (duraklatılmış)")
        tb.addSeparator()
        tb.addWidget(QLabel(" Hız "))
        self.hiz = QSlider(Qt.Horizontal)
        self.hiz.setRange(1, 40)
        self.hiz.setValue(10)
        self.hiz.setFixedWidth(130)
        self.hiz_lbl = QLabel("1.0x ")
        self.hiz.valueChanged.connect(self._hiz_degisti)
        tb.addWidget(self.hiz)
        tb.addWidget(self.hiz_lbl)
        self.her_satir = QCheckBox("Her satırda dur")
        tb.addWidget(self.her_satir)
        self.canli = QCheckBox("Anlık oynat")
        self.canli.setToolTip("Kod değişince (yazma durunca) kendiliğinden derle ve maçı baştan oynat.\n"
                              "Kod derlenmiyorsa hatalı satır işaretlenir, son çalışan kod oynamaya devam eder.")
        self.canli.setChecked(str(self.ayar.value("canli", "1")) == "1")
        self.canli.toggled.connect(self._canli_degisti)
        tb.addWidget(self.canli)
        tb.addSeparator()
        self.a_yer = act("✥ Yerleşim", "", self.yerlesim_modu, "Robotları sahada sürükleyerek yerleştir")
        self.a_yer.setCheckable(True)
        act("Kamera", "", lambda: self.saha.kamera_sifirla(), "Kamerayı başa al")
        self.golge = QCheckBox("Gölgeler")
        self.golge.setToolTip("Gölge ve yansıma: daha güzel ama tümleşik ekran kartında yavaş")
        self.golge.toggled.connect(self._golge)
        tb.addWidget(self.golge)
        tb.addSeparator()
        self.a_test = act("100 deneme testi", "", lambda: self.test_baslat(100), "Başlangıç hatasıyla 100 kez çalıştır, AWP yüzdesini ver")
        self.a_video = act("Video kaydet", "", self.video_kaydet, "Saha + kod videosu (mp4)")

        self.orta = orta = QSplitter(Qt.Horizontal)
        sol = QSplitter(Qt.Vertical)
        self.saha = SahaView()
        self.saha.robot_tasindi.connect(lambda i, x, y, a: self.konum_ayarla(i, x, y, a))
        self.saha.tasima_bitti.connect(self._tasima_bitti)
        sol.addWidget(self.saha)
        alt = QWidget()
        av = QVBoxLayout(alt)
        av.setContentsMargins(4, 2, 4, 2)
        self.skor = QLabel()
        self.skor.setFont(QFont("Consolas", 10, QFont.Bold))
        self.skor.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        av.addWidget(self.skor)
        self.olaylar = QListWidget()
        self.olaylar.setFont(QFont("Consolas", 9))
        av.addWidget(self.olaylar)
        sol.addWidget(alt)
        sol.setStretchFactor(0, 4)
        sol.setStretchFactor(1, 1)
        orta.addWidget(sol)
        self.kod_alani = QSplitter(Qt.Vertical)          # robot kodları sağda, alt alta
        self.kod_alani.setChildrenCollapsible(False)
        orta.addWidget(self.kod_alani)
        orta.setStretchFactor(0, 66)
        orta.setStretchFactor(1, 34)
        self.setCentralWidget(orta)
        self.sb = QStatusBar()
        self.setStatusBar(self.sb)
        self.ilerleme = QProgressBar()
        self.ilerleme.setMaximumWidth(260)
        self.ilerleme.hide()
        self.sb.addPermanentWidget(self.ilerleme)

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

    def _hiz_degisti(self):
        self.hiz_lbl.setText(f"{self.hiz.value() / 10:.1f}x ")
        self.saat = None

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
            robot_ayni = eski is not None and [(r["robot"], bool(r.get("on_yukleme"))) for r in eski.robotlar] == \
                [(r["robot"], bool(r.get("on_yukleme"))) for r in pr.robotlar] and eski.sure == pr.sure and not getattr(self, "model_eski", False)
            if not robot_ayni:
                self.sb.showMessage("Saha ve robotlar kuruluyor...")
                QApplication.processEvents()
                mac = pr.mac(visual=True)
        except Exception as e:
            self.sb.clearMessage()
            QMessageBox.critical(self, "Proje açılamadı", f"{klasor}\n\n{acilmama_nedeni(e)}")
            return False
        self.pr = pr
        self.model_eski = False
        self._json_degisti = False
        self.gecici_baslangic = self.izlenen = None
        for a_, eylem in self.a_awp.items():
            eylem.setChecked(a_ == pr.awp)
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
        self._baslik()
        self.bastan()
        self.sb.showMessage(f"Açıldı: {klasor}", 5000)
        return True

    def _baslik(self):
        deg = any(p.ed.document().isModified() for p in self.paneller) or getattr(self, "_json_degisti", False)
        self.setWindowTitle(f"{'* ' if deg else ''}{self.pr.ad}"
                            f"{'' if self.izlenen is None else f'  [deneme #{self.izlenen} izleniyor]'} - VEX Otonom Simülatörü")

    def _kayit_sor(self):
        if self.pr is None:
            return True
        if not (any(p.ed.document().isModified() for p in self.paneller) or getattr(self, "_json_degisti", False)):
            return True
        c = QMessageBox.question(self, "Kaydedilmemiş değişiklik", f"'{self.pr.ad}' projesindeki değişiklikler kaydedilsin mi?",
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
            QMessageBox.information(self, "Örnek proje", "Örnek projeler değiştirilmez. Değişiklikleri yeni bir klasöre kaydedin.")
            return self.farkli_kaydet()
        self.pr.kaydet(self.kaynaklar())
        for p in self.paneller:
            p.ed.document().setModified(False)
        self._json_degisti = False
        self._baslik()
        self.sb.showMessage(f"Kaydedildi: {self.pr.klasor}", 4000)
        return True

    def farkli_kaydet(self):
        os.makedirs(PROJELER, exist_ok=True)
        d = QFileDialog.getExistingDirectory(self, "Projeyi kaydetmek için boş bir klasör seçin", PROJELER)
        if not d:
            return False
        if os.listdir(d) and not os.path.exists(os.path.join(d, "proje.json")):
            QMessageBox.warning(self, "Klasör dolu", "Lütfen boş bir klasör seçin (ya da bir proje klasörü).")
            return False
        self.pr.kaydet(self.kaynaklar(), klasor=d)
        for p in self.paneller:
            p.ed.document().setModified(False)
        self._json_degisti = False
        self.ayar.setValue("son_proje", d)
        self._baslik()
        self.sb.showMessage(f"Kaydedildi: {d}", 4000)
        return True

    def proje_sec(self):
        d = QFileDialog.getExistingDirectory(self, "Proje klasörü (içinde proje.json olan)", PROJELER if os.path.isdir(PROJELER) else ORNEKLER)
        if d:
            if not os.path.exists(os.path.join(d, "proje.json")):
                QMessageBox.warning(self, "Proje değil", "Bu klasörde proje.json yok.")
                return
            self.proje_ac(d)

    def yeni_proje(self):
        dlg = YeniProjeDialog(self)
        if dlg.exec() != QDialog.Accepted:
            return
        veri = dlg.veri()
        os.makedirs(PROJELER, exist_ok=True)
        d = QFileDialog.getExistingDirectory(self, "Yeni proje için boş bir klasör seçin (ya da oluşturun)", PROJELER)
        if not d:
            return
        if os.listdir(d):
            QMessageBox.warning(self, "Klasör dolu", "Lütfen boş bir klasör seçin.")
            return
        with open(os.path.join(d, "proje.json"), "w", encoding="utf8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
        for r in veri["robotlar"]:
            with open(os.path.join(d, r["kod"]), "w", encoding="utf8", newline="\n") as f:
                f.write(sablon_py(r["robot"], r["taraf"]) if r["kod"].endswith(".py") else sablon(r["robot"], r["taraf"]))
        self.proje_ac(d)

    def awp_ayarla(self, esik):
        """Projenin AWP eşiği (SC8). Kaydedilince proje.json'a yazılır."""
        for a_, eylem in self.a_awp.items():
            eylem.setChecked(a_ == esik)
        if esik == self.pr.awp:
            return
        self.pr.veri["awp"] = esik
        self._json_degisti = True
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
        self.deneme_projesi(dlg.kimlik)

    def awp_uret(self):
        """Senaryo üretici penceresi (açıkken uygulama kullanılabilir)."""
        from uygulama.uretici_pencere import UreticiPenceresi
        w = getattr(self, "_uretici", None)
        if w is None or not w.isVisible():
            w = self._uretici = UreticiPenceresi(self, robot_listesi(), ROBOT_AD, tutucu, PROJELER)
        w.show()
        w.raise_()

    def mac_ac(self):
        """2'ye 2 maç penceresi. Bellek ve hız için ana penceredeki oynatma durur."""
        from uygulama.mac_pencere import MacPenceresi
        if self.calisiyor:
            self.duraklat_devam()
        w = getattr(self, "_mac_p", None)
        if w is None or not w.isVisible():
            if w is not None:
                w.deleteLater()
            w = self._mac_p = MacPenceresi(self, robot_listesi(), ROBOT_AD)
        w.show()
        w.raise_()

    def takimlar(self):
        from uygulama.takim_pencere import TakimPenceresi
        TakimPenceresi(self, robot_listesi(), ROBOT_AD).exec()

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
        self.proje_ac(d)

    def kaynaklar(self):
        return {i: p.ed.toPlainText() for i, p in enumerate(self.paneller)}

    def kod_degisti(self, i):
        self.kod_eski = True
        self.paneller[i].takip = False
        self._baslik()
        if self.canli.isChecked():
            self.canli_zam.start()

    # ------------------------------------------------------------------ anlık oynatma
    def _canli_degisti(self, on):
        self.ayar.setValue("canli", "1" if on else "0")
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
            self.sb.showMessage(f"Kod henüz derlenmiyor, son çalışan kod oynuyor  |  r{i}: {ileti}")
            return
        self.sb.showMessage("Kod derlendi, maç yeni kodla baştan oynuyor", 4000)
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
        self.saha.uyarilar = [f"r{i} {ROBOT_AD.get(self.pr.robotlar[i]['robot'], '')}: {t}" for i, t in u]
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
        self.kos = None
        try:
            self.kos = self.pr.kosucu(self.mac, self.kaynaklar())
        except CppError as e:
            i = e.robot or 0
            self.paneller[i].ed.set_marks(None, e.line)
            self.olaylar.addItem(f"r{i} DERLEME HATASI: {e}")
            self.olaylar.item(self.olaylar.count() - 1).setForeground(QColor(tema.HATA))
            self.sb.showMessage(f"r{i}: {e}", 10000)
        except Exception as e:
            self.olaylar.addItem(f"HATA: {type(e).__name__}: {e}")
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
        self.a_dur.setText("❚❚ Duraklat")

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
            self.a_dur.setText("❚❚ Duraklat")

    def duraklat_devam(self):
        if self.kos is None:
            return
        if self.kod_eski and not self.calisiyor and self.mac.t == 0:
            self._hazirla()
        self.calisiyor = not self.calisiyor and not self.kos.over
        self.saat = None
        self.a_dur.setText("❚❚ Duraklat" if self.calisiyor else "▶ Devam")

    def bir_satir(self):
        if self.kos is None or self.kos.over:
            return
        self.tek_satir, self.calisiyor, self.saat = True, True, None

    def denemeyi_izle(self, tohum, starts):
        """Denemeyi kendi başlangıç hatasıyla oynat. Çalıştır, Baştan, Yerleşim ya da proje açmak projenin kendi yerine döndürür."""
        if self.saha.yerlesim:
            self.a_yer.setChecked(False)
            self.saha.yerlesim = False
        self.gecici_baslangic, self.izlenen = [tuple(s) for s in starts], tohum
        self._baslik()
        self._izleyerek_baslat()
        self.sb.showMessage(f"Test denemesi #{tohum} izleniyor (başlangıç hatasıyla; proje değişmedi). Çalıştır ya da Baştan projenin kendi başlangıcına döner.", 10000)

    def _dongu(self):
        if not (self.calisiyor and self.kos is not None):
            return
        now = time.perf_counter()
        if self.saat is None:
            self.saat = (now, self.mac.t)
            self.olcum = (now, self.mac.t)
        w0, t0 = self.saat
        hedef = t0 + (now - w0) * self.hiz.value() / 10
        dur = False
        while self.mac.t < hedef - 1e-9 and time.perf_counter() - now < 0.035:   # arayüz donmasın: 35 ms bütçe
            self.kos.tick()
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
        if dur:
            self.calisiyor, self.tek_satir = False, False
            self.a_dur.setText("▶ Devam" if not self.kos.over else "❚❚ Duraklat")
        aralik = 0.05 if k <= 1 else 0.12                         # hızlı oynatmada daha seyrek çiz, fiziğe zaman kalsın
        if dur or now - getattr(self, "son_cizim", 0) > aralik:   # en çok ~20 kare/s; arada yalnız fizik ilerler
            self.son_cizim = now
            self.saha.ciz()
            self._guncelle()

    def _guncelle(self):
        m, k = self.mac, self.kos
        h, g = m.awp_counts()
        tg = "  ".join(f"{n}: {'KIRMIZI' if m.toggles[n] == 1 else 'nötr'}" for n in ("left", "bottom"))
        s = f"t = {m.t:5.2f} / {m.seconds:.0f} s    toggle  {tg}    yarım {h}/{m.cfg.awp_halves}, goal {g}/{m.cfg.awp_goals}    puan {m.points()}"
        if m.result:
            s += "    " + ("AWP KAZANILDI" if m.result["awp"] else "AWP YOK: " + "; ".join(m.result["neden"]))
            self.skor.setStyleSheet(f"color:{tema.IYI if m.result['awp'] else tema.HATA}")
        else:
            self.skor.setStyleSheet(f"color:{tema.BILGI}")
        self.skor.setText(s)
        hz = getattr(self, "gercek_hiz", None)
        self.saha.ust_yazi = f"t = {m.t:5.2f} s   " + (f"ÇALIŞIYOR  (gerçek hız {hz:.1f}x)" if self.calisiyor and hz else
                                                     "ÇALIŞIYOR" if self.calisiyor else ("BİTTİ" if k and k.over else "DURAKLATILDI"))
        while self.n_olay < len(m.events):
            t, txt = m.events[self.n_olay]
            self.olaylar.addItem(f"{t:6.2f} s  {txt}")
            if "HATA" in txt or "İHLAL" in txt or "DEVRİLDİ" in txt or "AWP YOK" in txt:
                self.olaylar.item(self.olaylar.count() - 1).setForeground(QColor(tema.HATA))
            self.olaylar.scrollToBottom()
            self.n_olay += 1
        if k is None:
            return
        for i, p in enumerate(self.paneller):
            prog = k.progs[i]
            if prog is None:
                continue
            err = None
            if prog.error:
                import re
                mm = re.match(r"satır (\d+)", prog.error)
                err = int(mm[1]) if mm else None
            if i in self.canli_hata:
                err = self.canli_hata[i][0]
            p.ed.set_marks(prog.current_line, err, follow=p.takip)
            pos, yaw = m.robots[i].pose()
            durum = "HATA" if prog.error else ("bitti" if prog.done else ("çalışıyor" if m.t > 0 else "hazır"))
            p.durum.setText(f"{durum:9s} | ({pos[0]:+.3f}, {pos[1]:+.3f}) m, {math.degrees(yaw):+6.1f}° | {prog.status[:70]}")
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
            QMessageBox.information(self, "Meşgul", "Bir arka plan işi zaten sürüyor.")
            return
        try:
            self.pr.kosucu(self.mac, self.kaynaklar()).kapat()
        except CppError as e:
            QMessageBox.warning(self, "Kod hatası", f"Önce derleme hatasını düzeltin:\n{e}")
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
        self.ilerleme.setFormat(f"{n} deneme: %p%")
        self.ilerleme.show()
        self.a_test.setEnabled(False)
        self.t_test = time.time()
        QTimer.singleShot(300, self._is_kontrol)

    def video_kaydet(self):
        if any(not f.done() for f, *_ in self.isler):
            QMessageBox.information(self, "Meşgul", "Bir arka plan işi zaten sürüyor.")
            return
        yol, _ = QFileDialog.getSaveFileName(self, "Video kaydet", os.path.join(self.pr.klasor, "otonom.mp4"), "MP4 video (*.mp4)")
        if not yol:
            return
        if not yazilabilir(yol):
            QMessageBox.warning(self, "Video kaydedilemiyor", f"Bu yere yazılamıyor:\n{yol}\n\nKlasör korumalı olabilir ya da dosya başka bir programda açıktır. "
                                "Başka bir yer ya da ad seçin.")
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
                self.sb.showMessage(f"100 deneme bitti ({time.time() - self.t_test:.0f} s): AWP %{oz['awp_yuzde']:.0f}", 15000)
                self._test_penceresi = TestPenceresi(self, self.test_pr, sonuclar, oz)
                self._test_penceresi.show()
            else:
                self.a_video.setEnabled(True)
                res = isler[0][0].result()
                QMessageBox.information(self, "Video hazır", f"{isler[0][2]}\n\nSonuç: {'AWP' if res.get('awp') else 'AWP yok'}, {res.get('puan')} puan")
        except Exception as e:
            self.a_test.setEnabled(True)
            self.a_video.setEnabled(True)
            ilk = (str(e).strip().splitlines() or [""])[0][:200]
            QMessageBox.critical(self, "Arka plan işi başarısız", f"{'Video kaydedilemedi' if tur == 'video' else 'Deneme testi yapılamadı'}.\n{type(e).__name__}: {ilk}")

    def closeEvent(self, e):
        if not self._kayit_sor():
            e.ignore()
            return
        self.zam.stop()
        for w in (getattr(self, "_uretici", None), getattr(self, "_mac_p", None)):
            if w is not None and w.isVisible():
                w.close()
        if self.kos is not None:
            self.kos.kapat()
        self.saha.kapat()
        if self.havuz is not None:
            self.havuz.shutdown(wait=False, cancel_futures=True)
        e.accept()


def acilmama_nedeni(e):
    """Proje açma hatası -> kullanıcıya Türkçe açıklama."""
    if isinstance(e, FileNotFoundError) and e.filename:
        return f"Projenin bir dosyası eksik: {os.path.basename(e.filename)}"
    if isinstance(e, json.JSONDecodeError):
        return f"proje.json bozuk (satır {e.lineno})."
    if isinstance(e, UnicodeDecodeError):
        return "Projedeki bir dosya UTF-8 metin değil."
    if isinstance(e, KeyError):
        return f"proje.json içindeki bilgi eksik ya da geçersiz: {e}"
    if isinstance(e, OSError):
        return f"Dosya okunamadı: {os.path.basename(e.filename or '')} ({e.strerror})"
    return str(e) or type(e).__name__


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


def uygulama_kur():
    """Koyu tema."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("VEX Otonom Simülatörü")
    tema.uygula(app)
    return app


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("proje", nargs="?", help="proje klasörü (içinde proje.json)")
    a = ap.parse_args()
    app = uygulama_kur()
    w = Ana(os.path.abspath(a.proje) if a.proje else None)
    w.resize(1800, 1000)
    w.showMaximized()
    QTimer.singleShot(0, w.yerlesimi_ayarla)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
