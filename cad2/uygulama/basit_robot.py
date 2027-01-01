"""CAD'siz robot penceresi: ölçüler solda yazılır, sağdaki ölçülü çizim hemen değişir."""
import re

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.dil import C, birim, hata, uzunluk
from uygulama.olcu import OlcuKutusu
from vexsim.kayit import basit
from vexsim.kayit.kaydet import kimlik_yap
from vexsim.robots import kayitli


class Cizim(QWidget):
    """Üstten ve yandan görünüş; parçalar basit.parcalar'dan, yani kaydedilecek robotun kendisi."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(420, 420)
        self.o = dict(basit.VARSAYILAN)

    def paintEvent(self, _):
        o = self.o
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            P, n, rol = basit.parcalar(o)
        except (ValueError, ZeroDivisionError):
            return
        W, H = self.width(), self.height()
        boy = o["boy"] + (o["uzan"] + 45 if o["kiskac"] else 0)
        z1 = max(o["yuk"], o["ust"] + 45 if o["kiskac"] else 0)
        k = max(.05, min((W - 120) / max(boy, 1), (H - 190) / max(o["en"] + z1, 1)))
        x0 = (W - boy * k) / 2 + o["boy"] / 2 * k + 16
        yu, yy = 52 + o["en"] / 2 * k, H - 54                 # üst görünüşün ekseni, yan görünüşün zemini
        p.setFont(tema.baslik(13))
        p.setPen(QColor(tema.SOLUK))
        p.drawText(QPointF(12, 22), C("Üstten"))
        p.drawText(QPointF(12, yu + o["en"] / 2 * k + 52), C("Yandan"))
        kalem = lambda c, w=1.3, s=Qt.SolidLine: p.setPen(QPen(QColor(c), w, s))

        def kutu(v, yer, yan, dz=0):
            a, b = v.min(0) + yer, v.max(0) + yer
            if yan:
                return QRectF(QPointF(x0 + a[1] * k, yy - (b[2] + dz) * k), QPointF(x0 + b[1] * k, yy - (a[2] + dz) * k))
            return QRectF(QPointF(x0 + a[1] * k, yu - b[0] * k), QPointF(x0 + b[1] * k, yu - a[0] * k))
        p.setBrush(Qt.NoBrush)
        kalem(tema.KENAR)
        p.drawLine(QPointF(24, yy), QPointF(W - 24, yy))
        for i, (_, (v, _f), yer) in enumerate(P):
            r = rol.get(i)
            for yan in (False, True):
                q = kutu(v, yer, yan)
                kalem(tema.VURGU if r else tema.BASLIK if i >= n else tema.SOLUK)
                if i < n and yan:
                    p.drawEllipse(q)
                else:
                    p.drawRect(q)
                if r and yan and o["ust"] > o["alt"]:         # kıskacın en yüksek duruşu
                    kalem(tema.VURGU, 1, Qt.DotLine)
                    p.drawRect(kutu(v, yer, True, o["ust"] - o["alt"]))

        def olcu(a, b, yazi):
            p.setPen(QPen(QColor(tema.OLCU), 1.1))
            p.drawLine(a, b)
            for q in (a, b):
                p.drawLine(QPointF(q.x() - 4, q.y() + 4), QPointF(q.x() + 4, q.y() - 4))
            w = p.fontMetrics().horizontalAdvance(yazi) + 8
            h = p.fontMetrics().height()
            p.save()
            kisa = abs(b.x() - a.x()) + abs(b.y() - a.y()) < w + 14          # sığmıyorsa yazı çizginin sağında
            p.translate((a.x() + b.x()) / 2 if not kisa else max(a.x(), b.x()) + w / 2 + 6, (a.y() + b.y()) / 2)
            if abs(b.y() - a.y()) > abs(b.x() - a.x()):
                p.rotate(-90)
            p.fillRect(QRectF(-w / 2, -h / 2, w, h), QColor(tema.PANEL))
            p.drawText(QRectF(-w / 2, -h / 2, w, h), Qt.AlignCenter, yazi)
            p.restore()
        a0, a1 = x0 - o["boy"] / 2 * k, x0 + o["boy"] / 2 * k
        olcu(QPointF(a0 - 22, yu + o["en"] / 2 * k), QPointF(a0 - 22, yu - o["en"] / 2 * k), uzunluk(o['en']))
        olcu(QPointF(a0, yu + o["en"] / 2 * k + 18), QPointF(a1, yu + o["en"] / 2 * k + 18), uzunluk(o['boy']))
        olcu(QPointF(a0 - 22, yy), QPointF(a0 - 22, yy - o["yuk"] * k), uzunluk(o['yuk']))
        if o["kiskac"]:
            xt = x0 + (o["boy"] / 2 + o["uzan"]) * k
            olcu(QPointF(a1, yy + 20), QPointF(xt, yy + 20), uzunluk(o['uzan']))
            olcu(QPointF(xt + 50 * k + 14, yy), QPointF(xt + 50 * k + 14, yy - o["alt"] * k), uzunluk(o['alt']))
            if o["ust"] > o["alt"]:
                olcu(QPointF(xt + 50 * k + 38, yy), QPointF(xt + 50 * k + 38, yy - o["ust"] * k), uzunluk(o['ust']))


class BasitRobotDialog(QDialog):
    def __init__(self, ana, kimlik=None):
        super().__init__(ana)
        self.kimlik, self.duzenlenen = None, kimlik
        self.setWindowTitle(C("CAD'siz robot"))
        g = self.screen().availableGeometry()
        self.resize(min(1060, g.width() - 40), min(780, g.height() - 60))
        h = QHBoxLayout(self)
        h.setContentsMargins(24, 20, 24, 20)
        h.setSpacing(20)
        sol = QWidget()
        sol.setFixedWidth(430)
        v = QVBoxLayout(sol)
        v.setContentsMargins(0, 0, 0, 0)
        x = QLabel(C("CAD'siz robot"))
        x.setFont(tema.baslik(24))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        v.addWidget(x)
        x = QLabel(C("Robotunu cetvelle ölç. Kutulardan oluşan sade bir robot kurulur: sürüş, çarpışma ve kıskaç çalışır, ama gerçek robotun ayrıntıları yoktur. CAD'in olunca CAD'den ekle."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        v.addWidget(x)
        ic = QWidget()
        f = QFormLayout(ic)
        f.setContentsMargins(0, 8, 12, 8)
        f.setVerticalSpacing(8)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        D = basit.VARSAYILAN

        def bolum(t):
            y = QLabel(C(t))
            y.setFont(tema.baslik(16))
            y.setStyleSheet(f"color:{tema.BASLIK}; padding-top:8px")
            f.addRow(y)

        def sayi(ad, a, b, yazi, adim=5):
            s = OlcuKutusu()
            s.setDecimals(0)
            s.setRange(a, b)
            s.setSingleStep(adim)
            s.setValue(int(D[ad]))
            s.valueChanged.connect(self._degisti)
            f.addRow(C(yazi), s)
            return s
        self.ad = QLineEdit()
        self.ad.setPlaceholderText(C("örn. 1234A robotu"))
        f.addRow(C("Robotun adı"), self.ad)
        self.kutle = QDoubleSpinBox()
        self.kutle.setRange(1, 15)
        self.kutle.setValue(5.5)
        self.kutle.setSingleStep(.1)
        self.kutle.setSuffix(" kg")
        f.addRow(C("Kütle, bataryayla"), self.kutle)
        bolum("Gövde")
        self.en, self.boy, self.yuk = sayi("en", 200, 457, "Genişlik"), sayi("boy", 180, 457, "Uzunluk, kıskaç hariç"), sayi("yuk", 90, 457, "Yükseklik")
        self.tampon = QCheckBox(birim(C("Arkası toggle'a değiyor (yerden 336 mm)")))
        self.tampon.setChecked(True)
        self.tampon.toggled.connect(self._degisti)
        f.addRow(self.tampon)
        bolum("Sürüş")
        self.cap = QComboBox()
        for t, c in (("2,75\"  (69,9 mm)", 69.85), ("3,25\"  (82,6 mm)", 82.55), ("4\"  (101,6 mm)", 101.6)):
            self.cap.addItem(t, c)
        self.cap.setCurrentIndex(1)
        self.teker, self.duz = QComboBox(), QComboBox()
        for n in (2, 3, 4):
            self.teker.addItem(str(n), n)
        for t, d in (("Hepsi omni", 0), ("Ortadakiler düz", 1), ("Hepsi düz", 2)):
            self.duz.addItem(C(t), d)
        for w in (self.cap, self.teker, self.duz):
            w.currentIndexChanged.connect(self._degisti)
        f.addRow(C("Teker çapı"), self.cap)
        f.addRow(C("Her yanda teker"), self.teker)
        f.addRow(C("Teker türü"), self.duz)
        self.motor, self.kartus, self.adet = QComboBox(), QComboBox(), QSpinBox()
        self.motor.addItems(["11W", "5.5W"])
        self.kartus.addItems(["100 rpm", "200 rpm", "600 rpm"])
        self.kartus.setCurrentIndex(1)
        self.motor.currentIndexChanged.connect(self._motor)
        self.adet.setRange(1, 4)
        self.adet.setValue(2)
        self.adet.valueChanged.connect(self._portlar)
        s = QHBoxLayout()
        s.addWidget(self.motor)
        s.addWidget(self.kartus)
        f.addRow(C("Motor ve kartuş"), s)
        f.addRow(C("Her yanda motor"), self.adet)
        self.md, self.td = QSpinBox(), QSpinBox()
        s = QHBoxLayout()
        for w, n in ((self.md, 48), (self.td, 48)):
            w.setRange(6, 120)
            w.setValue(n)
            w.setSuffix(C(" diş"))
            s.addWidget(w)
        f.addRow(C("Dişli: motor, teker"), s)
        self.p_sol, self.p_sag, self.p_kal, self.p_imu = QLineEdit(), QLineEdit(), QLineEdit(), QSpinBox()
        self.p_imu.setRange(0, 21)
        self.p_imu.setSpecialValueText(C("yok"))
        f.addRow(C("Sol motor portları"), self.p_sol)
        f.addRow(C("Sağ motor portları"), self.p_sag)
        f.addRow(C("Yön sensörü portu"), self.p_imu)
        bolum("Kıskaç ve kaldırma")
        self.kis = QCheckBox(C("Pnömatik kıskacı var (A portu)"))
        self.kis.setChecked(True)
        self.kis.toggled.connect(self._degisti)
        f.addRow(self.kis)
        self.uzan = sayi("uzan", 50, 200, "Gövdenin önünden uzaklığı")
        self.alt = sayi("alt", 60, 430, "En alçakken yerden")
        self.ust = sayi("ust", 60, 900, "En yüksekken yerden", 10)
        f.addRow(C("Kaldırma motoru portları"), self.p_kal)
        x = QLabel(C("Ölçüler pin'in tutulduğu noktaya göredir. Kaldırma düşey hareket eder; iki yükseklik aynıysa kaldırma yoktur."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        f.addRow(x)
        k = QScrollArea()
        k.setWidgetResizable(True)
        k.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        k.setWidget(ic)
        v.addWidget(k, 1)
        self.sorun = QLabel()
        self.sorun.setWordWrap(True)
        self.sorun.setStyleSheet(f"color:{tema.HATA}")
        v.addWidget(self.sorun)
        s = QHBoxLayout()
        s.addStretch()
        b = QPushButton(C("Vazgeç"))
        b.clicked.connect(self.reject)
        s.addWidget(b)
        self.b = QPushButton(C("Kaydet ve sahada dene"))
        self.b.setProperty("ana", "1")
        self.b.setDefault(True)
        self.b.clicked.connect(self.kaydet)
        s.addWidget(self.b)
        v.addLayout(s)
        h.addWidget(sol)
        self.ciz = Cizim()
        self.ciz.setStyleSheet(f"background:{tema.PANEL}")
        h.addWidget(self.ciz, 1)
        self._portlar()
        if kimlik:
            self._doldur(kimlik)
        self._degisti()

    def _doldur(self, kimlik):
        """Kayıtlı CAD'siz robotun değerleri."""
        v, o = kayitli.oku(kimlik), basit.olculeri(kimlik)
        s, k = v["surus"], v["kaldirma"]
        self.ad.setText(v["ad"])
        self.kutle.setValue(v["kutle"])
        for w, ad in ((self.en, "en"), (self.boy, "boy"), (self.yuk, "yuk"), (self.uzan, "uzan"), (self.alt, "alt"), (self.ust, "ust")):
            w.setValue(o[ad])
        for w, ad in ((self.cap, "cap"), (self.teker, "teker"), (self.duz, "duz")):
            w.setCurrentIndex(max(0, w.findData(o[ad])))
        self.tampon.setChecked(o["tampon"])
        self.kis.setChecked(o["kiskac"])
        self.motor.setCurrentText(s["motor"])
        self.kartus.setCurrentText(f"{s['kartus']} rpm")
        self.adet.setValue(s["adet"])
        self.md.setValue(s["motor_dis"])
        self.td.setValue(s["teker_dis"])
        y = lambda p: ", ".join(map(str, p))
        self.p_sol.setText(y(s["sol_port"]))
        self.p_sag.setText(y(s["sag_port"]))
        self.p_imu.setValue(s["imu_port"] or 0)
        if k["tur"] != "yok":
            self.p_kal.setText(y(k["sol_port"] + k["sag_port"]))

    def _motor(self):
        if self.motor.currentText() == "5.5W":
            self.kartus.setCurrentIndex(1)
        self.kartus.setEnabled(self.motor.currentText() == "11W")

    def _portlar(self, *_):
        n = self.adet.value()
        y = lambda a, b: ", ".join(str(i) for i in range(a, b))
        self.p_sol.setText(y(1, n + 1))
        self.p_sag.setText(y(n + 1, 2 * n + 1))
        self.p_kal.setText(y(2 * n + 1, 2 * n + 3))
        self.p_imu.setValue(max(10, 2 * n + 3))

    def olcu(self):
        def deger(w):
            x = round(w.value(), 1)
            return int(x) if x == int(x) else x
        return dict(en=deger(self.en), boy=deger(self.boy), yuk=deger(self.yuk), cap=self.cap.currentData(), teker=self.teker.currentData(), duz=self.duz.currentData(),
                    kiskac=self.kis.isChecked(), uzan=deger(self.uzan), alt=deger(self.alt), ust=deger(self.ust), tampon=self.tampon.isChecked())

    def _degisti(self, *_):
        o = self.olcu()
        for w in (self.uzan, self.alt, self.ust, self.p_kal):
            w.setEnabled(o["kiskac"])
        self.ciz.o = o
        self.ciz.update()
        s = basit.denetle(o)
        self.sorun.setText("\n".join(birim(hata(x)) for x in s))
        self.b.setEnabled(not s)

    def kaydet(self):
        kimlik = kimlik_yap(self.ad.text())
        if kimlik != self.duzenlenen and kimlik in kayitli.liste() and QMessageBox.question(self, C("Robot var"), C("'{ad}' adlı robot zaten kayıtlı. Üzerine yazılsın mı?", ad=self.ad.text())) != QMessageBox.Yes:
            return
        try:
            P = {}
            for w, ad in ((self.p_sol, "Sol"), (self.p_sag, "Sağ"), (self.p_kal, "Kaldırma")):
                try:
                    P[ad] = [int(x) for x in re.split(r"[,\s]+", w.text().strip()) if x]
                except ValueError:
                    raise ValueError(C("{ad} portları sayı olmalı (örn. 1, 2)", ad=C(ad))) from None
            s = dict(motor=self.motor.currentText(), kartus=self.kartus.currentText().split()[0], adet=self.adet.value(), motor_dis=self.md.value(),
                     teker_dis=self.td.value(), sol_port=P["Sol"], sag_port=P["Sağ"], imu_port=self.p_imu.value())
            self.kimlik, uyari = basit.kaydet(self.ad.text(), self.olcu(), s, self.kutle.value(), P["Kaldırma"])
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, C("Kaydedilemedi"), "\n".join(hata(x) for x in str(e).split("\n")))
            return
        if uyari:
            QMessageBox.information(self, C("Kaydedildi"), C("Robot kaydedildi. Bilginize:") + "\n\n" + "\n".join(map(hata, uyari)))
        self.accept()
