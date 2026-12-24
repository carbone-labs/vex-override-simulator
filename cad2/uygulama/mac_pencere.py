"""2'ye 2 maç penceresi: iki proje ya da dört takım seç, otonomu canlı izle, sapmalı denemelerle kazanma yüzdesini gör."""
import json
import math
import os
import time
from collections import Counter

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QListWidget,
                               QMessageBox, QProgressBar, QPushButton, QSlider, QSplitter, QTabWidget, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget)

from uygulama import isci, tema
from uygulama.saha import SahaView
from vexsim import takim as T
from vexsim.game import BLUE, NEUTRAL, RED, TOGGLES
from vexsim.proje import Karsilasma, Proje, yerlesim_kontrol
from vexsim.vexcode.interp import CppError

RENK = {RED: "#ff7b7b", BLUE: "#6fa8ff"}
AD = {RED: "Kırmızı", BLUE: "Mavi"}
YERLER = (("kirmizi", "sağ"), ("kirmizi", "sol"), ("mavi", "sağ"), ("mavi", "sol"))
KAMERALAR = {"Genel": (4.9, 0.0, -55.0), "Üstten": (5.0, 0.0, -89.0), "Kırmızı taraf": (4.4, 45.0, -38.0), "Mavi taraf": (4.4, 225.0, -38.0)}
SATIRLAR = ("Puan", "Otonom bonusu", "AWP", "Yarım / goal", "Toggle", "Ceza")


def projeler():
    """[(ad, klasör)]: kullanıcının projeleri, sonra örnekler."""
    out = []
    for ust, ek in (("projeler", ""), ("otonom", " (örnek)")):
        kok = os.path.join(T.KOK, ust)
        for d in sorted(os.listdir(kok)) if os.path.isdir(kok) else ():
            k = os.path.join(kok, d)
            try:
                out.append((Proje.ac(k).ad + f"  [{d}]{ek}", k))
            except (OSError, ValueError, KeyError):
                continue
    return out


def kazanan_yazisi(r):
    if r["kazanan"] is None:
        return "İki ittifak da ihlal yaptı: bonus yok"
    if r["kazanan"] == NEUTRAL:
        return "Berabere: bonus 6 + 6"
    return f"{AD[r['kazanan']].upper()} ittifak kazandı: bonus 12"


