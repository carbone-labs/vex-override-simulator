"""Maç sayfası: 2'ye 2 otonom. İki proje ya da dört takım seç, canlı izle, geri sar, sapmalı denemelerle kazanma yüzdesini gör."""
import json
import math
import os
import time
from collections import Counter

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel,
                               QMessageBox, QProgressBar, QPushButton, QSlider, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from uygulama import isci, tema
from uygulama.adlar import tur
from uygulama.akis import ZamanAkisi
from uygulama.dil import C, hata, sayi
from uygulama.editor import CodeEditor
from uygulama.oynatici import Oynatici
from uygulama.saha import KAMERALAR, SahaView
from uygulama.skor import OlayListesi, Tabela, yaz
from vexsim import takim as T
from vexsim.game import BLUE, NEUTRAL, RED, TOGGLES
from vexsim.proje import Karsilasma, Proje, yerlesim_kontrol
from vexsim.vexcode.interp import CppError
from vexsim.yer import PROJELER, proje_adlari, ust_klasor

YERLER = (("kirmizi", "sağ"), ("kirmizi", "sol"), ("mavi", "sağ"), ("mavi", "sol"))
DUVAR = ("Sağ, alt duvar", "Sol, sol duvar", "Sağ, üst duvar", "Sol, sağ duvar")
SATIRLAR = ("Goal puanı", "Otonom bonusu", "AWP", "Toggle", "Ceza")


def ittifak_adi(al):
    return C("Kırmızı") if al == RED else C("Mavi")


def ittifak_rengi(al):
    return tema.KIRMIZI_YAZI if al == RED else tema.MAVI_YAZI if al == BLUE else tema.YAZI


def projeler():
    """[(ad, klasör)]: kullanıcının projeleri, sonra örnekler."""
    out = []
    for ust, ek in (("projeler", ""), ("otonom", f" ({C('örnek')})")):
        kok = ust_klasor(ust)
        for d in proje_adlari(ust):
            k = os.path.join(kok, d)
            try:
                pr = Proje.ac(k)
                if not pr.skills:                       # Skills tek robotla oynanır, maça girmez
                    out.append((C(pr.ad) + ek, k))
            except (OSError, ValueError, KeyError):
                continue
    adlar = [a for a, _ in out]
    return [(a if adlar.count(a) == 1 else f"{a}  [{os.path.basename(k)}]", k) for a, k in out]      # klasör yalnız aynı adlı projelerde


def kazanan_yazisi(r):
    if r["kazanan"] is None:
        return C("İki ittifak da ihlal yaptı: bonus yok")
    if r["kazanan"] == NEUTRAL:
        return C("Berabere: bonus 6 + 6")
    return C("Kırmızı kazandı: bonus 12") if r["kazanan"] == RED else C("Mavi kazandı: bonus 12")


def tablo(sutun, baslik):
    tb = QTableWidget(0, len(sutun))
    tb.setHorizontalHeaderLabels([C(x) for x in sutun])
    tb.verticalHeader().hide()
    tb.setShowGrid(False)
    tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
    tb.setSelectionBehavior(QAbstractItemView.SelectRows)
    tb.horizontalHeader().setHighlightSections(False)
    tb.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    tb.horizontalHeader().setSectionResizeMode(baslik, QHeaderView.Stretch)
    return tb


