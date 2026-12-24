"""Takımlar penceresi: takım kaydet/düzenle/sil, robotlarını ve sağ/sol otonomunu seç, maç geçmişini gör. Kayıt yalnız bu bilgisayarda."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QPushButton, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from uygulama import tema
from vexsim import takim as T

SUTUN = ("Tarih", "İttifak", "Taraf", "Ortak", "Rakipler", "Puan", "Bonus", "AWP", "Sonuç")
SONUC_RENK = {"kazandı": tema.IYI, "kaybetti": tema.HATA}


class TakimPenceresi(QDialog):
    degisti = Signal()                       # takım eklendi, değişti ya da silindi

    def __init__(self, ana, robotlar, adlar):
        super().__init__(ana)
        self.robot_kimlik, self.adlar = list(robotlar), adlar
        self.no = None                       # açık kayıt (None: yeni takım)
        self.kirli, self._sessiz = False, False
        self.setWindowTitle("Takımlar")
        self.resize(1080, 640)
        ana_v = QVBoxLayout(self)
        bol = QSplitter(Qt.Horizontal)
        ana_v.addWidget(bol, 1)

        sol = QWidget()
        v = QVBoxLayout(sol)
        v.setContentsMargins(0, 0, 0, 0)
        self.liste = QListWidget()
        self.liste.currentItemChanged.connect(self._secildi)
        v.addWidget(self.liste, 1)
        self.bozuk = QLabel()
        self.bozuk.setWordWrap(True)
        self.bozuk.setStyleSheet(f"color:{tema.HATA}")
        v.addWidget(self.bozuk)
        self.b_yeni = QPushButton("+ Yeni takım")
        self.b_yeni.clicked.connect(self.yeni)
        v.addWidget(self.b_yeni)
        bol.addWidget(sol)

        sag = QWidget()
        v = QVBoxLayout(sag)
        v.setContentsMargins(0, 0, 0, 0)
        f = QFormLayout()
        self.e_no, self.e_ad, self.e_okul, self.e_sehir = (QLineEdit() for _ in range(4))
        self.e_no.setMaxLength(8)
        self.e_no.setPlaceholderText("1234A")
        for t, w in (("Takım numarası", self.e_no), ("Takım adı", self.e_ad), ("Okul", self.e_okul), ("Şehir", self.e_sehir)):
            w.textEdited.connect(self._kirlet)
            f.addRow(t, w)
        self.l_robot = QListWidget()
        self.l_robot.setMaximumHeight(96)
        self.l_robot.itemChanged.connect(self._robot_degisti)
        f.addRow("Robotları", self.l_robot)
        self.c_oto = {}
        for t, yazi in (("sağ", "Sağ otonom (alt duvar)"), ("sol", "Sol otonom (sol duvar)")):
            c = self.c_oto[t] = QComboBox()
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(30)
            c.currentIndexChanged.connect(self._kirlet)
            f.addRow(yazi, c)
        v.addLayout(f)
        n = QLabel("Otonom, seçilen projeye bağlıdır: projede kodu değiştirip kaydedince takımın otonomu da değişir.")
        n.setWordWrap(True)
        n.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(n)
        h = QHBoxLayout()
        self.b_kaydet, self.b_sil = QPushButton("Kaydet"), QPushButton("Takımı sil...")
        self.b_kaydet.clicked.connect(self.kaydet)
        self.b_sil.clicked.connect(self.sil)
        for b in (self.b_yeni, self.b_kaydet, self.b_sil):
            b.setAutoDefault(False)
        h.addWidget(self.b_kaydet)
        h.addWidget(self.b_sil)
        self.mesaj = QLabel()
        h.addWidget(self.mesaj, 1)
        v.addLayout(h)
        self.ozet = QLabel()
        self.ozet.setWordWrap(True)
        self.ozet.setStyleSheet(f"color:{tema.BILGI}")
        v.addWidget(self.ozet)
        self.tablo = QTableWidget(0, len(SUTUN))
        self.tablo.setHorizontalHeaderLabels(SUTUN)
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.verticalHeader().hide()
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        v.addWidget(self.tablo, 1)
        bol.addWidget(sag)
        bol.setSizes([260, 820])
        self.tazele()

    # ------------------------------------------------------------ liste
    def tazele(self, sec=None):
        """Takımları diskten yeniden oku (ör. maç bitince). Kaydedilmemiş form değişikliği varsa forma dokunulmaz."""
        takimlar, bozuk = T.tara()
        self.bozuk.setText("Okunamayan kayıt: " + ", ".join(bozuk) if bozuk else "")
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
            it = QListWidgetItem(f"{t.no}  {t.ad}")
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
            QMessageBox.warning(self, "Takım açılamadı", str(e))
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
            it = QListWidgetItem(self.adlar.get(r, r) if r in self.robot_kimlik else f"{r} (artık kayıtlı değil)")
            it.setData(Qt.UserRole, r)
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            it.setCheckState(Qt.Checked if r in secili else Qt.Unchecked)
            self.l_robot.addItem(it)
        for taraf in T.TARAFLAR:
            self._otonom_kur(taraf, t.otonomlar[taraf] if t else None)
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
        c.addItem("(seçilmedi)", None)
        for etiket, b in T.otonom_adaylari(self.secili_robotlar(), taraf):
            c.addItem(etiket, b)
            c.setItemData(c.count() - 1, etiket, Qt.ToolTipRole)
        i = next((i for i in range(1, c.count()) if c.itemData(i) == sec), 0) if sec else 0
        if sec and not i:
            c.addItem(f"⚠ kopuk bağlantı: {sec.get('proje', '?') if isinstance(sec, dict) else '?'}", sec)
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
            self.setWindowTitle("* Takımlar")
            self.mesaj.setText("")

    def _temiz(self):
        self.kirli = False
        self.setWindowTitle("Takımlar")
        self.mesaj.setText("")

    def _gecmis(self, t):
        maclar = list(reversed(t.maclar)) if t else []           # en yeni üstte
        if maclar:
            o = t.ozet()
            self.ozet.setText(f"{o['oynadigi']} maç: {o['galibiyet']} galibiyet, {o['beraberlik']} beraberlik, {o['maglubiyet']} mağlubiyet"
                              + (f", {o['bonus_yok']} bonus yok" if o["bonus_yok"] else "")
                              + f"  |  AWP {o['awp']}  |  ortalama {o['ortalama_puan']:.1f} puan")
        else:
            self.ozet.setText("Bu takım henüz uygulamada maç oynamadı.")
        self.tablo.setRowCount(len(maclar))
        for s, m in enumerate(maclar):
            rakip = m.get("rakipler") or []
            vals = (m.get("tarih", ""), m.get("renk", ""), m.get("taraf", ""), m.get("ortak") or "-",
                    ", ".join(map(str, rakip)) if isinstance(rakip, (list, tuple)) else str(rakip),
                    f"{m.get('puan', '-')} - {m.get('rakip_puan', '-')}", m.get("bonus", "-"), "evet" if m.get("awp") else "hayır", m.get("sonuc", ""))
            for k, x in enumerate(vals):
                it = QTableWidgetItem(str(x))
                if k == 8 and x in SONUC_RENK:
                    it.setForeground(QColor(SONUC_RENK[x]))
                self.tablo.setItem(s, k, it)

    # ------------------------------------------------------------ kaydet / sil
    def kaydet(self):
        try:
            no = T.no_duzelt(self.e_no.text())
            if not self.e_ad.text().strip():
                raise ValueError("Takım adını yazın.")
            t = T.oku(self.no) if self.no else T.Takim(no)       # geçmiş diskten: pencere açıkken biten maç silinmesin
            t.no, t.ad, t.okul, t.sehir = no, self.e_ad.text().strip(), self.e_okul.text().strip(), self.e_sehir.text().strip()
            t.robotlar = self.secili_robotlar()
            t.otonomlar = {x: c.currentData() for x, c in self.c_oto.items()}
            t.kaydet(yeni=self.no is None, eski_no=self.no)
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Takım kaydedilmedi", str(e))
            return False
        self.kirli = False
        self.no = no
        self.tazele()
        self.mesaj.setText(f"Kaydedildi: {no}")
        self.degisti.emit()
        return True

    def sil(self):
        if self.no is None:
            return
        n = self.tablo.rowCount()
        c = QMessageBox.question(self, "Takımı sil", f"{self.no} numaralı takım silinsin mi?\n\n"
                                 + (f"{n} maçlık geçmişi de silinir. " if n else "") + "Bu işlem geri alınamaz. Bağlı projeler ve robotlar silinmez.",
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if c != QMessageBox.Yes:
            return
        try:
            T.sil(self.no)
        except OSError as e:
            QMessageBox.warning(self, "Takım silinemedi", str(e))
            return
        self.no, self.kirli = None, False
        self.tazele()
        self.degisti.emit()

    def birak(self):
        """Formdan ayrılmadan önce: kaydedilmemiş değişikliği sor. False: vazgeçildi."""
        if not self.kirli:
            return True
        c = QMessageBox.question(self, "Kaydedilmemiş değişiklik", f"{self.no or 'Yeni takım'}: değişiklikler kaydedilsin mi?",
                                 QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel, QMessageBox.Save)
        if c == QMessageBox.Save:
            return self.kaydet()
        if c == QMessageBox.Discard:
            self._temiz()
            return True
        return False

    def done(self, r):                       # Kapat düğmesi, Esc
        if self.birak():
            super().done(r)

    def closeEvent(self, e):
        if self.birak():
            e.accept()
        else:
            e.ignore()
