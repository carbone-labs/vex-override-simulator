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

from PySide6.QtCore import QSettings, QSize, Qt, QTimer, Signal                             # noqa: E402
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter                             # noqa: E402
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,  # noqa: E402
                               QFileDialog, QFormLayout, QFrame, QGraphicsOpacityEffect, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMenu, QMessageBox, QProgressBar, QPushButton, QSizePolicy, QSlider, QSplitter, QStackedWidget, QStatusBar,
                               QTableWidget, QTableWidgetItem, QToolButton, QVBoxLayout, QWidget)

from uygulama import dil, isci, tema                                                 # noqa: E402
from uygulama.adlar import okunur                                                    # noqa: E402
from uygulama.akis import ZamanAkisi                                                 # noqa: E402
from uygulama.dil import C, hata, sayi                                               # noqa: E402
from uygulama.olcu import OlcuKutusu                                                 # noqa: E402
from uygulama.editor import CodeEditor                                               # noqa: E402
from uygulama.oynatici import Oynatici                                               # noqa: E402
from uygulama.saha import KAMERALAR, SahaView                                        # noqa: E402
from uygulama.serit import Serit, beklenmeyen, gunluge_yaz, kurtarma_oku, kurtarma_sil, kurtarma_yaz   # noqa: E402
from uygulama.simge import logo, logo_resmi, simge                                                     # noqa: E402
from uygulama.skills_ayar import GpsDialog                                             # noqa: E402
from uygulama.skor import GoalListesi, OlayListesi, Tabela                           # noqa: E402
from vexsim.proje import ROBOTLAR, OnayYok, Proje, yerlesim_kontrol                           # noqa: E402
from vexsim import olcum as olcumler, paket                                           # noqa: E402
from vexsim.yer import ORNEKLER, PROJELER, isci_bagla, ornek_awp, ornek_mi, ornekler                                   # noqa: E402
from vexsim.game import AWP_ESIK, tutucu                                             # noqa: E402
from vexsim.arena import robot_class                                                  # noqa: E402
from vexsim.robots import kayitli                                                    # noqa: E402
from vexsim.uretici.yonet import bos_bellek_mb                                        # noqa: E402
from vexsim.vexcode import aktar                                                     # noqa: E402
from vexsim import gecmis                                                                # noqa: E402
from vexsim.vexcode.gps import oku as gps_oku                                            # noqa: E402
from vexsim.vexcode.hardware import donanim                                               # noqa: E402
from vexsim.vexcode.sensorler import oku as sensor_oku                                   # noqa: E402
from vexsim.vexcode.interp import CppError, derle                                           # noqa: E402

UYGULAMA = "Synapse"
DAR = 1420                                      # bundan dar pencerede sol menü simgeye iner
ROBOT_AD = {"assembly2": "Assembly 2", "axon": "AXON", "ornek_robot": "Örnek robot", **kayitli.liste()}


def robot_listesi():
    """Yerleşik + kayıtlı robotların kimlikleri (adlar ROBOT_AD'de tazelenir)."""
    k = kayitli.liste()
    ROBOT_AD.update(k)
    return [*ROBOTLAR, *k]


