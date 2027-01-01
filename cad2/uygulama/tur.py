"""Kısa tanıtım turu: ekranın ilgili yerini aydınlatır, yanında ne işe yaradığını yazar. İstendiği an geçilir (Esc)."""
from PySide6.QtCore import QEvent, QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QRegion
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from uygulama import tema
from uygulama.dil import C

# (sayfa, hedef, başlık, metin)
ADIMLAR = (
    ("ana", lambda a: a.menu["ana"].parentWidget(), "Her şey bu menüde", "Sekiz bölüm var: ana sayfa, kod, maç, Skills, otonom üretici, robotlar, takımlar ve gerçek maçlar. Kılavuz ve ayarlar altta."),
    ("kod", lambda a: a.saha, "Saha", "Robotlar kodunu burada fizik simülasyonunda oynar. Sol sürükle döndürür, tekerlek yakınlaştırır."),
    ("kod", lambda a: a.kod_alani, "Kod", "Her robotun kodu ayrı panelde. Çalışan satır sarı yanar. Bir sayıyı değiştirip durursan maç baştan oynar."),
    ("kod", lambda a: a.alt_yigin, "Zaman akışı", "Her blok bir görev. Koddaki etiket aynı numarayı taşır: bloğa tıkla, o görevin satırları işaretlensin. Zamana tıklarsan maç o ana sarılır."),
    ("kod", lambda a: a.skor, "Skor ve AWP", "Puan, süre ve AWP için eksik kalanlar. AWP alınamazsa nedeni burada yazar."),
    ("kod", lambda a: a.menu["mac"], "Rakibe karşı", "Maç bölümünde dört robot aynı sahada oynar. Otonom üretici ise otonomu senin yerine arayıp kodunu yazar."),
    ("kod", lambda a: a.menu["sk"], "Skills", "Tek robotla 60 saniyelik otonom burada oynanır. Örnekler hazır; kendi Skills projeni de buradan açabilirsin."),
    ("ana", lambda a: a.menu["kil"], "Takılırsan", "Kılavuzda kısayollar, desteklenen komutlar ve sorun giderme var. Bu turu oradan yeniden açabilirsin."),
)


class Tur(QWidget):
    def __init__(self, ana):
        super().__init__(ana)
        self.ana, self.i = ana, 0
        self.yer = QRect()
        self.kart = QFrame(self)
        self.kart.setObjectName("kart")
        self.kart.setStyleSheet(f"#kart {{ background:{tema.PANEL}; border:1px solid {tema.KENAR}; }}")
        self.kart.setFixedWidth(370)
        v = QVBoxLayout(self.kart)
        v.setContentsMargins(22, 18, 22, 18)
        self.no, self.bas, self.metin = QLabel(), QLabel(), QLabel()
        self.no.setStyleSheet(f"color:{tema.SOLUK}")
        self.bas.setFont(tema.baslik(20))
        self.bas.setStyleSheet(f"color:{tema.BASLIK}")
        self.metin.setFont(tema.metin(15))
        self.metin.setWordWrap(True)
        for x in (self.no, self.bas, self.metin):
            v.addWidget(x)
        v.addSpacing(10)
        h = QHBoxLayout()
        self.b_gec, self.b_geri, self.b_ileri = QPushButton(C("Turu geç")), QPushButton(C("Geri")), QPushButton()
        self.b_ileri.setProperty("ana", "1")
        self.b_gec.clicked.connect(lambda: self.bitir())
        self.b_geri.clicked.connect(lambda: self.git(self.i - 1))
        self.b_ileri.clicked.connect(lambda: self.git(self.i + 1))
        h.addWidget(self.b_gec)
        h.addStretch()
        h.addWidget(self.b_geri)
        h.addWidget(self.b_ileri)
        v.addLayout(h)
        ana.installEventFilter(self)
        self.setGeometry(ana.rect())
        self.show()
        self.setFocusPolicy(Qt.StrongFocus)
        self.git(0)

    def git(self, i):
        if i >= len(ADIMLAR):
            return self.bitir()
        self.i = max(0, i)
        sayfa, _, b, m = ADIMLAR[self.i]
        if not self.ana.sayfa(sayfa):
            return self.bitir()
        if sayfa == "kod":
            self.ana.alt_yigin.setCurrentIndex(0)
        self.no.setText(f"{self.i + 1} / {len(ADIMLAR)}")
        self.bas.setText(C(b))
        self.metin.setText(C(m))
        self.b_geri.setVisible(self.i > 0)
        self.b_ileri.setText(C("Bitir") if self.i == len(ADIMLAR) - 1 else C("İleri"))
        self.raise_()
        self.setFocus()
        QTimer.singleShot(0, self.yerlestir)            # sayfa düzeni otursun

    def yerlestir(self):
        self.setGeometry(self.ana.rect())
        w = ADIMLAR[self.i][1](self.ana)
        self.yer = QRect(w.mapTo(self.ana, QPoint(0, 0)), w.size())
        en = self.kart.width()
        self.kart.resize(en, self.kart.layout().heightForWidth(en) if self.kart.layout().hasHeightForWidth() else self.kart.sizeHint().height())
        k, y, B = self.kart.size(), self.yer, 16
        aday = (QPoint(y.right() + B, y.top() + min(40, max(0, (y.height() - k.height()) // 2))), QPoint(y.left() - k.width() - B, y.top() + 40),
                QPoint(y.left() + 20, y.top() - k.height() - B), QPoint(y.left() + 20, y.bottom() + B))
        ic = self.rect().adjusted(8, 8, -8, -8)
        p = next((q for q in aday if ic.contains(QRect(q, k))), None)
        if p is None:                                    # sığmadı: ekranın içine çek
            q = aday[0]
            p = QPoint(max(8, min(q.x(), self.width() - k.width() - 8)), max(8, min(q.y(), self.height() - k.height() - 8)))
        self.kart.move(p)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setClipRegion(QRegion(self.rect()) - QRegion(self.yer))
        p.fillRect(self.rect(), QColor(5, 7, 10, 175))
        p.setClipping(False)
        p.setPen(QColor("#ffffff"))
        p.drawRect(self.yer.adjusted(0, 0, -1, -1))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.bitir()
        elif e.key() in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter):
            self.git(self.i + 1)
        elif e.key() == Qt.Key_Left:
            self.git(self.i - 1)

    def mousePressEvent(self, e):
        e.accept()                                       # arkadaki pencereye geçmesin

    def eventFilter(self, o, e):
        if e.type() == QEvent.Resize:
            QTimer.singleShot(0, self.yerlestir)
        return False

    def bitir(self):
        self.ana.removeEventFilter(self)
        self.ana.ayar_yaz("tur_goruldu", True)
        self.ana._tur = None
        self.hide()
        self.deleteLater()