class MacPenceresi(QDialog):
    def __init__(self, ana, robotlar, adlar):
        super().__init__(ana)
        self.ana, self.robotlar, self.adlar = ana, robotlar, adlar
        self.K = self.mac = self.kos = None
        self.imza = None                    # kurulu modelin robotları; aynıysa yeniden kurulmaz
        self.calisiyor = self.takimli = self.kayitli = False
        self.deneme_no = None               # izlenen sapmalı deneme (geçmişe yazılmaz)
        self.saat = None
        self.n_olay = 0
        self.isler = []
        self.setWindowTitle("2'ye 2 maç")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1380, 820)
        self._kur()
        self.secenekleri_doldur()
        self.zam = QTimer(self, interval=15, timeout=self._dongu)
        self.zam.start()

    # ------------------------------------------------------------------ arayüz
    def _kur(self):
        v = QVBoxLayout(self)
        self.sekme = QTabWidget()
        self.sekme.setMaximumHeight(118)
        w = QWidget()
        g = QGridLayout(w)
        self.c_proje = {}
        for s, (al, t) in enumerate((("kirmizi", "Kırmızı ittifak"), ("mavi", "Mavi ittifak"))):
            c = self.c_proje[al] = QComboBox()
            b = QPushButton("Klasör seç...")
            b.clicked.connect(lambda _, al=al: self._klasor_sec(al))
            for k, x in enumerate((self._renkli(t, RED if s == 0 else BLUE), c, b)):
                g.addWidget(x, s, k)
        g.setColumnStretch(1, 1)
        self.sekme.addTab(w, "Projeyle")
        w = QWidget()
        g = QGridLayout(w)
        self.c_takim = {}
        for n, (al, taraf) in enumerate(YERLER):
            c = self.c_takim[(al, taraf)] = QComboBox()
            x = QLabel(taraf)
            if n % 2 == 0:
                g.addWidget(self._renkli("Kırmızı ittifak" if n == 0 else "Mavi ittifak", RED if n == 0 else BLUE), n // 2, 0)
            g.addWidget(x, n // 2, 1 + 2 * (n % 2))
            g.addWidget(c, n // 2, 2 + 2 * (n % 2))
        g.setColumnStretch(2, 1)
        g.setColumnStretch(4, 1)
        b = QPushButton("Takımlar...")
        b.clicked.connect(self.takimlar)
        g.addWidget(b, 0, 5, 2, 1)
        self.sekme.addTab(w, "Takımla")
        v.addWidget(self.sekme)

        h = QHBoxLayout()
        self.b_basla = QPushButton("▶ Maçı başlat")
        self.b_basla.clicked.connect(self.basla)
        self.b_dur = QPushButton("❚❚ Duraklat")
        self.b_dur.clicked.connect(self.duraklat_devam)
        self.b_dur.setEnabled(False)
        h.addWidget(self.b_basla)
        h.addWidget(self.b_dur)
        h.addWidget(QLabel("Hız"))
        self.hiz = QSlider(Qt.Horizontal)
        self.hiz.setRange(1, 40)
        self.hiz.setValue(10)
        self.hiz.setFixedWidth(120)
        self.hiz_yazi = QLabel("1.0x")
        self.hiz.valueChanged.connect(self._hiz)
        h.addWidget(self.hiz)
        h.addWidget(self.hiz_yazi)
        self.kamera = QComboBox()
        self.kamera.addItems(list(KAMERALAR))
        self.kamera.activated.connect(self._kamera)
        h.addWidget(QLabel("Kamera"))
        h.addWidget(self.kamera)
        h.addStretch()
        self.cubuk = QProgressBar()
        self.cubuk.setMaximumWidth(220)
        self.cubuk.hide()
        h.addWidget(self.cubuk)
        self.b_test = QPushButton("100 deneme")
        self.b_test.setToolTip("Dört robota da başlangıç hatası (±1 cm, ±1°) verip maçı 100 kez oynatır, kazanma yüzdesini verir")
        self.b_test.clicked.connect(self._test_dugmesi)
        h.addWidget(self.b_test)
        v.addLayout(h)

        orta = QSplitter(Qt.Horizontal)
        self.saha = SahaView()
        self.saha.etiketler = self._etiketler
        orta.addWidget(self.saha)
        sag = QWidget()
        s = QVBoxLayout(sag)
        s.setContentsMargins(4, 0, 0, 0)
        self.sonuc = QLabel("Rakipleri seçip maçı başlatın.")
        self.sonuc.setWordWrap(True)
        self.sonuc.setFont(QFont("Segoe UI", 12, QFont.Bold))
        s.addWidget(self.sonuc)
        self.skor = QTableWidget(len(SATIRLAR), 2)
        self.skor.setHorizontalHeaderLabels(["Kırmızı", "Mavi"])
        self.skor.setVerticalHeaderLabels(SATIRLAR)
        self.skor.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.skor.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.skor.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.skor.setSelectionMode(QAbstractItemView.NoSelection)
        self.skor.setWordWrap(True)
        for a in range(len(SATIRLAR)):
            for b_, al in enumerate((RED, BLUE)):
                it = QTableWidgetItem("-")
                it.setTextAlignment(Qt.AlignCenter)
                it.setForeground(QColor(RENK[al]))
                if a == 0:
                    it.setFont(QFont("Segoe UI", 18, QFont.Bold))
                self.skor.setItem(a, b_, it)
        s.addWidget(self.skor, 3)
        self.olaylar = QListWidget()
        self.olaylar.setFont(QFont("Consolas", 9))
        s.addWidget(self.olaylar, 2)
        orta.addWidget(sag)
        orta.setStretchFactor(0, 68)
        orta.setStretchFactor(1, 32)
        orta.setSizes([930, 440])
        v.addWidget(orta, 1)
        self._kamera()

    @staticmethod
    def _renkli(t, al):
        x = QLabel(t)
        x.setStyleSheet(f"color:{RENK[al]}; font-weight:bold")
        return x

    def _hiz(self):
        self.hiz_yazi.setText(f"{self.hiz.value() / 10:.1f}x")
        self.saat = None

    def _kamera(self, *_):
        c = self.saha.cam
        c.lookat[:] = (0, 0, 0)
        c.distance, c.azimuth, c.elevation = KAMERALAR[self.kamera.currentText()]
        self.saha.ciz()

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
            c.addItem("(takım seçin)", None)
            for t in ts:
                var = bool(t.otonomlar.get(yer[1]))
                c.addItem(f"{t.no}  {t.ad}" + ("" if var else f"  ({yer[1]} otonomu yok)"), t.no)
                if not var:
                    c.setItemData(c.count() - 1, QColor(tema.SOLUK), Qt.ForegroundRole)
            c.setCurrentIndex(max(0, c.findData(eski)) if eski else 0)

    def _klasor_sec(self, al):
        d = QFileDialog.getExistingDirectory(self, "Proje klasörü (içinde proje.json olan)", T.KOK)
        if not d:
            return
        try:
            ad = Proje.ac(d).ad
        except (OSError, ValueError, KeyError) as e:
            QMessageBox.warning(self, "Proje değil", f"Bu klasördeki proje açılamadı:\n{e}")
            return
        c = self.c_proje[al]
        i = c.findData(d)
        if i < 0:
            c.addItem(f"{ad}  [{os.path.basename(d)}]", d)
            i = c.count() - 1
        c.setCurrentIndex(i)

    def takimlar(self):
        from uygulama.takim_pencere import TakimPenceresi
        w = TakimPenceresi(self, self.robotlar, self.adlar)
        w.degisti.connect(self.secenekleri_doldur)
        w.exec()

    def karsilasma(self):
        """Seçimlerden Karsilasma; eksik ya da hatalı seçimde Türkçe ValueError."""
        if self.sekme.currentIndex() == 0:
            prs = []
            for al, c in self.c_proje.items():
                if not c.currentData():
                    raise ValueError("Önce iki ittifak için de proje seçin.")
                try:
                    prs.append(Proje.ac(c.currentData()))
                except (OSError, ValueError, KeyError) as e:
                    raise ValueError(f"Proje açılamadı: {c.currentText()}\n{e}") from e
            try:
                return Karsilasma.projelerden(*prs), False
            except OSError as e:
                raise ValueError(f"Kod dosyası okunamadı:\n{e}") from e
        nolar = [c.currentData() for c in self.c_takim.values()]
        if not all(nolar):
            raise ValueError("Dört yer için de takım seçin. Takım yoksa Takımlar... düğmesiyle ekleyin.")
        if len(set(nolar)) < 4:
            raise ValueError("Bir takım aynı maçta yalnız bir yerde oynayabilir.")
        return Karsilasma([T.oku(no).uye(taraf, al) for (al, taraf), no in zip(YERLER, nolar)]), True

    # ------------------------------------------------------------------ maç
    def basla(self):
        """Seçilen maçı baştan başlat (kodlar diskten okunur)."""
        if self.ana is not None and not self.ana.mac_oncesi():          # ana penceredeki kaydedilmemiş kod
            return
        try:
            K, takimli = self.karsilasma()
        except ValueError as e:
            QMessageBox.warning(self, "Maç kurulamadı", str(e))
            return
        self.oynat(K, takimli)

    def oynat(self, K, takimli=False, starts=None, deneme_no=None):
        from vexsim.robots.kayitli import surum
        self.calisiyor = False
        self._kos_kapat()
        try:
            imza = [(u["robot"], surum(u["robot"]), u["on_yukleme"], u["ittifak"]) for u in K.kadro], K.sure, K.awp
            if imza != self.imza:
                self.sonuc.setText("Saha ve dört robot kuruluyor...")
                self.repaint()
                self.imza = None
                self.mac = K.mac(visual=True)
                self.saha.mac_ayarla(self.mac)
                self.imza = imza
            self.mac.reset(starts or K.baslangiclar())
            uyari = yerlesim_kontrol(self.mac)
            self.mac.reset(starts or K.baslangiclar())
            self.kos = K.kosucu(self.mac)
        except CppError as e:
            u = K.kadro[e.robot or 0]
            self._kurulamadi(f"{self._uye_adi(u)}: kod derlenmiyor, maç başlamadı.\n{u['yol']}\n{e}")
            return
        except Exception as e:                                   # bozuk robot kaydı, bellek...
            self.imza = None
            self._kurulamadi(f"{type(e).__name__}: {e}")
            return
        self.K, self.takimli, self.kayitli, self.deneme_no = K, takimli, False, deneme_no
        self.saha.uyarilar = [f"{self._uye_adi(K.kadro[i])}: {t}" for i, t in uyari]
        self.olaylar.clear()
        self.n_olay = 0
        self.sonuc.setStyleSheet("")
        self.calisiyor, self.saat = True, None
        self.b_dur.setEnabled(True)
        self.b_dur.setText("❚❚ Duraklat")
        self.b_basla.setText("⟲ Baştan başlat")
        self._guncelle()
        self.saha.ciz()

    def _kurulamadi(self, ileti):
        self._kos_kapat()
        self.sonuc.setText("Maç kurulamadı.")
        self.b_dur.setEnabled(False)
        QMessageBox.warning(self, "Maç kurulamadı", ileti)

    def _uye_adi(self, u):
        return f"{'Kırmızı' if u['ittifak'] == 'kirmizi' else 'Mavi'} {u['taraf']} ({self.adlar.get(u['robot'], u['robot'])})"

    def _etiketler(self):
        """Sahada robotların üstüne yazılanlar: [(konum, yazı, renk)]."""
        if self.mac is None or self.K is None or len(self.K.kadro) != len(self.mac.robots):
            return []
        out = []
        for r, u in zip(self.mac.robots, self.K.kadro):
            p = r.pose()[0]
            ad = (u["takim"] + " " if self.takimli else "") + self.adlar.get(u["robot"], u["robot"])
            out.append(((p[0], p[1], .50), ad, RENK[RED if u["ittifak"] == "kirmizi" else BLUE]))
        return out

    def duraklat_devam(self):
        if self.kos is None:
            return
        if self.kos.over:
            self.calisiyor = False
        else:
            self.calisiyor = not self.calisiyor
        self.saat = None
        self.b_dur.setText("❚❚ Duraklat" if self.calisiyor else "▶ Devam")

    def _dongu(self):
        if not self.calisiyor or self.kos is None:
            return
        simdi = time.perf_counter()
        k = self.hiz.value() / 10
        if self.saat is None:
            self.saat = self.olcum = (simdi, self.mac.t)
        hedef = self.saat[1] + (simdi - self.saat[0]) * k
        bitti = False
        while self.mac.t < hedef - 1e-9 and time.perf_counter() - simdi < .045:     # arayüz donmasın
            self.kos.tick()
            if self.kos.over and self.mac.t >= self.mac.seconds + 1.0:
                bitti = True
                break
        if self.mac.t < hedef - .2 * k:                  # yetişemiyor: açığı unut, takılıp hızlanma olmasın
            self.saat = (simdi, self.mac.t + .1 * k)
        if simdi - self.olcum[0] > 1.0:
            self.gercek = (self.mac.t - self.olcum[1]) / (simdi - self.olcum[0])
            self.olcum = (simdi, self.mac.t)
        if self.mac.result is not None:
            self._gecmise_yaz()
        if bitti:
            self.calisiyor = False
            self.b_dur.setEnabled(False)
        if bitti or simdi - getattr(self, "son_cizim", 0) > .07:
            self.son_cizim = simdi
            self.saha.ciz()
            self._guncelle()

    def _guncelle(self):
        m = self.mac
        r = m.result
        for s, al in enumerate((RED, BLUE)):
            h, g = m.awp_counts(al)
            benim = r["ittifak"][al] if r else None
            tg = [n for n in TOGGLES if m.toggles[n] == al]
            ceza = m.ihlal.get(al)
            vals = (m.points(al), r["bonus"][al] if r else "-", ("KAZANDI" if benim["awp"] else "yok") if r else "-",
                    f"{h}/{m.cfg.awp_halves}, {g}/{m.cfg.awp_goals}", str(len(tg)),
                    "; ".join(benim["ceza"]) or "yok" if r else (f"çizgi ihlali: {ceza[2]}" if ceza else "yok"))
            for a, x in enumerate(vals):
                it = self.skor.item(a, s)
                if it.text() != str(x):
                    it.setText(str(x))
        if r:
            self.sonuc.setText(kazanan_yazisi(r))
            self.sonuc.setStyleSheet(f"color:{RENK.get(r['kazanan'], tema.YAZI)}")
        else:
            self.sonuc.setText("Otonom sürüyor" if self.calisiyor else "Duraklatıldı")
        hz = getattr(self, "gercek", None)
        on = f"Deneme #{self.deneme_no}   " if self.deneme_no is not None else ""
        self.saha.ust_yazi = on + f"t = {min(m.t, m.seconds):5.2f} / {m.seconds:.0f} s   " + (
            "BİTTİ" if r else f"CANLI (gerçek hız {hz:.1f}x)" if self.calisiyor and hz else "CANLI" if self.calisiyor else "DURAKLATILDI")
        while self.n_olay < len(m.events):
            t, x = m.events[self.n_olay]
            self.n_olay += 1
            self.olaylar.addItem(f"{t:6.2f} s  {self._isimle(x)}")
            if any(k in x for k in ("HATA", "İHLAL", "DEVRİLDİ", "CEZA")):
                self.olaylar.item(self.olaylar.count() - 1).setForeground(QColor(tema.HATA))
            self.olaylar.scrollToBottom()

    def _isimle(self, x):
        """Olay satırındaki r0..r3 yerine ittifak + taraf."""
        if x[:1] == "r" and x[1:2].isdigit() and int(x[1]) < len(self.K.kadro):
            u = self.K.kadro[int(x[1])]
            return f"{'KIRMIZI' if u['ittifak'] == 'kirmizi' else 'MAVİ'} {u['taraf']}{x[2:]}"
        return x

    def _gecmise_yaz(self):
        """Biten takım maçını dört takımın geçmişine bir kez yaz."""
        if self.kayitli or not self.takimli or self.deneme_no is not None:
            return
        self.kayitli = True
        try:
            T.mac_ekle(mac_kayitlari(self.K.kadro, self.mac.result))
        except (ValueError, OSError) as e:
            self.olaylar.addItem(f"Maç geçmişe yazılamadı: {e}")
            self.olaylar.item(self.olaylar.count() - 1).setForeground(QColor(tema.HATA))

    # ------------------------------------------------------------------ sapmalı denemeler
    def _test_dugmesi(self):
        self.test_dur() if self.isler else self.test_baslat(100)

    def test_baslat(self, n=100):
        if self.isler:
            return self.test_dur()
        if self.ana.mesgul():
            QMessageBox.information(self, "Meşgul", "Ana pencerede bir arka plan işi sürüyor.")
            return
        if not self.ana.mac_oncesi():
            return
        try:
            K, takimli = self.karsilasma()
        except ValueError as e:
            QMessageBox.warning(self, "Maç kurulamadı", str(e))
            return
        self.test_K, self.test_takimli, self.t_test = K, takimli, time.time()
        veri = (json.loads(json.dumps(K.kadro)), K.sure, K.awp)
        tohum = list(range(n + 1))                      # 0 = hatasız başlangıç
        self.isler = [self.ana._havuz().submit(isci.mac_deneme, *veri, tohum[i:i + 3]) for i in range(0, n + 1, 3)]
        self.cubuk.setRange(0, len(self.isler))
        self.cubuk.setValue(0)
        self.cubuk.setFormat(f"{n} deneme: %p%")
        self.cubuk.show()
        self.b_test.setText("Denemeyi durdur")
        QTimer.singleShot(300, self._test_izle)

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
        self.b_test.setText("100 deneme")
        try:
            sonuc = sorted((x for f in isler if not f.cancelled() for x in f.result()), key=lambda x: x[0])
        except Exception as e:
            self.ana.havuz_sifirla()
            QMessageBox.critical(self, "Denemeler başarısız", f"{type(e).__name__}: {e}")
            return
        if any(t for t, *_ in sonuc):
            self._sonuclar = MacSonuclari(self, sonuc, self.test_K, self.test_takimli, time.time() - self.t_test)
            self._sonuclar.show()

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

    def done(self, r):
        self.kapat()
        super().done(r)

    def closeEvent(self, e):
        self.kapat()
        super().closeEvent(e)


def mac_kayitlari(kadro, r):
    """Maç sonucundan takım geçmişi satırları: {takım no: kayıt}."""
    al = lambda u: RED if u["ittifak"] == "kirmizi" else BLUE
    out = {}
    for u in kadro:
        a = al(u)
        out[u["takim"]] = dict(
            tarih=time.strftime("%Y-%m-%d %H:%M"), renk=AD[a].lower(), taraf=u["taraf"],
            ortak=next((x["takim"] for x in kadro if al(x) == a and x is not u), ""), rakipler=[x["takim"] for x in kadro if al(x) != a],
            puan=r["ittifak"][a]["puan"], rakip_puan=r["ittifak"][-a]["puan"], bonus=r["bonus"][a], awp=r["ittifak"][a]["awp"],
            sonuc="bonus yok" if r["kazanan"] is None else "berabere" if r["kazanan"] == NEUTRAL else "kazandı" if r["kazanan"] == a else "kaybetti")
    return out


class MacSonuclari(QDialog):
    """Sapmalı denemelerin özeti; satıra çift tıklayınca o deneme maç penceresinde izlenir."""

    def __init__(self, pencere, sonuc, K, takimli, sure):
        super().__init__(pencere)
        self.pencere, self.sonuc, self.K, self.takimli = pencere, sonuc, K, takimli
        rs = [r for t, _, r in sonuc if t]
        n = len(rs)
        say = Counter(r["kazanan"] for r in rs)
        yz = lambda x: f"%{100 * x / n:.0f}"
        self.setWindowTitle(f"Maç denemeleri ({n})")
        self.resize(940, 600)
        v = QVBoxLayout(self)
        ort = {al: sum(r["ittifak"][al]["puan"] for r in rs) / n for al in (RED, BLUE)}
        awp = {al: sum(r["ittifak"][al]["awp"] for r in rs) for al in (RED, BLUE)}
        satir = "".join(f"<tr><td style='color:{RENK[al]}'><b>{AD[al]}</b></td><td>&nbsp;&nbsp;otonomu kazandı {yz(say[al])}</td>"
                        f"<td>&nbsp;&nbsp;AWP {yz(awp[al])}</td><td>&nbsp;&nbsp;ortalama {ort[al]:.1f} puan</td></tr>" for al in (RED, BLUE))
        x = QLabel(f"<table>{satir}</table>Berabere {yz(say[NEUTRAL])}, iki taraf da ihlalli {yz(say[None])}. {n} deneme, "
                   f"başlangıç hatası ±{isci.JITTER[0] * 100:.0f} cm, ±{math.degrees(isci.JITTER[1]):.0f}°, {sure:.0f} s sürdü.<br>"
                   "Bir denemeyi izlemek için satırına çift tıklayın.")
        x.setTextFormat(Qt.RichText)
        v.addWidget(x)
        tb = self.tablo = QTableWidget(len(sonuc), 6)
        tb.setHorizontalHeaderLabels(["Deneme", "Kazanan", "Kırmızı", "Mavi", "AWP", "Ceza / hata"])
        tb.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        tb.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tb.setSelectionBehavior(QAbstractItemView.SelectRows)
        for s, (t, _, r) in enumerate(sonuc):
            kz = "ihlal (yok)" if r["kazanan"] is None else "berabere" if r["kazanan"] == NEUTRAL else AD[r["kazanan"]]
            a = " + ".join(AD[al] for al in (RED, BLUE) if r["ittifak"][al]["awp"]) or "-"
            hata = r.get("hata", []) + [f"{AD[al]}: {c}" for al in (RED, BLUE) for c in r["ittifak"][al]["ceza"]]
            for k, d in enumerate(("hatasız" if t == 0 else f"#{t}", kz, r["ittifak"][RED]["puan"], r["ittifak"][BLUE]["puan"], a, "; ".join(hata))):
                it = QTableWidgetItem(str(d))
                if k == 1 and r["kazanan"] in RENK:
                    it.setForeground(QColor(RENK[r["kazanan"]]))
                tb.setItem(s, k, it)
        tb.cellDoubleClicked.connect(lambda s, _: self.izle(s))
        v.addWidget(tb, 1)

    def izle(self, s):
        t, starts, _ = self.sonuc[s]
        self.pencere.oynat(self.K, self.takimli, [tuple(x) for x in starts], t)
        self.pencere.raise_()