# =============================================================================== robot paneli
class Bolme(QSplitter):
    """Genişliği değişince haber veren bölme."""
    boyut = Signal()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.boyut.emit()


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
        self.b_al = QPushButton(C("Koddan al..."))
        self.b_al.setToolTip(C("VEXcode projesindeki kodu bu robota getir (.cpp, .py, .v5cpp, .v5python)"))
        self.b_al.clicked.connect(lambda: self.ana.kod_al(self.i))
        self.b_buyut = QPushButton(C("Büyüt"))
        self.b_buyut.setToolTip(C("Yalnız bu robotun kodunu göster"))
        self.b_buyut.clicked.connect(lambda: self.ana.panel_buyut(self.i))
        self.b_buyut.setVisible(len(ana.pr.robotlar) > 1)
        for b in (self.b_al, self.b_buyut):
            b.setProperty("kucuk", "1")
            h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        h.setContentsMargins(14, 0, 14, 0)
        h.setSpacing(5)
        self.sx, self.sy, self.sa = OlcuKutusu(1000), OlcuKutusu(1000), QDoubleSpinBox()
        for sb, lo, hi, st, suf, dec in ((self.sx, -1.8, 1.8, .005, " m", 3), (self.sy, -1.8, 1.8, .005, " m", 3),
                                         (self.sa, -180, 180, 1, "°", 1)):
            sb.setRange(lo, hi)
            sb.setSingleStep(st)
            sb.setSuffix(suf)
            sb.setDecimals(dec)
            sb.setKeyboardTracking(False)
            sb.setMinimumWidth(66)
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
        self.b_sensor = QPushButton(C("Sensörler"))
        self.b_sensor.setToolTip(C("Robottaki mesafe, renk, dönüş, çizgi sensörleri ve düğmeler"))
        self.b_sensor.clicked.connect(lambda: self.ana.sensor_ayarla(self.i))
        h.addWidget(self.b_sensor)
        v.addLayout(h)
        self.durum = QLabel()                   # görev ve robotun durumu
        self.durum.setContentsMargins(14, 0, 14, 0)
        self.durum.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)        # her karede değişen yazı yerleşimi oynatmasın
        v.addWidget(self.durum)
        self.uyari = QLabel()                   # robotta olmayan port ya da sensör gibi, puanı sessizce bozan sorunlar
        self.uyari.setWordWrap(True)
        self.uyari.setContentsMargins(14, 3, 14, 3)
        self.uyari.setStyleSheet(f"color:{tema.UYARI}")
        self.uyari.hide()
        v.addWidget(self.uyari)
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

    def uyari_goster(self, L):
        t = "\n".join(L[:2]) + (f"  (+{len(L) - 2})" if len(L) > 2 else "")
        if t != self.uyari.text():
            self.uyari.setText(t)
            self.uyari.setToolTip("\n".join(L))
            self.uyari.setVisible(bool(L))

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
        m = re.search(r"^[^\n/#]*\bauton\w*\s*\(", self.ed.toPlainText(), re.M)      # port tanımları değil, otonom görünsün
        if m:
            QTimer.singleShot(0, self, lambda n=self.ed.toPlainText()[:m.start()].count("\n"): self.ed.verticalScrollBar().setValue(n))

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
        for i, (varsay, taraf) in enumerate((("assembly2", "sağ"), (ROBOTLAR[1], "sol"))):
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
            f.addRow(C("İttifak ortağı") if i else C("Benim robotum"), h)
            self.satirlar.append((rb, tb, pb))
        self.mod.currentIndexChanged.connect(self._mod_degisti)
        if skills:
            self.mod.setCurrentIndex(self.mod.findData("skills"))
        f.addRow(QLabel(C("Sağ = alt duvar, sol = sol duvar (kırmızı ittifak). Her çeyrekte bir robot durur.\n"
                        "Kod, robotun port tanımları hazır yazılmış olarak açılır.\n"
                        "Robotlar kurala uygun bir yere konur; sahada sürükleyerek değiştirebilirsin.\n"
                        "Proje şuraya kaydedilir: {yol}", yol=PROJELER.replace(os.path.expanduser("~"), "~"))))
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
        pb.setChecked(r in ("axon", "ornek_robot"))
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
    if robot in ("assembly2", "axon"):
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
    if robot in ("assembly2", "axon"):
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
        v.addWidget(QLabel(C("{n} deneme, gerçek şart farklarıyla", n=oz["n"]) + "\n"
                           + C("Her denemede değişenler: robotun yeri (±1 cm, ±1°; duvara yaslıysa yalnız duvar boyunca), pil, motor gücü, zemin sürtünmesi, yön sensörünün hatası ve yerdeki parçaların yeri.") + "\n"
                           + C("Farkların büyüklüğü tahmindir; sahadaki oran farklı çıkabilir.") + "\n"
                           + C("Puan: ortalama {o}, en az {a}, en çok {b}", o=sayi(oz["puan_ort"], 1), a=oz["puan_min"], b=oz["puan_max"]) + "\n"
                           + (C("Hatasız çalışma: {p} puan", p=nom["puan"] if nom else "-") if sk else C("Hatasız çalışma: {awp}, {p} puan", awp=C("AWP") if nom and nom["awp"] else C("AWP yok"), p=nom["puan"] if nom else "-"))))
        if oz["nedenler"]:
            v.addWidget(QLabel(C("Başarısızlık nedenleri (bir denemede birden çok olabilir):")))
            for n, k in oz["nedenler"]:
                v.addWidget(QLabel("    " + C("{neden}: {k} deneme", neden=okunur(n, ana.robot_adi, ROBOT_AD), k=k)))
        v.addWidget(QLabel(C("Bir satıra çift tıklayın: o denemeyi aynı şartlarla sahada izleyin.")))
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
        self.setWindowTitle(UYGULAMA)
        self.setAcceptDrops(True)
        self.setMinimumSize(1180, 640)                          # yerleşimin istediği değil: dar pencerede menü küçülür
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
        self.disk = {}                      # dosya -> son bildiğimiz içerik (başka düzenleyicide değişti mi?)
        self.disk_zam = QTimer(self, interval=1500, timeout=self._disk_bak)
        self.kurtarma_zam = QTimer(self, interval=20000, timeout=self._kurtarma_yaz)
        self.disk_zam.start()
        self.kurtarma_zam.start()
        self.kurtar_bekliyor = False
        kurtar = None if devir is not None else kurtarma_oku()
        klasor = klasor or self.ayar.value("son_proje") or ornek_awp()
        if not os.path.exists(os.path.join(klasor, "proje.json")):
            klasor = ornek_awp()
        ornek = ornek_awp()
        if not self.proje_ac(klasor) and not self.proje_ac(ornek):      # son proje açılmıyorsa uygulama örnekle açılsın
            sys.exit(1)
        if kurtar:
            self._kurtar_sor(kurtar)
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
        act("karsi", "Karşılaştır", "Ctrl+H", self.karsilastir, "Kodun eski halleriyle karşılaştır ya da eski hale dön")
        act("basit", "CAD'siz robot kur...", "", self.basit_robot)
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
        act("paylas", "Dosya olarak paylaş...", "", self.paylas, "Projeyi robotlarıyla tek dosyaya koy")
        act("paylasilan", "Paylaşılan dosyayı aç...", "", self.paylasilan_ac, "Başka bir takımdan gelen .synapse dosyasını aç")
        act("foy", "Yerleşim föyü (PDF)...", "Ctrl+P", self.foy_kaydet, "Robotların sahadaki yerini ölçüleriyle yazdır")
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
        self.yigin, self.serit = QStackedWidget(), Serit()
        sag = QVBoxLayout()
        sag.setSpacing(0)
        sag.addWidget(self.serit)
        sag.addWidget(self.yigin, 1)
        h.addLayout(sag, 1)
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
        m = self.menu_kutu = QFrame()
        m.setProperty("panel", "1")
        m.setFixedWidth(176)
        self.menu_dar, self.menu_yazi = False, []
        v = QVBoxLayout(m)
        v.setContentsMargins(0, 18, 0, 6)
        v.setSpacing(0)
        h = QHBoxLayout()
        h.setContentsMargins(12, 0, 6, 0)
        h.setSpacing(10)
        x = QLabel()
        o = self.devicePixelRatioF()
        pm = logo_resmi(round(32 * o))
        pm.setDevicePixelRatio(o)
        x.setPixmap(pm)
        x.setFixedSize(32, 32)
        x.setAccessibleName(UYGULAMA)
        h.addWidget(x)
        x = QLabel(UYGULAMA)
        x.setFont(tema.baslik(24, True))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(x, 1)
        self.menu_yazi.append((x, UYGULAMA))
        v.addLayout(h)
        v.addSpacing(4)
        x = QLabel(C("Otonom simülatörü"))
        x.setFont(tema.baslik(13))
        x.setStyleSheet(f"color:{tema.SOLUK}; padding-left:12px")
        v.addWidget(x)
        self.menu_yazi.append((x, C("Otonom simülatörü")))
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
                self.menu_yazi.append((b, "  " + C(t)))
                b.setProperty("menu", "1")
                b.setCheckable(True)
                b.setIcon(simge(ad))
                b.setIconSize(QSize(22, 22))
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _, ad=ad: self.sayfa(ad))
                g.addButton(b)
                v.addWidget(b)
        return m

    def resizeEvent(self, e):
        """Dar ekranda (dizüstü, 1366 piksel) sol menü yalnız simge olur; sayfaya yer kalır."""
        super().resizeEvent(e)
        dar = self.width() < DAR
        if dar == self.menu_dar:
            return
        self.menu_dar = dar
        self.menu_kutu.setFixedWidth(56 if dar else 176)
        for w, t in self.menu_yazi:
            w.setText("" if dar else t)
            if isinstance(w, QPushButton):
                w.setToolTip(t.strip() if dar else "")
                w.setAccessibleName(t.strip())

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
        for d in ornekler():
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
        pm = QMenu(self)
        for k in ("yeni", "ac", "paylasilan"):
            pm.addAction(self.a[k])
        o = self.ornek_menusu()
        o.setTitle(C("Örnek projeler"))
        pm.addMenu(o)
        pm.addSeparator()
        for k in ("kaydet", "farkli", "karsi", "paylas", "foy"):
            pm.addAction(self.a[k])
        h.addWidget(self.dugme(C("Proje"), menu=pm))
        h.addWidget(self.dugme(self.a["kaydet"]))
        m = QMenu(self)
        for a in self.a_awp.values():
            m.addAction(a)
        self.b_awp = self.dugme(C("AWP eşiği"), menu=m)
        h.addWidget(self.b_awp)
        h.addSpacing(14)
        for k in ("yer", "karsi", "video", "test"):
            h.addWidget(self.dugme(self.a[k]))
        v.addWidget(w)

        self._yerlesti, self._alta_indi = False, None
        self.orta = orta = Bolme(Qt.Horizontal)
        orta.boyut.connect(lambda: self._yerlesti and QTimer.singleShot(0, self.cubugu_sigdir))
        orta.setChildrenCollapsible(False)               # kod paneli yanlışlıkla 0 genişliğe kapanmasın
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
        self.oynat_cubugu = w
        h.addWidget(self.dugme(self.a_calis, True))
        for a in (self.a_dur, self.a_bastan, self.a_satir):
            h.addWidget(self.dugme(a))
        h.addSpacing(8)
        self.hiz = QSlider(Qt.Horizontal)
        self.hiz.setRange(1, 40)
        self.hiz.setMinimumWidth(46)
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
        self.her_satir.ensurePolished(); self.her_satir.setMinimumWidth(self.her_satir.sizeHint().width() + 8)          # stil uygulanmadan ölçülürse yazı kesiliyor
        h.addWidget(self.her_satir)
        self.canli = QCheckBox(C("Anlık oynat"))
        self.canli.setToolTip(C("Kod değişince (yazma durunca) kendiliğinden derle ve maçı baştan oynat.\n"
                                "Kod derlenmiyorsa hatalı satır işaretlenir, son çalışan kod oynamaya devam eder."))
        self.canli.setChecked(self.ayar_al("canli", True, bool))
        self.canli.toggled.connect(self._canli_degisti)
        h.addWidget(self.canli)
        self.oynat_satiri = h
        self.onay_yeri = h.indexOf(self.her_satir)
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
        self.ipucu, self.sekme_satiri = x, h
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
        if self.focusWidget() in (None, *self.menu.values()):      # odak çizgisi eski ya da ilk düğmede kalmasın
            self.menu[ad].setFocus()
        self.menu[ad].setChecked(True)
        w = self.sayfalar[ad]
        for ad_ in ("tazele", "secenekleri_doldur"):
            if ad != "kod" and hasattr(w, ad_):
                getattr(w, ad_)()
        self.yigin.setCurrentWidget(w)
        if ad == "kod" and self.isVisible() and not self._yerlesti:       # sayfa görünmeden genişliği belli olmaz: bölme ilk açılışta ayarlanır
            QTimer.singleShot(0, self.yerlesimi_ayarla)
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
            if self.acik_sayfa == "kod":
                QTimer.singleShot(150, self.yerlesimi_ayarla)

    def yerlesimi_ayarla(self):
        self._yerlesti = True
        self.cubugu_sigdir()
        w = self.orta.width()
        a = max(int(w * 0.64), self.orta.widget(0).minimumWidth())          # oynatma çubuğu kesilmesin
        self.orta.setSizes([a, w - a])
        y = self.sol.height()
        self.sol.setSizes([max(200, y - 270), 270])

    def cubugu_sigdir(self):
        """Oynatma çubuğu ile kod paneli yan yana sığmıyorsa iki onay kutusu alttaki sekme satırına iner."""
        kutu = (self.her_satir, self.canli)
        if self._alta_indi is None:
            self._alta_indi, self._cubuk_tam = False, self.oynat_cubugu.minimumSizeHint().width()
        alta = self.orta.width() < self._cubuk_tam + max(p.minimumSizeHint().width() for p in self.paneller) + self.orta.handleWidth()
        if alta != self._alta_indi:
            self._alta_indi = alta
            for k, x in enumerate(kutu):
                (self.sekme_satiri if alta else self.oynat_satiri).insertWidget(self.sekme_satiri.indexOf(self.ipucu) if alta else self.onay_yeri + k, x)
            self.ipucu.setVisible(not alta)
            self.sekme_satiri.setContentsMargins(0, 0, 14 if alta else 0, 0)
            self.oynat_satiri.activate()
        self.orta.widget(0).setMinimumWidth(self.oynat_cubugu.minimumSizeHint().width())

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
                sensor_oku(r.get("sensorler"))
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
        if self.serit.tur != "kurtar":
            self.serit.gizle()
        self._disk_oku()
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
        self.mac.duvar_serbest = pr.duvarsizlar()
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
        self.mac.sensor = [sensor_oku(r.get("sensorler")) for r in pr.robotlar]
        self._baslik()
        self.bastan()
        self.son_projeye_yaz()
        self.sb.showMessage(C("Açıldı: {yol}", yol=klasor), 5000)
        return True

    def foy_kaydet(self):
        """Projedeki başlangıç yerlerinin ölçülü planı, A4 PDF."""
        from uygulama import plan
        self.ayak_izleri()
        yol, _ = QFileDialog.getSaveFileName(self, C("Yerleşim föyünü kaydet"), os.path.join(self.pr.klasor, C("yerlesim") + ".pdf"), "PDF (*.pdf)")
        if not yol:
            return
        if plan.foy_yaz(yol, self.pr, ROBOT_AD, self.son_sonuc()):
            self.sb.showMessage(C("Yazıldı: {yol}", yol=yol), 8000)
        else:
            QMessageBox.critical(self, C("Yazılamadı"), C("Dosya başka bir programda açık olabilir: {yol}", yol=yol))

    def ayak_izleri(self):
        from uygulama import plan
        for i, r in enumerate(self.pr.robotlar):
            plan.ayak_izi(self.mac, i, r["robot"])

    def son_sonuc(self):
        """Açık projenin son koşusu: '60 puan, AWP'; koşulmadıysa None."""
        k = os.path.normcase(os.path.abspath(self.pr.klasor))
        r = next((x.get("sonuc") for x in self.son_projeler() if os.path.normcase(x["klasor"]) == k), None)
        return None if not r else C("{p} puan", p=r["puan"]) + (", AWP" if r["awp"] else "")

    def _baslik(self):
        if self.pr is None:
            return
        deg = any(p.ed.document().isModified() for p in self.paneller) or getattr(self, "_json_degisti", False)
        izle = "" if self.izlenen is None else "  [" + C("deneme #{n} izleniyor", n=self.izlenen) + "]"
        self.setWindowTitle(f"{'* ' if deg else ''}{C(self.pr.ad)}{izle} - {UYGULAMA}")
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
        self._kurtarma_bitti()
        return True

    # ------------------------------------------------------------------ dosyalar: dışarıdaki değişiklik ve kurtarma
    def _disk_oku(self):
        self.disk = {}
        for i in range(len(self.pr.robotlar)):
            try:
                self.disk[i] = (os.stat(self.pr.yol(i)).st_mtime_ns, self.pr.kaynak(i))
            except (OSError, UnicodeDecodeError):
                pass

    def _disk_bak(self):
        """Kod dosyası VS Code gibi başka bir düzenleyicide değişmiş mi? Burada değişiklik yoksa yenisi yüklenir, varsa sorulur."""
        if self.pr is None or QApplication.activeModalWidget() is not None or len(self.paneller) != len(self.pr.robotlar):
            return
        for i, (mt, eski) in list(self.disk.items()):
            try:
                yeni_mt = os.stat(self.pr.yol(i)).st_mtime_ns
                if yeni_mt == mt:
                    continue
                yeni = self.pr.kaynak(i)
            except (OSError, UnicodeDecodeError):
                continue                                          # öbür program şu an yazıyor olabilir
            self.disk[i] = (yeni_mt, yeni)
            p = self.paneller[i]
            if yeni in (eski, p.ed.toPlainText()):
                continue
            ad = self.pr.robotlar[i]["kod"]
            if not p.ed.document().isModified():
                self._disktekini_al(i, yeni)
                self.sb.showMessage(C("{ad} başka bir programda değişti; yeni hali yüklendi.", ad=ad), 6000)
            else:
                self.serit.goster("uyari", C("{ad} başka bir programda da değişti. Burada kaydedilmemiş değişikliğin var; kaydedersen oradaki silinir.", ad=ad),
                                  [(C("Dosyadakini yükle"), lambda i=i: self._disktekini_al(i, self.pr.kaynak(i))), (C("Benimkini tut"), None)], kapat=False, ad="disk")

    def _disktekini_al(self, i, metin):
        ed = self.paneller[i].ed
        y = ed.verticalScrollBar().value()
        ed.selectAll()
        ed.insertPlainText(metin)                                 # geri alınabilsin
        ed.document().setModified(False)
        ed.verticalScrollBar().setValue(y)
        self._baslik()

    def panel_buyut(self, i):
        """Tek robotun kodu bütün yüksekliği alır; ikinci basışta ikisi de görünür."""
        tek = self.paneller[i].b_buyut.text() == C("Büyüt")
        for k, p in enumerate(self.paneller):
            p.setVisible(k == i or not tek)
            p.b_buyut.setText(C("İkisini göster") if tek else C("Büyüt"))

    def kod_al(self, i):
        """VEXcode projesinin kodunu robotun paneline getir (geri alınabilir)."""
        yol, _ = QFileDialog.getOpenFileName(self, C("VEXcode kodunu seç"), "", C("VEXcode kodu") + " (*.v5cpp *.v5python *.cpp *.py)")
        if not yol:
            return
        try:
            v = aktar.oku(yol)
        except (OSError, aktar.AktarHatasi) as e:
            QMessageBox.warning(self, C("Kod alınamadı"), hata(e.strerror if isinstance(e, OSError) else e))
            return
        r, p = self.pr.robotlar[i], self.paneller[i]
        if v["dil"] != r.get("dil", "cpp"):
            QMessageBox.warning(self, C("Dil farklı"), C("Bu robotun kodu {a}, seçtiğin dosya {b}. {b} için yeni bir proje aç.",
                                                          **{k: "Python" if d == "py" else "C++" for k, d in (("a", r.get("dil", "cpp")), ("b", v["dil"]))}))
            return
        p.ed.selectAll()
        p.ed.insertPlainText(v["metin"])
        self.sb.showMessage(C("{n} dosyadan kod alındı. Port uyarısı varsa portları robotunkilerle değiştir. Ctrl+Z geri alır.", n=len(v["dosyalar"])), 12000)

    def _degisti_mi(self):
        return self.pr is not None and (any(p.ed.document().isModified() for p in self.paneller) or self._json_degisti)

    def _kurtarma_yaz(self):
        if self._degisti_mi() and not self.kurtar_bekliyor:
            kurtarma_yaz(dict(klasor=self.pr.klasor, ad=self.pr.ad, kodlar=[p.ed.toPlainText() for p in self.paneller], veri=self.pr.veri))

    def _kurtar_sor(self, k):
        """Son oturum kaydedilmeden kapanmış."""
        self.kurtar_bekliyor = True

        def sil():
            self.kurtar_bekliyor = False
            kurtarma_sil()

        def yukle():
            if not self.proje_ac(k["klasor"]) or len(k["kodlar"]) != len(self.paneller):
                return
            for p, t in zip(self.paneller, k["kodlar"]):
                if t != p.ed.toPlainText():
                    p.ed.selectAll()
                    p.ed.insertPlainText(t)
            if k["veri"] != self.pr.veri and [r["robot"] for r in k["veri"]["robotlar"]] == [r["robot"] for r in self.pr.robotlar]:
                self.pr.veri = k["veri"]
                self._json_degisti = True
                for i, p in enumerate(self.paneller):
                    p.konum_goster(*self.pr.baslangic(i))
            self.kurtar_bekliyor = False
            self.bastan()
            self._baslik()
            self.sayfa("kod")
        self.serit.goster("uyari", C("Program son seferinde '{ad}' projesi kaydedilmeden kapanmış.", ad=C(str(k.get("ad")))),
                          [(C("Değişiklikleri geri getir"), yukle), (C("Sil"), sil)], kapat=False, ad="kurtar")

    def _kurtarma_bitti(self):
        """Değişiklikler kaydedildi ya da bırakıldı. Önceki oturumun yanıtlanmamış kopyası durur, sonraki açılışta yine sorulur."""
        if not self.kurtar_bekliyor:
            kurtarma_sil()

    def _yazilamadi(self, e):
        QMessageBox.critical(self, C("Kaydedilemedi"), C("Dosya yazılamadı: {neden}\nDosya salt okunur ya da başka bir programda açık olabilir. Kodun burada duruyor; Farklı kaydet ile başka yere kaydedebilirsin.",
                                                       neden=f"{os.path.basename(getattr(e, 'filename', '') or self.pr.klasor).removesuffix('.tmp')} ({e.strerror or e})"))

    def _ornek_mi(self):
        return ornek_mi(self.pr.klasor)

    def kaydet(self):
        if self._ornek_mi():
            QMessageBox.information(self, C("Örnek proje"), C("Örnek projeler değiştirilmez. Değişiklikleri yeni bir klasöre kaydedin."))
            return self.farkli_kaydet()
        self._disk_bak()
        if self.serit.tur == "disk" and QMessageBox.question(self, C("Dosya değişti"), C("Kod dosyası başka bir programda da değişti. Kaydedersen oradaki değişiklik silinir. Kaydedilsin mi?"),
                                                             QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
            return False
        try:
            self.pr.kaydet(self.kaynaklar())
        except OSError as e:
            self._yazilamadi(e)
            return False
        self._kaydedildi()
        self._hali_sakla()
        self._baslik()
        self.sb.showMessage(C("Kaydedildi: {yol}", yol=self.pr.klasor), 4000)
        return True

    def _hali_sakla(self, sonuc=None):
        """Kodun bu hali karşılaştırma için saklansın; yazılamazsa oynatmayı ya da kaydetmeyi bozmaz."""
        try:
            gecmis.ekle(self.pr.klasor, self.pr.veri, self.kaynaklar(), sonuc)
        except (OSError, ValueError) as e:
            self.sb.showMessage(C("Kodun bu hali saklanamadı: {neden}", neden=str(e)), 6000)

    def karsilastir(self):
        from uygulama.karsilastir import KarsilastirPenceresi
        if self.calisiyor:
            self.duraklat_devam()
        self.ayak_izleri()
        KarsilastirPenceresi(self).show()

    def hale_don(self, h):
        """Editördeki kodu ve yerleşimi saklanan hale çevir (kaydetmeden)."""
        if [(r["robot"], bool(r.get("on_yukleme")), r["kod"]) for r in h["veri"]["robotlar"]] != [(r["robot"], bool(r.get("on_yukleme")), r["kod"]) for r in self.pr.robotlar]:
            QMessageBox.information(self, C("Bu hale dön"), C("O zaman projedeki robotlar farklıydı; yalnız aynı robotlarla kaydedilen hallere dönülebilir."))
            return
        for p, t in zip(self.paneller, (h["kaynaklar"].get(i, "") for i in range(len(self.paneller)))):
            if t != p.ed.toPlainText():
                p.ed.selectAll()
                p.ed.insertPlainText(t)                     # Ctrl+Z ile geri alınabilir
        if h["veri"]["robotlar"] != self.pr.robotlar:
            self.pr.veri["robotlar"] = json.loads(json.dumps(h["veri"]["robotlar"]))
            self._json_degisti = True
            self.mac.gps = [gps_oku(r.get("gps")) for r in self.pr.robotlar]
            self.mac.sensor = [sensor_oku(r.get("sensorler")) for r in self.pr.robotlar]
            for i, p in enumerate(self.paneller):
                p.konum_goster(*self.pr.baslangic(i))
        self.bastan()
        self._baslik()
        self.sayfa("kod")

    def _kaydedildi(self):
        for p in self.paneller:
            p.ed.document().setModified(False)
        self._json_degisti = False
        self._disk_oku()
        self.serit.gizle("disk")
        self._kurtarma_bitti()

    def farkli_kaydet(self):
        ad, ok = QInputDialog.getText(self, C("Farklı kaydet"), C("Yeni projenin adı") + ":", QLineEdit.Normal, C(self.pr.ad))
        ad = ad.strip()
        if not ok or not ad:
            return False
        eski, d = (self.pr.klasor, self.pr.veri.get("ad")), yeni_klasor(ad)
        try:
            self.pr.veri["ad"] = ad
            self.pr.kaydet(self.kaynaklar(), klasor=d)
        except OSError as e:
            self.pr.klasor, self.pr.veri["ad"] = eski
            self._yazilamadi(e)
            return False
        self._kaydedildi()
        self.son_projeye_yaz()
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
        d = yeni_klasor(veri["ad"])
        os.makedirs(d, exist_ok=True)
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

    def robot_ekle(self, *_, duzenle=None):
        """Robot kaydı penceresi; kaydedilince robot tek başına bir deneme projesinde açılır. duzenle: kayıtlı robotun kimliği."""
        from uygulama.robot_kayit import RobotKayitDialog, cadsiz
        if duzenle and cadsiz(duzenle):
            return self.basit_robot(duzenle=duzenle)
        if self.calisiyor:
            self.duraklat_devam()
        dlg = RobotKayitDialog(self)
        if duzenle:
            try:
                dlg.duzenle(duzenle)
            except (OSError, ValueError, KeyError, IndexError) as e:
                dlg.reject()
                QMessageBox.warning(self, C("Robotu düzenle"), C("Kayıt okunamadı:") + f" {hata(e)}")
                return
        ok = dlg.exec() == QDialog.Accepted
        self.saha.ciz()
        if not ok:
            return
        self.robotlar_degisti()
        self.deneme_projesi(dlg.kimlik)

    def basit_robot(self, *_, duzenle=None):
        """Ölçülerden robot; kaydedilince deneme projesinde açılır."""
        from uygulama.basit_robot import BasitRobotDialog
        if self.calisiyor:
            self.duraklat_devam()
        d = BasitRobotDialog(self, duzenle)
        if d.exec() == QDialog.Accepted:
            self.robotlar_degisti()
            self.deneme_projesi(d.kimlik)

    def robotlar_degisti(self):
        """Yeni robot öbür sayfaların listelerinde de görünsün."""
        robot_listesi()
        for ad in ("mac", "sk", "ur", "tak", "rob"):
            w = self.sayfalar.get(ad)
            if w is not None and hasattr(w, "robotlari_tazele"):
                w.robotlari_tazele(robot_listesi())

    # ------------------------------------------------------------------ paylaşım dosyası
    def _paylas_sor(self, ad, kimlikler):
        """(dosya yolu, ölçümler de eklensin mi) ya da None."""
        olcumlu = False
        if any(olcumler.oku(r) for r in kimlikler):
            q = QMessageBox(QMessageBox.Question, C("Paylaş"), C("Dosyaya robot, kod ve başlangıç yerleri konur. Takım kayıtları ve erişim anahtarı konmaz."),
                            QMessageBox.Ok | QMessageBox.Cancel, self)
            k = QCheckBox(C("Robotun gerçek ölçümlerini de ekle"))
            q.setCheckBox(k)
            if q.exec() != QMessageBox.Ok:
                return None
            olcumlu = k.isChecked()
        os.makedirs(PROJELER, exist_ok=True)
        temiz = re.sub(r'[<>:"/\\|?*]+', " ", ad).strip()[:60] or "synapse"
        yol, _ = QFileDialog.getSaveFileName(self, C("Paylaşım dosyasını kaydet"), os.path.join(PROJELER, temiz + paket.UZANTI), "Synapse (*.synapse)")
        return (yol, olcumlu) if yol else None

    def _paketle(self, fn, hedef):
        try:
            fn(*hedef)
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.critical(self, C("Yazılamadı"), hata(e))
            return
        self.sb.showMessage(C("Yazıldı: {yol}", yol=hedef[0]), 8000)
        QMessageBox.information(self, C("Paylaşım dosyası hazır"), C("{yol}\n\nBu dosyayı istediğiniz yolla gönderin. Karşı taraf Synapse'te Proje > Paylaşılan dosyayı aç ile açar.", yol=hedef[0]))

    def paylas(self):
        if not self._kayit_sor():
            return
        klasor = self.pr.klasor
        h = self._paylas_sor(self.pr.ad, [r["robot"] for r in self.pr.robotlar])
        if h:
            self._paketle(lambda yol, o: paket.proje_yaz(yol, klasor, o), h)

    def robot_paylas(self, kimlik):
        h = self._paylas_sor(ROBOT_AD[kimlik], [kimlik])
        if h:
            self._paketle(lambda yol, o: paket.robot_yaz(yol, kimlik, o), h)

    def paylasilan_ac(self, yol=None):
        """Başkasından gelen .synapse dosyası: robotu ve projeyi ekler, projeyi açar."""
        if not yol:
            yol, _ = QFileDialog.getOpenFileName(self, C("Paylaşılan dosyayı aç"), os.path.expanduser("~"), "Synapse (*.synapse)")
        if not yol:
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            r = paket.ac(yol)
        except (OSError, ValueError) as e:
            QApplication.restoreOverrideCursor()
            QMessageBox.warning(self, C("Dosya açılamadı"), hata(e))
            return
        QApplication.restoreOverrideCursor()
        self.robotlar_degisti()
        if r["klasor"]:
            if self.proje_ac(r["klasor"]):
                self.sayfa("kod")
        else:
            self.sayfa("rob")
            QMessageBox.information(self, C("Robot eklendi"), C("{ad} robotlar listesinde.", ad=ROBOT_AD[next(iter(r["robotlar"].values()))]) if r["yeni"] else
                                    C("Bu robot zaten kayıtlıydı; değişen bir şey yok."))

    def dragEnterEvent(self, e):
        if any(u.toLocalFile().lower().endswith(paket.UZANTI) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        yol = next((u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(paket.UZANTI)), None)
        if yol:
            QTimer.singleShot(0, lambda: self.paylasilan_ac(yol))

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

    def sensor_ayarla(self, i):
        from uygulama.sensor_pencere import SensorDialog
        r = self.pr.robotlar[i]
        self.bastan()                                       # yerler robotun başlangıç duruşunda gösterilir
        dolu = set(donanim(r["robot"])["motors"]) | set(donanim(r["robot"])["imu"]) | set(donanim(r["robot"])["three_wire"]) | ({r["gps"]["port"]} if r.get("gps") else set())
        d = SensorDialog(self, r.get("sensorler"), ROBOT_AD.get(r["robot"], r["robot"]), self.mac, i, r.get("dil") or "cpp", dolu)
        if d.exec() != QDialog.Accepted or d.deger() == r.get("sensorler"):
            return
        r.pop("sensorler", None)
        if d.deger():
            r["sensorler"] = d.deger()
        self.mac.sensor[i] = sensor_oku(r.get("sensorler"))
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
            self._guncelle()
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
        self.mac.duvar_serbest = self.pr.duvarsizlar()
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
        self.mac.duvar_serbest = self.pr.duvarsizlar()
        self.mac.reset(self.gecici_baslangic or self.pr.baslangiclar(), isci.cek(self.izlenen, len(self.pr.robotlar)))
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
            self.serit.gizle("ic")
        except OnayYok:
            self.serit.goster("uyari", C("Bu proje başkasından geldi. Kodu sağda okuyabilirsin; sen izin verene kadar çalışmaz."), [(C("Kodu çalıştır"), self._kodu_onayla)], kapat=False, ad="onay")
        except CppError as e:
            i = e.robot or 0
            self.paneller[i].ed.set_marks(None, e.line)
            self.hata_yazisi[i] = hata(e)
            self.olaylar.yaz(f"{self.robot_adi(i)} {C('DERLEME HATASI')}: {hata(e)}", "kotu")
            self.sb.showMessage(f"{self.robot_adi(i)}: {hata(e)}", 10000)
        except Exception as e:
            self.olaylar.yaz(f"{C('HATA')}: {type(e).__name__}: {e}", "kotu")
            metin = gunluge_yaz(type(e), e, e.__traceback__)
            self.serit.goster("hata", C("Maç başlatılamadı: {neden}", neden=f"{type(e).__name__}: {str(e)[:160]}"),
                              [(C("Hata raporunu kopyala"), lambda: QApplication.clipboard().setText(metin))], ad="ic")
        self.kod_eski = False
        self.canli_hata = {}
        self.canli_zam.stop()
        self.n_olay = 0
        self.son_satirlar = None
        self._uyari_guncelle()
        self._guncelle()
        self.saha.ciz()
        return self.kos is not None

    def _kodu_onayla(self):
        """Başkasından gelen projenin kodu çalışabilir."""
        self.pr.veri.pop("disaridan", None)
        try:
            self.pr.kaydet()
        except OSError:
            self._json_degisti = True
        self.bastan()

    def _soldur(self):
        """Tabeladaki sonuç eski kodun: soluk gösterilir."""
        eski = bool(self.canli_hata) or self.kod_eski and not self.calisiyor
        if eski != (self.skor.graphicsEffect() is not None):
            e = QGraphicsOpacityEffect(self.skor) if eski else None
            if e:
                e.setOpacity(.35)
            self.skor.setGraphicsEffect(e)
            self.skor.setToolTip(C("Bu sonuç kodun önceki halinin") if eski else "")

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
        """Denemeyi kendi şartlarıyla oynat. Çalıştır, Baştan, Yerleşim ya da proje açmak projenin kendi yerine döndürür."""
        if self.saha.yerlesim:
            self.a_yer.setChecked(False)
            self.saha.yerlesim = False
        self.gecici_baslangic, self.izlenen = [tuple(s) for s in starts], tohum
        self._baslik()
        self.sayfa("kod")
        self._izleyerek_baslat()
        self.sb.showMessage(C("Test denemesi #{n} izleniyor (kendi şartlarıyla; proje değişmedi). Çalıştır ya da Baştan projenin kendi başlangıcına döner.", n=tohum), 10000)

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
                self._hali_sakla(dict(puan=int(r["puan"]), awp=bool(r["awp"])))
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
        self._soldur()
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
                p.uyari_goster([])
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
            k_, b_ = (39.3701, "in") if dil.BIRIM == "in" else (1, "m")
            yer = f"({sayi(pos[0] * k_, 2, True)}, {sayi(pos[1] * k_, 2, True)}) {b_}, {math.degrees(yaw):.0f}°"
            if prog.error or i in self.canli_hata:
                yazi = hata(prog.error or self.canli_hata[i][1])
            elif g is not None and g.tur not in ("suruyor", "son"):
                yazi = f"{C('Görev')} {g.no}: {g.ad}, {g.satir_yazisi()}   {yer}"
            else:
                yazi = f"{hata(durumlar[i])[:60] if m.t > 0 else C('Hazır')}   {yer}"
            p.durum.setText(yazi)
            p.durum.setToolTip(yazi)
            p.durum.setStyleSheet(f"color:{tema.HATA if prog.error or i in self.canli_hata else tema.SOLUK}")
            p.uyari_goster([hata(x) for x in k.ctx[i].warnings])
            scr = k.ctx[i].screen
            if p.ekran.count() != len(scr):
                p.ekran.clear()
                p.ekran.addItems(scr)
                p.ekran.scrollToBottom()

    # ------------------------------------------------------------------ arka plan işleri
    def _havuz(self):
        if self.havuz is None:
            self.havuz = cf.ProcessPoolExecutor(max_workers=int(max(1, min(3, (os.cpu_count() or 2) - 1, bos_bellek_mb() // 450))), initializer=isci_bagla)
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
                                 self.gecici_baslangic, self.izlenen)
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
        self.disk_zam.stop()
        self.kurtarma_zam.stop()
        if not self._devredildi:
            self._kurtarma_bitti()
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


def yeni_klasor(ad):
    """Projeler klasöründe bu ad için kullanılmayan bir klasör."""
    taban = re.sub(r'[<>:"/\\|?*\x00-\x1f ]+', " ", " ".join(ad.split())).strip(" .")[:60] or "proje"
    d, n = os.path.join(PROJELER, taban), 2
    while os.path.exists(d):
        d, n = os.path.join(PROJELER, f"{taban} ({n})"), n + 1
    return d


def acilmama_nedeni(e):
    """Proje açma hatası -> kullanıcıya Türkçe açıklama."""
    if isinstance(e, FileNotFoundError) and e.filename:
        return C("Projenin bir dosyası eksik: {ad}", ad=os.path.basename(e.filename))
    if isinstance(e, json.JSONDecodeError):
        return C("proje.json bozuk (satır {n}).", n=e.lineno)
    if isinstance(e, UnicodeDecodeError):
        return C("Projedeki bir dosya UTF-8 metin değil.")
    if isinstance(e, KeyError):
        return C("proje.json içindeki bilgi eksik ya da geçersiz: {neden}", neden=e)
    if isinstance(e, OSError):
        return C("Dosya okunamadı: {ad} ({neden})", ad=os.path.basename(e.filename or ""), neden=e.strerror)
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
    dil.BIRIM = "in" if ayar.value("birim") == "in" else "mm"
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
    app.setApplicationName(UYGULAMA)
    if sys.platform == "win32":                                  # görev çubuğunda pythonw değil Synapse görünsün
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(UYGULAMA)
    app.setWindowIcon(logo())
    gorunum_ayarla(QSettings("VEXSim", "OtonomSimulator"))
    ROBOT_AD["ornek_robot"] = C("Örnek robot")
    return app


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("proje", nargs="?", help="proje klasörü (içinde proje.json) ya da .synapse dosyası")
    ap.add_argument("--sina", nargs="+", metavar=("RAPOR", "CAD"), help="kurulumu dene, sonucu rapora yaz")
    a = ap.parse_args()
    app = uygulama_kur()
    if a.sina:
        from uygulama.sina import calistir
        return calistir(app, *a.sina[:2])
    gelen = os.path.abspath(a.proje) if a.proje and a.proje.lower().endswith(paket.UZANTI) else None
    klasor = os.path.abspath(a.proje) if a.proje and not gelen else None
    app.pencere = None
    sys.excepthook = lambda t, d, iz: beklenmeyen(app.pencere, t, d, iz)
    w = app.pencere = Ana(klasor, sayfa="kod" if klasor else None)
    if gelen:
        QTimer.singleShot(300, lambda: app.pencere.paylasilan_ac(gelen))
    w.resize(1600, 900)
    w.showMaximized()
    del w                                                # dil değişince yerine yenisi geçer (app.pencere)
    if not gelen and not app.pencere.ayar_al("tur_goruldu", False, bool):
        QTimer.singleShot(400, lambda: app.pencere.tur_baslat())
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