class MacPenceresi(Oynatici, QWidget):
    IKILI, SURE = True, 15                  # Skills sayfası (skills_pencere.py) bu sınıftan türer
    BOS_YAZI = "Sağdan rakipleri seçip maçı başlatın"
    KURULAMADI = "Maç kurulamadı"
    KURULUYOR = "Saha ve dört robot kuruluyor..."
    KAMERA_ADLARI = ("Genel", "Üstten", "Kırmızı", "Mavi")
    BASLAT, BASTAN = "Maçı başlat", "Seçilen maçı baştan başlat"
    ILK_SEKME = "Kadro"
    TEST_YAZISI = "Seçili maçı 100 kez oynatır; her seferinde robotların yeri, pil, motor, zemin, yön sensörü ve parça yerleri biraz değişir."
    TEST_SUTUN = ("Deneme", "Kazanan", "Puan", "AWP")

    def __init__(self, ana, robotlar, adlar):
        super().__init__(ana)
        self.ana, self.robotlar, self.adlar = ana, robotlar, adlar
        self.kimlikler = adlar
        self.K = self.mac = self.kos = None
        self.imza = None                    # kurulu modelin robotları; aynıysa yeniden kurulmaz
        self.calisiyor = self.takimli = self.kayitli = False
        self.deneme_no = None               # izlenen sapmalı deneme (geçmişe yazılmaz)
        self.saat = None
        self.n_olay = 0
        self.isler = []
        self.sonuclar = []
        self._kur()
        self.oynatici_kur()
        self.secenekleri_doldur()
        self.zam = QTimer(self, interval=15, timeout=self._dongu)
        self.zam.start()

    # ------------------------------------------------------------------ arayüz
    def _kur(self):
        ana = self.ana
        h0 = QHBoxLayout(self)
        h0.setContentsMargins(0, 0, 0, 0)
        orta = QSplitter(Qt.Horizontal)
        orta.setHandleWidth(3)
        h0.addWidget(orta)
        sol = QSplitter(Qt.Vertical)
        sol.setHandleWidth(3)
        ust = QWidget()
        v = QVBoxLayout(ust)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.skor = Tabela(self.IKILI)
        yaz(self.skor.sure, sayi(self.SURE, 1))
        yaz(self.skor.sure_alt, C("saniye"))
        v.addWidget(self.skor)
        self.saha = SahaView()
        self.saha.kamera_adi = ana.ayar_al("kamera", "Genel")
        self.saha.kamera_sifirla()
        self.saha.golge = ana.ayar_al("golge", False, bool)
        self.saha.adlar_acik = ana.ayar_al("adlar", True, bool)
        self.saha.etiketler = self._etiketler
        self.saha.ust_yazi = C(self.BOS_YAZI)
        v.addWidget(self.saha, 1)
        sol.addWidget(ust)
        alt = QWidget()
        v = QVBoxLayout(alt)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(1)
        w, h = ana.cubuk(48)

        def dugme(yazi, fn, ana_=False, ipucu=""):
            b = QPushButton(C(yazi))
            b.clicked.connect(lambda: fn())
            b.setEnabled(False)
            if ana_:
                b.setProperty("ana", "1")
            if ipucu:
                b.setToolTip(C(ipucu))
            h.addWidget(b)
            return b
        self.b_dur = dugme("Duraklat", self.duraklat_devam, True, "Duraklat / devam (F6)")
        self.b_bas = dugme("Baştan", self.bastan, ipucu="Aynı maçı 0. saniyeden başlat")
        self.b_geri = dugme("Bir olay geri", lambda: self.olaya_git(-1), ipucu="Önceki toggle, kavrama, goal ya da ceza anına sar")
        self.b_ileri = dugme("Bir olay ileri", lambda: self.olaya_git(1), ipucu="Sonraki olaya kadar ilerle")
        self.hiz = QSlider(Qt.Horizontal)
        self.hiz.setRange(1, 40)
        self.hiz.setMinimumWidth(50)
        self.hiz.setMaximumWidth(110)
        self.hiz.setToolTip(C("Oynatma hızı (0,1x - 4x)"))
        self.hiz_yazi = QLabel()
        self.hiz_yazi.setMinimumWidth(38)
        self.hiz.valueChanged.connect(self._hiz)
        self.hiz.setValue(ana.ayar_al("hiz", 10, int))
        self._hiz()
        h.addWidget(self.hiz, 1)
        h.addWidget(self.hiz_yazi)
        h.addStretch(1)
        self.b_kamera = QButtonGroup(self)
        for ad, kisa in zip(KAMERALAR, self.KAMERA_ADLARI):
            b = QPushButton(C(kisa))
            b.setCheckable(True)
            b.setChecked(ad == self.saha.kamera_adi)
            b.setToolTip(C("Kamera") + ": " + C(ad))
            b.clicked.connect(lambda _, ad=ad: self.saha.kamera(ad))
            self.b_kamera.addButton(b)
            h.addWidget(b)
        v.addWidget(w)
        self.akis = ZamanAkisi()
        self.akis.sure = float(self.SURE)
        v.addWidget(self.akis, 1)
        sol.addWidget(alt)
        sol.setStretchFactor(0, 1)
        sol.setStretchFactor(1, 0)
        sol.setSizes([560, 285])
        orta.addWidget(sol)
        orta.addWidget(self._sag_kur())
        orta.setStretchFactor(0, 1)
        orta.setStretchFactor(1, 0)
        orta.setSizes([1040, 384])

    def _sag_kur(self):
        sag = QWidget()
        sag.setProperty("panel", "1")
        sag.setAttribute(Qt.WA_StyledBackground)
        sag.setMinimumWidth(330)
        v = QVBoxLayout(sag)
        v.setContentsMargins(0, 6, 0, 0)
        v.setSpacing(0)
        h = QHBoxLayout()
        h.setSpacing(0)
        v.addLayout(h)
        self.sekmeler, self.b_sekme = QStackedWidget(), {}
        g = QButtonGroup(self)
        self.olaylar = OlayListesi()
        for ad, t, w in (("kadro", self.ILK_SEKME, self._kadro_kur()), ("olay", "Olaylar", self.olaylar), ("kod", "Kod", self._kod_kur()),
                         ("test", "100 deneme", self._test_kur())):
            b = self.b_sekme[ad] = QPushButton(C(t))
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.clicked.connect(lambda _, ad=ad: self.sekme_ac(ad))
            g.addButton(b)
            h.addWidget(b, 1)
            self.sekmeler.addWidget(w)
        self.b_sekme["kadro"].setChecked(True)
        v.addWidget(self.sekmeler, 1)
        return sag

    def sekme_ac(self, ad):
        self.b_sekme[ad].setChecked(True)
        self.sekmeler.setCurrentIndex(list(self.b_sekme).index(ad))
        if self.mac is not None:
            self._guncelle()

    def _kadro_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 16, 18, 14)
        h = QHBoxLayout()
        g = QButtonGroup(self)
        self.b_projeyle, self.b_takimla = QPushButton(C("Projeyle")), QPushButton(C("Takımla"))
        self.secim = QStackedWidget()
        for k, b in enumerate((self.b_projeyle, self.b_takimla)):
            b.setCheckable(True)
            b.toggled.connect(lambda on, k=k: on and self.secim.setCurrentIndex(k))
            g.addButton(b)
            h.addWidget(b)
        v.addLayout(h)
        self.c_proje, self.c_takim = {}, {}

        def baslik(kv, t, al):
            x = QLabel(C(t))
            x.setFont(tema.baslik(17))
            x.setStyleSheet(f"color:{ittifak_rengi(al)}; padding-top:8px")
            kv.addWidget(x)
        p1, p2 = QWidget(), QWidget()
        kv = QVBoxLayout(p1)
        kv.setContentsMargins(0, 0, 0, 0)
        for al, t, a in (("kirmizi", "Kırmızı ittifak", RED), ("mavi", "Mavi ittifak", BLUE)):
            baslik(kv, t, a)
            c = self.c_proje[al] = QComboBox()
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(16)
            c.currentIndexChanged.connect(self._plan_guncelle)
            kv.addWidget(c)
            b = QPushButton(C("Klasör seç..."))
            b.clicked.connect(lambda _, al=al: self._klasor_sec(al))
            kv.addWidget(b, 0, Qt.AlignLeft)
        kv.addStretch()
        kv = QVBoxLayout(p2)
        kv.setContentsMargins(0, 0, 0, 0)
        kv.setSpacing(4)
        for n, yer in enumerate(YERLER):
            if n % 2 == 0:
                baslik(kv, "Kırmızı ittifak" if n == 0 else "Mavi ittifak", RED if n == 0 else BLUE)
            x = QLabel(C(DUVAR[n]))
            x.setStyleSheet(f"color:{tema.SOLUK}")
            kv.addWidget(x)
            c = self.c_takim[yer] = QComboBox()
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(16)
            kv.addWidget(c)
        kv.addStretch()
        self.secim.addWidget(p1)
        self.secim.addWidget(p2)
        self.b_projeyle.setChecked(True)
        self.b_takimla.toggled.connect(self._plan_guncelle)
        v.addWidget(self.secim)
        self.b_basla = QPushButton(C(self.BASLAT))
        self.b_basla.setProperty("ana", "1")
        self.b_basla.setMinimumHeight(42)
        self.b_basla.setToolTip("F5")
        self.b_basla.clicked.connect(lambda: self.basla())
        v.addWidget(self.b_basla)
        v.addSpacing(8)
        self.sonuc = QLabel(C("Skor"))
        self.sonuc.setFont(tema.baslik(18))
        self.sonuc.setWordWrap(True)
        v.addWidget(self.sonuc)
        g = QGridLayout()
        g.setVerticalSpacing(7)
        g.setColumnStretch(0, 0)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(2, 1)
        g.setHorizontalSpacing(16)
        self.hucre = {}
        for k, al in enumerate((RED, BLUE)):
            x = QLabel(ittifak_adi(al))
            x.setStyleSheet(f"color:{ittifak_rengi(al)}")
            g.addWidget(x, 0, 1 + k)
        for s, t in enumerate(SATIRLAR):
            x = QLabel(C(t))
            x.setStyleSheet(f"color:{tema.SOLUK}")
            g.addWidget(x, s + 1, 0, Qt.AlignTop)
            for k, al in enumerate((RED, BLUE)):
                y = self.hucre[(s, al)] = QLabel("-")
                y.setWordWrap(True)
                g.addWidget(y, s + 1, 1 + k, Qt.AlignTop)
        v.addLayout(g)
        v.addStretch(1)
        return w

    def _kod_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 10, 0, 0)
        self.c_robot = QComboBox()
        self.c_robot.currentIndexChanged.connect(self._robot_secildi)
        h = QHBoxLayout()
        h.setContentsMargins(14, 0, 14, 0)
        h.addWidget(self.c_robot)
        v.addLayout(h)
        self.kod_durum = QLabel(C("Maç başlayınca seçilen robotun kodu burada izlenir."))
        self.kod_durum.setContentsMargins(14, 0, 14, 0)
        self.kod_durum.setStyleSheet(f"color:{tema.SOLUK}")
        self.kod_durum.setWordWrap(True)
        v.addWidget(self.kod_durum)
        self.ed = CodeEditor(punto=self.ana.ayar_al("punto", 13, int))
        self.ed.setReadOnly(True)
        self.ed.gorev_tiklandi.connect(lambda no: self.gorev_sec(self.c_robot.currentIndex(), no))
        v.addWidget(self.ed, 1)
        return w

    def _test_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(18, 16, 18, 14)
        x = QLabel(C(self.TEST_YAZISI))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(x)
        self.b_test = QPushButton(C("100 deneme"))
        self.b_test.setProperty("ana", "1")
        self.b_test.clicked.connect(lambda: self._test_dugmesi())
        v.addWidget(self.b_test)
        self.cubuk = QProgressBar()
        self.cubuk.hide()
        v.addWidget(self.cubuk)
        self.test_ozet = QLabel()
        self.test_ozet.setWordWrap(True)
        self.test_ozet.setTextFormat(Qt.RichText)
        v.addWidget(self.test_ozet)
        tb = self.test_tablo = tablo(self.TEST_SUTUN, 1)
        tb.cellDoubleClicked.connect(lambda s, _: self.denemeyi_izle(s))
        tb.hide()
        v.addWidget(tb, 1)
        v.addStretch(0)
        return w

    def _hiz(self):
        self.hiz_yazi.setText(sayi(self.hiz.value() / 10, 1) + "x")
        self.saat = None

    # ------------------------------------------------------------------ seçim
    def secenekleri_doldur(self):
        """Proje ve takım listelerini tazele; seçili olanlar korunur."""
        ps = projeler()
        acik = os.path.normcase(os.path.abspath(self.ana.pr.klasor)) if self.ana is not None and self.ana.pr is not None else None
        for al, c in self.c_proje.items():
            eski = c.currentData()
            elle = [(c.itemText(i), c.itemData(i)) for i in range(c.count()) if c.itemData(i) not in [k for _, k in ps]]
            c.clear()
            for ad, k in ps + elle:
                c.addItem(ad, k)
            hedef = eski or next((k for _, k in ps if os.path.normcase(os.path.abspath(k)) == acik), None) \
                or next((k for _, k in ps if "senaryo_AWP" in k), None)
            c.setCurrentIndex(max(0, c.findData(hedef)))
        ts = T.liste()
        for n, (yer, c) in enumerate(self.c_takim.items()):
            eski = c.currentData()
            c.clear()
            c.addItem(C("(takım seçin)"), None)
            for t in ts:
                var = bool(t.otonomlar.get(yer[1]))
                c.addItem(f"{t.no}  {t.ad}" + ("" if var else "  (" + C("{taraf} otonomu yok", taraf=C(yer[1])) + ")"), t.no)
                if not var:
                    c.setItemData(c.count() - 1, QColor(tema.SOLUK), Qt.ForegroundRole)
            c.setCurrentIndex(max(0, c.findData(eski)) if eski else 0)

    def _plan_guncelle(self, *_):
        """Maç kurulmadan önce planda seçili projelerin başlangıç yerleri görünür."""
        if self.mac is not None or not hasattr(self, "saha"):
            return
        from uygulama import plan
        k, m = (plan.ornek_oku(self.c_proje[al].currentData() or "") for al in ("kirmizi", "mavi"))
        self.saha.bos_robotlar = [] if self.b_takimla.isChecked() else [*k, *plan.karsi(m)]
        self.saha.bos_adlar = self.adlar
        self.saha.update()

    def _klasor_sec(self, al):
        d = QFileDialog.getExistingDirectory(self, C("Proje klasörü (içinde proje.json olan)"), PROJELER)
        if not d:
            return
        try:
            pr = Proje.ac(d)
            ad = pr.ad
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, C("Proje değil"), C("Bu klasördeki proje açılamadı:") + f"\n{hata(e)}")
            return
        if pr.skills:
            QMessageBox.information(self, C("Skills projesi"), C("Skills projesi 2'ye 2 maçta oynatılamaz."))
            return
        c = self.c_proje[al]
        i = c.findData(d)
        if i < 0:
            c.addItem(f"{ad}  [{os.path.basename(d)}]", d)
            i = c.count() - 1
        c.setCurrentIndex(i)

    def robotlari_tazele(self, robotlar):
        self.robotlar = robotlar

    def karsilasma(self):
        """Seçimlerden Karsilasma; eksik ya da hatalı seçimde ValueError."""
        if not self.b_takimla.isChecked():
            prs = []
            for al, c in self.c_proje.items():
                if not c.currentData():
                    raise ValueError(C("Önce iki ittifak için de proje seçin."))
                try:
                    prs.append(Proje.ac(c.currentData()))
                except (OSError, ValueError, KeyError) as e:
                    raise ValueError(C("Proje açılamadı") + f": {c.currentText()}\n{hata(e)}") from e
            try:
                return Karsilasma.projelerden(*prs), False
            except OSError as e:
                raise ValueError(C("Kod dosyası okunamadı:") + f"\n{e}") from e
        nolar = [c.currentData() for c in self.c_takim.values()]
        if not all(nolar):
            raise ValueError(C("Dört yer için de takım seçin. Takım yoksa Takımlar sayfasından ekleyin."))
        if len(set(nolar)) < 4:
            raise ValueError(C("Bir takım aynı maçta yalnız bir yerde oynayabilir."))
        return Karsilasma([T.oku(no).uye(taraf, al) for (al, taraf), no in zip(YERLER, nolar)]), True

    # ------------------------------------------------------------------ maç
    def basla(self):
        """Seçilen maçı baştan başlat (kodlar diskten okunur)."""
        if not self.ana.mac_oncesi():                          # Kod sayfasındaki kaydedilmemiş kod
            return
        try:
            K, takimli = self.karsilasma()
        except ValueError as e:
            QMessageBox.warning(self, C(self.KURULAMADI), hata(e))
            return
        self.oynat(K, takimli)

    def bastan(self):
        if self.K is not None:
            self.oynat(self.K, self.takimli, self.starts, self.deneme_no)

    def oynat(self, K, takimli=False, starts=None, deneme_no=None):
        from vexsim.robots.kayitli import surum
        self.calisiyor = False
        self._kos_kapat()
        self.izleyici = self.bak_t = self.sabit = None
        try:
            imza = [(u["robot"], surum(u["robot"]), u["on_yukleme"], u["ittifak"], u.get("gps"), u.get("sensorler")) for u in K.kadro], K.sure, K.awp, getattr(getattr(K, "pr", None), "veri", {}).get("yukleyiciler")
            if imza != self.imza:
                self.sonuc.setText(C(self.KURULUYOR))
                self.repaint()
                self.imza = None
                self.mac = K.mac(visual=True)
                self.saha.mac_ayarla(self.mac)
                self.imza = imza
            self.mac.duvar_serbest = getattr(K, "duvarsizlar", set)()
            self.mac.reset(starts or K.baslangiclar())
            uyari = yerlesim_kontrol(self.mac)
            self.mac.reset(starts or K.baslangiclar(), isci.cek(deneme_no, len(K.kadro)))
            self.kos = K.kosucu(self.mac)
        except CppError as e:
            u = K.kadro[e.robot or 0]
            self._kurulamadi(C("{ad}: kod derlenmiyor, maç başlamadı.", ad=self._uye_adi(u)) + f"\n{u['yol']}\n{hata(e)}")
            return
        except Exception as e:                                   # bozuk robot kaydı, bellek...
            self.imza = None
            self._kurulamadi(f"{type(e).__name__}: {e}")
            return
        self.K, self.takimli, self.kayitli, self.deneme_no, self.starts = K, takimli, False, deneme_no, starts
        self.izlemeye_basla([u["kaynak"] for u in K.kadro])
        self.saha.uyarilar = [f"{self._uye_adi(K.kadro[i])}: {hata(t)}" for i, t in uyari]
        self.olaylar.clear()
        self.n_olay = 0
        self._tabela_adlari()
        i = max(0, self.c_robot.currentIndex())
        self.c_robot.blockSignals(True)
        self.c_robot.clear()
        self.c_robot.addItems([self._uye_adi(u) for u in K.kadro])
        self.c_robot.setCurrentIndex(min(i, len(K.kadro) - 1))
        self.c_robot.blockSignals(False)
        self._robot_secildi()
        self.calisiyor, self.saat = True, None
        for b in (self.b_dur, self.b_bas, self.b_geri, self.b_ileri):
            b.setEnabled(True)
        self.b_dur.setText(C("Duraklat"))
        self.b_basla.setText(C(self.BASTAN))
        self._guncelle()
        self.saha.ciz()

    def _tabela_adlari(self):
        for al, k in ((RED, "kirmizi"), (BLUE, "mavi")):
            uy = [u for u in self.K.kadro if u["ittifak"] == k]
            alt = " + ".join(dict.fromkeys(u["takim"] if self.takimli else self.adlar.get(u["robot"], u["robot"]) for u in uy))
            yaz(self.skor.ad[al], f"{ittifak_adi(al)}<br><span style='font-size:13px; font-weight:400'>{alt}</span>")

    def _kurulamadi(self, ileti):
        self._kos_kapat()
        self.sonuc.setText(C(self.KURULAMADI))
        for b in (self.b_dur, self.b_bas, self.b_geri, self.b_ileri):
            b.setEnabled(False)
        QMessageBox.warning(self, C(self.KURULAMADI), ileti)

    def _uye_adi(self, u):
        t = ittifak_adi(RED if u["ittifak"] == "kirmizi" else BLUE)
        return f"{t} {C(u['taraf'])}, {self.adlar.get(u['robot'], u['robot'])}"

    def _serit_adi(self, i):
        u = self.K.kadro[i]
        ad = self.adlar.get(u["robot"], u["robot"])
        return f"{u['takim']} {ad}" if self.takimli else ad

    def _toggle_gruplari(self):
        return [(C("Toggle'lar"), ("bottom", "left", "top", "right"))]

    def _etiketler(self):
        """Sahada robotların üstüne yazılanlar: [(konum, yazı, renk)]."""
        if self.mac is None or self.K is None or len(self.K.kadro) != len(self.mac.robots):
            return []
        return [((*self.saha.poz(i)[0][:2], .50), self._serit_adi(i), self.ittifak_renk(i)) for i in range(len(self.mac.robots))]

    def _robot_adi(self, i):
        """Olaylarda robot: takımlıysa takım ve robot, değilse ittifak ve robot."""
        u = self.K.kadro[i]
        return self._serit_adi(i) if self.takimli else f"{ittifak_adi(self.mac.alliance[i])} {self.adlar.get(u['robot'], u['robot'])}"

    def _robot_secildi(self, *_):
        i = self.c_robot.currentIndex()
        if self.K is None or not 0 <= i < len(self.K.kadro):
            return
        u = self.K.kadro[i]
        self.ed.etiketle([])
        self.ed.set_marks()
        self.ed.dil_ayarla("py" if u["yol"].lower().endswith(".py") else "cpp")
        self.ed.setPlainText(u["kaynak"])
        if self.izleyici is not None:
            self._guncelle()

    def gorev_sec(self, i, no):
        self.c_robot.setCurrentIndex(i)
        self.sekme_ac("kod")
        super().gorev_sec(i, no)

    def oynatmayi_durdur(self):
        self.olaya_kadar = None
        self.calisiyor = False
        self.saat = None
        if self.kos is not None:
            self.b_dur.setText(C("Devam"))

    def oynatmayi_surdur(self):
        self.calisiyor, self.saat = True, None
        self.b_dur.setText(C("Duraklat"))

    def duraklat_devam(self):
        if self.kos is None:
            return
        if self.calisiyor or self.kos.over and self.bak_t is None:
            self.oynatmayi_durdur()
        else:
            self.sabit = None
            self.oynatmayi_surdur()
        self._guncelle()

    def _dongu(self):
        if not self.calisiyor or self.kos is None:
            return
        simdi = time.perf_counter()
        k = self.hiz.value() / 10
        if self.saat is None:
            self.saat = self.olcum = (simdi, self.mac.t)
            self.son_an = simdi
        bitti = False
        if self.bak_t is not None:                       # geri sarılmış: kayıttan oynat, sonuna gelince canlı sürer
            canli = self.kayittan_oynat((simdi - self.son_an) * k)
            self.son_an = simdi
            if canli:
                self.saat = None
                bitti = self.kos.over and self.mac.t >= self.mac.seconds + 1.0
        else:
            hedef = self.saat[1] + (simdi - self.saat[0]) * k
            while self.mac.t < hedef - 1e-9 and time.perf_counter() - simdi < .045:     # arayüz donmasın
                self.kos.tick()
                self.izleyici.adim()
                if self.olaya_kadar is not None and any(tur(x) != "soluk" for _, x in self.mac.events[self.olaya_kadar:]):
                    self.oynatmayi_durdur()
                    break
                if self.kos.over and self.mac.t >= self.mac.seconds + 1.0:
                    bitti = True
                    break
            if self.saat is not None and self.mac.t < hedef - .2 * k:    # yetişemiyor: açığı unut, takılıp hızlanma olmasın
                self.saat = (simdi, self.mac.t + .1 * k)
            if simdi - self.olcum[0] > 1.0:
                self.gercek = (self.mac.t - self.olcum[1]) / (simdi - self.olcum[0])
                self.olcum = (simdi, self.mac.t)
            if self.mac.result is not None:
                self._gecmise_yaz()
        if bitti:
            self.oynatmayi_durdur()
            self.kosu_bitti()
        if not self.calisiyor or simdi - getattr(self, "son_cizim", 0) > .07:
            self.son_cizim = simdi
            self.saha.ciz()
            self._guncelle()

    def _guncelle(self):
        if self.kos is None:
            return
        m = self.mac
        skor, satirlar, durumlar, n_olay = self.goruntu()
        r = skor["sonuc"]
        self._sonuc_yaz(skor, r)
        hz = getattr(self, "gercek", None)
        on = C("Deneme #{n}", n=self.deneme_no) + "   " if self.deneme_no is not None else ""
        self.saha.ust_yazi = on + (C("Kayıttan") if self.bak_t is not None else C("Canlı") + (f"  {sayi(hz, 1)}x" if hz else "") if self.calisiyor
                                   else C("Bitti") if r else C("Duraklatıldı"))
        self.olaylari_yaz(n_olay)
        self.akisi_ciz()
        i = self.c_robot.currentIndex()
        if self.b_sekme["kod"].isChecked() and i >= 0:
            t, p = self.goruntu_t(), self.kos.progs[i]
            G, no = self.etiket_gorevleri(i), self.etkin_gorev(i, t)
            secili = self.sabit is not None and self.sabit[0] == i
            self.ed.etiketle(G, no, goster=secili)
            self.ed.set_marks(None if secili else satirlar[i], None)
            g = next((g for g in (*self.gorevler[i], *G) if g.no == no), None)
            yaz(self.kod_durum, hata(p.error) if p is not None and p.error else f"{C('Görev')} {g.no}: {g.ad}, {g.satir_yazisi()}"
                if g is not None and g.tur not in ("suruyor", "son") else hata(durumlar[i] or ""))

    def _sonuc_yaz(self, skor, r):
        """Tabela ve Kadro sekmesindeki sonuç satırları. r: maç bittiyse sonuç."""
        m = self.mac
        self.skor.guncelle(skor)
        for al in (RED, BLUE):
            a, benim = skor["ittifak"][al], r["ittifak"][al] if r else None
            ihlal = m.ihlal.get(al) if a["ceza"] else None
            ceza = "; ".join(self._metin(x) for x in benim["ceza"]) if r else self._metin(f"çizgi ihlali: {ihlal[2]}") if ihlal else C("devrilme") if a["ceza"] else ""
            vals = (a["puan"], f"+{r['bonus'][al]}" if r else C("bitince"), (C("kazanıldı") if benim["awp"] else C("yok")) if r else C("bitince"),
                    sum(skor["toggles"][n] == al for n in TOGGLES), ceza or C("yok"))
            for s, x in enumerate(vals):
                yaz(self.hucre[(s, al)], str(x), f"color:{tema.HATA if s == 4 and ceza else tema.YAZI}")
        yaz(self.sonuc, kazanan_yazisi(r) if r else C("Skor"), f"color:{ittifak_rengi(r['kazanan']) if r else tema.BASLIK}")

    def _metin(self, x):
        from uygulama.adlar import okunur
        return okunur(x, self._robot_adi, self.adlar)

    def _gecmise_yaz(self):
        """Biten takım maçını dört takımın geçmişine bir kez yaz."""
        if self.kayitli or not self.takimli or self.deneme_no is not None:
            return
        self.kayitli = True
        try:
            T.mac_ekle(mac_kayitlari(self.K.kadro, self.mac.result))
        except (ValueError, OSError) as e:
            self.olaylar.yaz(C("Maç geçmişe yazılamadı:") + f" {hata(e)}", "kotu")

    # ------------------------------------------------------------------ sapmalı denemeler
    def _test_dugmesi(self):
        self.test_dur() if self.isler else self.test_baslat(100)

    def test_baslat(self, n=100):
        if self.isler:
            return self.test_dur()
        if self.ana.mesgul():
            QMessageBox.information(self, C("Meşgul"), C("Kod sayfasında bir arka plan işi sürüyor."))
            return
        if not self.ana.mac_oncesi():
            return
        try:
            K, takimli = self.karsilasma()
        except ValueError as e:
            QMessageBox.warning(self, C(self.KURULAMADI), hata(e))
            return
        self.test_K, self.test_takimli, self.t_test = K, takimli, time.time()
        fn, veri = self._deneme_isi(K)
        tohum = list(range(n + 1))                      # 0 = hatasız başlangıç
        self.isler = [self.ana._havuz().submit(fn, *veri, tohum[i:i + 3]) for i in range(0, n + 1, 3)]
        self.cubuk.setRange(0, len(self.isler))
        self.cubuk.setValue(0)
        self.cubuk.setFormat(C("{n} deneme", n=n) + ": %p%")
        self.cubuk.show()
        self.b_test.setText(C("Denemeyi durdur"))
        QTimer.singleShot(300, self._test_izle)

    @staticmethod
    def _deneme_isi(K):
        """Arka planda çağrılacak işlev ve tohumlardan önceki değişkenleri."""
        return isci.mac_deneme, (json.loads(json.dumps(K.kadro)), K.sure, K.awp)

    def test_dur(self):
        """Başlamamış denemeleri iptal et; bitenlerle sonuç gösterilir."""
        for f in self.isler:
            f.cancel()

    def _test_izle(self):
        if not self.isler:
            return
        biten = [f for f in self.isler if f.done()]
        self.cubuk.setValue(len(biten))
        if len(biten) < len(self.isler):
            QTimer.singleShot(300, self._test_izle)
            return
        isler, self.isler = self.isler, []
        self.cubuk.hide()
        self.b_test.setText(C("100 deneme"))
        try:
            sonuc = sorted((x for f in isler if not f.cancelled() for x in f.result()), key=lambda x: x[0])
        except Exception as e:
            self.ana.havuz_sifirla()
            QMessageBox.critical(self, C("Denemeler başarısız"), f"{type(e).__name__}: {e}")
            return
        if any(t for t, *_ in sonuc):
            self._sonuclari_yaz(sonuc, time.time() - self.t_test)

    def _sonuclari_yaz(self, sonuc, sure):
        self.sonuclar = sonuc
        rs = [r for t, _, r in sonuc if t]
        n, say = len(rs), Counter(r["kazanan"] for r in rs)

        def yz(x):
            return f"{100 * x / n:.0f}%" if C("evet") == "yes" else f"%{100 * x / n:.0f}"
        satir = "".join(f"<tr><td style='color:{ittifak_rengi(al)}'><b>{ittifak_adi(al)}</b></td><td>&nbsp;&nbsp;{yz(say[al])}</td>"
                        f"<td>&nbsp;&nbsp;{yz(sum(r['ittifak'][al]['awp'] for r in rs))}</td>"
                        f"<td>&nbsp;&nbsp;{sayi(sum(r['ittifak'][al]['puan'] for r in rs) / n, 1)}</td></tr>" for al in (RED, BLUE))
        bas = "".join(f"<td style='color:{tema.SOLUK}'>&nbsp;&nbsp;{t}</td>" for t in ("", C("Kazandı"), "AWP", C("Ortalama puan")))
        self.test_ozet.setText(f"<table cellpadding='3'><tr>{bas}</tr>{satir}</table>"
                               + C("Berabere {a}, iki taraf da ihlalli {b}.", a=yz(say[NEUTRAL]), b=yz(say[None])) + " "
                               + C("{n} deneme, {s} saniye sürdü.", n=n, s=f"{sure:.0f}") + "<br>"
                               + C("Bir denemeyi izlemek için satırına çift tıklayın."))
        tb = self.test_tablo
        tb.show()
        tb.setRowCount(len(sonuc))
        for s, (t, _, r) in enumerate(sonuc):
            kz = C("ihlal (yok)") if r["kazanan"] is None else C("berabere") if r["kazanan"] == NEUTRAL else ittifak_adi(r["kazanan"])
            a = " + ".join(ittifak_adi(al) for al in (RED, BLUE) if r["ittifak"][al]["awp"]) or "-"
            neden = r.get("hata", []) + [f"{ittifak_adi(al)}: {c}" for al in (RED, BLUE) for c in r["ittifak"][al]["ceza"]]
            for k, d in enumerate((C("hatasız") if t == 0 else f"#{t}", kz + ("  !" if neden else ""), f"{r['ittifak'][RED]['puan']} - {r['ittifak'][BLUE]['puan']}", a)):
                it = QTableWidgetItem(str(d))
                if k == 1 and r["kazanan"] in (RED, BLUE):
                    it.setForeground(QColor(ittifak_rengi(r["kazanan"])))
                it.setToolTip("\n".join(self._metin(x) if self.K else x for x in neden))
                tb.setItem(s, k, it)

    def denemeyi_izle(self, s):
        t, starts, _ = self.sonuclar[s]
        self.oynat(self.test_K, self.test_takimli, [tuple(x) for x in starts], t)

    # ------------------------------------------------------------------ kapanış
    def _kos_kapat(self):
        if self.kos is not None:
            self.kos.kapat()
            self.kos = None

    def kapat(self):
        self.calisiyor = False
        self.zam.stop()
        self.test_dur()
        self.isler = []
        self._kos_kapat()
        self.saha.kapat()


def mac_kayitlari(kadro, r):
    """Maç sonucundan takım geçmişi satırları: {takım no: kayıt}."""
    al = lambda u: RED if u["ittifak"] == "kirmizi" else BLUE
    out = {}
    for u in kadro:
        a = al(u)
        out[u["takim"]] = dict(
            tarih=time.strftime("%Y-%m-%d %H:%M"), renk={RED: "kırmızı", BLUE: "mavi"}[a], taraf=u["taraf"],
            ortak=next((x["takim"] for x in kadro if al(x) == a and x is not u), ""), rakipler=[x["takim"] for x in kadro if al(x) != a],
            puan=r["ittifak"][a]["puan"], rakip_puan=r["ittifak"][-a]["puan"], bonus=r["bonus"][a], awp=r["ittifak"][a]["awp"],
            sonuc="bonus yok" if r["kazanan"] is None else "berabere" if r["kazanan"] == NEUTRAL else "kazandı" if r["kazanan"] == a else "kaybetti")
    return out
