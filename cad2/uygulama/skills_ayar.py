"""Skills yükleyicilerinin parça listesi ve robotun GPS sensörü: proje.json'daki "yukleyiciler" ve "gps" bölümlerinin pencereleri."""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.dil import C, hata
from uygulama.olcu import OlcuKutusu
from vexsim import yukleyici as Y
from vexsim.vexcode import gps as G

RENK = {"Y": "sarı", "R": "kırmızı", "B": "mavi"}


def parca_adi(x):
    """"yigin:Y/R" -> Bardak + pin: üstte sarı, altta kırmızı"""
    tur, r = x.split(":")
    ust, alt = r.split("/")
    return C("{tur}: üstte {a}, altta {b}", tur=C("Tek pin" if tur == "pin" else "Bardak + pin"), a=C(RENK[ust]), b=C(RENK[alt]))


def _dugmeler(d, v):
    bb = QDialogButtonBox()
    for t, rol, fn in (("Kaydet", QDialogButtonBox.AcceptRole, d.accept), ("Vazgeç", QDialogButtonBox.RejectRole, d.reject)):
        b = bb.addButton(C(t), rol)
        b.clicked.connect(fn)
        if t == "Kaydet":
            b.setProperty("ana", "1")
            d.b_kaydet = b
    v.addWidget(bb)


class _Liste(QWidget):
    """Bir yükleyicinin sırası: ekle, yukarı, aşağı, çıkar."""

    def __init__(self, baslik, parcalar, degisti):
        super().__init__()
        self.degisti = degisti
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        x = QLabel(baslik)
        x.setFont(tema.baslik(16))
        v.addWidget(x)
        self.l = QListWidget()
        self.l.setMinimumSize(290, 170)
        for p in parcalar:
            self._koy(p)
        v.addWidget(self.l)
        h = QHBoxLayout()
        self.c = QComboBox()
        for t in Y.TURLER:
            self.c.addItem(parca_adi(t), t)
        h.addWidget(self.c, 1)
        self.b_ekle = QPushButton(C("Ekle"))
        self.b_ekle.clicked.connect(lambda: (self._koy(self.c.currentData()), self.l.setCurrentRow(self.l.count() - 1), degisti()))
        h.addWidget(self.b_ekle)
        v.addLayout(h)
        h = QHBoxLayout()
        for t, fn in (("Yukarı", lambda: self._tasi(-1)), ("Aşağı", lambda: self._tasi(1)), ("Çıkar", self._cikar)):
            b = QPushButton(C(t))
            b.clicked.connect(lambda _, fn=fn: fn())
            h.addWidget(b)
        h.addStretch()
        v.addLayout(h)

    def _koy(self, p, yer=None):
        it = QListWidgetItem(parca_adi(p))
        it.setData(256, p)
        self.l.insertItem(self.l.count() if yer is None else yer, it)

    def _tasi(self, d):
        r = self.l.currentRow()
        if r >= 0 and 0 <= r + d < self.l.count():
            self.l.insertItem(r + d, self.l.takeItem(r))
            self.l.setCurrentRow(r + d)
            self.degisti()

    def _cikar(self):
        if self.l.currentRow() >= 0:
            self.l.takeItem(self.l.currentRow())
            self.degisti()

    def deger(self):
        return [self.l.item(i).data(256) for i in range(self.l.count())]


