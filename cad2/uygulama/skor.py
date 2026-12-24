"""Skor tabelası (puan, süre, AWP ilerlemesi, toggle'lar), goal listesi ve olay listesi. Veri: akis.skor_al()."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QSizePolicy, QVBoxLayout, QWidget

from uygulama import tema
from uygulama.adlar import RENK_AD, YER_AD, bas_buyuk, goal_adi, okunur, tur
from uygulama.dil import C, sayi

TARAF = {1: ("left", "bottom"), -1: ("right", "top")}
TOGGLE_4 = ("left", "bottom", "right", "top")


def yaz(x, metin, stil=None):
    """Yalnız değişince yaz (her karede yerleşim hesaplanmasın)."""
    if x.text() != metin:
        x.setText(metin)
    if stil is not None and x.styleSheet() != stil:
        x.setStyleSheet(stil)


class AwpSatiri(QWidget):
    """AWP koşulları: yarım ve goal çubukları, ittifakın iki toggle'ı."""

    def __init__(self, ittifak=1):
        super().__init__()
        self.al, self.d = ittifak, None
        self.setFixedHeight(32)
        self.setMinimumWidth(300)
        self.setToolTip(C("AWP ilerlemesi: görünen pin yarımı, dolu goal, toggle'lar"))

    def guncelle(self, s):
        a = s["ittifak"].get(self.al)
        d = a and (a["yarim"], a["goal"], s["esik"], tuple((n, s["toggles"][n]) for n in (TOGGLE_4 if s["skills"] else TARAF[self.al])), s["skills"], s["ortada"])
        if d != self.d:
            self.d = d
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tema.PANEL))
        if self.d is None:
            return
        y, g, (ny, ng), tg, skills, ortada = self.d
        p.setFont(tema.baslik(13, False))
        fm, H, x = p.fontMetrics(), self.height(), 12

        def metin(t, renk=tema.YAZI):
            nonlocal x
            p.setPen(QColor(renk))
            p.drawText(QRectF(x, 0, 200, H), Qt.AlignVCenter, t)
            x += fm.horizontalAdvance(t)
        en = min(18, max(8, (self.width() - 200) // (ny + ng) - 4))
        if skills:
            metin(C("{y} yarım", y=y))
            x += 16
            metin(C("Orta alanda +8") if ortada else C("Orta alanda değil"), tema.IYI if ortada else tema.SOLUK)
            x += 16
        else:
            metin("AWP")
            x += 10
        for k, n in () if skills else ((y, ny), (g, ng)):
            for i in range(n):
                p.fillRect(QRectF(x, H / 2 - 4, en, 8), QColor(tema.IYI if k >= n else tema.SARI if i < k else tema.BOS))
                x += en + 4
            metin(f"{k}/{n}")
            x += 10
        sag = sum(fm.horizontalAdvance(YER_AD(n)) + 25 for n, _ in tg)
        x = max(x, self.width() - sag - 4)
        for n, s in tg:
            p.fillRect(QRectF(x, H / 2 - 5, 10, 10), QColor({1: "#d8434b", -1: "#3f7fe0"}.get(s, tema.SARI)))
            x += 15
            metin(YER_AD(n))
            x += 10


class Tabela(QFrame):
    """Puan tabelası. ikili: kırmızı | süre | mavi; değilse kırmızı | süre | AWP."""

    def __init__(self, ikili):
        super().__init__()
        self.ikili = ikili
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(0)
        self.puan, self.ad, self.awp = {}, {}, {}
        for s, al in enumerate((1, -1) if ikili else (1,)):
            f = QFrame()
            f.setStyleSheet(f"QFrame {{ background:{tema.KIRMIZI if al == 1 else tema.MAVI}; }} QLabel {{ color:#ffffff; }}")
            h = QHBoxLayout(f)
            h.setContentsMargins(20, 0, 20, 0)
            self.puan[al], self.ad[al] = QLabel("0"), QLabel()
            self.puan[al].setFont(tema.baslik(52 if ikili else 44))
            self.ad[al].setFont(tema.baslik(17))
            self.ad[al].setAlignment(Qt.AlignVCenter | (Qt.AlignRight if al == -1 else Qt.AlignLeft))
            self.ad[al].setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
            for w in (self.ad[al], self.puan[al]) if al == 1 else (self.puan[al], self.ad[al]):
                h.addWidget(w, 1 if w is self.ad[al] else 0)
            f.setFixedHeight(76 if ikili else 66)
            if not ikili:
                f.setFixedWidth(200)
            g.addWidget(f, 0, 2 * s)
            self.awp[al] = AwpSatiri(al)
        o = QFrame()
        o.setFixedWidth(128)
        o.setStyleSheet("QFrame { background:#f3f4f6; } QLabel { color:#0c0f14; }")
        v = QVBoxLayout(o)
        v.setContentsMargins(0, 6, 0, 6)
        v.setSpacing(0)
        self.sure, self.sure_alt = QLabel(), QLabel()
        self.sure.setFont(tema.baslik(32 if ikili else 28))
        self.sure_alt.setFont(tema.baslik(13, False))
        for x in (self.sure, self.sure_alt):
            x.setAlignment(Qt.AlignCenter)
            v.addWidget(x)
        g.addWidget(o, 0, 1)
        self.durum = QLabel()                    # tek ittifakta AWP'nin durumu ve alınamadıysa nedeni
        self.durum.setFont(tema.metin(13))
        self.durum.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        if ikili:
            for s, al in enumerate((1, -1)):
                g.addWidget(self.awp[al], 1, 2 * s)
            alt = QFrame()
            alt.setProperty("panel", "1")
            g.addWidget(alt, 1, 1)
            for s in (0, 2):
                g.setColumnStretch(s, 1)
            yaz(self.ad[1], C("Kırmızı"))
            yaz(self.ad[-1], C("Mavi"))
        else:
            w = QFrame()
            w.setProperty("panel", "1")
            v = QVBoxLayout(w)
            v.setContentsMargins(0, 3, 0, 5)
            v.setSpacing(0)
            v.addWidget(self.awp[1])
            self.durum.setContentsMargins(12, 0, 12, 0)
            v.addWidget(self.durum)
            g.addWidget(w, 0, 2)
            g.setColumnStretch(2, 1)
            yaz(self.ad[1], C("Puan"))

    def guncelle(self, s, neden=""):
        for al, x in self.puan.items():
            if al in s["ittifak"]:
                yaz(x, str(s["ittifak"][al]["puan"]))
                self.awp[al].guncelle(s)
        t = min(s["t"], s["sure"])
        if self.ikili:
            yaz(self.sure, sayi(max(0.0, s["sure"] - t), 1))
            yaz(self.sure_alt, C("otonom bitti") if s["sonuc"] else C("saniye kaldı"))
            return
        yaz(self.sure, sayi(t, 1))
        yaz(self.sure_alt, C("/ {n} saniye", n=f"{s['sure']:.0f}"))
        a, (ny, ng) = s["ittifak"][1], s["esik"]
        if s["skills"]:
            m, c = self._skills_durumu(s, a, neden)
        elif s["sonuc"]:
            m, c = (C("AWP kazanıldı"), tema.IYI) if s["sonuc"]["awp"] else (C("AWP yok: {neden}", neden=neden), tema.HATA)
        elif a["ceza"]:
            m, c = C("Ceza var, AWP alınamaz"), tema.HATA
        elif a["yarim"] >= ny and a["goal"] >= ng:
            m, c = C("AWP koşulları tamam, süre bitince kesinleşir"), tema.IYI
        else:
            m, c = C("AWP için {y} yarım ve {g} dolu goal gerekir", y=ny, g=ng), tema.SOLUK
        yaz(self.durum, m, f"color:{c}")
        self.durum.setToolTip(m)


    @staticmethod
    def _skills_durumu(s, a, neden):
        if s["sonuc"]:
            return (neden, tema.HATA) if neden else (C("Skills bitti: {p} puan", p=a["puan"]), tema.IYI)
        return C("Skills: sarı yarımlar toggle çeyreğin rengindeyken sayılır"), tema.SOLUK


class GoalListesi(QWidget):
    """Kendi goal'lerinin puanı ve toggle'ların durumu."""

    def __init__(self):
        super().__init__()
        self.setProperty("panel", "1")
        self.setAttribute(Qt.WA_StyledBackground)
        self.g = QGridLayout(self)
        self.g.setContentsMargins(16, 12, 16, 12)
        self.g.setHorizontalSpacing(28)
        self.x, self.adlar, self.skills = {}, [], False
        self.g.setRowStretch(5, 1)
        self.g.setColumnStretch(6, 1)

    def _satir(self, k, ad):
        if k not in self.x:
            n = len(self.x)
            a, b = QLabel(ad), QLabel()
            self.g.addWidget(a, n % 5, n // 5 * 2)
            self.g.addWidget(b, n % 5, n // 5 * 2 + 1)
            self.adlar.append(a)
            self.x[k] = b
        return self.x[k]

    def guncelle(self, s):
        if s["skills"] != self.skills:                # proje türü değişti: satırları yeniden kur
            self.skills = s["skills"]
            for w in (*self.x.values(), *self.adlar):
                w.hide()
                w.deleteLater()
            self.x, self.adlar = {}, []
        for ad, p, yr in s["ittifak"][1]["goller"]:
            yaz(self._satir(ad, bas_buyuk(C("{ad} goal", ad=goal_adi(ad)))), C("{y} yarım, {p} puan", y=yr, p=p),
                f"color:{tema.IYI if yr >= 2 else tema.YAZI if yr else tema.SOLUK}")
        for n in TOGGLE_4 if s["skills"] else TARAF[1]:
            d = s["toggles"][n]
            yaz(self._satir("tg_" + n, bas_buyuk(C("{yer} toggle", yer=YER_AD(n)))), RENK_AD(d), f"color:{ {1: tema.KIRMIZI_YAZI, -1: tema.MAVI_YAZI}.get(d, tema.UYARI)}")


class OlayListesi(QListWidget):
    """Okunur olay satırları. Üstüne gelince ayrıntılı (ham) metin görünür."""

    def __init__(self):
        super().__init__()
        self.setWordWrap(True)
        self.setMinimumHeight(60)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def olay(self, t, ham, robot, kimlikler):
        self.yaz(f"{sayi(t, 1):>5}   {bas_buyuk(okunur(ham, robot, kimlikler))}", tur(ham), f"{t:.2f} s  {ham}")

    def yaz(self, metin, tur_="", ipucu=""):
        it = QListWidgetItem(metin)
        if tur_:
            it.setForeground(QColor(dict(kotu=tema.HATA, uyari=tema.UYARI, iyi=tema.IYI, soluk=tema.SOLUK)[tur_]))
        it.setToolTip(ipucu)
        self.addItem(it)
        self.scrollToBottom()
