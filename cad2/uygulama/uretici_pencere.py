"""AWP üretici sayfası: robotları seç, başlat, bulunan planları izle; seçili planın akışı ve kodu yan yana etiketli görünür."""
import json
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QProgressBar, QPushButton,
                               QSpinBox, QSplitter, QTableWidgetItem, QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.akis import Gorev, ZamanAkisi
from uygulama.dil import C, hata, sayi
from uygulama.editor import CodeEditor
from uygulama.mac_pencere import tablo
from vexsim.uretici import calis
from vexsim.uretici.yonet import Uretim


def yuzde(x):
    return f"{x:.0f}%" if C("evet") == "yes" else f"%{x:.0f}"


def plan_gorevleri(s, i):
    """Üretilen planda i. robotun görevleri: süreler plan tahmini, satırlar koddaki paragraflar (her işin başında bir yorum satırı vardır)."""
    d, W, L = s["pl"]["D"][i], s["pl"]["W"][i], s["kaynak"][i].splitlines()
    bas = next((k for k, x in enumerate(L) if x.startswith(("void autonomous", "def autonomous"))), 0)
    P = [k for k in range(bas + 1, len(L)) if L[k].strip().startswith(("//", "#")) and not L[k - 1].strip()][:len(d["adim"])]
    out, t0, ek = [], 0.0, 0.0
    for j, a in enumerate(d["adim"]):
        tur, ad = a[0]
        ek += W.get(j, 0)
        t1 = d["bitis"][a[0]] + ek
        son = k = P[j] + 1 if j < len(P) else 0
        while son and son < len(L) and L[son].strip() and L[son].strip() != "}" and "creen.print" not in L[son]:
            son += 1
        out.append(Gorev(j + 1, "koy" if tur == "pin" else tur, dict(pin="pin", koy="stack").get(tur, ad), "" if tur == "al" else ad, t0, t1, range(k + 1, son + 1)))
        t0 = t1
    return out


def plan_ozeti(s, i):
    return "; ".join(g.ad for g in plan_gorevleri(s, i) if g.tur != "al") or C("görev yok")


