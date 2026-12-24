"""AWP kodu üretme penceresi: robotları seç, başlat, bulunan planları izle, beğendiğini proje olarak aç."""
import json
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QMessageBox,
                               QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout)

from uygulama import tema
from vexsim.uretici import calis
from vexsim.uretici.yonet import Uretim


class UreticiPenceresi(QDialog):
    def __init__(self, ana, robotlar, adlar, tutucu, proje_klasoru):
        super().__init__(ana)
        self.ana, self.robotlar, self.adlar, self.tutucu, self.klasor = ana, robotlar, adlar, tutucu, proje_klasoru
        self.u = None
        self.setWindowTitle("AWP kodu üret")
        self.resize(980, 560)
        v = QVBoxLayout(self)
        f = QFormLayout()
        self.r, self.p = [], []
        for i, (t, varsay) in enumerate((("Sağ robot (alt duvar)", "assembly2"), ("Sol robot (sol duvar)", "axon"))):
            c, k = QComboBox(), QCheckBox("ön yükleme pin'i")
            c.addItems([adlar[x] for x in robotlar])
            c.setCurrentIndex(robotlar.index(varsay) if varsay in robotlar else 0)
            c.currentIndexChanged.connect(lambda _, i=i: self._kiskac(i))
            h = QHBoxLayout()
            h.addWidget(c, 1)
            h.addWidget(k)
            f.addRow(t, h)
            self.r.append(c)
            self.p.append(k)
        for i in (0, 1):
            self._kiskac(i)
        h = QHBoxLayout()
        self.esik, self.dil, self.dk = QComboBox(), QComboBox(), QSpinBox()
        self.esik.addItem("6 yarım, 2 goal", "6/2")
        self.esik.addItem("7 yarım, 3 goal", "7/3")
        self.dil.addItem("VEXcode C++", "cpp")
        self.dil.addItem("VEXcode Python", "python")
        self.dk.setRange(2, 60)
        self.dk.setValue(10)
        self.dk.setSuffix(" dakika")
        for t, w in (("AWP eşiği", self.esik), ("Dil", self.dil), ("En çok süre", self.dk)):
            h.addWidget(QLabel(t))
            h.addWidget(w)
        h.addStretch()
        f.addRow(h)
        v.addLayout(f)
        h = QHBoxLayout()
        self.b_basla = QPushButton("▶ Üretmeye başla")
        self.b_basla.clicked.connect(self.basla_dur)
        h.addWidget(self.b_basla)
        self.cubuk = QProgressBar()
        self.cubuk.setTextVisible(True)
        h.addWidget(self.cubuk, 1)
        v.addLayout(h)
        self.mesaj = QLabel("Program sahayı ve robotların ölçülerini kullanarak plan arar, planları simülasyonda ayarlar ve sapmalı denemelerle sıralar.")
        self.mesaj.setWordWrap(True)
        self.mesaj.setStyleSheet(f"color:{tema.BILGI}")
        v.addWidget(self.mesaj)
        self.tablo = QTableWidget(0, 6)
        self.tablo.setHorizontalHeaderLabels(["AWP", "Deneme", "Puan", "Son iş", "Sağ robot", "Sol robot"])
        self.tablo.verticalHeader().hide()
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tablo.setWordWrap(True)
        b = self.tablo.horizontalHeader()
        for i in range(4):
            b.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        b.setSectionResizeMode(4, QHeaderView.Stretch)
        b.setSectionResizeMode(5, QHeaderView.Stretch)
        self.tablo.itemSelectionChanged.connect(lambda: self.b_ac.setEnabled(bool(self._secili())))
        self.tablo.doubleClicked.connect(lambda _: self.ac())
        v.addWidget(self.tablo, 1)
        h = QHBoxLayout()
        y = QLabel("Sıralama: önce AWP oranı, sonra puan, sonra hız. Sonuçlar simülasyon içindir; gerçek robotta mesafeleri yeniden deneyin.")
        y.setStyleSheet(f"color:{tema.SOLUK}")
        y.setWordWrap(True)
        h.addWidget(y, 1)
        self.b_ac = QPushButton("Seçili planı aç")
        self.b_ac.setEnabled(False)
        self.b_ac.clicked.connect(self.ac)
        h.addWidget(self.b_ac)
        v.addLayout(h)
        for w in (self.b_basla, self.b_ac):
            w.setAutoDefault(False)
        self.sira = []
        self.zam = QTimer(self, interval=300, timeout=self._izle)

    def _kiskac(self, i):
        var = self.tutucu(self.robotlar[self.r[i].currentIndex()]) is not None
        self.p[i].setEnabled(var)
        self.p[i].setChecked(var)

    # ------------------------------------------------------------ üretim
    def basla_dur(self):
        if self.u is not None and not self.u.bitti:
            self.u.dur()
            self._izle()
            return
        rb = [self.robotlar[c.currentIndex()] for c in self.r]
        self.u = Uretim(rb, [k.isChecked() for k in self.p], self.esik.currentData(), "cpp" if self.dil.currentData() == "cpp" else "py", self.dk.value() * 60)
        self.tablo.setRowCount(0)
        self.sira = []
        self._etkin(False)
        self.zam.start()

    def _etkin(self, on):
        for w in (*self.r, *self.p, self.esik, self.dil, self.dk):
            w.setEnabled(on)
        if on:
            for i in (0, 1):
                self.p[i].setEnabled(self.tutucu(self.robotlar[self.r[i].currentIndex()]) is not None)
        self.b_basla.setText("▶ Üretmeye başla" if on else "■ Durdur (en iyisi kalır)")

    def _izle(self):
        u = self.u
        degisti = u.adim()
        g = int(u.gecen())
        self.cubuk.setRange(0, int(u.sure))
        self.cubuk.setValue(int(u.sure) if u.bitti else min(g, int(u.sure)))
        self.cubuk.setFormat("bitti" if u.bitti else f"{g // 60}:{g % 60:02d} / {int(u.sure) // 60}:00")
        m = u.mesaj
        if u.bitti and u.sonuc:
            m += f". {len(u.sonuc)} plan hazır; en iyisi en üstte."
        elif u.bitti and u.elenen and not u.hata:
            m += f". Denenen {u.elenen} planın hiçbiri simülasyonda tutmadı."
        self.mesaj.setText(m)
        if degisti or u.bitti:
            self._tablo()
        if u.bitti:
            self.zam.stop()
            self._etkin(True)

    def _tablo(self):
        eski = self._secili()
        self.sira = self.u.siralama()
        self.tablo.setRowCount(len(self.sira))
        for i, s in enumerate(self.sira):
            n, a = len(s["denemeler"]), sum(d[1] for d in s["denemeler"])
            for j, t in enumerate((f"%{100 * a / n:.0f}" if n else "...", f"{a}/{n}" if n else "sırada", str(s["puan"]), f"{s['son']:.1f} s", *s["ozet"])):
                it = QTableWidgetItem(t)
                if j < 4:
                    it.setTextAlignment(Qt.AlignCenter)
                self.tablo.setItem(i, j, it)
        self.tablo.resizeRowsToContents()
        if self.sira:
            self.tablo.selectRow(next((i for i, s in enumerate(self.sira) if s is eski), 0))

    def _secili(self):
        r = self.tablo.currentRow()
        return self.sira[r] if 0 <= r < len(self.sira) else None

    # ------------------------------------------------------------ projeye çevir
    def ac(self):
        s = self._secili()
        if s is None:
            return
        u = self.u
        ad = f"AWP {self.adlar[u.robotlar[0]]} + {self.adlar[u.robotlar[1]]}"
        kok, n = f"uretilen_{u.robotlar[0]}_{u.robotlar[1]}", 1
        while os.path.exists(os.path.join(self.klasor, f"{kok}_{n}")):
            n += 1
        d = os.path.join(self.klasor, f"{kok}_{n}")
        veri = calis.proje_verisi(u.robotlar, u.yuk, u.esik, s["pl"], u.dil, f"{ad} ({n})")
        try:
            os.makedirs(d)
            with open(os.path.join(d, "proje.json"), "w", encoding="utf8") as f:
                json.dump(veri, f, ensure_ascii=False, indent=2)
            for i, r in enumerate(veri["robotlar"]):
                with open(os.path.join(d, r["kod"]), "w", encoding="utf8", newline="\n") as f:
                    f.write(s["kaynak"][i])
        except OSError as e:
            QMessageBox.critical(self, "Yazılamadı", str(e))
            return
        self.ana.proje_ac(d)
        self.ana.raise_()

    def done(self, r):
        self.zam.stop()
        if self.u is not None:
            self.u.dur()
        super().done(r)

    def closeEvent(self, e):
        self.done(0)
        e.accept()
