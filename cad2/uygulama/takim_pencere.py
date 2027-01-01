"""Takımlar sayfası: takım kaydet/düzenle/sil, robotlarını ve sağ/sol otonomunu seç, maç geçmişini gör. Kayıt yalnız bu bilgisayarda."""
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListView, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QTableWidgetItem, QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.dil import C, hata, sayi
from uygulama.mac_pencere import tablo
from vexsim import takim as T

SUTUN = ("Tarih", "İttifak", "Taraf", "Ortak", "Rakipler", "Puan", "Bonus", "AWP", "Sonuç")


class TakimPenceresi(QWidget):
    degisti = Signal()                       # takım eklendi, değişti ya da silindi

    def __init__(self, ana, robotlar, adlar):
        super().__init__(ana)
        self.robot_kimlik, self.adlar = list(robotlar), adlar
        self.no = None                       # açık kayıt (None: yeni takım)
        self.kirli, self._sessiz = False, False
        h0 = QHBoxLayout(self)
        h0.setContentsMargins(0, 0, 0, 0)
        h0.setSpacing(1)
        sol = QWidget()
        sol.setProperty("panel", "1")
        sol.setAttribute(Qt.WA_StyledBackground)
        sol.setFixedWidth(270)
        v = QVBoxLayout(sol)
        v.setContentsMargins(0, 26, 0, 20)
        x = QLabel(C("Takımlar"))
        x.setFont(tema.baslik(24))
        x.setStyleSheet(f"color:{tema.BASLIK}; padding:0 18px 10px 18px")
        v.addWidget(x)
        self.liste = QListWidget()
        self.liste.setProperty("buyuk", "1")
        self.liste.currentItemChanged.connect(self._secildi)
        v.addWidget(self.liste, 1)
        self.bozuk = QLabel()
        self.bozuk.setWordWrap(True)
        self.bozuk.setStyleSheet(f"color:{tema.HATA}; padding:0 18px")
        v.addWidget(self.bozuk)
        self.b_yeni = QPushButton(C("Yeni takım"))
        self.b_yeni.setProperty("ana", "1")
        self.b_yeni.setMinimumHeight(42)
        self.b_yeni.clicked.connect(lambda: self.yeni())
        h = QHBoxLayout()
        h.setContentsMargins(18, 8, 18, 0)
        h.addWidget(self.b_yeni)
        v.addLayout(h)
        h0.addWidget(sol)

        sag = QWidget()
        sag.setProperty("izgara", "1")
        sag.setAttribute(Qt.WA_StyledBackground)
        v = QVBoxLayout(sag)
        v.setContentsMargins(32, 24, 32, 16)
        v.setSpacing(10)
        h = QHBoxLayout()
        self.b_no, self.b_ad = QLabel(), QLabel()
        self.b_no.setFont(tema.baslik(38))
        self.b_ad.setFont(tema.baslik(18))
        for x in (self.b_no, self.b_ad):
            x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(self.b_no)
        h.addSpacing(12)
        h.addWidget(self.b_ad, 1)
        self.mesaj = QLabel()
        self.mesaj.setStyleSheet(f"color:{tema.SOLUK}")
        h.addWidget(self.mesaj)
        self.b_kaydet, self.b_sil = QPushButton(C("Kaydet")), QPushButton(C("Takımı sil"))
        self.b_kaydet.setProperty("ana", "1")
        self.b_kaydet.clicked.connect(lambda: self.kaydet())
        self.b_sil.clicked.connect(lambda: self.sil())
        h.addWidget(self.b_sil)
        h.addWidget(self.b_kaydet)
        v.addLayout(h)
        g = QGridLayout()
        g.setHorizontalSpacing(20)
        g.setVerticalSpacing(4)

        def hucre(k, t, w):
            x = QLabel(C(t))
            x.setStyleSheet(f"color:{tema.SOLUK}; padding-top:6px")
            g.addWidget(x, k // 3 * 2, k % 3)
            g.addWidget(w, k // 3 * 2 + 1, k % 3)
        self.e_no, self.e_ad, self.e_okul, self.e_sehir = (QLineEdit() for _ in range(4))
        self.e_no.setMaxLength(8)
        self.e_no.setPlaceholderText("1234A")
        for k, (t, w) in enumerate((("Takım numarası", self.e_no), ("Takım adı", self.e_ad), ("Okul", self.e_okul), ("Şehir", self.e_sehir))):
            w.textEdited.connect(self._kirlet)
            hucre(k, t, w)
        self.c_oto = {}
        for k, (t, yazi) in enumerate((("sağ", "Sağ otonom (alt duvar)"), ("sol", "Sol otonom (sol duvar)")), 4):
            c = self.c_oto[t] = QComboBox()
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(14)
            c.currentIndexChanged.connect(self._kirlet)
            hucre(k, yazi, c)
        for k in range(3):
            g.setColumnStretch(k, 1)
        v.addLayout(g)
        x = QLabel(C("Robotları"))
        x.setStyleSheet(f"color:{tema.SOLUK}; padding-top:6px")
        v.addWidget(x)
        self.l_robot = QListWidget()
        self.l_robot.setFlow(QListView.LeftToRight)
        self.l_robot.setWrapping(True)
        self.l_robot.setResizeMode(QListView.Adjust)
        self.l_robot.setStyleSheet("QListWidget { background:transparent; } QListWidget::item { border:0; padding:4px 16px 4px 0; }")
        self.l_robot.setFixedHeight(40)
        self.l_robot.itemChanged.connect(self._robot_degisti)
        v.addWidget(self.l_robot)
        n = QLabel(C("Otonom, seçilen projeye bağlıdır: projede kodu değiştirip kaydedince takımın otonomu da değişir. Kayıtlar yalnız bu bilgisayarda durur."))
        n.setWordWrap(True)
        n.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        v.addWidget(n)
        v.addSpacing(10)
        h = QHBoxLayout()
        x = QLabel(C("Maç geçmişi"))
        x.setFont(tema.baslik(18))
        x.setStyleSheet(f"color:{tema.BASLIK}")
        h.addWidget(x)
        h.addSpacing(12)
        self.ozet = QLabel()
        self.ozet.setWordWrap(True)
        self.ozet.setStyleSheet(f"color:{tema.SOLUK}")
        h.addWidget(self.ozet, 1)
        v.addLayout(h)
        self.tablo = tablo(SUTUN, 4)
        for k in range(len(SUTUN)):
            if k != 4:
                self.tablo.horizontalHeader().setSectionResizeMode(k, QHeaderView.ResizeToContents)
        v.addWidget(self.tablo, 1)
        h0.addWidget(sag, 1)
        self.tazele()

    def robotlari_tazele(self, robotlar):
        self.robot_kimlik = list(robotlar)
        if not self.kirli:
            self.tazele()

    # ------------------------------------------------------------ liste
    def tazele(self, sec=None):
        """Takımları diskten yeniden oku (ör. maç bitince). Kaydedilmemiş form değişikliği varsa forma dokunulmaz."""
        takimlar, bozuk = T.tara()
        self.bozuk.setText(C("Okunamayan kayıt:") + " " + ", ".join(bozuk) if bozuk else "")
        self.bozuk.setVisible(bool(bozuk))
        sec = sec or self.no or (takimlar[0].no if takimlar and not self.kirli else None)
        self._liste_kur(takimlar, sec)
        if self.kirli:
            t = next((t for t in takimlar if t.no == self.no), None)
            if t:
                self._gecmis(t)
        else:
            self._forma(next((t for t in takimlar if t.no == sec), None))

    def _liste_kur(self, takimlar, sec):
        self.liste.blockSignals(True)
        self.liste.clear()
        for t in takimlar:
            it = QListWidgetItem(f"{t.no}\n{t.ad}")
            it.setData(Qt.UserRole, t.no)
            self.liste.addItem(it)
            if t.no == sec:
                self.liste.setCurrentItem(it)
        self.liste.blockSignals(False)

    def _secildi(self, it, _=None):
        no = it.data(Qt.UserRole) if it else None
        if no is None or no == self.no:
            return
        if not self.birak():
            self._isaretle()
            return
        # birak() kaydettiyse liste yeniden kuruldu: seçimi tıklanan takıma getir
        try:
            t = T.oku(no)
        except ValueError as e:
            QMessageBox.warning(self, C("Takım açılamadı"), hata(e))
            self.tazele()
            return
        self._forma(t)
        self._isaretle()

    def _isaretle(self):
        """Listede açık kaydı işaretle (yeni takımda hiçbiri)."""
        self.liste.blockSignals(True)
        self.liste.setCurrentRow(next((i for i in range(self.liste.count()) if self.liste.item(i).data(Qt.UserRole) == self.no), -1))
        self.liste.blockSignals(False)

    def yeni(self):
        if self.birak():
            self._forma(None)
            self._isaretle()
            self.e_no.setFocus()

    # ------------------------------------------------------------ form
    def _forma(self, t):
        self._sessiz = True
        self.no = t.no if t else None
        for e, x in ((self.e_no, "no"), (self.e_ad, "ad"), (self.e_okul, "okul"), (self.e_sehir, "sehir")):
            e.setText(getattr(t, x) if t else "")
        self.l_robot.clear()
        secili = t.robotlar if t else []
        for r in self.robot_kimlik + [r for r in secili if r not in self.robot_kimlik]:
            it = QListWidgetItem(self.adlar.get(r, r) if r in self.robot_kimlik else f"{r} ({C('artık kayıtlı değil')})")
            it.setData(Qt.UserRole, r)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Checked if r in secili else Qt.Unchecked)
            it.setSizeHint(QSize(self.fontMetrics().horizontalAdvance(it.text()) + 62, 30))
            self.l_robot.addItem(it)
        for taraf in T.TARAFLAR:
            self._otonom_kur(taraf, t.otonomlar[taraf] if t else None)
        self.b_no.setText(t.no if t else "")
        self.b_no.setVisible(t is not None)
        self.b_ad.setText(t.ad if t else C("Yeni takım"))
        self._gecmis(t)
        self.b_sil.setEnabled(t is not None)
        self._sessiz = False
        self._temiz()

    def secili_robotlar(self):
        return [it.data(Qt.UserRole) for it in (self.l_robot.item(i) for i in range(self.l_robot.count())) if it.checkState() == Qt.Checked]

    def _otonom_kur(self, taraf, sec):
        """Takımın robotlarına uyan otonomlar. sec listede yoksa (proje silinmiş/değişmiş) bağlantı görünür kalır."""
        c, sessiz = self.c_oto[taraf], self._sessiz
        self._sessiz = True
        c.clear()
        c.addItem(C("(seçilmedi)"), None)
        for etiket, b in T.otonom_adaylari(self.secili_robotlar(), taraf):
            c.addItem(etiket, b)
            c.setItemData(c.count() - 1, etiket, Qt.ToolTipRole)
        i = next((i for i in range(1, c.count()) if c.itemData(i) == sec), 0) if sec else 0
        if sec and not i:
            c.addItem(f"{C('kopuk bağlantı')}: {sec.get('proje', '?') if isinstance(sec, dict) else '?'}", sec)
            i = c.count() - 1
            c.setItemData(i, QColor(tema.HATA), Qt.ForegroundRole)
        c.setCurrentIndex(i)
        self._sessiz = sessiz

    def _robot_degisti(self, _):
        if self._sessiz:
            return
        for taraf, c in self.c_oto.items():      # robotu kaldırılan otonom seçimi düşer
            sec = c.currentData()
            uyan = [b for _, b in T.otonom_adaylari(self.secili_robotlar(), taraf)]
            self._otonom_kur(taraf, sec if sec in uyan else None)
        self._kirlet()

    def _kirlet(self, *_):
        if not self._sessiz:
            self.kirli = True
            self.mesaj.setText(C("kaydedilmedi"))

    def _temiz(self):
        self.kirli = False
        self.mesaj.setText("")

    def _gecmis(self, t):
        maclar = list(reversed(t.maclar)) if t else []           # en yeni üstte
        if maclar:
            o = t.ozet()
            self.ozet.setText(C("{m} maç, {g} galibiyet, {b} beraberlik, {k} mağlubiyet, {a} AWP, ortalama {p} puan", m=o["oynadigi"], g=o["galibiyet"],
                                b=o["beraberlik"], k=o["maglubiyet"], a=o["awp"], p=sayi(o["ortalama_puan"], 1))
                              + (", " + C("{n} bonus yok", n=o["bonus_yok"]) if o["bonus_yok"] else ""))
        else:
            self.ozet.setText(C("Bu takım henüz uygulamada maç oynamadı."))
        self.tablo.setRowCount(len(maclar))
        for s, m in enumerate(maclar):
            rakip = m.get("rakipler") or []
            vals = (m.get("tarih", ""), C(m.get("renk", "")), C(m.get("taraf", "")), m.get("ortak") or "-",
                    ", ".join(map(str, rakip)) if isinstance(rakip, (list, tuple)) else str(rakip),
                    f"{m.get('puan', '-')} - {m.get('rakip_puan', '-')}", m.get("bonus", "-"), C("evet") if m.get("awp") else C("hayır"), C(m.get("sonuc", "")))
            for k, x in enumerate(vals):
                it = QTableWidgetItem(str(x))
                renk = {"kazandı": tema.IYI, "kaybetti": tema.HATA}.get(m.get("sonuc")) if k == 8 else \
                    {"kırmızı": tema.KIRMIZI_YAZI, "mavi": tema.MAVI_YAZI}.get(m.get("renk")) if k == 1 else None
                if renk:
                    it.setForeground(QColor(renk))
                self.tablo.setItem(s, k, it)

    # ------------------------------------------------------------ kaydet / sil
    def kaydet(self):
        try:
            no = T.no_duzelt(self.e_no.text())
            if not self.e_ad.text().strip():
                raise ValueError(C("Takım adını yazın."))
            t = T.oku(self.no) if self.no else T.Takim(no)       # geçmiş diskten: pencere açıkken biten maç silinmesin
            t.no, t.ad, t.okul, t.sehir = no, self.e_ad.text().strip(), self.e_okul.text().strip(), self.e_sehir.text().strip()
            t.robotlar = self.secili_robotlar()
            t.otonomlar = {x: c.currentData() for x, c in self.c_oto.items()}
            t.kaydet(yeni=self.no is None, eski_no=self.no)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, C("Takım kaydedilmedi"), hata(e))
            return False
        self.kirli = False
        self.no = no
        self.tazele()
        self.mesaj.setText(C("Kaydedildi: {yol}", yol=no))
        self.degisti.emit()
        return True

    def sil(self):
        if self.no is None:
            return
        n = self.tablo.rowCount()
        c = QMessageBox.question(self, C("Takımı sil"), C("{no} numaralı takım silinsin mi?", no=self.no) + "\n\n"
                                 + (C("{n} maçlık geçmişi de silinir.", n=n) + " " if n else "") + C("Bu işlem geri alınamaz. Bağlı projeler ve robotlar silinmez."),
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if c != QMessageBox.Yes:
            return
        try:
            T.sil(self.no)
        except OSError as e:
            QMessageBox.warning(self, C("Takım silinemedi"), str(e))
            return
        self.no, self.kirli = None, False
        self.tazele()
        self.degisti.emit()

    def birak(self):
        """Formdan ayrılmadan önce: kaydedilmemiş değişikliği sor. False: vazgeçildi."""
        if not self.kirli:
            return True
        c = QMessageBox.question(self, C("Kaydedilmemiş değişiklik"), C("{ad}: değişiklikler kaydedilsin mi?", ad=self.no or C("Yeni takım")),
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if c == QMessageBox.Save:
            return self.kaydet()
        if c == QMessageBox.Discard:
            self._temiz()
            return True
        return False