class UreticiPenceresi(QWidget):
    def __init__(self, ana, robotlar, adlar, tutucu, proje_klasoru):
        super().__init__(ana)
        self.ana, self.robotlar, self.adlar, self.tutucu, self.klasor = ana, list(robotlar), adlar, tutucu, proje_klasoru
        self.u = self._gosterilen = None
        self.gorevler, self.secili_gorev = [[], []], None
        h0 = QHBoxLayout(self)
        h0.setContentsMargins(0, 0, 0, 0)
        h0.setSpacing(1)
        sol = QWidget()
        sol.setProperty("panel", "1")
        sol.setAttribute(Qt.WA_StyledBackground)
        sol.setFixedWidth(310)
        v = QVBoxLayout(sol)
        v.setContentsMargins(24, 26, 24, 20)
        v.setSpacing(5)
        x = QLabel(C("AWP üretici"))
        x.setFont(tema.baslik(24))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        v.addWidget(x)
        v.addSpacing(10)

        def yazi(t):
            x = QLabel(C(t))
            x.setStyleSheet(f"color:{tema.SOLUK}")
            v.addWidget(x)
        self.r, self.p = [], []
        for i, (t, varsay) in enumerate((("Sağ robot, alt duvar", "assembly2"), ("Sol robot, sol duvar", "axon"))):
            yazi(t)
            c, k = QComboBox(), QCheckBox(C("Ön yükleme pin'i var"))
            c.addItems([adlar[x] for x in self.robotlar])
            c.setCurrentIndex(self.robotlar.index(varsay) if varsay in self.robotlar else 0)
            c.currentIndexChanged.connect(lambda _, i=i: self._kiskac(i))
            v.addWidget(c)
            v.addWidget(k)
            v.addSpacing(10)
            self.r.append(c)
            self.p.append(k)
        for i in (0, 1):
            self._kiskac(i)
        self.esik, self.dil, self.dk = QComboBox(), QComboBox(), QSpinBox()
        self.esik.addItem(C("6 yarım, 2 goal"), "6/2")
        self.esik.addItem(C("7 yarım, 3 goal"), "7/3")
        self.dil.addItem("VEXcode C++", "cpp")
        self.dil.addItem("VEXcode Python", "python")
        self.dk.setRange(2, 60)
        self.dk.setValue(10)
        self.dk.setSuffix(C(" dakika"))
        for t, w in (("AWP eşiği", self.esik), ("Dil", self.dil), ("En çok süre", self.dk)):
            yazi(t)
            v.addWidget(w)
            v.addSpacing(8)
        self.b_basla = QPushButton(C("Üretmeye başla"))
        self.b_basla.setProperty("ana", "1")
        self.b_basla.setMinimumHeight(42)
        self.b_basla.clicked.connect(lambda: self.basla_dur())
        v.addSpacing(8)
        v.addWidget(self.b_basla)
        x = QLabel(C("Durdurursan o ana kadar bulunan planlar kalır."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        v.addWidget(x)
        v.addStretch()
        h0.addWidget(sol)

        sag = QWidget()
        v = QVBoxLayout(sag)
        v.setContentsMargins(24, 22, 24, 12)
        v.setSpacing(8)
        self.mesaj = QLabel(C("Program sahayı ve robotların ölçülerini kullanarak plan arar, planları simülasyonda ayarlar ve sapmalı denemelerle sıralar."))
        self.mesaj.setWordWrap(True)
        self.mesaj.setFont(tema.baslik(16))
        self.mesaj.setStyleSheet(f"color:{tema.BASLIK}")
        v.addWidget(self.mesaj)
        self.cubuk = QProgressBar()
        self.cubuk.setValue(0)
        self.cubuk.setFormat("")
        v.addWidget(self.cubuk)
        self.tablo = tablo(("AWP", "Deneme", "Puan", "Son iş", "Sağ robot", "Sol robot"), 4)
        self.tablo.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tablo.setWordWrap(True)
        b = self.tablo.horizontalHeader()
        for i in range(4):
            b.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        b.setSectionResizeMode(5, QHeaderView.Stretch)
        self.tablo.itemSelectionChanged.connect(self._plan_goster)
        self.tablo.doubleClicked.connect(lambda _: self.ac())
        self.tablo.setMinimumHeight(110)
        v.addWidget(self.tablo, 2)
        y = QLabel(C("Sıralama: önce AWP oranı, sonra puan, sonra hız. Sonuçlar simülasyon içindir; gerçek robotta mesafeleri yeniden deneyin."))
        y.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        y.setWordWrap(True)
        v.addWidget(y)
        self.alt = QWidget()
        a = QVBoxLayout(self.alt)
        a.setContentsMargins(0, 6, 0, 0)
        h = QHBoxLayout()
        x = QLabel(C("Seçili planın akışı"))
        x.setFont(tema.baslik(18))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(x)
        x = QLabel(C("Süreler tahmindir. Göreve tıkla: kodu işaretlenir."))
        x.setStyleSheet(f"color:{tema.SOLUK}")
        h.addWidget(x)
        h.addStretch()
        self.b_ac = QPushButton(C("Projeye aç"))
        self.b_ac.setProperty("ana", "1")
        self.b_ac.clicked.connect(lambda: self.ac())
        h.addWidget(self.b_ac)
        a.addLayout(h)
        self.akis = ZamanAkisi()
        self.akis.sarilabilir = False
        self.akis.setFixedHeight(122)
        self.akis.gorev_secildi.connect(self.gorev_sec)
        a.addWidget(self.akis)
        bol = QSplitter(Qt.Horizontal)
        bol.setHandleWidth(3)
        self.ed = []
        for i in (0, 1):
            e = CodeEditor(punto=ana.ayar_al("punto", 13, int))
            e.setReadOnly(True)
            e.gorev_tiklandi.connect(lambda no, i=i: self.gorev_sec(i, no))
            bol.addWidget(e)
            self.ed.append(e)
        a.addWidget(bol, 1)
        self.alt.hide()
        v.addWidget(self.alt, 5)
        v.addStretch(0)
        h0.addWidget(sag, 1)
        self.sira = []
        self.zam = QTimer(self, interval=300, timeout=self._izle)

    def _kiskac(self, i):
        k = self.r[i].currentIndex()
        var = k >= 0 and self.tutucu(self.robotlar[k]) is not None
        self.p[i].setEnabled(var)
        self.p[i].setChecked(var)

    def robotlari_tazele(self, robotlar):
        if self.suruyor():
            return
        for c in self.r:
            sec = self.robotlar[c.currentIndex()]
            c.blockSignals(True)
            c.clear()
            c.addItems([self.adlar[x] for x in robotlar])
            c.setCurrentIndex(robotlar.index(sec) if sec in robotlar else 0)
            c.blockSignals(False)
        self.robotlar = list(robotlar)
        for i in (0, 1):
            self._kiskac(i)

    # ------------------------------------------------------------ üretim
    def suruyor(self):
        return self.u is not None and not self.u.bitti

    def basla_dur(self):
        if self.suruyor():
            self.u.dur()
            self._izle()
            return
        rb = [self.robotlar[c.currentIndex()] for c in self.r]
        self.u = Uretim(rb, [k.isChecked() for k in self.p], self.esik.currentData(), "cpp" if self.dil.currentData() == "cpp" else "py", self.dk.value() * 60)
        self.tablo.setRowCount(0)
        self.sira = []
        self._plan_goster()
        self._etkin(False)
        self.zam.start()

    def _etkin(self, on):
        for w in (*self.r, *self.p, self.esik, self.dil, self.dk):
            w.setEnabled(on)
        if on:
            for i in (0, 1):
                self.p[i].setEnabled(self.tutucu(self.robotlar[self.r[i].currentIndex()]) is not None)
        self.b_basla.setText(C("Üretmeye başla") if on else C("Durdur"))

    def _izle(self):
        u = self.u
        degisti = u.adim()
        g = int(u.gecen())
        self.cubuk.setRange(0, int(u.sure))
        self.cubuk.setValue(int(u.sure) if u.bitti else min(g, int(u.sure)))
        self.cubuk.setFormat(C("bitti") if u.bitti else f"{g // 60}:{g % 60:02d} / {int(u.sure) // 60}:00")
        m = hata(u.mesaj)
        if u.bitti and u.sonuc:
            m += ". " + C("{n} plan hazır; en iyisi en üstte.", n=len(u.sonuc))
        elif u.bitti and u.elenen and not u.hata:
            m += ". " + C("Denenen {n} planın hiçbiri simülasyonda tutmadı.", n=u.elenen)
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
            for j, t in enumerate((yuzde(100 * a / n) if n else "...", f"{a}/{n}" if n else C("sırada"), str(s["puan"]), f"{sayi(s['son'], 1)} s",
                                   plan_ozeti(s, 0), plan_ozeti(s, 1))):
                self.tablo.setItem(i, j, QTableWidgetItem(t))
        self.tablo.resizeRowsToContents()
        if self.sira:
            self.tablo.selectRow(next((i for i, s in enumerate(self.sira) if s is eski), 0))
        self._plan_goster()

    def _secili(self):
        r = self.tablo.currentRow()
        return self.sira[r] if 0 <= r < len(self.sira) else None

    # ------------------------------------------------------------ seçili plan
    def _plan_goster(self):
        s = self._secili()
        self.alt.setVisible(s is not None)
        if s is None or s is self._gosterilen:
            self._gosterilen = s
            return
        self._gosterilen, self.secili_gorev = s, None
        self.gorevler = [plan_gorevleri(s, i) for i in (0, 1)]
        for i, e in enumerate(self.ed):
            e.dil_ayarla("py" if self.u.dil == "py" else "cpp")
            e.setPlainText(s["kaynak"][i])
            e.etiketle(self.gorevler[i])
            if self.gorevler[i] and self.gorevler[i][0].ust:
                e._show_line(min(self.gorevler[i][0].ust))
        self._akis()

    def _akis(self):
        son = max((g.t1 for G in self.gorevler for g in G), default=0.0)
        self.akis.ayarla(son, [dict(ad=self.adlar[self.u.robotlar[i]], ittifak=1, gorevler=self.gorevler[i]) for i in (0, 1)], [], self.secili_gorev, 15.0)

    def gorev_sec(self, i, no):
        self.secili_gorev = (i, no)
        for k, e in enumerate(self.ed):
            e.etiketle(self.gorevler[k], no if k == i else None, goster=k == i)
        self._akis()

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
            QMessageBox.critical(self, C("Yazılamadı"), str(e))
            return
        if self.ana.proje_ac(d):
            self.ana.sayfa("kod")

    def kapat(self):
        self.zam.stop()
        if self.u is not None:
            self.u.dur()
