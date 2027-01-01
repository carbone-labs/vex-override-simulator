"""Otonom üretici sayfası: maç AWP'si (iki robot, 15 s), çizilen yol ya da Skills (tek robot, 60 s).

Üstte ayarlar; solda planlar ya da başlangıç ve görev şartları; ortada saha (şartlar / 2B oynatma); sağda seçili planın özeti, kodu ve denemeleri.
"""
import json
import math
import os

from PySide6.QtCore import QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem, QMenu,
                               QMessageBox, QProgressBar, QPushButton, QScrollArea, QSpinBox, QSplitter, QStackedWidget, QStyle, QStyledItemDelegate, QTableWidgetItem,
                               QToolButton, QVBoxLayout, QWidget)

from uygulama import isci, tema
from uygulama.akis import Gorev, ZamanAkisi
from uygulama.dil import C, hata, sayi
from uygulama.editor import CodeEditor
from uygulama.mac_pencere import tablo
from uygulama.plan import mm
from uygulama.uretici_saha import Oynatici2B, SartSaha, hedef_adi
from uygulama.yol import YolCizici
from vexsim import takim
from vexsim.proje import Proje
from vexsim.uretici import calis, skills
from vexsim.uretici.cizim import cizimden
from vexsim.uretici.incelt import HEDEF
from vexsim.uretici.plan import durus_bul
from vexsim.uretici.yonet import CizimUretim, SkillsUretim, Uretim
from vexsim.yer import proje_yolu


def yuzde(x):
    return f"{x:.0f}%" if C("evet") == "yes" else f"%{x:.0f}"


def _paragraf(L, n):
    """Koddaki ilk n görevin satır aralıkları (her işin başında bir yorum satırı vardır)."""
    bas = next((k for k, x in enumerate(L) if x.startswith(("void autonomous", "def autonomous"))), 0)
    out = []
    for p in [k for k in range(bas + 1, len(L)) if L[k].strip().startswith(("//", "#")) and not L[k - 1].strip()][:n]:
        son = p + 1
        while son < len(L) and L[son].strip() and L[son].strip() != "}" and "creen.print" not in L[son]:
            son += 1
        out.append((p + 1, son))
    return out + [(0, 0)] * (n - len(out))


def skills_gorevleri(s):
    """Üretilen Skills planının görevleri; süreler ayarlama sürüşünden."""
    T, O = s["gorev"] + [s["son"]], s["ozet"]
    return [Gorev(j + 1, t, parca, hedef, T[j], T[j + 1], range(k + 1, son + 1))
            for j, ((t, parca, hedef), (k, son)) in enumerate(zip(O, _paragraf(s["kaynak"][0].splitlines(), len(O))))]


def plan_gorevleri(s, i):
    """Üretilen planda i. robotun görevleri: süreler plan tahmini, satırlar koddaki paragraflar."""
    d, W = s["pl"]["D"][i], s["pl"]["W"][i]
    P = _paragraf(s["kaynak"][i].splitlines(), len(d["adim"]))
    out, t0, ek = [], 0.0, 0.0
    for j, a in enumerate(d["adim"]):
        tur, ad = a[0]
        ek += W.get(j, 0)
        t1 = d["bitis"][a[0]] + ek
        if s.get("gorev"):                                  # ayarlama sürüşünde ölçülen süreler
            T = s["gorev"][i] + [s["son"]]
            t0, t1 = T[j], max(T[j], T[j + 1])
        k, son = P[j]
        out.append(Gorev(j + 1, "koy" if tur == "pin" else tur, "" if tur == "gec" else dict(pin="pin", koy="stack").get(tur, ad), "" if tur in ("al", "gec") else ad, t0, t1, range(k + 1, son + 1)))
        t0 = t1
    return out


def plan_ozeti(s, i):
    return "; ".join(g.ad for g in plan_gorevleri(s, i) if g.tur not in ("al", "gec")) or C("görev yok")


class PlanKarti(QStyledItemDelegate):
    """Plan listesinde bir satır: büyük başarı oranı, sonuç ve robotların işleri."""
    YUK = 104

    def sizeHint(self, _, __):
        return QSize(200, self.YUK)

    def paint(self, p, o, ix):
        d, r = ix.data(Qt.UserRole), QRectF(o.rect).adjusted(0, 0, 0, -8)
        sec = bool(o.state & QStyle.State_Selected)
        p.save()
        p.setPen(QPen(QColor(tema.VURGU if sec else tema.CIZGI), 1))
        p.setBrush(QColor(tema.SECIM if sec else tema.PANEL))
        p.drawRect(r.adjusted(.5, .5, -.5, -.5))
        if sec:
            p.fillRect(QRectF(r.left(), r.top(), 3, r.height()), QColor(tema.VURGU))

        def yaz(x, y, h, t, f, renk):
            p.setFont(f)
            p.setPen(QColor(renk))
            p.drawText(QRectF(r.left() + x, r.top() + y, r.width() - x - 10, h), Qt.AlignVCenter, p.fontMetrics().elidedText(t, Qt.ElideRight, int(r.width() - x - 10)))
        yaz(14, 8, 36, d["yz"], tema.baslik(25), tema.BASLIK)
        yaz(94, 7, 19, d["l1"], tema.metin(13), tema.YAZI)
        yaz(94, 26, 19, d["l2"], tema.metin(13), tema.SOLUK)
        yaz(14, 50, 19, d["r1"], tema.metin(13), tema.MAVI_YAZI if d["r2"] else tema.YAZI)
        yaz(14, 69, 19, d["r2"], tema.metin(13), tema.KIRMIZI_YAZI)
        p.restore()


DURUS_AD = dict(arka="Arkası duvarda", on="Önü duvarda", sag="Sağ yanı duvarda", sol="Sol yanı duvarda")