class YukleyiciDialog(QDialog):
    def __init__(self, parent, veri):
        super().__init__(parent)
        self.setWindowTitle(C("Yükleyiciler"))
        try:
            v0, ilk = Y.oku(veri), ""
        except ValueError as e:                             # elle bozulmuş liste: boş başla, nedenini göster
            v0, ilk = Y.oku(None), hata(e)
        v = QVBoxLayout(self)
        v.setSpacing(12)
        x = QLabel(C("Takım üyesinin iki kırmızı yükleyiciye koyacağı parçalar, sırasıyla. İlk parça baştan hazırdır; robot onu alıp uzaklaşınca sıradaki konur.\n"
                     "Boş bırakılan yükleyici inik kalır ve kullanılmaz."))
        x.setWordWrap(True)
        v.addWidget(x)
        g = QGridLayout()
        g.setHorizontalSpacing(22)
        self.liste = {"alt": _Liste(C("Alt duvar tarafı"), v0["alt"], self._bak), "ust": _Liste(C("Üst duvar tarafı"), v0["ust"], self._bak)}
        for k, w in enumerate(self.liste.values()):
            g.addWidget(w, 0, k)
        v.addLayout(g)
        h = QHBoxLayout()
        h.addWidget(QLabel(C("Robot uzaklaştıktan sonra bekleme")))
        self.s = QDoubleSpinBox()
        self.s.setRange(0, 60)
        self.s.setSingleStep(.5)
        self.s.setDecimals(1)
        self.s.setSuffix(C(" sn"))
        self.s.setValue(v0["bekleme_s"])
        h.addWidget(self.s)
        h.addStretch()
        v.addLayout(h)
        self.durum = QLabel()
        self.durum.setWordWrap(True)
        v.addWidget(self.durum)
        _dugmeler(self, v)
        self._bak()
        if ilk:
            self.durum.setText(ilk)
            self.durum.setStyleSheet(f"color:{tema.HATA}")

    def _bak(self):
        """Kılavuz sınırı (RSC4) aşılmışsa kaydettirme."""
        try:
            Y.oku(self.deger())
        except ValueError as e:
            self.durum.setText(hata(e))
            self.durum.setStyleSheet(f"color:{tema.HATA}")
            self.b_kaydet.setEnabled(False)
            return
        L = self.liste["alt"].deger() + self.liste["ust"].deger()
        self.durum.setText(C("Kullanılan: {r}/3 kırmızı-sarı pin, {b}/4 mavi-sarı pin, {c}/7 bardak.", r=sum("R" in x for x in L), b=sum("B" in x for x in L),
                             c=sum(x.startswith("yigin") for x in L)))
        self.durum.setStyleSheet(f"color:{tema.SOLUK}")
        self.b_kaydet.setEnabled(True)

    def deger(self):
        return dict(alt=self.liste["alt"].deger(), ust=self.liste["ust"].deger(), bekleme_s=self.s.value() if hasattr(self, "s") else Y.BEKLEME)


class GpsDialog(QDialog):
    ALAN = (("port", "Port", ""), ("x_mm", "Yeri: sağa", " mm"), ("y_mm", "Yeri: ileri", " mm"), ("yon", "Kameranın baktığı yön", "°"),
            ("hata_mm", "Konum hatası", " mm"), ("hata_derece", "Yön hatası", "°"), ("kor_mm", "Duvara en az uzaklık", " mm"))

    def __init__(self, parent, veri, robot):
        super().__init__(parent)
        self.setWindowTitle(C("GPS sensörü") + f": {robot}")
        a = {**G.VARSAYILAN, **(veri or {})}
        v = QVBoxLayout(self)
        self.acik = QCheckBox(C("Bu robotta GPS sensörü var"))
        self.acik.setChecked(bool(veri))
        v.addWidget(self.acik)
        w = QWidget()
        f = QFormLayout(w)
        f.setContentsMargins(0, 4, 0, 4)
        self.s = {}
        for k, ad, ek in self.ALAN:
            s = self.s[k] = QSpinBox() if k == "port" else OlcuKutusu() if ek == " mm" else QDoubleSpinBox()
            lo, hi = G.SINIR[k]
            if k != "port":
                s.setDecimals(1)
            s.setRange(lo, hi)
            s.setSuffix(ek)
            s.setValue(int(a[k]) if k == "port" else float(a[k]))
            f.addRow(C(ad), s)
        v.addWidget(w)
        w.setEnabled(bool(veri))
        self.acik.toggled.connect(w.setEnabled)
        x = QLabel(C("Yer robotun ortasından ölçülür. Yön: 0 ileri, 90 sağ, 180 geri. VEX sensörü arkaya, geriye bakacak şekilde takmayı önerir.\n"
                     "VEX hata miktarı ve en az uzaklık için sayı yayımlamıyor; buradaki değerler tahmindir. Kendi sensörünüzü ölçüp yazın."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(x)
        _dugmeler(self, v)
        self.setMinimumWidth(430)

    def deger(self):
        return {k: s.value() for k, s in self.s.items()} if self.acik.isChecked() else None
