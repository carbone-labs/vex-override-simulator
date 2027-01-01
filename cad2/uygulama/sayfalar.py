"""Ana sayfa, Robotlar, Kılavuz ve Ayarlar sayfaları."""
import json
import math
import os

from PySide6.QtCore import QRectF, Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QMessageBox, QPushButton, QScrollArea, QSizePolicy, QStackedWidget, QTableWidgetItem, QTextBrowser, QToolButton,
                               QVBoxLayout, QWidget)

from uygulama import dil, tema
from uygulama.dil import C, sayi
from uygulama.kilavuz_metni import KONULAR
from uygulama.saha import KAMERALAR
from vexsim import olcum as olcumler
from vexsim.yer import ORNEKLER, PROJELER, ornek_awp, ornekler

GORSEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gorsel")
ORNEK = ornek_awp()


def yazi(t, px=14, renk=None, baslik=False, sar=False):
    x = QLabel(t)
    x.setFont(tema.baslik(px) if baslik else tema.metin(px))
    x.setStyleSheet(f"color:{renk or (tema.BASLIK if baslik else tema.YAZI)}")
    x.setWordWrap(sar)
    if baslik:                                           # Bahnschrift: İ, Ö, Ü noktaları kırpılmasın
        x.setContentsMargins(0, max(2, px // 6), 0, 0)
    return x


def dugme(t, fn, ana=False, yuk=34):
    b = QPushButton(t)
    if ana:
        b.setProperty("ana", "1")
    b.setMinimumHeight(yuk)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda: fn())
    return b


def cizgi():
    c = QFrame()
    c.setFixedHeight(1)
    c.setStyleSheet(f"background:{tema.CIZGI}")
    return c


class Resim(QWidget):
    """Alanı dolduran resim (oranı korunur, taşan kısım kırpılır)."""

    def __init__(self, ad, yatay=.5, dikey=.5):
        super().__init__()
        self.pm = QPixmap(os.path.join(GORSEL, ad)) if ad else QPixmap()
        self.yatay, self.dikey = yatay, dikey

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tema.PANEL))
        if self.pm.isNull():
            return
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        W, H, w, h = self.width(), self.height(), self.pm.width(), self.pm.height()
        k = max(W / w, H / h)
        p.drawPixmap(QRectF(0, 0, W, H), self.pm, QRectF((w - W / k) * self.yatay, (h - H / k) * self.dikey, W / k, H / k))


def kaydirma(ic):
    a = QScrollArea()
    a.setWidgetResizable(True)
    a.setFrameShape(QFrame.NoFrame)
    a.setWidget(ic)
    return a


def sol_panel(baslik, en=280):
    w = QWidget()
    w.setProperty("panel", "1")
    w.setAttribute(Qt.WA_StyledBackground)
    w.setFixedWidth(en)
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 26, 0, 20)
    x = yazi(baslik, 24, baslik=True)
    x.setContentsMargins(18, 4, 18, 10)
    v.addWidget(x)
    return w, v