class UreticiPenceresi(QWidget):
    def __init__(self, ana, robotlar, adlar, tutucu, proje_klasoru):
        super().__init__(ana)
        self.ana, self.robotlar, self.adlar, self.tutucu, self.klasor = ana, list(robotlar), adlar, tutucu, proje_klasoru
        self.u = self._gosterilen = self.kiyas = self.tohum = None
        self.gorevler, self.secili_gorev, self.sira = [[], []], None, []
        self.elle_secildi = self.diziliyor = False
        self._genis, self._eski_gen = False, 350
        self.hal, self.ortak, self._tablolar, self._olcum_isi, self._kos = {}, None, {}, {}, None
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self._ust_kur())
        g = QHBoxLayout()
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(0)
        g.addWidget(self._sol_kur())
        sag = QWidget()
        sag.setProperty("izgara", "1")
        sag.setAttribute(Qt.WA_StyledBackground)
        w = QVBoxLayout(sag)
        w.setContentsMargins(18, 12, 18, 12)
        w.setSpacing(8)
        h = QHBoxLayout()
        self.mesaj = QLabel()
        self.mesaj.setWordWrap(True)
        self.mesaj.setFont(tema.baslik(15))
        self.mesaj.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(self.mesaj, 1)
        self.cubuk = QProgressBar()
        self.cubuk.setFixedWidth(190)
        h.addWidget(self.cubuk, 0, Qt.AlignTop)
        w.addLayout(h)
        self.bol = QSplitter(Qt.Horizontal)
        self.bol.setHandleWidth(3)
        self.bol.setChildrenCollapsible(False)
        self.orta = QStackedWidget()
        self.orta.setMinimumWidth(330)
        self.sart = SartSaha()
        self.sart.adlar = adlar
        self.oyna = Oynatici2B()
        for x in (self.sart, self.yol.saha, self.oyna):
            self.orta.addWidget(x)
        self.bol.addWidget(self.orta)
        self.sag = self._sag_kur()
        self.bol.addWidget(self.sag)
        self.bol.setStretchFactor(0, 1)
        self.bol.setSizes([620, 350])
        w.addWidget(self.bol, 1)
        self.akis = ZamanAkisi()
        self.akis.setFixedHeight(122)
        self.akis.gorev_secildi.connect(self.gorev_sec)
        self.akis.zamana_git.connect(self.oyna.git)
        self.oyna.an.connect(self._an_degisti)
        w.addWidget(self.akis)
        g.addWidget(sag, 1)
        v.addLayout(g, 1)
        for x in (self.sart, self.yol.saha):
            x.uyari.connect(lambda t, x=x: self._yer_uyarisi(t) if x is (self.yol.saha if self.ciz else self.sart) else None)
        self.sart.degisti.connect(self._sart_degisti)
        self.yol.degisti.connect(self._yol_degisti)
        self.yol.yukle(self._kayitli_yol())
        self.zam = QTimer(self, interval=300, timeout=self._izle)
        self.bak = QTimer(self, interval=150, timeout=self._isler)
        self.tur.currentIndexChanged.connect(lambda _: self._tur_degisti())
        self._tur = self.tur.currentData()
        self._robot_degisti()
        self._tur_degisti()

    # ------------------------------------------------------------ kurulum
    def _ust_kur(self):
        """Ayar şeridi."""
        w = QWidget()
        w.setProperty("panel", "1")
        w.setAttribute(Qt.WA_StyledBackground)
        h = QHBoxLayout(w)
        h.setContentsMargins(18, 12, 18, 10)
        h.setSpacing(12)

        def alan(t, x, pay, alt=None):
            k = QVBoxLayout()
            k.setSpacing(4)
            y = QLabel(C(t))
            y.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
            y.setBuddy(x)
            k.addWidget(y)
            x.setAccessibleName(C(t))
            x.setMinimumWidth(84)
            if isinstance(x, QComboBox):
                x.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                x.setMinimumContentsLength(6)
            k.addWidget(x)
            k.addWidget(alt) if alt else k.addStretch()
            h.addLayout(k, pay)
            return y
        self.tur = QComboBox()
        self.tur.addItem(C("Maç AWP'si (15 s)"), "awp")
        self.tur.addItem(C("Yolu ben çizeyim (15 s)"), "ciz")
        self.tur.addItem(C("Skills otonomu (60 s)"), "skills")
        alan("Otonom türü", self.tur, 15)
        self.r, self.p, self.y_r = [], [], []
        for i, (t, varsay) in enumerate((("Sağ robot, alt duvar", self.robotlar[0]), ("Sol robot, sol duvar", self.robotlar[min(1, len(self.robotlar) - 1)]))):
            c, k = QComboBox(), QCheckBox(C("Ön yükleme pin'i var"))
            c.addItems([self.adlar[x] for x in self.robotlar])
            c.setCurrentIndex(self.robotlar.index(varsay))
            c.currentIndexChanged.connect(lambda _, i=i: self._robot_degisti(i))
            self.y_r.append(alan(t, c, 13, k))
            self.r.append(c)
            self.p.append(k)
        self.esik, self.dil, self.dk = QComboBox(), QComboBox(), QSpinBox()
        self.esik.addItem(C("6 yarım, 2 goal"), "6/2")
        self.esik.addItem(C("7 yarım, 3 goal"), "7/3")
        self.dil.addItem("VEXcode C++", "cpp")
        self.dil.addItem("VEXcode Python", "python")
        self.dk.setRange(2, 60)
        self.dk.setValue(10)
        self.dk.setSuffix(C(" dakika"))
        self.y_esik = alan("AWP eşiği", self.esik, 11)
        alan("Dil", self.dil, 11)
        alan("En çok süre", self.dk, 8)
        k = QVBoxLayout()
        k.setSpacing(4)
        k.addSpacing(21)
        self.b_basla = QPushButton(C("Üretmeye başla"))
        self.b_basla.setProperty("ana", "1")
        self.b_basla.setMinimumSize(140, 36)
        self.b_basla.setToolTip(C("Durdurursan o ana kadar bulunan planlar kalır."))
        self.b_basla.clicked.connect(lambda: self.basla_dur())
        k.addWidget(self.b_basla)
        k.addStretch()
        h.addLayout(k)
        return w

    def _sol_kur(self):
        """Planlar | Yerler ve şartlar (çizimde: Yol)."""
        sol = QWidget()
        sol.setProperty("panel", "1")
        sol.setAttribute(Qt.WA_StyledBackground)
        sol.setFixedWidth(330)
        v = QVBoxLayout(sol)
        v.setContentsMargins(14, 6, 14, 12)
        v.setSpacing(8)
        h = QHBoxLayout()
        h.setSpacing(0)
        self.b_sekme = []
        for i, t in enumerate(("Yerler ve şartlar", "Planlar")):
            b = QPushButton(C(t))
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self._sekme(i))
            h.addWidget(b, 1)
            self.b_sekme.append(b)
        v.addLayout(h)
        self.sol = QStackedWidget()
        v.addWidget(self.sol, 1)
        # --- yerler ve şartlar
        a = QWidget()
        k = QVBoxLayout(a)
        k.setContentsMargins(0, 0, 0, 0)
        k.setSpacing(6)
        self.rb = []
        for i in (0, 1):
            q = QWidget()
            g = QGridLayout(q)
            g.setContentsMargins(0, 4, 0, 6)
            g.setHorizontalSpacing(8)
            g.setVerticalSpacing(4)
            ad = QLabel()
            ad.setFont(tema.baslik(15))
            ad.setStyleSheet(f"color:{tema.BASLIK}")
            g.addWidget(ad, 0, 0)
            yer = QLabel()
            yer.setWordWrap(True)
            g.addWidget(yer, 1, 0, 1, 2)
            b = QPushButton(C("Programa bırak"))
            b.clicked.connect(lambda _, i=i: self._yer_birak(i))
            g.addWidget(b, 0, 1, Qt.AlignTop)
            dur = QComboBox()
            for yuz, t in DURUS_AD.items():
                dur.addItem(C(t), yuz)
            dur.setAccessibleName(C("Başlangıçta duvara bakan yüz"))
            dur.setToolTip(C("Başlangıçta duvara bakan yüz"))
            dur.activated.connect(lambda _, i=i: self._durus_sec(i))
            uy = QLabel()
            uy.setWordWrap(True)
            uy.setStyleSheet(f"color:{tema.KIRMIZI_YAZI}; font-size:13px")
            g.addWidget(uy, 2, 0, 1, 2)
            g.addWidget(dur, 3, 0, 1, 2)
            oto = QComboBox()
            oto.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            oto.setMinimumContentsLength(10)
            oto.setAccessibleName(C("Bu robotun otonomu"))
            oto.activated.connect(lambda _, i=i: self._ortak_sec(i))
            g.addWidget(oto, 4, 0, 1, 2)
            g.setColumnStretch(0, 1)
            k.addWidget(q)
            self.rb.append(dict(kutu=q, ad=ad, yer=yer, birak=b, oto=oto, dur=dur, uyari=uy))
        self.y_yer = QLabel()
        self.y_yer.setWordWrap(True)
        self.y_yer.setStyleSheet(f"color:{tema.OLCU}; font-size:13px")
        k.addWidget(self.y_yer)
        self.alt = QStackedWidget()
        g_ = QWidget()
        m = QVBoxLayout(g_)
        m.setContentsMargins(0, 0, 0, 0)
        m.setSpacing(6)
        x = QLabel(C("Görev şartları"))
        x.setFont(tema.baslik(15))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        m.addWidget(x)
        x = QLabel(C("Sahada goal'e, toggle'a ya da yığına tıkla: önce mutlaka yap, sonra dokunma, sonra serbest."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        m.addWidget(x)
        self.sart_kay = QScrollArea()
        self.sart_kay.setWidgetResizable(True)
        self.sart_kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        m.addWidget(self.sart_kay, 1)
        self.alt.addWidget(g_)
        self.yol = YolCizici(self.adlar)
        self.yol.setParent(self)
        self.yol.hide()
        self.alt.addWidget(self.yol.sag)
        k.addWidget(self.alt, 1)
        self.sol.addWidget(a)
        # --- planlar
        b = QWidget()
        k = QVBoxLayout(b)
        k.setContentsMargins(0, 4, 0, 0)
        self.y_bos = QLabel(C("Planlar bulundukça burada sıralanır; en iyisi en üstte olur."))
        self.y_bos.setWordWrap(True)
        self.y_bos.setStyleSheet(f"color:{tema.SOLUK}")
        k.addWidget(self.y_bos)
        self.liste = QListWidget()
        self.liste.setProperty("buyuk", "1")
        self.liste.setItemDelegate(PlanKarti(self.liste))
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.liste.setAccessibleName(C("Planlar"))
        self.liste.currentRowChanged.connect(lambda _: self._satir_secildi())
        self.liste.itemDoubleClicked.connect(lambda _: self.ac())
        k.addWidget(self.liste, 1)
        self.sol.addWidget(b)
        return sol

    def _sag_kur(self):
        """Seçili plan: özet, kod, denemeler."""
        w = QWidget()
        w.setMinimumWidth(300)
        v = QVBoxLayout(w)
        v.setContentsMargins(16, 0, 0, 0)
        v.setSpacing(8)
        h = QHBoxLayout()
        x = QLabel(C("Seçili plan"))
        x.setFont(tema.baslik(18))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(x, 1)
        self.b_ac = QPushButton(C("Projeye aç"))
        self.b_ac.setProperty("ana", "1")
        self.b_ac.clicked.connect(lambda: self.ac())
        h.addWidget(self.b_ac)
        v.addLayout(h)
        h = QHBoxLayout()
        h.setSpacing(0)
        self.b_ayr = []
        for i, t in enumerate(("Özet", "Kod", "Denemeler")):
            b = QPushButton(C(t))
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self._ayrinti(i))
            h.addWidget(b)
            self.b_ayr.append(b)
        h.addStretch()
        v.addLayout(h)
        self.ayr = QStackedWidget()
        v.addWidget(self.ayr, 1)
        self.oz_kay = QScrollArea()
        self.oz_kay.setWidgetResizable(True)
        self.oz_kay.setFrameShape(QFrame.NoFrame)
        self.oz_kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.ayr.addWidget(self.oz_kay)
        q = QWidget()
        k = QVBoxLayout(q)
        k.setContentsMargins(0, 0, 0, 0)
        k.setSpacing(6)
        h = QHBoxLayout()
        h.setSpacing(0)
        self.ed_y, self.b_ed, self.ed = QStackedWidget(), [], []
        for i in (0, 1):
            b = QPushButton()
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self._kod_sec(i))
            h.addWidget(b, 1)
            self.b_ed.append(b)
            e = CodeEditor(punto=self.ana.ayar_al("punto", 13, int))
            e.setReadOnly(True)
            e.gorev_tiklandi.connect(lambda no, i=i: self.gorev_sec(i, no))
            self.ed_y.addWidget(e)
            self.ed.append(e)
        k.addLayout(h)
        k.addWidget(self.ed_y, 1)
        self.ayr.addWidget(q)
        q = QWidget()
        k = QVBoxLayout(q)
        k.setContentsMargins(0, 0, 0, 0)
        x = QLabel(C("Denemeye tıkla: o denemenin şartlarıyla sahada oynatılır."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        k.addWidget(x)
        self.den = tablo(("No", "Sonuç", "Puan", "Neden"), 3)
        self.den.setWordWrap(True)
        for i in range(3):
            self.den.horizontalHeader().setSectionResizeMode(i, QHeaderView.ResizeToContents)
        self.den.cellClicked.connect(lambda r, _: self._denemeyi_oynat(r))
        k.addWidget(self.den, 1)
        self.b_temiz = QPushButton(C("Sapmasız koşuya dön"))
        self.b_temiz.clicked.connect(lambda: self._denemeyi_oynat(None))
        k.addWidget(self.b_temiz)
        self.ayr.addWidget(q)
        self._ayrinti(0)
        self._kod_sec(0)
        return w

    def _kayitli_yol(self):
        try:
            return json.loads(self.ana.ayar_al("cizim", ""))
        except ValueError:
            return [dict(bas=None, durak=[]), dict(bas=None, durak=[])]

    def _sekme(self, i):
        """0: yerler ve şartlar / yol, 1: planlar"""
        for k, b in enumerate(self.b_sekme):
            b.setChecked(k == i)
        self.sol.setCurrentIndex(i)
        self._orta_goster()

    def _ayrinti(self, i):
        for k, b in enumerate(self.b_ayr):
            b.setChecked(k == i)
        self.ayr.setCurrentIndex(i)
        if self.isVisible() and (i == 1) != self._genis:                          # kod dar kolonda okunmaz; çıkınca eski genişlik
            self._genis, (a, b) = i == 1, self.bol.sizes()
            if i == 1:
                self._eski_gen = b
            g = max(b, min(480, (a + b) * 55 // 100)) if i == 1 else self._eski_gen
            self.bol.setSizes([a + b - g, g])

    def _kod_sec(self, i):
        for k, b in enumerate(self.b_ed):
            b.setChecked(k == i)
        self.ed_y.setCurrentIndex(i)

    def _orta_goster(self):
        """Ortadaki saha: planlar sekmesinde seçili planın oynatıcısı, yoksa düzenlenen saha."""
        plan = self.sol.currentIndex() == 1
        oynat = plan and self._secili() is not None
        self.sag.setVisible(plan)                                                 # yer ve şart seçerken saha büyük kalsın
        self.akis.setVisible(oynat)
        if not oynat:
            self.oyna.dur()
        self.orta.setCurrentIndex(2 if oynat else 1 if self.ciz else 0)

    # ------------------------------------------------------------ tür, robot, başlangıç
    @property
    def ciz(self):
        return self.tur.currentData() == "ciz"

    @property
    def sk(self):
        return self.tur.currentData() == "skills"

    def _robot(self, i):
        return self.robotlar[max(0, self.r[i].currentIndex())]

    def _tur_degisti(self):
        """Gereken seçimler görünür; öbür türün bulunan planları saklanır, türe dönünce geri gelir."""
        self.hal[self._tur] = (self.u, self.sira, self.elle_secildi)
        self._tur = self.tur.currentData()
        self.u, self.sira, self.elle_secildi = self.hal.get(self._tur, (None, [], False))
        sk = self.sk
        for w in (self.y_r[1], self.r[1], self.p[1], self.y_esik, self.esik, self.b_ed[0], self.b_ed[1], self.rb[1]["kutu"], self.rb[0]["oto"]):
            w.setVisible(not sk)
        self.y_r[0].setText(C("Robot, sol çeyrekte başlar") if sk else C("Sağ robot, alt duvar"))
        self.b_sekme[0].setText(C("Yol") if self.ciz else C("Yerler ve şartlar"))
        self.alt.setCurrentIndex(1 if self.ciz else 0)
        self.sart.skills(sk)
        self.kiyas = self._gosterilen = self.tohum = None
        self._kod_sec(0)
        self.y_yer.setText("")
        self._robotlari_yerlestir()
        if self.u is None:
            self._giris_yazisi()
            self.cubuk.hide()
        else:
            self._durum()
        self._liste_yaz()
        self._sekme(1 if self.sira else 0)

    def _giris_yazisi(self):
        self.mesaj.setText(C("Robotların yolunu çiz, duraklarda ne yapacaklarını seç. Program kodu yazar, gerçek şart farklarıyla dener ve %90'ın altında kalırsa ince ayar yapar.") if self.ciz else
                           C("Tek robot için 60 saniyelik otonomlar aranır, simülasyonda ayarlanır ve sapmalı denemelerdeki ortalama puana göre sıralanır.") if self.sk else
                           C("Program sahayı ve robotların ölçülerini kullanarak plan arar, planları simülasyonda ayarlar ve sapmalı denemelerle sıralar."))

    def _robot_degisti(self, i=None):
        for k in (0, 1) if i is None else (i,):
            var = self.tutucu(self._robot(k)) is not None
            self.p[k].setEnabled(var)
            self.p[k].setChecked(var)
            o = self.rb[k]["oto"]
            o.clear()
            o.addItem(C("Otonomunu program yazsın"), None)
            for e, a in takim.otonom_adaylari([self._robot(k)], ("sağ", "sol")[k]):
                o.addItem(C("Hazır kod: {ad}", ad=e), a)
                o.setItemData(o.count() - 1, e, Qt.ToolTipRole)
            if self.ortak and self.ortak["i"] == k:
                self.ortak = None
        if hasattr(self, "sart") and hasattr(self, "akis"):
            self._robotlari_yerlestir()

    def _robotlari_yerlestir(self):
        """Seçili robotlar sahalara; başlayabilecekleri yerler arka planda ölçülür."""
        R = [self._robot(0), self._robot(1)]
        self.yol.robotlar(R)
        L = [R[0], R[0]] if self.sk else R
        for i, (a, b) in enumerate(zip(self.sart.robot, L)):
            if a != b:
                self.sart.tablo.pop(i, None)
        self.sart.robot = L
        for i in (1,) if self.sk else (0, 1):
            for s in (self.sart,) if self.sk else (self.sart, self.yol.saha):
                k = (L[i], ("sağ", "sol")[i], self.sk, s.yol[i]["durus"])
                T = self._tablolar.get(k)
                s.tablo_ver(i, T)
                if T is None and k not in self._olcum_isi:
                    self._olcum_isi[k] = self.ana._havuz().submit(calis.bas_tablosu, *k)
                    self.bak.start()
        self._sabitle()
        self._sart_yaz()

    def _sabitle(self):
        o = self.ortak if not self.sk else None
        s = (o["i"], o["bas"]) if o else None
        self.sart.sabit = s
        self.yol.sabitle(s)
        for i in (0, 1):
            sb = bool(o) and o["i"] == i
            if sb:
                self.p[i].setChecked(o["yuk"])
            self.p[i].setEnabled(not sb and not self.suruyor() and self.tutucu(self._robot(i)) is not None)
        self.sart.update()

    def _ortak_sec(self, i):
        """Bu robotun otonomu hazır koddan gelsin; program yalnız öbür robota yazar."""
        c = self.rb[i]["oto"]
        a = c.currentData()
        self.ortak = None
        if a is not None:
            try:
                pr = Proje.ac(proje_yolu(a["proje"]))
                if pr.onaysiz:
                    raise ValueError(C("Bu proje başkasından geldi. Önce Kod sayfasında açıp kodunun çalışmasına izin verin."))
                r = pr.robotlar[a["sira"]]
                self.ortak = dict(i=i, robot=r["robot"], kaynak=pr.kaynak(a["sira"]), dil="py" if r["kod"].endswith(".py") else "cpp", bas=pr.baslangic(a["sira"]),
                                  yuk=bool(r.get("on_yukleme")), gps=r.get("gps"), sensorler=r.get("sensorler"), gorev=r.get("gorev") or "", duvarsiz=bool(r.get("duvarsiz")))
                self.rb[1 - i]["oto"].setCurrentIndex(0)
            except (OSError, ValueError, KeyError, IndexError) as e:
                QMessageBox.warning(self, C("Otonom açılamadı"), hata(e))
                c.setCurrentIndex(0)
        self._sabitle()
        self._sart_yaz()

    def _durus_sec(self, i):
        """Robotun hangi yüzü duvara baksın: durabileceği yerler yeniden ölçülür."""
        s, k = (self.sart, 1) if self.sk else (self.yol.saha if self.ciz else self.sart, i)
        s.yol[k]["durus"] = self.rb[i]["dur"].currentData()
        s.tablo.pop(k, None)
        if k != s.sabit_i():
            s.i = k
        self.y_yer.setText("")
        self._robotlari_yerlestir()
        if self.ciz:
            self.yol.robot_sec(s.i)
            self._yol_degisti()

    def _yer_birak(self, i):
        if self.ciz:
            self.yol.saha.yol[i]["bas"] = None
            self.yol._degisti()
            self.y_yer.setText("")
        else:
            self.sart.birak(1 if self.sk else i)

    def _yer_uyarisi(self, t):
        self.y_yer.setText(t)

    def _sart_degisti(self):
        self._sart_yaz()

    def _yol_degisti(self):
        self.ana.ayar_yaz("cizim", json.dumps(self.yol.veri()))
        self._sart_yaz()

    def _yer_yazisi(self, i, q):
        """(x, y) -> 'Alt duvar, ortadan 200 mm sola'"""
        t = q[0] if i == 0 else q[1]
        if abs(t) < .005:
            return C("Alt duvarın ortası") if i == 0 else C("Sol duvarın ortası")
        return (C("Alt duvar, ortadan {d} sağa") if t > 0 else C("Alt duvar, ortadan {d} sola")).format(d=mm(abs(t))) if i == 0 else \
               (C("Sol duvar, ortadan {d} yukarı") if t > 0 else C("Sol duvar, ortadan {d} aşağı")).format(d=mm(abs(t)))

    def _sart_yaz(self):
        """Sol panelde seçilmiş başlangıçlar ve görev şartları."""
        surer = self.suruyor()
        for i in (0,) if self.sk else (0, 1):
            k, s = (1, self.sart) if self.sk else (i, self.yol.saha if self.ciz else self.sart)
            b = self.rb[i]
            sb = not self.sk and bool(self.ortak) and self.ortak["i"] == i
            b["ad"].setText(f"{C('Robot') if self.sk else C(('Sağ robot', 'Sol robot')[i])}: {self.adlar[self._robot(i)]}")
            sec = sb or s.yol[k]["bas"] is not None or self.ciz
            b["yer"].setText(self._yer_yazisi(k, s.bas(k)) if sec else
                             C("Başlayabileceği yerler ölçülüyor...") if s.tablo.get(k) is None else C("Başlangıcı program seçer. Sahada sürükle: sen seçersin."))
            dur = s.yol[k]["durus"]
            b["dur"].setCurrentIndex(b["dur"].findData(dur))
            b["dur"].setVisible(not sb)
            b["dur"].setEnabled(not surer)
            yok = None if sb else s.hic_yok(k)
            if yok:
                b["yer"].setText(C("Bu yönle başlayabileceği yer yok: {n}.", n=C(yok)))
            b["uyari"].setText(s.bosluk_yazisi(k) if sec and not yok else "")
            b["uyari"].setVisible(bool(b["uyari"].text()))
            b["yer"].setVisible(not self.ciz or dur != "arka" or s.bosluk(k) is not None)     # çizerken sahadaki ölçü çizgileri gösterir
            b["birak"].setVisible(sec and not sb and not self.ciz)
            b["birak"].setEnabled(not surer)
            b["oto"].setEnabled(not surer)
            b["uyari"].ensurePolished()
            b["kutu"].layout().activate()
            b["kutu"].setMinimumHeight(b["kutu"].layout().totalHeightForWidth(302))      # uzun yazı küçük pencerede kesilmesin
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 6, 0)
        v.setSpacing(0)
        for k, d in sorted(self.sart.sart.items(), key=lambda x: (x[1], x[0])):
            h = QHBoxLayout()
            x = QLabel((C("Mutlaka yap") if d == "mutlaka" else C("Dokunma")) + ": " + hedef_adi(k))
            x.setWordWrap(True)
            x.setStyleSheet(f"color:{tema.MAVI_YAZI if d == 'mutlaka' else tema.KIRMIZI_YAZI}")
            h.addWidget(x, 1)
            b = QToolButton()
            b.setText("\u00d7")
            b.setToolTip(C("Şartı kaldır"))
            b.setAccessibleName(C("Şartı kaldır"))
            b.setEnabled(not surer)
            b.clicked.connect(lambda _=False, k=k: (self.sart.sart.pop(k, None), self.sart.update(), self._sart_yaz()))
            h.addWidget(b)
            v.addLayout(h)
        if not self.sart.sart:
            x = QLabel(C("Şart yok: bütün görevler serbest."))
            x.setStyleSheet(f"color:{tema.SOLUK}")
            v.addWidget(x)
        v.addStretch()
        self.sart_kay.setWidget(w)

    def _uretim_sarti(self):
        """Üreticiye giden şartlar; hiçbiri seçilmediyse None."""
        s = {}
        if self.ortak and not self.sk:
            s["ortak"] = self.ortak
        if not self.ciz:
            yer = lambda i: self.sart.bas(i)[i] if self.sart.secili(i) and i != self.sart.sabit_i() else None
            B = [yer(1)] if self.sk else [yer(0), yer(1)]
            if any(b is not None for b in B):
                s["bas"] = [None if b is None else round(float(b), 2) for b in B]
            D = [None if i == self.sart.sabit_i() or self.sart.yol[i]["durus"] == "arka" and not self.sart.secili(i) else self.sart.yol[i]["durus"] for i in self.sart.aktif]
            if any(D):
                s["durus"] = D
            for d in ("mutlaka", "dokunma"):
                L = [("goal" if k[0] == "koy" else k[0], k[1]) for k, x in self.sart.sart.items() if x == d]
                if L:
                    s[d] = L
        return s or None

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
        self._tablolar.clear()                                   # robotun ölçüsü ya da gerçek ölçümü değişmiş olabilir
        self._robot_degisti()

    # ------------------------------------------------------------ üretim
    def suruyor(self):
        return self.u is not None and not self.u.bitti

    def basla_dur(self):
        if self.suruyor():
            self.u.dur()
            self._izle()
            return
        rb = [self._robot(0), self._robot(1)]
        dil, sure = "cpp" if self.dil.currentData() == "cpp" else "py", self.dk.value() * 60
        if self.ciz and not self.yol.dolu():
            self.mesaj.setText(C("Önce sahaya en az bir durak koy."))
            return
        if self._olcum_isi and (self.ciz or any(self.sart.secili(i) for i in self.sart.aktif)):
            self.mesaj.setText(C("Robotun başlayabileceği yerler daha ölçülüyor. Birkaç saniye sonra yeniden başlat."))
            return
        yuk, sart = [k.isChecked() for k in self.p], self._uretim_sarti()
        if self.ciz:
            self.u = CizimUretim(rb, yuk, self.yol.uretim_verisi(), self.esik.currentData(), dil, sure, sart)
        elif self.sk:
            self.u = SkillsUretim(rb[0], yuk[0], dil, sure, sart)
        else:
            self.u = Uretim(rb, yuk, self.esik.currentData(), dil, sure, sart)
        self.sira, self.elle_secildi, self.kiyas, self.tohum = [], False, None, None
        self._liste_yaz()
        self._etkin(False)
        self._sekme(1)
        self._izle()
        self.zam.start()

    def _etkin(self, on):
        for w in (self.tur, *self.r, *self.p, self.esik, self.dil, self.dk):
            w.setEnabled(on)
        self.yol.etkin(on)
        self.sart.acik = on
        self.sart.update()
        self._sabitle()
        self._sart_yaz()
        self.b_basla.setText(C("Üretmeye başla") if on else C("Durdur"))

    def _izle(self):
        u = self.u
        degisti = u.adim()
        self._durum()
        if degisti or u.bitti:
            self._tablo()
        if u.bitti:
            self.zam.stop()
            self._etkin(True)

    def _durum(self):
        u, g = self.u, int(self.u.gecen())
        self.cubuk.show()
        self.cubuk.setRange(0, int(u.sure))
        self.cubuk.setValue(int(u.sure) if u.bitti else min(g, int(u.sure)))
        self.cubuk.setFormat(C("bitti") if u.bitti else f"{g // 60}:{g % 60:02d} / {int(u.sure) // 60}:00")
        m = hata(u.mesaj)
        if u.bitti and u.sonuc:
            m += ". " + C("{n} plan hazır; en iyisi en üstte.", n=len(u.sonuc))
        elif u.bitti and u.elenen and not u.hata:
            m += ". " + (hata(u.neden) if getattr(u, "neden", "") else C("Denenen {n} planın hiçbiri simülasyonda tutmadı.", n=u.elenen))
        if getattr(u, "uyari", ""):
            m += "\n" + "\n".join(hata(x) for x in u.uyari.split("; "))
        self.mesaj.setText(m)

    # ------------------------------------------------------------ plan listesi
    def _satir_secildi(self):
        if not self.diziliyor:
            self.elle_secildi, self.tohum = self._secili() is not None, None
            self._plan_goster()

    def _tablo(self):
        eski = self._secili() if self.elle_secildi else None          # kullanıcı seçmediyse hep en iyi plan gösterilir
        self.sira = self.u.siralama()
        if self.u.bitti:                                             # süre yetmeyip hiç denenmemiş plan denenmişlerin önüne geçmesin
            self.sira.sort(key=lambda s: not s["denemeler"])
        self._liste_yaz(eski)

    def _kart(self, s):
        D = s["denemeler"]
        n, a = len(D), sum(d[1] for d in D)
        l2 = C("{p} puan, son iş {t} s", p=s["puan"], t=sayi(s["son"], 1))
        if self.sk:
            return dict(yz=sayi(a / n, 1) if n else "...", l1=C("{n} denemenin ortalaması", n=n) if n else C("deneme sırası bekliyor"), l2=l2,
                        r1="; ".join(g.ad if g.tur != "son" else C("Orta alanda bitiş") for g in skills_gorevleri(s)), r2="")
        return dict(yz=yuzde(100 * a / n) if n else "...", l1=((C("{a}/{n} denemede tam") if self.ciz else C("{a}/{n} denemede AWP")).format(a=a, n=n)) if n else C("deneme sırası bekliyor"),
                    l2=l2, r1=self._robot_ozeti(s, 0), r2=self._robot_ozeti(s, 1))

    def _robot_ozeti(self, s, i):
        o = (self.u.sart or {}).get("ortak")
        return C("Hazır kod") if o and o["i"] == i else plan_ozeti(s, i)

    def _liste_yaz(self, eski=None):
        self.diziliyor = True
        while self.liste.count() > len(self.sira):
            self.liste.takeItem(self.liste.count() - 1)
        while self.liste.count() < len(self.sira):
            self.liste.addItem(QListWidgetItem())
        for i, s in enumerate(self.sira):
            d = self._kart(s)
            self.liste.item(i).setData(Qt.UserRole, d)
            self.liste.item(i).setData(Qt.AccessibleTextRole, ", ".join(x for x in d.values() if x))
            self.liste.item(i).setToolTip("\n".join(x for x in (d["r1"], d["r2"]) if x))
        if self.sira:
            self.liste.setCurrentRow(next((i for i, s in enumerate(self.sira) if s is eski), 0))
        self.diziliyor = False
        self.y_bos.setVisible(not self.sira)
        self.b_sekme[1].setText(C("Planlar") + (f" ({len(self.sira)})" if self.sira else ""))
        if self.kiyas is not None and not any(s is self.kiyas for s in self.sira):
            self.kiyas = None
        self._plan_goster()

    def _secili(self):
        r = self.liste.currentRow()
        return self.sira[r] if 0 <= r < len(self.sira) else None

    # ------------------------------------------------------------ seçili plan
    def _plan_goster(self):
        s = self._secili()
        self._orta_goster()
        self.b_ac.setEnabled(s is not None)
        self.ayr.setCurrentIndex(next(i for i, b in enumerate(self.b_ayr) if b.isChecked()))
        for b in self.b_ayr[1:]:
            b.setEnabled(s is not None)
        if s is None:
            self._gosterilen = None
            self._ayrinti(0)
            self._ozet(None)
            self.oyna.goster(None, [], {}, 15.0)
            return
        if s is not self._gosterilen:
            self._gosterilen, self.secili_gorev, self.tohum = s, None, None
            self.gorevler = [skills_gorevleri(s), []] if self.sk else [plan_gorevleri(s, i) for i in (0, 1)]
            ort = (self.u.sart or {}).get("ortak")
            for i, e in enumerate(self.ed[:len(s["kaynak"])]):
                self.b_ed[i].setText(self.adlar[self.u.robotlar[i]])
                e.dil_ayarla("py" if (ort["dil"] if ort and ort["i"] == i else self.u.dil) == "py" else "cpp")
                e.setPlainText(s["kaynak"][i])
                e.etiketle(self.gorevler[i])
                if self.gorevler[i] and self.gorevler[i][0].ust:
                    e._show_line(min(self.gorevler[i][0].ust))
        self._ozet(s)
        self._denemeler(s)
        self._kosu_goster()

    def _veri(self, s, ad=""):
        u = self.u
        return skills.proje_verisi(u.robot, u.on, s["pl"], u.dil, ad) if self.sk else calis.proje_verisi(u.robotlar, u.yuk, u.esik, s["pl"], u.dil, ad, sart=u.sart)

    def _kosu_goster(self):
        """Seçili planın koşusu hazırsa sahaya; değilse arka planda oynatılır."""
        s = self._secili()
        if s is None:
            return
        K, y = s.setdefault("kosu", {}), ""
        k = K.get(self.tohum)
        if isinstance(k, str):
            k, y = None, k
        elif k is None:
            y = C("Plan simülasyonda oynatılıyor...")
            self._kos_iste(s, self.tohum)
        self.oyna.goster(k, self._veri(s)["robotlar"], self.adlar, 60.0 if self.sk else 15.0, y)
        o = self.kiyas.setdefault("kosu", {}).get(None) if self.kiyas else None
        if self.kiyas and o is None:
            self._kos_iste(self.kiyas, None)
        self.oyna.saha.oteki = o if isinstance(o, dict) else None
        self.oyna.saha.update()
        self._akis()

    def _kos_iste(self, s, tohum):
        if self._kos is not None:
            return                                                    # bitince _isler yeniden bakar
        v = json.loads(json.dumps(self._veri(s)))
        self._kos = (self.ana._havuz().submit(isci.kosu_kaydi, ".", v, dict(s["kaynak"]) if isinstance(s["kaynak"], dict) else dict(enumerate(s["kaynak"])), tohum), s, tohum)
        self.bak.start()

    def _isler(self):
        """Arka plandaki ölçümler ve koşular."""
        for k, f in [x for x in self._olcum_isi.items() if x[1].done()]:
            del self._olcum_isi[k]
            try:
                self._tablolar[k] = f.result()
            except Exception as e:
                self._tablolar[k] = dict(ayak=(-.2, .2, -.2, .2), yer=[], kapali=[], bosluk={})
                self.y_yer.setText(hata(e))
            self._robotlari_yerlestir()
        if self._kos is not None and self._kos[0].done():
            f, s, tohum = self._kos
            self._kos = None
            try:
                s.setdefault("kosu", {})[tohum] = f.result()
            except Exception as e:
                s.setdefault("kosu", {})[tohum] = hata(e)
            self._kosu_goster()
        if not self._olcum_isi and self._kos is None:
            self.bak.stop()

    def _sayilar(self, s):
        """Özetteki satırlar: [(ad, değer)]"""
        D = s["denemeler"]
        P = [d[1] if self.sk else d[2] for d in D]
        L = [(C("Ortalama puan"), sayi(sum(P) / len(P), 1) if P else "..."), (C("En düşük puan"), str(min(P)) if P else "..."), (C("Son iş"), f"{sayi(s['son'], 1)} s")]
        if not self.sk:
            T = [tuple(x) for d in D for x in d[4]]
            if T:
                i, j = max(set(T), key=T.count)
                n = sum((i, j) in [tuple(x) for x in d[4]] for d in D)
                G = plan_gorevleri(s, i)
                L.append((C("En çok takılan iş"), C("{r}, {is_} ({n}/{m} deneme)", r=self.adlar[self.u.robotlar[i]], is_=C("ceza") if j < 0 else f"{j + 1}. {G[j].ad}", n=n, m=len(D))))
            if s.get("ince"):
                L.append((C("İnce ayar"), "; ".join(hata(x) for x in s["ince"])))
        for i, r in enumerate(self._veri(s)["robotlar"]):
            b, k = r["baslangic"], 1 if self.sk else i
            d = C(DURUS_AD[durus_bul(math.radians(b["yon_derece"]), k)]).lower() if not r.get("duvarsiz") else C("duvara değmiyor (SG1'e uymaz)")
            L.append((C("{r} başlangıcı", r=self.adlar[r["robot"]]), f"{self._yer_yazisi(k, (b['x'], b['y']))}, {d}"))
        return L

    def _ozet(self, s):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 6, 8, 0)
        v.setSpacing(8)

        def yazi(t, px=14, renk=None):
            x = QLabel(t)
            x.setWordWrap(True)
            x.setStyleSheet(f"color:{renk or tema.YAZI}; font-size:{px}px")
            return x
        if s is None:
            for t in ("Solda robotların yerini ve istersen görev şartlarını seç, sonra üretimi başlat. Mavi bant robotun başlayabileceği yerdir.", "Bulunan planı burada sahada 2B oynatabilir, kodunu görebilir, başka planla karşılaştırabilir ve üzerinde değişiklik yapabilirsin."):
                v.addWidget(yazi(C(t), renk=tema.SOLUK))
            v.addStretch()
            self.oz_kay.setWidget(w)
            return
        d, D = self._kart(s), s["denemeler"]
        h = QHBoxLayout()
        h.setSpacing(16)
        x = QLabel(d["yz"])
        x.setFont(tema.baslik(46))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(x)
        k = QVBoxLayout()
        k.setSpacing(2)
        k.addStretch()
        k.addWidget(yazi(d["l1"]))
        if D and not self.sk:
            iyi = sum(x[1] for x in D) / len(D) >= HEDEF
            k.addWidget(yazi(C("%90 hedefine ulaştı.") if iyi else C("%90 hedefinin altında."), renk=tema.IYI if iyi else tema.SOLUK))
        k.addStretch()
        h.addLayout(k, 1)
        v.addLayout(h)
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(7)
        A, B = self._sayilar(s), dict(self._sayilar(self.kiyas)) if self.kiyas else None
        r = 0
        if B is not None:
            no = next(i for i, x in enumerate(self.sira) if x is self.kiyas) + 1
            A, B = [(C("Başarı") if not self.sk else C("Ortalama"), d["yz"])] + A, {**B, (C("Başarı") if not self.sk else C("Ortalama")): self._kart(self.kiyas)["yz"]}
            for c, t in ((1, C("Bu plan")), (2, C("{n}. plan", n=no))):
                g.addWidget(yazi(t, 13, tema.SOLUK), r, c)
            r += 1
        for a, b in A:
            g.addWidget(yazi(a, 13, tema.SOLUK), r, 0, Qt.AlignTop)
            g.addWidget(yazi(b, renk=tema.BASLIK), r, 1, Qt.AlignTop)
            if B is not None:
                g.addWidget(yazi(B.get(a, C("yok"))), r, 2, Qt.AlignTop)
            r += 1
        for c in range(3 if B is not None else 2):
            g.setColumnStretch(c, (2, 3, 3)[c])
        v.addLayout(g)
        h = QVBoxLayout()
        b = QPushButton(C("Karşılaştırmayı kapat") if self.kiyas else C("Başka planla karşılaştır"))
        b.setEnabled(bool(self.kiyas) or len(self.sira) > 1)
        b.clicked.connect(lambda _=False, b=b: self._karsilastir(b))
        h.addWidget(b)
        if not self.sk:
            b = QPushButton(C("Yolu düzenle") if self.ciz else C("Bu plandan devam et"))
            b.setToolTip(C("Planı çizim olarak açar: durak ekle, sil, taşı ve yeniden üret."))
            b.setEnabled(not self.suruyor())
            b.clicked.connect(lambda: self._sekme(0) if self.ciz else self.devam())
            h.addWidget(b)
        v.addLayout(h)
        v.addWidget(yazi(C("Denemelerde robotun yeri, pil, motor, zemin, yön sensörü ve parça yerleri değişir. Gerçek robotta önce koddaki JIRO ayarını yap, sonra mesafeleri dene."), 13, tema.SOLUK))
        v.addStretch()
        self.oz_kay.setWidget(w)

    def _karsilastir(self, b):
        if self.kiyas is not None:
            self._kiyasla(None)
            return
        m = QMenu(self)
        for i, s in enumerate(self.sira):
            if s is not self._secili():
                d = self._kart(s)
                m.addAction(C("{n}. plan", n=i + 1) + f": {d['yz']}, {d['l2']}").triggered.connect(lambda _=False, s=s: self._kiyasla(s))
        m.exec(b.mapToGlobal(b.rect().bottomLeft()))

    def _kiyasla(self, s):
        self.kiyas = s
        self._ozet(self._secili())
        self._kosu_goster()

    def _denemeler(self, s):
        self.den.setRowCount(len(s["denemeler"]))
        for i, d in enumerate(s["denemeler"]):
            if self.sk:
                H = (str(d[0]), C("Orta alanda bitti") if d[2] else C("Ortaya varamadı"), str(d[1]), "")
            else:
                H = (str(d[0]), C("Başarılı") if d[1] else C("Başarısız"), str(d[2]), "" if d[1] else "; ".join(hata(x) for x in d[3]) or C("iş tamamlanmadı"))
            for j, t in enumerate(H):
                self.den.setItem(i, j, QTableWidgetItem(t))
        self.den.resizeRowsToContents()
        self.b_temiz.setEnabled(self.tohum is not None)

    def _denemeyi_oynat(self, r):
        s = self._secili()
        if s is None:
            return
        self.tohum = None if r is None else s["denemeler"][r][0]
        self.b_temiz.setEnabled(r is not None)
        self._sekme(1)
        self._kosu_goster()

    def _an_degisti(self, t):
        if self._gosterilen is not None:
            self._akis()

    def _akis(self):
        u, k = self.u, self.oyna.saha.k
        if u is None or self._gosterilen is None:
            return
        ort, L = (u.sart or {}).get("ortak"), []
        for i, r in enumerate(u.robotlar):
            G = self.gorevler[i]
            if ort and ort["i"] == i:                                  # hazır kodun işleri oynatılan koşudan okunur
                G = [g for g in k["gorevler"][i] if g.tur not in ("son", "suruyor")] if k else []
            L.append(dict(ad=self.adlar[r], ittifak=-1 if i == 0 else 1, gorevler=G))
        self.akis.ayarla(self.oyna.saha.t if k else 0.0, L, [], self.secili_gorev, 60.0 if self.sk else 15.0)

    def gorev_sec(self, i, no):
        self.secili_gorev = (i, no)
        for k, e in enumerate(self.ed[:len(self.u.robotlar)]):
            e.etiketle(self.gorevler[k], no if k == i else None, goster=k == i)
        self._kod_sec(i)
        self._akis()

    # ------------------------------------------------------------ plandan devam, projeye çevir
    def devam(self):
        """Seçili planı düzenlenebilir çizime çevirir; ortak sabitse sabit kalır."""
        s = self._secili()
        if s is None or self.suruyor():
            return
        if self.yol.dolu() and QMessageBox.question(self, C("Bu plandan devam et"), C("Çizim sayfasındaki yol bu planla değişecek. Devam edilsin mi?")) != QMessageBox.Yes:
            return
        u, c = self.u, cizimden(s["pl"]["D"], s["pl"]["W"])
        for i, r in enumerate(u.robotlar):
            if r in self.robotlar:
                self.r[i].setCurrentIndex(self.robotlar.index(r))
            self.p[i].setChecked(u.yuk[i])
        self.esik.setCurrentIndex(self.esik.findData(u.esik))
        self.tur.setCurrentIndex(self.tur.findData("ciz"))
        self.yol.yukle(c)
        self._yol_degisti()
        self._robotlari_yerlestir()
        self._sekme(0)
        self.mesaj.setText(C("Plan çizime aktarıldı. Durakları taşı, sil ya da yenisini ekle; sonra üretimi başlat."))

    def ac(self):
        s = self._secili()
        if s is None:
            return
        u = self.u
        ad = f"Skills {self.adlar[u.robot]}" if self.sk else f"{C('Çizilen yol') if self.ciz else 'AWP'} {self.adlar[u.robotlar[0]]} + {self.adlar[u.robotlar[1]]}"
        kok, n = f"uretilen_skills_{u.robot}" if self.sk else f"uretilen_{u.robotlar[0]}_{u.robotlar[1]}", 1
        while os.path.exists(os.path.join(self.klasor, f"{kok}_{n}")):
            n += 1
        d = os.path.join(self.klasor, f"{kok}_{n}")
        veri = self._veri(s, f"{ad} ({n})")
        if self.ciz:
            veri["cizim"] = u.cizim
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
        self.bak.stop()
        self.oyna.dur()
