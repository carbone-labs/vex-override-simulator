"""Gerçek maçlar sayfası: kayıtlı takımların ve izlenen etkinliklerin VEX Events'teki sonuçları. Veri ve anahtar: vexsim/gercek.py."""
import concurrent.futures as cf
import json
import os

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QPushButton, QStackedWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from uygulama import anlatim, gercek_ciz, jenerik, tema
from uygulama.dil import C, hata, sayi
from uygulama.mac_pencere import tablo
from uygulama.sayfalar import dugme, kaydirma, sol_panel, yazi
from vexsim import gercek as R
from vexsim import takim as T

JETON_SAYFASI = "https://events.vex.com/api/v2/tokens"
TUR = Qt.UserRole
YARISMALAR = ("yarismalar", "liste")


def _servis_dene(anahtar, adres):
    R.Servis(anahtar, adres).sezon()
    return True


class AnahtarDialog(QDialog):
    """Anahtarı al, serviste dene, çalışırsa sakla."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(C("VEX Events anahtarı"))
        self.havuz, self.is_ = cf.ThreadPoolExecutor(1), None
        v = QVBoxLayout(self)
        x = QLabel(C("Anahtarı VEX Events'teki Erişim Jetonları sayfasından kopyalayıp yapıştırın. Yalnız bu bilgisayarda, şifreli saklanır ve yalnız VEX Events'e gönderilir."))
        x.setWordWrap(True)
        v.addWidget(x)
        self.e = QLineEdit()
        self.e.setEchoMode(QLineEdit.Password)
        self.e.setMaxLength(9000)
        self.e.setPlaceholderText(C("Anahtarı buraya yapıştırın"))
        self.e.textChanged.connect(lambda: self.b.setEnabled(bool(self.e.text().strip()) and self.is_ is None))
        v.addWidget(self.e)
        self.durum = QLabel(C("Kayıtlı bir anahtar var. Yenisi onun yerine geçer.") if R.anahtar_var() else "")
        self.durum.setWordWrap(True)
        self.durum.setMinimumHeight(40)
        self.durum.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(self.durum)
        h = QHBoxLayout()
        h.addWidget(dugme(C("Erişim Jetonları sayfasını aç"), lambda: QDesktopServices.openUrl(QUrl(JETON_SAYFASI))))
        self.b_sil = dugme(C("Anahtarı sil"), self._sil)
        self.b_sil.setVisible(R.anahtar_var())
        h.addWidget(self.b_sil)
        h.addStretch()
        self.b = dugme(C("Dene ve kaydet"), self._dene, True)
        self.b.setEnabled(False)
        h.addWidget(self.b)
        h.addWidget(dugme(C("Vazgeç"), self.reject))
        v.addLayout(h)
        self.setMinimumWidth(620)
        self.zam = QTimer(self)
        self.zam.timeout.connect(self._yokla)

    def _kotu(self, t):
        self.durum.setText(t)
        self.durum.setStyleSheet(f"color:{tema.HATA}")

    def _dene(self):
        try:
            self.anahtar = R.anahtar_temizle(self.e.text())
        except ValueError as e:
            self._kotu(hata(e))
            return
        self.is_ = self.havuz.submit(_servis_dene, self.anahtar, R.ADRES)
        self.b.setEnabled(False)
        self.durum.setText(C("Anahtar deneniyor..."))
        self.durum.setStyleSheet(f"color:{tema.SOLUK}")
        self.zam.start(100)

    def _yokla(self):
        if self.is_ is None or not self.is_.done():
            return
        f, self.is_ = self.is_, None
        self.zam.stop()
        self.b.setEnabled(True)
        try:
            f.result()
            R.anahtar_kaydet(self.anahtar)
        except Exception as e:
            self._kotu(hata(e))
            return
        self.accept()

    def _sil(self):
        if QMessageBox.question(self, C("Anahtarı sil"), C("Anahtar bu bilgisayardan silinsin mi? İndirilen maçlar kalır.")) == QMessageBox.Yes:
            R.anahtar_sil()
            self.accept()

    def done(self, r):
        self.zam.stop()
        self.e.clear()
        self.havuz.shutdown(wait=False, cancel_futures=True)
        super().done(r)


def yerel(x, bicim="%d.%m %H:%M"):
    d = R.tarih(x)
    return d.astimezone().strftime(bicim) if d else "-"


def gun(x):
    """Etkinlik günü: servisin yazdığı tarih, saat dilimine göre kaydırılmadan."""
    d = R.tarih(x)
    return d.strftime("%d.%m.%Y") if d else "-"


def _hucre(t, k, s, x, renk=None, kalin=False):
    it = QTableWidgetItem("-" if x is None else str(x))
    if renk:
        it.setForeground(QColor(renk))
    if kalin:
        f = it.font()
        f.setBold(True)
        it.setFont(f)
    t.setItem(s, k, it)
    return it


class GercekMaclar(QWidget):
    def __init__(self, ana):
        super().__init__(ana)
        self.ana, self.sec = ana, None                          # sec: ("takim", no) | ("etkinlik", kod)
        self.havuz, self.is_, self.istek = cf.ThreadPoolExecutor(1), None, None
        self.servis, self.hatalar, self.bekle = None, {}, 0     # bekle: servis "çok sık" derse o süre dolana kadar istek yok (sn)
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(1)
        w, v = sol_panel(C("Gerçek maçlar"), 290)
        self.sol = w
        self.liste = QListWidget()
        self.liste.setProperty("buyuk", "1")
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setTextElideMode(Qt.ElideRight)
        self.liste.currentItemChanged.connect(self._secildi)
        v.addWidget(self.liste, 1)
        k = QVBoxLayout()
        k.setContentsMargins(18, 8, 18, 0)
        k.addWidget(yazi(C("Kodla etkinlik izle"), 14, tema.SOLUK))
        self.e_kod = QLineEdit()
        self.e_kod.setPlaceholderText("VE-V5-26-67534")
        self.e_kod.setToolTip(C("Etkinliğin kodu ya da VEX Events'teki adresi"))
        self.e_kod.returnPressed.connect(self._kod_ekle)
        k.addWidget(self.e_kod)
        self.b_ekle = dugme(C("İzle"), self._kod_ekle)
        k.addWidget(self.b_ekle)
        self.b_anahtar = dugme(C("VEX Events anahtarı..."), self.anahtar_ac)
        k.addWidget(self.b_anahtar)
        v.addLayout(k)
        h.addWidget(w)
        self.yigin = QStackedWidget()
        h.addWidget(self.yigin, 1)
        self.yigin.addWidget(self._bos_kur())
        self.yigin.addWidget(self._ayrinti_kur())
        self.yigin.addWidget(self._yarisma_kur())
        self.zam = QTimer(self)
        self.zam.timeout.connect(self._tik)
        for t, fn in (("F11", lambda: self.yigin.currentIndex() == 1 and self.tam_ekran(not self.tam)), ("Esc", self._esc)):
            QShortcut(QKeySequence(t), self, fn, context=Qt.WidgetWithChildrenShortcut)

    def _bos_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(46, 40, 46, 40)
        self.bos_baslik, self.bos_yazi = yazi("", 24, baslik=True), yazi("", 15, tema.SOLUK, sar=True)
        self.bos_yazi.setMaximumWidth(620)
        self.bos_dugme = dugme(C("Anahtarı gir"), self.anahtar_ac, True, 42)
        for x in (self.bos_baslik, self.bos_yazi):
            v.addWidget(x)
        v.addSpacing(12)
        h = QHBoxLayout()
        h.addWidget(self.bos_dugme)
        h.addStretch()
        v.addLayout(h)
        v.addStretch()
        return w

    def _yarisma_kur(self):
        """Yakındaki yarışmalar: ülke ve ada göre süzülür, düğmesiyle izlemeye alınır."""
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(32, 24, 32, 16)
        v.setSpacing(8)
        h = QHBoxLayout()
        h.addWidget(yazi(C("Güncel yarışmalar"), 30, baslik=True), 1)
        self.y_yenile = dugme(C("Yenile"), lambda: self._yenile(True))
        h.addWidget(self.y_yenile)
        v.addLayout(h)
        self.y_durum = yazi("", 14, tema.SOLUK, sar=True)
        v.addWidget(self.y_durum)
        h = QHBoxLayout()
        self.y_ulke = QComboBox()
        self.y_ulke.setMinimumWidth(200)
        self.y_ulke.activated.connect(self._ulke_secildi)
        self.y_ara = QLineEdit()
        self.y_ara.setPlaceholderText(C("Yarışma, şehir ya da kod ara"))
        self.y_ara.textChanged.connect(self._yarisma_doldur)
        h.addWidget(self.y_ulke)
        h.addWidget(self.y_ara, 1)
        v.addLayout(h)
        self.t_yar = tablo(("Tarih", "Etkinlik", "Yer", "Kod", ""), 1)
        for k in (0, 2, 3):
            self.t_yar.horizontalHeader().setSectionResizeMode(k, QHeaderView.ResizeToContents)
        self._dugme_sutunu(self.t_yar, 4)
        v.addWidget(self.t_yar, 1)
        return w

    @staticmethod
    def _dugme_sutunu(t, k):
        """İçeriğe göre genişlik hücredeki düğmeyi hesaba katmaz; sütun sabit."""
        t.horizontalHeader().setSectionResizeMode(k, QHeaderView.Fixed)
        t.setColumnWidth(k, 96)

    def _ulke_secildi(self, _):
        self.ana.ayar_yaz("yarisma_ulke", self.y_ulke.currentData())
        self._yarisma_doldur()

    def _yarismalar(self, v):
        """Ülke listesini kayıttan kur; son seçilen ülke, şu an yarışması olmasa da listede kalır."""
        L, sec = v["yarismalar"] if v else [], self.ana.ayar_al("yarisma_ulke", "") or ""
        self.y_ulke.clear()
        self.y_ulke.addItem(C("Bütün ülkeler"), "")
        for u in sorted({e["ulke"] for e in L if e["ulke"]} | ({sec} if sec else set())):
            self.y_ulke.addItem(u, u)
        self.y_ulke.setCurrentIndex(max(0, self.y_ulke.findData(sec)))
        self._yarisma_doldur()

    def _yarisma_doldur(self, *_):
        v = R.son(*YARISMALAR)
        u, ara = self.y_ulke.currentData(), self.y_ara.text().strip().casefold()
        L = [e for e in (v["yarismalar"] if v else []) if (not u or e["ulke"] == u) and ara in f"{e['ad']} {e['yer']} {e['kod']}".casefold()]
        izl, t = {e["kod"] for e in R.izlenenler()}, self.t_yar
        t.setRowCount(0)
        t.setRowCount(len(L))
        for s, e in enumerate(L):
            bugun = R.canli(e)
            _hucre(t, 0, s, C("Bugün") if bugun else gun(e["bas"]), tema.IYI if bugun else None, bugun)
            for k, x in ((1, e["ad"]), (2, e["yer"]), (3, e["kod"])):
                _hucre(t, k, s, x).setToolTip(x)
            b = QPushButton(C("Aç") if e["kod"] in izl else C("İzle"))
            b.clicked.connect(lambda _=False, e=e: self.etkinlik_izle(e["kod"], e["ad"]))
            t.setCellWidget(s, 4, b)
            t.setRowHeight(s, 38)
        if v is not None and not L and self.sec == YARISMALAR and not (self.is_ is not None and self.istek == YARISMALAR) and YARISMALAR not in self.hatalar:
            self.y_durum.setText(C("Bu seçime uyan, bugün süren ya da önümüzdeki 30 günde başlayacak yarışma yok."))
        elif self.sec == YARISMALAR:
            self._durum_yaz(v)

    def _ayrinti_kur(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(32, 20, 32, 12)
        v.setSpacing(4)
        h = QHBoxLayout()
        self.b1 = yazi("", 24, baslik=True, sar=True)
        v.addWidget(self.b1)
        self.b2 = yazi("", 14, tema.SOLUK)
        self.durum = yazi("", 14, tema.SOLUK, sar=True)
        bilgi = QVBoxLayout()
        bilgi.setSpacing(2)
        bilgi.addWidget(self.b2)
        bilgi.addWidget(self.durum)
        h.addLayout(bilgi, 1)
        self.c_grup = QComboBox()
        self.c_grup.setMinimumWidth(150)
        self.c_grup.activated.connect(self._grup)
        h.addWidget(self.c_grup)
        self.b_site = dugme(C("Sitede aç"), self._site)
        self.b_cikar = dugme(C("İzlemeyi bırak"), self._cikar)
        self.b_yenile = dugme(C("Yenile"), lambda: self._yenile(True))
        self.b_jen = QPushButton(C("Jenerikler"))
        self.b_jen.setMinimumHeight(34)
        self.b_jen.setToolTip(C("Jenerikleri bu etkinliğin gerçek maçlarıyla oynatın"))
        self.m_jen = QMenu(self.b_jen)
        self.m_jen.aboutToShow.connect(self._jen_menu)
        self.b_jen.setMenu(self.m_jen)
        self.b_tam = dugme(C("Tam ekran"), lambda: self.tam_ekran(not self.tam), True)
        self.b_tam.setToolTip("F11")
        for b in (self.b_site, self.b_cikar, self.b_yenile, self.b_jen, self.b_tam):
            h.addWidget(b)
        v.addLayout(h)
        self.sekme = QTabWidget()
        v.addWidget(self.sekme, 1)

        def sayfa(ad, *parca):
            x = QWidget()
            d = QVBoxLayout(x)
            d.setContentsMargins(0, 10, 0, 0)
            d.setSpacing(8)
            for a in parca:
                d.addWidget(a, 0 if a in (self.oz, self.seyir, self.kars, self.t_takim) else 1)
            if parca[-1] is self.kars:
                d.addStretch()
            self.sekme.addTab(x, C(ad))
        self.tabela, self.serit, self.kart, self.yan = gercek_ciz.Tabela(), gercek_ciz.Serit(), gercek_ciz.Karsilasma(), gercek_ciz.YanTablo()
        self.anlati, self.agac, self.anlatici = gercek_ciz.Anlati(), gercek_ciz.Agac(), anlatim.Anlatici()
        self.akis, self.akis_t = gercek_ciz.Akis(), gercek_ciz.Akis()
        mac = QWidget()
        g = QHBoxLayout(mac)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(12)
        d = QVBoxLayout()
        d.setSpacing(0)
        d.addWidget(self.tabela)
        d.addWidget(self.anlati)
        d.addWidget(self.serit)
        d.addSpacing(8)
        d.addWidget(self.kart)
        d.addSpacing(8)
        d.addWidget(kaydirma(self.akis), 1)
        g.addLayout(d, 1)
        g.addWidget(self.yan)
        self.yan.hide()
        self.j_kucuk, self.j_tam, self.j_gecis = jenerik.Jenerik(self.tabela), jenerik.Jenerik(self), jenerik.Jenerik(self.sekme)
        self.j_kucuk.bitti.connect(self._sonraki)
        self.j_tam.bitti.connect(self._sonraki)
        self.tabela.setCursor(Qt.PointingHandCursor)
        self.tabela.setToolTip(C("Jeneriği yeniden oynatmak için tıklayın"))
        self.tabela.mousePressEvent = lambda _: self._elle(self._sonuc_sahnesi(self.tabela.m))
        self.kart.secildi.connect(lambda: self._elle(self._vs_sahnesi(self.kart.m)))
        self.akis.secildi.connect(self._mac_sec)
        self.agac.secildi.connect(self._agac_sec)
        self.akis_t.secildi.connect(lambda i: (self.sekme.setCurrentIndex(0), self._mac_sec(i)))
        self.sira, self.t_etk = gercek_ciz.SiraListesi(), tablo(("Tarih", "Etkinlik", "Yer", "Sıra", "G-M-B", "Otonom Skills", ""), 1)
        for k in (0, 2, 3, 4, 5):
            self.t_etk.horizontalHeader().setSectionResizeMode(k, QHeaderView.ResizeToContents)
        self._dugme_sutunu(self.t_etk, 6)
        self.skills = gercek_ciz.SkillsListesi()
        self.oz, self.seyir = yazi("", 20, baslik=True, sar=True), gercek_ciz.Seyir()
        self.t_takim = QComboBox()
        self.t_takim.setMaximumWidth(200)
        self.t_takim.activated.connect(lambda _: self._takimim(R.son(*self.sec)))
        self.kars = QWidget()
        self.kg = QGridLayout(self.kars)
        self.kg.setContentsMargins(0, 8, 0, 4)
        self.kg.setHorizontalSpacing(36)
        self.kg.setVerticalSpacing(10)
        self.kg.setColumnStretch(3, 1)
        for a in (("Maçlar", mac), ("Finaller", kaydirma(self.agac)), ("Sıralama", kaydirma(self.sira)), ("Etkinlikler", self.t_etk), ("Skills", kaydirma(self.skills)),
                  ("Takımım", self.t_takim, self.oz, self.seyir, kaydirma(self.akis_t)), ("Simülasyonla", self.kars)):
            sayfa(*a)
        self.kuyruk, self.oynatilan, self.mac_id, self.son_id, self.yeni = [], set(), None, None, []
        self.acilan, self.tam, self.onceki_durum = set(), False, None      # açılışı oynayan etkinlikler; tam ekran
        self.sekme.currentChanged.connect(self._sekme_degisti)
        return w

    # ------------------------------------------------------------ liste
    def tazele(self):
        """Sayfa açılınca: takımlar ve izlenen etkinlikler diskten okunur."""
        takimlar, _ = T.tara()
        self.takimlar = {t.no: t for t in takimlar}
        izl = R.izlenenler()
        self.liste.blockSignals(True)
        self.liste.clear()
        L = [(YARISMALAR, C("Güncel yarışmalar"))] + [(("takim", t.no), f"{t.no}\n{t.ad}") for t in takimlar] + [(("etkinlik", e["kod"]), f"{e.get('ad') or e['kod']}\n{C('Etkinlik')}, {e['kod']}") for e in izl]
        for k, ad in L:
            it = QListWidgetItem(ad)
            it.setData(TUR, k)
            it.setToolTip(ad)
            self.liste.addItem(it)
        kl = [k for k, _ in L]
        if self.sec not in kl:
            self.sec = kl[0] if kl else None
        self.liste.setCurrentRow(kl.index(self.sec) if self.sec else -1)
        self.liste.blockSignals(False)
        self._goster()
        self._yenile()

    def _secildi(self, it, _=None):
        if it is not None:
            self._sec_degis(tuple(it.data(TUR)))
            self._goster()
            self._yenile()

    def _sec_degis(self, k):
        self._jen_dur()
        self.sec, self.mac_id, self.son_id, self.yeni = k, None, None, []
        self.sekme.blockSignals(True)
        self.sekme.setCurrentIndex(0)
        self.sekme.blockSignals(False)

    def etkinlik_izle(self, kod, ad=""):
        L = R.izlenenler()
        if kod not in [e["kod"] for e in L]:
            R.izlenen_yaz(L + [dict(kod=kod, ad=ad, grup=None)])
        self._sec_degis(("etkinlik", kod))
        self.tazele()

    def _kod_ekle(self):
        try:
            kod = R.kod_duzelt(self.e_kod.text())
        except ValueError as e:
            QMessageBox.information(self, C("Etkinlik izle"), hata(e))
            return
        self.e_kod.clear()
        self.etkinlik_izle(kod)

    def _cikar(self):
        R.izlenen_yaz([e for e in R.izlenenler() if e["kod"] != self.sec[1]])
        self._sec_degis(None)
        self.tazele()

    def _grup(self, _):
        L = R.izlenenler()
        for e in L:
            if e["kod"] == self.sec[1]:
                e["grup"] = self.c_grup.currentData()
        R.izlenen_yaz(L)
        self._yenile(True)

    def _site(self):
        tur, k = self.sec
        QDesktopServices.openUrl(QUrl(f"https://events.vex.com/teams/V5RC/{k}" if tur == "takim" else f"https://events.vex.com/robot-competitions/vex-robotics-competition/{k}.html"))

    def anahtar_ac(self):
        if AnahtarDialog(self).exec() == QDialog.Accepted:
            self.servis, self.hatalar, self.bekle = None, {}, 0
            self._goster()
            self._yenile(True)

    # ------------------------------------------------------------ servis
    def showEvent(self, e):
        super().showEvent(e)
        self.zam.start(1000)

    def hideEvent(self, e):                                     # sayfa kapalıyken istek gönderilmez
        super().hideEvent(e)
        self.zam.stop()
        self._jen_dur()
        if self.tam and not e.spontaneous():
            self.tam_ekran(False)

    def _tik(self):
        self.bekle = max(0, self.bekle - 1)
        if self.is_ is not None:
            if self.is_.done():
                self._bitti()
            return
        self._yenile()

    def _grup_no(self, kod):
        return next((e.get("grup") for e in R.izlenenler() if e["kod"] == kod), None)

    def _yenile(self, zorla=False):
        """Seçili kayıt eskiyse iste: etkinlik günü dakikada bir, öbür günler en çok yarım saatte bir. Hatadan sonra en az bir dakika beklenir."""
        if self.sec is None or self.is_ is not None or not R.anahtar_var() or self.bekle > 0:
            return
        v, h = R.son(*self.sec), self.hatalar.get(self.sec)
        if h and h[0] in ("anahtar", "yok") and not zorla:
            return
        if not zorla and v is not None and R.yas(v) < (R.CANLI_SN if R.canli_mi(v) else R.ESKI_SN):
            return
        if self.servis is None:
            a = R.anahtar_oku()
            if a is None:
                self.hatalar[self.sec] = ("anahtar", C("Kayıtlı anahtar okunamadı. Anahtarı yeniden girin."))
                self._goster()
                return
            self.servis = R.Servis(a, R.ADRES)
        self.istek, self.onceki = self.sec, v
        tur, k = self.sec
        fn, arg = dict(takim=(self.servis.takim, (k,)), yarismalar=(self.servis.yarismalar, ())).get(tur) or (self.servis.etkinlik, (k, self._grup_no(k)))
        self.is_ = self.havuz.submit(fn, *arg)
        self._durum_yaz(v)

    def _bitti(self):
        f, self.is_, k = self.is_, None, self.istek
        try:
            v = f.result()
            self.hatalar.pop(k, None)
            if k == self.sec and k != YARISMALAR and self.isVisible():
                self._yeni_sonuc(self.onceki, v)
            if k[0] == "etkinlik":
                L = R.izlenenler()
                e = next((e for e in L if e["kod"] == k[1]), None)
                if e and e.get("ad") != v["ad"]:
                    e["ad"] = v["ad"]
                    R.izlenen_yaz(L)
                    for i in range(self.liste.count()):
                        if tuple(self.liste.item(i).data(TUR)) == k:
                            self.liste.item(i).setText(f"{v['ad']}\n{C('Etkinlik')}, {k[1]}")
        except R.ServisHatasi as e:
            self.hatalar[k] = (e.tur, hata(e))
            self.bekle = max(R.CANLI_SN, e.bekle)
        except Exception as e:                                  # diske yazılamadı ya da şema değişti
            self.hatalar[k] = ("servis", C("Yanıt okunamadı:") + f" {type(e).__name__}")
            self.bekle = R.CANLI_SN
        if k == self.sec:
            self._goster()

    def kapat(self):
        self.zam.stop()
        self._jen_dur()
        self.havuz.shutdown(wait=False, cancel_futures=True)

    # ------------------------------------------------------------ gösterim
    def _bos(self, baslik, metin, anahtar=False):
        self.bos_baslik.setText(baslik)
        self.bos_yazi.setText(metin)
        self.bos_dugme.setVisible(anahtar)
        self.yigin.setCurrentIndex(0)

    def _durum_yaz(self, v):
        h = self.hatalar.get(self.sec)
        renk = tema.SOLUK
        if self.is_ is not None and self.istek == self.sec:
            t = C("Güncelleniyor...")
        elif h:
            t, renk = h[1], tema.HATA
        elif v is not None:
            t = C("Son güncelleme {s}.", s=yerel(v["okundu"], "%H:%M:%S")) + " " + (C("Bugün etkinlik var, dakikada bir yenilenir.") if R.canli_mi(v) else "")
        else:
            t = ""
        for d, b in ((self.durum, self.b_yenile), (self.y_durum, self.y_yenile)):
            d.setText(t)
            d.setStyleSheet(f"color:{renk}")
            b.setEnabled(self.is_ is None and self.bekle <= 0)

    def _goster(self):
        self.b_ekle.setEnabled(R.anahtar_var())
        self.e_kod.setEnabled(R.anahtar_var())
        if not R.anahtar_var() and (self.sec is None or R.son(*self.sec) is None):
            self._bos(C("Gerçek maç sonuçları"), C("Kayıtlı takımlarının ve seçtiğin etkinliklerin resmî maçları, sıralaması ve Skills puanları burada görünür. "
                                                    "Bunun için bir kez erişim anahtarı gerekir.\n\n"
                                                    "1. Anahtarı gir düğmesine bas, açılan pencereden Erişim Jetonları sayfasını aç.\n"
                                                    "2. VEX hesabınla giriş yap ve anahtar iste. Onay birkaç gün sürebilir.\n"
                                                    "3. Gelen anahtarı aynı pencereye yapıştır. Anahtar yalnız bu bilgisayarda durur."), anahtar=True)
            return
        if self.sec == YARISMALAR:
            self.yigin.setCurrentIndex(2)
            v = R.son(*YARISMALAR)
            self._durum_yaz(v)
            self._yarismalar(v)
            return
        self.yigin.setCurrentIndex(1)
        v, takim = R.son(*self.sec), self.sec[0] == "takim"
        self.b_cikar.setVisible(not takim and not self.tam)
        self.c_grup.setVisible(not takim and v is not None and len(v["gruplar"]) > 1)
        for i, on in enumerate((True, not takim, not takim, takim, True, not takim, takim)):
            self.sekme.setTabVisible(i, on)
        self._durum_yaz(v)
        for x in (self.tabela, self.kart, self.yan, self.akis, self.akis_t, self.skills, self.sira, self.agac):
            x.adlar = (v or {}).get("adlar") or {}
        if v is None:
            self.agac.doldur([])
            self.anlati.goster("")
            self.b1.setText(self.sec[1])
            self.b2.setText("")
            self.t_etk.setRowCount(0)
            self.sira.doldur([])
            self.tabela.goster(None)
            self.serit.doldur([])
            self.kart.doldur(None, {})
            self.akis.doldur([])
            self.skills.doldur([])
            self._takimim(dict(maclar=[], siralama=[]))
            return
        if takim:
            self.b1.setText(f"{v['no']}  {v['ad']}")
            self.b2.setText(", ".join(x for x in (v["okul"], v["yer"], v["sezon"]) if x))
            self._karsilastir(v)
            self._etkinlikler(v)
        else:
            self.b1.setText(v["ad"])
            self.b2.setText(", ".join(x for x in (v["kod"], v["yer"], gun(v["bas"])) if x))
            self.c_grup.clear()
            for g in v["gruplar"]:
                self.c_grup.addItem(g["ad"], g["id"])
            self.c_grup.setCurrentIndex(max(0, self.c_grup.findData(v["grup"])))
            self.sira.doldur(v["siralama"], v["maclar"], self._takimlarim(v))
            self.agac.doldur(v["maclar"], self._takimlarim(v))
            self._takimim(v)
        self._skills_yaz(v)
        self._maclar(v)
        self._acilis(v)

    def _sim_skills(self, t):
        """Takımın robotuyla son açılan Skills projelerindeki en yüksek puan."""
        P = []
        for x in self.ana.son_projeler():
            if x.get("sonuc") and set(x.get("robotlar") or ()) & set(t.robotlar):
                try:
                    with open(os.path.join(x["klasor"], "proje.json"), encoding="utf8") as f:
                        if json.load(f).get("mod") == "skills":
                            P.append(x["sonuc"]["puan"])
                except (OSError, ValueError, KeyError):
                    continue
        return max(P, default=None)

    def _karsilastir(self, v):
        while self.kg.count():
            w = self.kg.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        o, t = R.takim_ozeti(v), self.takimlar.get(v["no"])
        s = t.ozet() if t else dict(oynadigi=0)
        n = lambda x, h=0: "-" if x is None else sayi(x, h)
        gmb = lambda a, b, c: C("{g} galibiyet, {m} mağlubiyet, {b} beraberlik", g=a, m=b, b=c)
        sm = s["oynadigi"]
        satir = [("Maç sonucu", gmb(o["g"], o["k"], o["b"]) if o["mac"] else "-", gmb(s["galibiyet"], s["maglubiyet"], s["beraberlik"]) if sm else "-"),
                 ("Ortalama ittifak puanı", n(o["ortalama"], 1), n(s["ortalama_puan"], 1) if sm else "-"),
                 ("En yüksek ittifak puanı", n(o["en_yuksek"]), n(max((m.get("puan") or 0 for m in t.maclar), default=None)) if t else "-"),
                 ("Otonom Skills puanı", n(o["otonom_skills"]), n(self._sim_skills(t)) if t else "-"),
                 ("Sürücü Skills puanı", n(o["surucu_skills"]), "-")]
        for k, x in enumerate(("", "Gerçek", "Simülasyon")):
            self.kg.addWidget(yazi(C(x), 13, tema.SOLUK), 0, k)
        for i, (ad, a, b) in enumerate(satir, 1):
            self.kg.addWidget(yazi(C(ad), 14, tema.SOLUK), i, 0)
            self.kg.addWidget(yazi(a, 15, tema.BASLIK), i, 1)
            self.kg.addWidget(yazi(b, 15), i, 2)
        self.kg.addWidget(yazi(C("Gerçek maç puanı otonom ve sürücü bölümünün toplamıdır, simülasyon yalnız 15 saniyelik otonomu oynar; bu yüzden puanlar doğrudan karşılaştırılamaz. "
                                 "Otonom Skills ikisinde de 60 saniyedir. Servis maçların AWP'sini vermez."), 13, tema.SOLUK, sar=True), len(satir) + 1, 0, 1, 4)

    # ------------------------------------------------------------ maçlar ve jenerik
    def _maclar(self, v):
        """Tabela seçili maçı, seçim yoksa son sonucu (hiç yoksa sıradaki maçı) gösterir."""
        L, no = v["maclar"], self._takimlarim(v)
        oyn, bek = [m for m in L if m["oynandi"]], R.siradakiler(L)
        m = next((m for m in L if m["id"] == self.mac_id), None) or (oyn[-1] if oyn else bek[0] if bek else None)
        self.tabela.goster(m, "" if m is None else C("Son sonuç") if oyn and (m is oyn[-1] or m["id"] == self.son_id) else C("Sıradaki maç") if bek and m is bek[0] else yerel(m["saat"]), no)
        self.akis.doldur(oyn + bek, no, m and m["id"], self.yeni)
        self.yeni = []
        self.anlati.goster(" ".join((anlatim.sonuc if m["oynandi"] else anlatim.karsilasma)(v, m, gercek_ciz.tur_adi(m))) if m else "")
        # akan şerit: özet ve son sonuçlar
        cok, az = R.one_cikan(L)
        S = [(C("Oynanan {a}/{b}", a=len(oyn), b=len(L)), None)]
        if v.get("siralama") and "no" not in v:
            r = v["siralama"][0]
            S.append((C("Lider {t}, {g}-{m}-{b}", t=r["takim"], g=r["g"], m=r["m"], b=r["b"]), tema.SARI))
        if cok:
            S.append((C("En yüksek puan {p} ({m})", p=max(cok["pk"], cok["pm"]), m=gercek_ciz.tur_adi(cok)), tema.SARI))
        if az:
            S.append((C("En az fark {p} ({m})", p=abs(az["pk"] - az["pm"]), m=gercek_ciz.tur_adi(az)), tema.SARI))
        if v.get("skills") and "no" not in v:
            x = v["skills"][0]
            S.append((C("Skills birincisi {t}, {p} puan", t=x["ad"], p=(x["otonom"] or 0) + (x["surucu"] or 0)), tema.SARI))
        for x in oyn[-8:][::-1]:
            S.append((f"{gercek_ciz.tur_adi(x)}:  {' '.join(x['kirmizi'])}  {x['pk']} - {x['pm']}  {' '.join(x['mavi'])}", jenerik.RENK[jenerik.kazanan(x)][0]))
        self.serit.doldur(S)
        # sıradaki maç
        self.kart.setVisible(bool(bek) or R.canli_mi(v))
        if bek:
            b = bek[0]
            son = C("Kazanan {t} çıkar, kaybeden elenir", t=C(anlatim.SONRAKI[b["tur"]])) if b["tur"] in anlatim.SONRAKI else C("Kupa bu finalde sahibini bulacak!") if b["tur"] == 5 else None
            self.kart.doldur(b, self._kayitlar(v), self._mac_zamani(v, b), son or C("Ardından: {m}", m=", ".join(gercek_ciz.tur_adi(x) for x in bek[1:4])) if bek[1:] else "", no)
        else:
            self.kart.doldur(None, {})
        E = R.eleme(L) if "no" not in v else {}
        tur = next((t for t in (5, 4, 3, 6) if t in E), None)
        self.yan.doldur(v["siralama"] if "no" not in v else [], v.get("skills") or [] if "no" not in v else [], no, [E[tur][s]["maclar"][-1] for s in sorted(E[tur])] if tur else [])
        self.yan.setVisible(self.tam and "no" not in v)

    @staticmethod
    def _kayitlar(v):
        return {} if "no" in v else {r["takim"]: r for r in v["siralama"]}

    @staticmethod
    def _mac_zamani(v, m):
        t = [m["saha"]] if m.get("saha") else []
        d = R.tarih(m.get("plan"))
        if d:
            t.append(C("planlanan {s}", s=yerel(m["plan"], "%H:%M" if R.canli_mi(v) else "%d.%m %H:%M")))
            g = R.gecikme([x for x in v["maclar"] if x["etkinlik"] == m["etkinlik"]], m.get("saha"))
            if g and g > 5 and R.canli_mi(v):
                t.append(C("saha yaklaşık {n} dk geriden geliyor", n=g))
        if m.get("basladi") and not m["oynandi"] and R.canli_mi(v):
            t.append(C("maç başladı, sonuç bekleniyor"))
        return "   ".join(t)

    def _takimlarim(self, v):
        if "no" in v:
            return [v["no"]]
        return [n for n in self.takimlar if any(n in m["kirmizi"] + m["mavi"] for m in v["maclar"]) or any(r["takim"] == n for r in v["siralama"])]

    def _mac_sec(self, i):
        self._jen_dur()
        self.mac_id = i
        v = R.son(*self.sec)
        if v:
            self._maclar(v)

    def _agac_sec(self, i):
        v = R.son(*self.sec)
        m = next((m for m in v["maclar"] if m["id"] == i), None) if v else None
        if m:
            self._elle(self._sonuc_sahnesi(m) if m["oynandi"] else self._vs_sahnesi(m), True)

    # sahneler
    def _sonuc_sahnesi(self, m):
        k = jenerik.kazanan(m) if m else None
        if k is None:
            return None
        v = R.son(*self.sec)
        L = v["maclar"] if v else []
        f, cok = abs(m["pk"] - m["pm"]), R.one_cikan(L)[0]
        elm, son = m["tur"] in anlatim.ELEME, None
        if elm and R.eleme([x for x in L if x["etkinlik"] == m["etkinlik"]])[m["tur"]][m["seri"]]["kazanan"] == k:
            son = m["tur"]                                   # seri bu ittifakla bitti
        bizim = next((n for n in self.tabela.no if n in m["kirmizi"] + m["mavi"]), None)
        kazandi = bool(bizim) and k != "berabere" and (bizim in m["kirmizi"]) == (k == "kirmizi")
        ozel = None
        if cok and cok["id"] == m["id"] and sum(x["oynandi"] for x in L) > 5:
            ozel = C("REKOR PUAN") if "no" not in v else C("EN YÜKSEK PUANI")
        elif k != "berabere" and f <= 5:
            ozel = C("KIL PAYI!")
        elif f >= 100:
            ozel = C("FARKLI GALİBİYET")
        if son in anlatim.SONRAKI:
            ozel = {6: C("ÇEYREK FİNALDE!"), 3: C("YARI FİNALDE!"), 4: C("FİNALDE!")}[son]
        if bizim:
            alt = C("{t} berabere kaldı", t=bizim) if k == "berabere" else C("{t} kazandı", t=bizim) if kazandi else C("{t} kaybetti", t=bizim)
        elif k == "berabere":
            alt = C("İki ittifak da {p} puan", p=m["pk"])
        else:
            alt = "  ".join(m[k]) + "   " + C("{p} puan farkla", p=f)
        return dict(tip="sonuc", m=m, eleme=elm, giris=m["id"] % 3, adlar=v.get("adlar") or {}, anlat=anlatim.sonuc(v, m, gercek_ciz.tur_adi(m))[1:], sesli=anlatim.sonuc(v, m, gercek_ciz.tur_adi(m), True), ust=gercek_ciz.tur_adi(m), alt=alt, ozel=ozel, kutla=kazandi, bizim=bool(bizim), ses="berabere" if k == "berabere" else "kazandi")

    def _vs_sahnesi(self, m):
        v = R.son(*self.sec) if m else None
        if not v:
            return None
        K, A = self._kayitlar(v), v.get("adlar") or {}
        bilgi = {n: f"{A.get(n, '')}   " + C("{s}. sıra   {g}-{m}-{b}", s=r["sira"], g=r["g"], m=r["m"], b=r["b"]) for n, r in K.items()}
        ad = gercek_ciz.tur_adi(m)
        return dict(tip="vs", m=m, eleme=m["tur"] in anlatim.ELEME, anlat=anlatim.karsilasma(v, m, ad)[2:], sesli=anlatim.karsilasma(v, m, ad, True), ust=C("SIRADAKİ MAÇ") + "   " + gercek_ciz.tur_adi(m), alt=self._mac_zamani(v, m), bilgi=bilgi,
                    bizim=any(n in m["kirmizi"] + m["mavi"] for n in self._takimlarim(v)), ses="vs")

    def _lider_sahnesi(self, v, yeni=False):
        r = v["siralama"][0]
        return dict(tip="manset", renk="sari", ust=C("SIRALAMADA YENİ LİDER") if yeni else C("SIRALAMA LİDERİ"), baslik=r["takim"], bizim=r["takim"] in self.takimlar, kutla=r["takim"] in self.takimlar, ses="manset",
                    alt=self._isimli(v, r["takim"], C("{g} galibiyet, {m} mağlubiyet, {b} beraberlik", g=r["g"], m=r["m"], b=r["b"])))

    def _skills_sahnesi(self, v, yeni=False):
        x = v["skills"][0]
        return dict(tip="manset", renk="koyu", ust=C("SKILLS'TE YENİ ZİRVE") if yeni else C("SKILLS BİRİNCİSİ"), baslik=x["ad"], bizim=x["ad"] in self.takimlar, kutla=x["ad"] in self.takimlar, ses="manset",
                    alt=self._isimli(v, x["ad"], C("{p} puan: otonom {o}, sürücü {s}", p=(x["otonom"] or 0) + (x["surucu"] or 0), o=x["otonom"] or 0, s=x["surucu"] or 0)))

    @staticmethod
    def _isimli(v, no, t):
        ad = (v.get("adlar") or {}).get(no)
        return f"{ad}   {t}" if ad else t

    def _tur_sahnesi(self, v, tur=None):
        """Final maçları başlıyor (tur None) ya da bir turun bütün eşleşmeleri belli oldu."""
        E = R.eleme(v["maclar"])
        ilk = tur is None
        tur = tur or next((t for t in anlatim.ELEME if t in E), None)
        if tur is None:
            return None
        onceki = {3: 6, 4: 3, 5: 4}.get(tur)
        L = [s[s["kazanan"]] for _, s in sorted(E.get(onceki, {}).items()) if s["kazanan"]]
        baslik = C("FİNALLER") if ilk else {3: C("ÇEYREK FİNAL"), 4: C("YARI FİNAL"), 5: C("BÜYÜK FİNAL")}[tur]
        alt = C("Kaybeden eleniyor, tek ittifak kupayı kaldıracak") if ilk else "     ".join(" ".join(x) for x in L)
        return dict(tip="manset", renk="koyu", eleme=True, bizim=False, kutla=False, ses="manset", ust=C("FİNAL MAÇLARI BAŞLIYOR") if ilk else C("EŞLEŞMELER BELLİ OLDU"), baslik=baslik, alt=alt,
                    sesli=[C("Final maçları başlıyor!"), alt + "."] if ilk else [{3: C("Çeyrek finalistler belli oldu."), 4: C("Yarı finalistler belli oldu."), 5: C("Finalistler belli oldu.")}[tur]])

    def _sampiyon_sahnesi(self, v):
        L = R.sampiyon(v["maclar"])
        if not L:
            return None
        A, m = v.get("adlar") or {}, [m for m in v["maclar"] if m["tur"] == 5 and m["oynandi"]][-1]
        return dict(tip="sampiyon", takimlar=[(n, A.get(n, "")) for n in L], ust=v["ad"], alt=C("Final: {u} - {l}", u=max(m["pk"], m["pm"]), l=min(m["pk"], m["pm"])), kutla=True, bizim=True, ses="sampiyon",
                    sesli=[C("Şampiyon belli oldu!"), C("Kupa {a} ittifakının. Tebrikler!", a=anlatim._ittifak(v, L, True))])

    # oynatma
    def _yeni_sonuc(self, eski, v):
        """Yeni sonuçlar (en çok son üçü), lider ve Skills değişimi, sonra sıradaki karşılaşma. Uzun aradan sonra yalnız son sonuç oynar."""
        if not eski:
            return
        taze = R.yas(eski) < 600
        Y = [m for m in R.yeni_sonuclar(eski, v) if m["id"] not in self.oynatilan]
        self.oynatilan |= {m["id"] for m in Y}
        if Y:
            self.yeni = [m["id"] for m in Y]
        K = [("sonuc", m["id"]) for m in Y[-(3 if taze else 1):]]
        if taze and "no" not in v and eski.get("grup") == v.get("grup"):
            top = lambda x: (x["otonom"] or 0) + (x["surucu"] or 0)
            if eski["siralama"] and v["siralama"] and eski["siralama"][0]["takim"] != v["siralama"][0]["takim"] and v["siralama"][0]["g"]:
                K.append(("lider", None))
            if eski.get("skills") and v.get("skills") and top(v["skills"][0]) > top(eski["skills"][0]):
                K.append(("skills", None))
        if "no" not in v and eski.get("grup") == v.get("grup"):
            simdi = R.tarih(eski["okundu"])
            E0, E1 = R.eleme(eski["maclar"], simdi), R.eleme(v["maclar"])
            tamam = lambda E, t: t in E and all(s["kazanan"] for s in E[t].values())
            if E1:
                K = [k for k in K if k[0] != "lider"]
            if E1 and not E0 and not any(m["oynandi"] for s in E1.values() for x in s.values() for m in x["maclar"]):
                K.insert(sum(k[0] == "sonuc" for k in K), ("tur", None))
            K += [("tur", t1) for t0, t1 in ((6, 3), (3, 4), (4, 5)) if taze and tamam(E1, t0) and not tamam(E0, t0)][-1:]
            if R.sampiyon(v["maclar"]) and not R.sampiyon(eski["maclar"], simdi):
                K.append(("sampiyon", None))
        if (Y or any(k == ("tur", None) for k in K)) and taze and R.siradakiler(v["maclar"]):
            K.append(("vs", None))
        if not K:
            return
        bos = not self.kuyruk and not self._oynuyor()
        self.kuyruk = [k for k in self.kuyruk if k[0] != "vs"] + K
        if bos:
            QTimer.singleShot(0, self._sonraki)

    def _oynuyor(self):
        return self.j_kucuk.oynuyor() or self.j_tam.oynuyor()

    def _sonraki(self):
        v = R.son(*self.sec) if self.sec and self.sec != YARISMALAR else None
        if v is None or not self.isVisible() or self.yigin.currentIndex() != 1:
            self.kuyruk = []
            return
        while self.kuyruk:
            tur, i = self.kuyruk.pop(0)
            if tur == "sonuc":
                self.mac_id = self.son_id = i
                self._maclar(v)
                s = self._sonuc_sahnesi(self.tabela.m)
            else:
                bek = R.siradakiler(v["maclar"])
                s = self._vs_sahnesi(bek[0]) if tur == "vs" and bek else self._lider_sahnesi(v, True) if tur == "lider" else self._skills_sahnesi(v, True) if tur == "skills" else self._tur_sahnesi(v, i) if tur == "tur" else self._sampiyon_sahnesi(v) if tur == "sampiyon" else None
            # başka sekme okunurken yalnız kendi takımının sahnesi araya girer; tam ekranda hepsi oynar
            if s and (self.tam or s["bizim"] or self.sekme.currentIndex() == 0 or s.get("eleme") and self.sekme.currentIndex() == 1):
                self._oynat(s)
                return

    def _oynat(self, s, buyuk=None):
        self._jen_dur(False)
        if s["tip"] == "sonuc":
            self.tabela.say()
        self.anlatici.dur()
        soz = s.get("sesli") if self.ana.ayar_al("gercek_anlatim", False, bool) and self.anlatici.var() else None
        if soz:
            s = dict(s, en_az=2.4 + len(" ".join(soz)) / 13)
        buyuk = self.tam or s.get("bizim") or s.get("eleme") if buyuk is None else buyuk       # final maçları hep büyük oynar
        j = self.j_tam if buyuk else self.j_kucuk
        j.oynat(s)
        if soz:                                              # önce vuruş, sonra ses
            QTimer.singleShot(1100, self, lambda: j.oynuyor() and j.s is s and self.anlatici.soyle(soz))
        if s.get("ses") and self.ana.ayar_al("gercek_ses", False, bool):
            jenerik.ses_cal(s["ses"])

    def _elle(self, s, buyuk=None):
        if s:
            self.kuyruk = []
            self._oynat(s, buyuk)

    def _jen_dur(self, kuyruk=True):
        if kuyruk:
            self.kuyruk = []
            self.anlatici.dur()
            if self._oynuyor() and self.ana.ayar_al("gercek_ses", False, bool):
                jenerik.ses_dur()
        for j in (self.j_kucuk, self.j_tam, self.j_gecis):
            j.dur()

    def _acilis(self, v):
        """Etkinlik ya da takım bu oturumda ilk kez açılınca kısa açılış."""
        if self.sec in self.acilan or not self.isVisible():
            return
        self.acilan.add(self.sec)
        for w in (self.akis, self.sira, self.skills):
            w.giris()
        self.j_tam.oynat(dict(tip="acilis", baslik=f"{v['no']}  {v['ad']}" if "no" in v else v["ad"], alt=self.b2.text()), self.yigin.geometry())

    def _sekme_degisti(self, i):
        if self.isVisible() and self.sec and R.son(*self.sec):
            for w in {0: (self.akis,), 1: (self.agac,), 2: (self.sira,), 4: (self.skills,), 5: (self.seyir, self.akis_t)}.get(i, ()):
                w.giris()
            if not self._oynuyor():
                self.j_gecis.oynat(dict(tip="gecis"))

    def _jen_menu(self):
        """Her jenerik bu kaydın gerçek verisiyle; örneği olmayan soluk kalır."""
        self.m_jen.clear()
        for ad, k, var in (("Jenerik sesi", "gercek_ses", True), ("Sesli anlatım", "gercek_anlatim", self.anlatici.var())):
            a = self.m_jen.addAction(C(ad))
            a.setCheckable(True)
            a.setChecked(var and self.ana.ayar_al(k, False, bool))
            a.setEnabled(var)
            a.toggled.connect(lambda on, k=k: self.ana.ayar_yaz(k, on))
        self.m_jen.addSeparator()
        v = R.son(*self.sec)
        L = v["maclar"] if v else []
        son = lambda k: next((m for m in reversed(L) if jenerik.kazanan(m) == k), None)
        bek, no = R.siradakiler(L), self._takimlarim(v) if v else []
        biz = next((m for m in reversed(L) if m["oynandi"] and any(n in m["kirmizi"] + m["mavi"] for n in no)), None) if "no" not in (v or {"no": 0}) else None
        cok, az = R.one_cikan(L)
        ev = v is not None and "no" not in v
        for ad, x, fn in (("Son kırmızı galibiyeti", son("kirmizi"), self._sonuc_sahnesi), ("Son mavi galibiyeti", son("mavi"), self._sonuc_sahnesi), ("Son beraberlik", son("berabere"), self._sonuc_sahnesi),
                          ("En yüksek puanlı maç", cok, self._sonuc_sahnesi), ("En az farklı maç", az, self._sonuc_sahnesi), ("Takımımın son maçı", biz, self._sonuc_sahnesi),
                          ("Sıradaki karşılaşma", bek[0] if bek else None, self._vs_sahnesi), ("Sıralama lideri", v if ev and v["siralama"] else None, self._lider_sahnesi),
                          ("Skills birincisi", v if ev and v.get("skills") else None, self._skills_sahnesi),
                          ("Son final maçı", next((m for m in reversed(L) if m["oynandi"] and m["tur"] in anlatim.ELEME), None), self._sonuc_sahnesi),
                          ("Finaller başlıyor", v if ev and R.eleme(L) else None, self._tur_sahnesi), ("Şampiyon", v if ev and R.sampiyon(L) else None, self._sampiyon_sahnesi)):
            a = self.m_jen.addAction(C(ad), lambda x=x, fn=fn: self._elle(fn(x), True))
            a.setEnabled(x is not None)

    # tam ekran
    def tam_ekran(self, on):
        """Yalnız bu bölüm: menü ve sol liste gizlenir, tabela büyür, sağda sıralama ve Skills özeti açılır."""
        if on == self.tam:
            return
        self._jen_dur()
        self.tam, w = on, self.ana
        if on:
            self.onceki_durum = w.windowState()
        for x in (w.menu["ana"].parentWidget(), w.statusBar(), self.sol, self.b_site, self.b_yenile):
            x.setVisible(not on)
        self.b_cikar.setVisible(not on and self.sec is not None and self.sec[0] == "etkinlik")
        self.b_tam.setText(C("Tam ekrandan çık") if on else C("Tam ekran"))
        w.setWindowState(Qt.WindowFullScreen if on else self.onceki_durum & ~Qt.WindowFullScreen)
        self._boyutla()
        v = R.son(*self.sec) if self.sec else None
        if v and "maclar" in v:
            self._maclar(v)
        if on and self.isVisible():
            self.akis.giris()
            self.j_gecis.oynat(dict(tip="gecis"))

    def _boyutla(self):
        self.tabela.yuk(max(182, self.height() * .3) if self.tam else 182)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._boyutla()

    def _esc(self):
        if self._oynuyor():
            self._jen_dur()
        elif self.tam:
            self.tam_ekran(False)

    def _takimim(self, v):
        """İzlenen etkinlikte kayıtlı takımın sırası, puan farkları ve maçları."""
        no, simdi = self._takimlarim(v), self.t_takim.currentText()
        self.t_takim.clear()
        self.t_takim.addItems(no)
        self.t_takim.setCurrentIndex(max(0, self.t_takim.findText(simdi)))
        self.t_takim.setVisible(len(no) > 1)
        n = self.t_takim.currentText()
        L = [m for m in v["maclar"] if n and n in m["kirmizi"] + m["mavi"]]
        self.seyir.doldur(L, n)
        self.akis_t.setVisible(bool(no))
        self.akis_t.doldur(L, no)
        if not no:
            self.oz.setText(C("Bu etkinlikte kayıtlı takımınız yok. Takımınızı Takımlar sayfasında gerçek numarasıyla kaydedin."))
            return
        r = next((r for r in v["siralama"] if r["takim"] == n), None)
        t = [n]
        if r:
            t += [C("{s}. sırada", s=r["sira"]), C("{g} galibiyet, {m} mağlubiyet, {b} beraberlik", g=r["g"], m=r["m"], b=r["b"])]
            if r["ortalama"] is not None:
                t.append(C("ortalama {p} puan", p=sayi(r["ortalama"], 1)))
        self.oz.setText("   ".join(t))

    def _skills_yaz(self, v):
        if "no" not in v:
            self.skills.doldur(v.get("skills") or [], self._takimlarim(v))
            return
        ad, T_ = {e["id"]: e["ad"] for e in v["etkinlikler"]}, {}
        for s in v["skills"]:
            t = T_.setdefault(s["etkinlik"], dict(ad=ad.get(s["etkinlik"], "-"), otonom=None, surucu=None, sira=s["sira"]))
            k = "otonom" if s["tur"] == "programming" else "surucu" if s["tur"] == "driver" else None
            if k:
                t[k] = max(t[k] or 0, s["puan"])
        self.skills.doldur(sorted(T_.values(), key=lambda t: -((t["otonom"] or 0) + (t["surucu"] or 0))))

    def _etkinlikler(self, v):
        t, L = self.t_etk, list(reversed(v["etkinlikler"]))
        sira = {r["etkinlik"]: r for r in v["siralama"]}
        t.setRowCount(len(L))
        for s, e in enumerate(L):
            r = sira.get(e["id"])
            sk = max((x["puan"] for x in v["skills"] if x["etkinlik"] == e["id"] and x["tur"] == "programming"), default=None)
            for k, x in enumerate((gun(e["bas"]), e["ad"], e["yer"], r and r["sira"], r and f"{r['g']}-{r['m']}-{r['b']}", sk)):
                _hucre(t, k, s, x)
            b = QPushButton(C("İzle"))
            b.clicked.connect(lambda _=False, e=e: self.etkinlik_izle(e["kod"], e["ad"]))
            t.setCellWidget(s, 6, b)
            t.setRowHeight(s, 38)