# =============================================================================== ana sayfa
class AnaSayfa(QWidget):
    """Solda açık projenin ölçülü yerleşim planı; sağda başlangıç ve son projeler; altta işlere kısa yollar."""

    def __init__(self, ana):
        super().__init__(ana)
        self.ana = ana
        self.setProperty("izgara", "1")
        self.setAttribute(Qt.WA_StyledBackground)
        v = QVBoxLayout(self)
        v.setContentsMargins(24, 24, 24, 20)
        v.setSpacing(18)
        ust = QHBoxLayout()
        ust.setSpacing(32)
        from uygulama.plan import Plan
        self.plan = Plan()
        self.plan.setCursor(Qt.PointingHandCursor)
        self.plan.setToolTip(C("Açık projenin başlangıç yerleri. Tıkla: projeyi aç."))
        self.plan.tiklandi.connect(lambda: ana.sayfa("kod"))
        ust.addWidget(self.plan, 60)
        sag = QVBoxLayout()
        sag.setSpacing(0)
        x = yazi(C("Otonomunu sahaya çıkmadan dene"), 34, baslik=True, sar=True)
        sag.addWidget(x)
        sag.addSpacing(8)
        sag.addWidget(yazi(C("VEXcode kodunu yaz, robotun fizik simülasyonunda 15 saniyeyi oynasın. Puan, AWP ve cezalar Override kılavuzu v2.1'e göre hesaplanır. Sürüş ve çarpışma fizikle hesaplanır; kıskacın tutması bir kuraldır."), 15, sar=True))
        sag.addSpacing(16)
        dh = QHBoxLayout()
        dh.setSpacing(8)
        dh.addWidget(dugme(C("Örnek otonomu izle"), self.ornek_izle, True, 40))
        dh.addWidget(dugme(C("Kısa tanıtım turu"), ana.tur_baslat, yuk=40))
        dh.addStretch()
        sag.addLayout(dh)
        sag.addSpacing(26)
        dh = QHBoxLayout()
        dh.setSpacing(8)
        dh.addWidget(yazi(C("Son projeler"), 18, baslik=True), 1)
        dh.addWidget(dugme(C("Yeni proje"), ana.yeni_proje, yuk=30))
        dh.addWidget(dugme(C("Klasörden aç"), ana.proje_sec, yuk=30))
        sag.addLayout(dh)
        sag.addSpacing(4)
        from uygulama.mac_pencere import tablo
        self.tablo = tablo(("Proje", "Son sonuç"), 0)
        self.tablo.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.tablo.setCursor(Qt.PointingHandCursor)
        self.tablo.cellClicked.connect(lambda s, _: self.ac(s))
        sag.addWidget(self.tablo, 1)
        ust.addLayout(sag, 40)
        v.addLayout(ust, 1)
        alt = QWidget()
        alt.setProperty("panel", "1")
        alt.setAttribute(Qt.WA_StyledBackground)
        g = QGridLayout(alt)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(0)
        for k, (t, a, fn) in enumerate((("Kendi robotumu eklemek", "STEP ya da STL dosyasından", lambda: ana.sayfa("rob")),
                                        ("Otonomu programa yazdırmak", "İki robot için plan ve kod", lambda: ana.sayfa("ur")),
                                        ("Rakibe karşı denemek", "2'ye 2 maç, canlı", lambda: ana.sayfa("mac")),
                                        ("Skills çalışmak", "60 saniye, tek robot", lambda: ana.sayfa("sk")),
                                        ("Takımları kaydetmek", "Robotlar, otonomlar, maç geçmişi", lambda: ana.sayfa("tak")),
                                        ("Nasıl kullanıldığını öğrenmek", "Kılavuz ve kısayollar", lambda: ana.sayfa("kil")))):
            b = QPushButton(f"{C(t)}\n{C(a)}")
            b.setProperty("satir", "1")
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(56)
            b.clicked.connect(lambda _, fn=fn: fn())
            g.addWidget(b, k // 3, k % 3)
        v.addWidget(alt)

    def tazele(self):
        """Son açılan projeler; azsa örneklerle tamamlanır."""
        from uygulama.ana import ROBOT_AD
        L = self.ana.son_projeler()
        var = {os.path.normcase(x["klasor"]) for x in L}
        kok = ORNEKLER
        for d in sorted(ornekler(), key=lambda d: "AWP" not in d):
            k = os.path.join(kok, d)
            if len(L) >= 5 or os.path.normcase(k) in var:
                continue
            try:
                with open(os.path.join(k, "proje.json"), encoding="utf8") as f:
                    v = json.load(f)
                L.append(dict(klasor=k, ad=v["ad"], robotlar=[r["robot"] for r in v["robotlar"]], sonuc=None))
            except (OSError, ValueError, KeyError):
                continue
        self.liste = L
        from uygulama import plan
        self.ana.ayak_izleri()
        self.plan.goster(self.ana.pr.robotlar, plan.kunye(self.ana.pr, ROBOT_AD, self.ana.son_sonuc()), ROBOT_AD)
        self.tablo.setRowCount(len(L))
        for s, x in enumerate(L):
            r = x.get("sonuc")
            son = C("henüz çalıştırılmadı") if not r else C("{p} puan", p=r["puan"]) + (", AWP" if r["awp"] else "")
            for k, t in enumerate((C(x["ad"]), son)):
                it = QTableWidgetItem(t)
                it.setToolTip(", ".join(ROBOT_AD.get(q, q) for q in x.get("robotlar") or ()) + "\n" + x["klasor"])
                if k == 1 and not r:
                    it.setForeground(QColor(tema.SOLUK))
                self.tablo.setItem(s, k, it)
            self.tablo.setRowHeight(s, 38)
        self.tablo.clearSelection()

    def ac(self, s):
        k = self.liste[s]["klasor"]
        if os.path.normcase(os.path.abspath(k)) == os.path.normcase(os.path.abspath(self.ana.pr.klasor)) or self.ana.proje_ac(k):
            self.ana.sayfa("kod")

    def ornek_izle(self):
        if self.ana.proje_ac(ORNEK):
            self.ana.sayfa("kod")
            self.ana.calistir()


# =============================================================================== robotlar
HAZIR = dict(
    assembly2=("assembly2.jpg", (("Sürüş", "6 teker, taraf başına 2 motor, tekerde 200 rpm"), ("En yüksek hız", "0,73 m/s"), ("Kaldırma", "DR4B, 4 motor"),
                                 ("Kıskaç", "Pnömatik, 155 ile 694 mm arası"), ("Kütle", "4,6 kg"))),
    axon=("axon.jpg", (("Sürüş", "4 teker, taraf başına 2 motor, tekerde 150 rpm"), ("En yüksek hız", "0,55 m/s"), ("Kaldırma", "Dikey, 2 motor; dönen kafa"),
                       ("Kıskaç", "Pnömatik"), ("Kütle", "6,1 kg"))),
    ornek_robot=("ornek.jpg", (("Sürüş", "6 teker, taraf başına 2 motor, tekerde 200 rpm"), ("Kaldırma", "Asansör, 2 motor"), ("Kıskaç", "Pnömatik, 160 ile 560 mm arası"),
                               ("Kütle", "5,5 kg"))))


class Robotlar(QWidget):
    def __init__(self, ana):
        super().__init__(ana)
        self.ana = ana
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(1)
        w, v = sol_panel(C("Robotlar"), 260)
        self.liste = QListWidget()
        self.liste.setProperty("buyuk", "1")
        self.liste.currentRowChanged.connect(self._secildi)
        v.addWidget(self.liste, 1)
        k = QVBoxLayout()
        k.setContentsMargins(18, 8, 18, 0)
        k.addWidget(dugme(C("CAD'den robot ekle"), ana.robot_ekle, True, 42))
        k.addWidget(yazi(C("STEP, STP ya da STL"), 13, tema.SOLUK))
        k.addWidget(dugme(C("CAD'siz robot kur"), ana.basit_robot))
        k.addWidget(dugme(C("Paylaşılan robotu aç"), ana.paylasilan_ac))
        v.addLayout(k)
        h.addWidget(w)
        orta = QWidget()
        v = QVBoxLayout(orta)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.resim = Resim("assembly2.jpg")
        v.addWidget(self.resim, 1)
        self.bos = QLabel()
        self.bos.setAlignment(Qt.AlignCenter)
        self.bos.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(self.bos, 1)
        ic = QWidget()
        iv = QVBoxLayout(ic)
        iv.setContentsMargins(28, 20, 28, 16)
        ust = QHBoxLayout()
        self.ad = yazi("", 28, baslik=True)
        ust.addWidget(self.ad, 1)
        ust.addWidget(dugme(C("Gerçek ölçüm..."), self.olcum))
        self.b_duzenle = dugme(C("Düzenle..."), self.duzenle)
        ust.addWidget(self.b_duzenle)
        self.b_paylas = dugme(C("Paylaş..."), self.paylas)
        ust.addWidget(self.b_paylas)
        ust.addWidget(dugme(C("Sahada dene"), self.dene))
        iv.addLayout(ust)
        self.alt = yazi("", 14, tema.SOLUK, sar=True)
        iv.addWidget(self.alt)
        iv.addSpacing(8)
        self.oz = QGridLayout()
        self.oz.setVerticalSpacing(9)
        self.oz.setColumnStretch(1, 1)
        self.oz.setHorizontalSpacing(40)
        iv.addLayout(self.oz)
        v.addWidget(ic)
        h.addWidget(orta, 1)
        sag = QWidget()
        sag.setProperty("panel", "1")
        sag.setAttribute(Qt.WA_StyledBackground)
        sag.setFixedWidth(320)
        v = QVBoxLayout(sag)
        v.setContentsMargins(24, 28, 24, 16)
        v.addWidget(yazi(C("Yeni robot kaydı"), 18, baslik=True))
        v.addWidget(yazi(C("Program önerir, sen onaylarsın."), 14, tema.SOLUK))
        v.addSpacing(10)
        for n, (t, a) in enumerate((("CAD dosyasını aç", "Büyük montajda birkaç dakika sürebilir"), ("Yön ve tekerler", "Robotun önünü ve tekerleri seç"),
                                    ("Sürüş", "Motor, kartuş, dişli oranı, portlar"), ("Kaldırma", "Tek kol, 4 bar, DR4B ya da asansör"),
                                    ("Kıskaç", "Pnömatik ya da motorlu, açık ve kapalı duruş"), ("Kaydet ve sahada dene", "Hazır kod şablonuyla açılır")), 1):
            s = QHBoxLayout()
            x = yazi(str(n), 18, baslik=True)
            x.setFixedWidth(28)
            x.setAlignment(Qt.AlignTop)
            s.addWidget(x)
            m = QVBoxLayout()
            m.setSpacing(0)
            y = yazi(C(t), 15, tema.BASLIK)
            y.setFont(tema.metin(15, True))
            m.addWidget(y)
            m.addWidget(yazi(C(a), 13, tema.SOLUK, sar=True))
            s.addLayout(m, 1)
            v.addLayout(s)
            v.addWidget(cizgi())
        v.addStretch()
        h.addWidget(sag)

    def tazele(self):
        from uygulama.ana import ROBOT_AD, robot_listesi
        self.kimlik = robot_listesi()
        i = max(0, self.liste.currentRow())
        self.liste.blockSignals(True)
        self.liste.clear()
        for r in self.kimlik:
            self.liste.addItem(QListWidgetItem(f"{ROBOT_AD[r]}\n{C('hazır robot') if r in HAZIR else C('kayıtlı robot')}"))
        self.liste.setCurrentRow(min(i, len(self.kimlik) - 1))
        self.liste.blockSignals(False)
        self._secildi(self.liste.currentRow())

    def robotlari_tazele(self, _):
        self.tazele()

    def _secildi(self, i):
        if not 0 <= i < len(self.kimlik):
            return
        from uygulama.ana import ROBOT_AD
        from uygulama.robot_kayit import cadsiz, duzenlenebilir
        r = self.kimlik[i]
        self.ad.setText(ROBOT_AD[r])
        if r in HAZIR:
            resim, oz = HAZIR[r]
            self.resim.pm = QPixmap(os.path.join(GORSEL, resim))
            self.alt.setText(C("Hazır örnek robot. Gerçek bir robotun CAD'i değildir.") if r == "ornek_robot" else C("Hazır robot. Değerlerin bir kısmı tahmindir."))
            oz = [(C(a), C(b)) for a, b in oz]
        else:
            resim = None
            self.alt.setText(C("Ölçülerden kuruldu, CAD'i yok.") if cadsiz(r) else C("CAD'den kaydedildi."))
            oz = self._ozellik(r)
        o = olcumler.oku(r)
        oz = oz + [(C("Gerçek ölçüm"), C("Yok") if not o else C("Kullanılıyor") if o.get("acik") else C("Kayıtlı ama kapalı"))]
        self.b_paylas.setVisible(r not in HAZIR)
        self.b_duzenle.setVisible(r not in HAZIR and duzenlenebilir(r))
        self.resim.setVisible(resim is not None)
        self.bos.setVisible(resim is None)
        self.bos.setText(C("Görmek için sahada dene."))
        self.resim.update()
        while self.oz.count():
            w = self.oz.takeAt(0).widget()
            w.hide()
            w.deleteLater()
        for k, (a, b) in enumerate(oz):
            self.oz.addWidget(yazi(a, 14, tema.SOLUK), k, 0)
            self.oz.addWidget(yazi(b, 14, sar=True), k, 1)

    @staticmethod
    def _ozellik(r):
        from vexsim.kayit.hareket import TURLER
        from vexsim.robots import kayitli
        try:
            v = kayitli.oku(r)
            s, T = v["surus"], v["tekerler"]
            rpm = int(s["kartus"]) * s["motor_dis"] / s["teker_dis"]
            kal, kis = v.get("kaldirma") or {}, v.get("kiskac")
            return [(C("Sürüş"), C("{t} teker, taraf başına {m} motor, tekerde {r} rpm", t=len(T), m=s["adet"], r=f"{rpm:.0f}")),
                    (C("En yüksek hız"), f"{sayi(rpm / 60 * math.pi * T[0]['cap'], 2)} m/s"), (C("Kaldırma"), C(TURLER.get(kal.get("tur"), "Kaldırma yok"))),
                    (C("Kıskaç"), C(dict(pnomatik="Pnömatik", motorlu="Motorlu").get((kis or {}).get("tur"), "Kıskaç yok"))), (C("Kütle"), f"{sayi(v['kutle'], 1)} kg")]
        except (OSError, ValueError, KeyError, IndexError) as e:
            return [(C("Kayıt okunamadı:"), str(e))]

    def olcum(self):
        i = self.liste.currentRow()
        if 0 <= i < len(self.kimlik) and self.ana.olcum_ac(self.kimlik[i]):
            self._secildi(i)

    def duzenle(self):
        i = self.liste.currentRow()
        if 0 <= i < len(self.kimlik):
            self.ana.robot_ekle(duzenle=self.kimlik[i])

    def paylas(self):
        i = self.liste.currentRow()
        if 0 <= i < len(self.kimlik):
            self.ana.robot_paylas(self.kimlik[i])

    def dene(self):
        i = self.liste.currentRow()
        if 0 <= i < len(self.kimlik):
            r = self.kimlik[i]
            if r in HAZIR:
                if self.ana.proje_ac(ORNEK):
                    self.ana.sayfa("kod")
            else:
                self.ana.deneme_projesi(r)


# =============================================================================== kılavuz
class Kilavuz(QWidget):
    def __init__(self, ana):
        super().__init__(ana)
        self.ana = ana
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(1)
        w, v = sol_panel(C("Kılavuz"))
        self.ara = QLineEdit()
        self.ara.setPlaceholderText(C("Kılavuzda ara"))
        self.ara.setClearButtonEnabled(True)
        self.ara.textChanged.connect(self._ara)
        k = QHBoxLayout()
        k.setContentsMargins(18, 0, 18, 6)
        k.addWidget(self.ara)
        v.addLayout(k)
        self.liste = QListWidget()
        self.liste.setProperty("buyuk", "1")
        self.konu = {k: d[dil.DIL] for k, d in KONULAR}
        for k, (b, _) in self.konu.items():
            it = QListWidgetItem(b)
            it.setData(Qt.UserRole, k)
            self.liste.addItem(it)
        self.liste.currentItemChanged.connect(self._goster)
        v.addWidget(self.liste, 1)
        self.yok = yazi(C("Bu kelime kılavuzda geçmiyor."), 14, tema.SOLUK, sar=True)
        self.yok.setContentsMargins(18, 0, 18, 0)
        self.yok.hide()
        v.addWidget(self.yok)
        h.addWidget(w)
        self.yigin = QStackedWidget()
        self.yigin.addWidget(kaydirma(self._ilk()))
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(44, 30, 24, 10)
        self.bas = yazi("", 28, baslik=True)
        v.addWidget(self.bas)
        self.metin = QTextBrowser()
        self.metin.setStyleSheet("QTextBrowser { background:transparent; }")
        self.metin.setMaximumWidth(860)
        v.addWidget(self.metin, 1)
        self.yigin.addWidget(w)
        h.addWidget(self.yigin, 1)
        self.liste.setCurrentRow(0)

    def _ilk(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(44, 30, 44, 24)
        b, a = self.konu["ilk"]
        v.addWidget(yazi(b, 28, baslik=True))
        v.addWidget(yazi(a, 15, tema.SOLUK, sar=True))
        v.addSpacing(14)
        g = QGridLayout()
        g.setHorizontalSpacing(24)
        for k, (r, t, a) in enumerate((("saha.jpg", "1. Örneği aç", "Ana sayfada Örnek otonomu izle düğmesine bas ya da bir örnek proje seç."),
                                       ("assembly2.jpg", "2. Çalıştır", "F5'e bas. İki robot 15 saniyede 60 puan ve AWP alır."),
                                       ("ornek.jpg", "3. Bir sayıyı değiştir", "Kodun başındaki bir mesafeyi değiştir. Maç kendiliğinden baştan oynar, akışta hangi görevin bozulduğunu gör."))):
            x = Resim(r)
            x.setFixedHeight(180)
            g.addWidget(x, 0, k)
            g.addWidget(yazi(C(t), 17, baslik=True), 1, k)
            y = yazi(C(a), 14, tema.SOLUK, sar=True)
            y.setAlignment(Qt.AlignTop)
            g.addWidget(y, 2, k)
            g.setColumnStretch(k, 1)
        v.addLayout(g)
        v.addSpacing(18)
        v.addWidget(cizgi())
        v.addSpacing(10)
        h = QHBoxLayout()
        g = QGridLayout()
        g.setVerticalSpacing(10)
        g.setColumnStretch(0, 1)
        g.addWidget(yazi(C("En çok kullanılan kısayollar"), 18, baslik=True), 0, 0, 1, 2)
        for k, (t, s) in enumerate((("Çalıştır", "F5"), ("Duraklat, devam", "F6"), ("Bir satır", "F10"), ("Baştan", "Ctrl+R"), ("Kaydet", "Ctrl+S"), ("Maç", "Ctrl+M")), 1):
            g.addWidget(yazi(C(t)), k, 0)
            x = yazi(s, 14, tema.BASLIK)
            x.setFont(tema.kod(14))
            g.addWidget(x, k, 1, Qt.AlignRight)
        h.addLayout(g, 1)
        h.addSpacing(60)
        k = QVBoxLayout()
        k.addWidget(yazi(C("Takıldın mı?"), 18, baslik=True))
        k.addWidget(yazi(C("Kırmızı satır derleme hatasıdır; üstünde nedeni ve önerisi yazar. AWP alınamadıysa skorun yanında hangi koşulun eksik kaldığı görünür."), 14, tema.SOLUK, sar=True))
        k.addSpacing(8)
        k.addWidget(dugme(C("Tanıtım turunu başlat"), self.ana.tur_baslat, True), 0, Qt.AlignLeft)
        k.addStretch()
        h.addLayout(k, 1)
        v.addLayout(h)
        v.addStretch()
        return w

    def _goster(self, it, _=None):
        if it is None:
            return
        k = it.data(Qt.UserRole)
        if k == "ilk":
            self.yigin.setCurrentIndex(0)
            return
        b, m = self.konu[k]
        self.bas.setText(b)
        f = tema.metin(15)
        self.metin.document().setDefaultFont(f)
        self.metin.document().setDefaultStyleSheet("")
        self.metin.setMarkdown(m.strip())
        self._bicimle()
        self.yigin.setCurrentIndex(1)

    def _bicimle(self):
        """Markdown'dan gelen tabloların kenarlığı ve satır aralığı."""
        from PySide6.QtGui import QTextBlockFormat, QTextCursor, QTextTable
        d = self.metin.document()
        c = QTextCursor(d)
        c.select(QTextCursor.Document)
        bf = QTextBlockFormat()
        bf.setLineHeight(130, QTextBlockFormat.ProportionalHeight.value)
        c.mergeBlockFormat(bf)
        for t in d.rootFrame().childFrames():
            if isinstance(t, QTextTable):
                f = t.format()
                f.setBorder(0)
                f.setCellPadding(7)
                f.setCellSpacing(0)
                t.setFormat(f)

    def _ara(self, x):
        x = x.strip().casefold()
        ilk = None
        for i in range(self.liste.count()):
            it = self.liste.item(i)
            b, m = self.konu[it.data(Qt.UserRole)]
            var = not x or x in (b + m).casefold()
            it.setHidden(not var)
            ilk = it if var and ilk is None else ilk
        self.yok.setVisible(ilk is None)
        if ilk is not None and (self.liste.currentItem() is None or self.liste.currentItem().isHidden()):
            self.liste.setCurrentItem(ilk)


# =============================================================================== ayarlar
class Ayarlar(QWidget):
    """Seçimler hemen kaydedilir. Dil ve görünüm pencereyi yeniden kurar; proje ve saha korunur."""

    def __init__(self, ana):
        super().__init__(ana)
        self.ana = ana
        ic = QWidget()
        v0 = QVBoxLayout(ic)
        v0.setContentsMargins(46, 28, 46, 24)
        v0.addWidget(yazi(C("Ayarlar"), 28, baslik=True))
        self.g = QGridLayout()
        self.g.setVerticalSpacing(8)
        self.g.setHorizontalSpacing(24)
        for k, e in enumerate((0, 0, 1)):
            self.g.setColumnStretch(k, e)
        self.g.setColumnMinimumWidth(0, 250)
        self.g.setColumnMinimumWidth(1, 250)
        v0.addLayout(self.g)
        v0.addStretch()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.addWidget(kaydirma(ic))
        self.n = 0
        a = ana
        self._grup("Görünüm")
        self.c_dil = self._secim("Dil", "Türkçe / English", [("Türkçe", "tr"), ("English", "en")], dil.DIL, lambda x: self._yeniden("dil", x, dil.DIL, self.c_dil))
        self.c_tema = self._secim("Tema", "Koyu ya da açık renkler", [(C("Koyu"), "koyu"), (C("Açık"), "acik")], tema.AD, lambda x: self._yeniden("tema", x, tema.AD, self.c_tema))
        self.c_birim = self._secim("Uzunluk birimi", "Ekrandaki ölçüler; kodun birimi değişmez", [(C("Milimetre"), "mm"), (C("İnç"), "in")], dil.BIRIM,
                                   lambda x: self._yeniden("birim", x, dil.BIRIM, self.c_birim))
        self.c_punto = self._secim("Kod yazı boyutu", "", [(str(n), n) for n in (11, 12, 13, 14, 15, 16, 18)], a.ayar_al("punto", 13, int), self._punto)
        self._grup("Açılış")
        self.c_acilis = self._secim("Uygulama açılınca", "Ana sayfa ya da son proje", [(C("Ana sayfa"), "ana"), (C("Son proje"), "kod")], a.ayar_al("acilis", "ana"), lambda x: a.ayar_yaz("acilis", x))
        self._grup("Oynatma")
        self.c_hiz = self._secim("Başlangıç hızı", "Kod ve Maç ekranlarında kullanılır", [(sayi(x / 10, 1) + "x", x) for x in (2, 5, 10, 20, 40)], a.ayar_al("hiz", 10, int), self._hiz)
        self.k_canli = self._kutu("Anlık oynat", "Kod değişince maç baştan oynar", a.canli.isChecked(), a.canli.setChecked)
        self.k_satir = self._kutu("Her satırda dur", "Adım adım izlemek için", a.her_satir.isChecked(), lambda on: (a.ayar_yaz("her_satir", on), a.her_satir.setChecked(on)))
        self._grup("Saha görüntüsü")
        self.c_kamera = self._secim("Açılış kamerası", "", [(C(k), k) for k in KAMERALAR], a.ayar_al("kamera", "Genel"), self._kamera)
        self.k_golge = self._kutu("Gölgeler", "Güzel görünür, tümleşik ekran kartını yavaşlatır", a.saha.golge, self._golge)
        self.k_adlar = self._kutu("Robot adları", "Sahada robotun üstünde yazar", a.saha.adlar_acik, self._adlar)
        self._grup("Gerçek maçlar")
        self.k_ses = self._kutu("Jenerik sesi", "Yeni maç sonucu gelince kısa bir ses çalar", a.ayar_al("gercek_ses", False, bool), lambda on: a.ayar_yaz("gercek_ses", on))
        self.k_anlatim = self._kutu("Sesli anlatım", "Sonuçları ve sıradaki maçı Windows'un konuşma sesiyle okur", a.ayar_al("gercek_anlatim", False, bool), lambda on: a.ayar_yaz("gercek_anlatim", on))
        self._grup("Dosyalar ve bilgi")
        self._dugme("Proje klasörü", "Klasörü göster", PROJELER, self._klasor)
        self._dugme("Sürüm ve kurallar", "Hakkında", C("Override kılavuzu v2.1"), self._hakkinda)

    def _satir(self, ad, w, acik):
        x = yazi(C(ad), 15, tema.BASLIK)
        x.setMinimumHeight(38)
        self.g.addWidget(x, self.n, 0)
        self.g.addWidget(w, self.n, 1, Qt.AlignVCenter)
        self.g.addWidget(yazi(C(acik), 14, tema.SOLUK), self.n, 2)
        self.g.addWidget(cizgi(), self.n + 1, 0, 1, 3)
        self.n += 2
        return w

    def _grup(self, ad):
        x = yazi(C(ad), 18, baslik=True)
        x.setContentsMargins(0, 18, 0, 2)
        self.g.addWidget(x, self.n, 0, 1, 3)
        self.n += 1

    def _secim(self, ad, acik, secenekler, simdi, fn):
        c = QComboBox()
        for t, v in secenekler:
            c.addItem(t, v)
        c.setCurrentIndex(max(0, c.findData(simdi)))
        c.activated.connect(lambda _: fn(c.currentData()))
        return self._satir(ad, c, acik)

    def _kutu(self, ad, acik, on, fn):
        k = QCheckBox()
        k.setChecked(on)
        k.toggled.connect(fn)
        return self._satir(ad, k, acik)

    def _dugme(self, ad, t, acik, fn):
        b = dugme(C(t), fn)
        b.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        return self._satir(ad, b, acik)

    def tazele(self):
        for k, on in ((self.k_canli, self.ana.canli.isChecked()), (self.k_satir, self.ana.her_satir.isChecked()), (self.k_golge, self.ana.saha.golge)):
            k.blockSignals(True)
            k.setChecked(on)
            k.blockSignals(False)

    def _sahalar(self):
        return [w.saha for w in (self.ana, *self.ana.mac_sayfalari())]

    def _yeniden(self, ad, yeni, eski, c):
        if yeni == eski:
            return
        self.ana.ayar_yaz(ad, yeni)
        if not self.ana.yeniden_kur():
            self.ana.ayar_yaz(ad, eski)
            c.setCurrentIndex(c.findData(eski))

    def _punto(self, n):
        self.ana.ayar_yaz("punto", n)
        L = [p.ed for p in self.ana.paneller]
        L += [w.ed for w in self.ana.mac_sayfalari()]
        L += self.ana._uretici.ed if getattr(self.ana, "_uretici", None) is not None else []
        for e in L:
            e.setFont(tema.kod(n))

    def _hiz(self, x):
        self.ana.ayar_yaz("hiz", x)
        self.ana.hiz.setValue(x)
        for w in self.ana.mac_sayfalari():
            w.hiz.setValue(x)

    def _kamera(self, k):
        self.ana.ayar_yaz("kamera", k)
        for s in self._sahalar():
            s.kamera(k)

    def _golge(self, on):
        self.ana.ayar_yaz("golge", on)
        self.ana.a_golge.setChecked(on)
        for w in self.ana.mac_sayfalari():
            w.saha.golge = on
            w.saha._yeni_renderer()

    def _adlar(self, on):
        self.ana.ayar_yaz("adlar", on)
        for s in self._sahalar():
            s.adlar_acik = on
            s.update()

    def _klasor(self):
        os.makedirs(PROJELER, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(PROJELER))

    def _hakkinda(self):
        QMessageBox.information(self, C("Hakkında"), "Synapse\n" + C("VEX V5 Override için otonom simülatörü") + "\n\n" + C(
            "Kurallar VEX V5 Override oyun kılavuzu v2.1'e göredir. Fizik motoru MuJoCo'dur. Program VEX Robotics'in ürünü değildir.\n\n"
            "Projeler, robotlar ve takım kayıtları yalnız bu bilgisayarda durur."))
