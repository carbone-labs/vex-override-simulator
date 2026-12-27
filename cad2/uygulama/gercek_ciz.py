"""Gerçek maçlar sayfasının çizimleri: skor tabelası, akan şerit, sıradaki maç kartı, maç akışı, sıralama, puan farkı ve Skills çubukları."""
import math

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from uygulama import tema
from uygulama.dil import C, sayi
from uygulama.jenerik import RENK, kazanan, kupa, poli
from uygulama.jenerik import yazi as _yazi
from uygulama.jenerik import yum as _yum
from vexsim import gercek as R

ELEME, ALTIN = (6, 3, 4, 5), "#e8c23e"
SOL, SAG = Qt.AlignLeft | Qt.AlignVCenter, Qt.AlignRight | Qt.AlignVCenter


def tur_adi(m):
    ad = C(R.TURLAR.get(m["tur"], "Eleme turu"))
    if m["tur"] in (1, 2):
        return f"{ad} {m['no']}"
    if m["tur"] == 5:                                        # finalde tek seri vardır; no serinin kaçıncı maçı
        return ad if m["no"] == 1 else f"{ad} {m['no']}"
    if m["tur"] == 6:
        ad = C("Son 16, maç")
    return f"{ad} {m['seri']}" if m["no"] == 1 else f"{ad} {m['seri']}-{m['no']}"


def isimler(L, adlar):
    """Takım adları; iki takım da aynı addaysa bir kez."""
    return ", ".join(dict.fromkeys(a for a in (adlar.get(n, "") for n in L) if a))


def saat(x):
    d = R.tarih(x)
    return d.astimezone().strftime("%H:%M") if d else "-"


class Giris:
    """Satırların sırayla büyüyerek gelişi. giris() başlatır, pay(i) satırın 0-1 ilerlemesidir."""

    def giris_kur(self):
        self.g_saat, self.g_zam = QElapsedTimer(), QTimer(self)
        self.g_zam.timeout.connect(self._g_tik)

    def giris(self):
        self.g_saat.start()
        self.g_zam.start(16)

    def _g_tik(self):
        if self.g_saat.elapsed() > 1700:
            self.g_zam.stop()
        self.update()

    def pay(self, i):
        return _yum((self.g_saat.elapsed() / 1000 - .15 - min(i, 16) * .045) / .7) if self.g_zam.isActive() else 1.


class Tabela(QWidget):
    """Büyük kırmızı/mavi skor tabelası; yüksekliği yuk() ile değişir (tam ekranda büyür)."""
    adlar = {}

    def __init__(self):
        super().__init__()
        self.m, self.no, self.etiket = None, (), ""
        self.saat = QElapsedTimer()
        self.zam = QTimer(self)
        self.zam.timeout.connect(self._tik)
        self.yuk(182)

    def yuk(self, h):
        self.setFixedHeight(int(h))

    def goster(self, m, etiket="", no=()):
        self.m, self.etiket, self.no = m, etiket, no
        if m is not None:
            self.setAccessibleName(f"{tur_adi(m)}, {C('Kırmızı')} {m['pk']}, {C('Mavi')} {m['pm']}" if m["oynandi"] else tur_adi(m))
        self.update()

    def say(self):
        """Skoru sıfırdan say."""
        self.saat.start()
        self.zam.start(16)

    def _tik(self):
        if self.saat.elapsed() > 1700:
            self.zam.stop()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, Y, m = float(self.width()), float(self.height()), self.m
        k = kazanan(m) if m else None
        s = _yum((self.saat.elapsed() / 1000 - .5) / 1.1) if self.zam.isActive() else 1.
        x, e = W / 2, Y * .14
        # kaybeden yan koyulaşır; ayırma çizgisi eğiktir ve kazanana yer açar
        kay = dict(kirmizi=1, mavi=-1).get(k, 0) * W * .035 * s
        p.fillRect(QRectF(0, 0, W, Y), QColor(RENK["mavi"][0] if k != "kirmizi" else "#1c3d74"))
        poli(p, RENK["kirmizi"][0] if k != "mavi" else "#6b2229", (0, 0), (x + e + kay, 0), (x - e + kay, Y), (0, Y))
        poli(p, tema.SARI if k == "berabere" else tema.ARKA, (x + e + kay - 3, 0), (x + e + kay + 3, 0), (x - e + kay + 3, Y), (x - e + kay - 3, Y))
        if m is None:
            _yazi(p, QRectF(0, 0, W, Y), C("Henüz maç yok"), 28, "#ffffff")
            return
        yarim, b = W / 2 - 60, Y / 182
        for sol, L, puan, kim in ((True, m["kirmizi"], m["pk"], "kirmizi"), (False, m["mavi"], m["pm"], "mavi")):
            hz, x0 = SOL if sol else SAG, 24 if sol else W / 2 + 36
            renk = "#ffffff" if k in (None, kim, "berabere") else "#c9ced6"
            adlar = "   ".join(L)
            _yazi(p, QRectF(x0, 42 * b, yarim, 34 * b), adlar, 24 * b, renk, hz)
            _yazi(p, QRectF(x0, 74 * b, yarim, 20 * b), isimler(L, self.adlar), 14 * b, renk, hz)
            _yazi(p, QRectF(x0, 90 * b, yarim, Y - 92 * b), str(round(puan * s)) if k else "-", 82 * b, renk, hz)
            if set(L) & set(self.no):
                g = min(yarim, QFontMetricsF(tema.baslik(int(24 * b))).horizontalAdvance(adlar))
                p.fillRect(QRectF(x0 if sol else x0 + yarim - g, 73 * b, g, 3), QColor(tema.SARI))
        if m["tur"] in ELEME:                                # final maçı: altın çerçeve
            p.setPen(QPen(QColor(ALTIN), 5))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(2.5, 2.5, W - 5, Y - 5))
        for sol, t in ((True, tur_adi(m)), (False, self.etiket)):
            _yazi(p, QRectF(24 if sol else W / 2 + 36, 12 * b, yarim, 26 * b), t, 15 * b, "#ffffff", SOL if sol else SAG)


class Serit(QWidget):
    """Sürekli akan bilgi şeridi: [(yazı, renk ya da None)]. Görünmezken durur, fare üstündeyken bekler."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(32)
        self.L, self.x, self.en = [], 0., 1.
        self.zam = QTimer(self)
        self.zam.timeout.connect(self._tik)

    def doldur(self, L):
        if L != self.L:
            self.L = L
            f = QFontMetricsF(tema.baslik(15))
            self.g = [f.horizontalAdvance(t) + 46 for t, _ in L]
            self.en = max(1., sum(self.g))
            self.update()

    def showEvent(self, _):
        self.zam.start(33)

    def hideEvent(self, _):
        self.zam.stop()

    def _tik(self):
        if self.L and not self.underMouse():
            self.x = (self.x + 1.6) % self.en
            self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor(tema.KUTU))
        if not self.L:
            return
        p.setFont(tema.baslik(15))
        x = -self.x
        while x < W:
            for (t, renk), g in zip(self.L, self.g):
                if x + g > 0 and x < W:
                    poli(p, renk or tema.PASIF, (x + 20, 10), (x + 26, 10), (x + 20, H - 10), (x + 14, H - 10))
                    p.setPen(QColor(tema.BASLIK))
                    p.drawText(QRectF(x + 34, 0, g, H), int(SOL), t)
                x += g


class Karsilasma(QWidget):
    """Sıradaki maç: saha, planlanan saat, iki ittifakın takımları ve şimdiye kadarki istatistikleri yan yana. Tahmin yapmaz."""
    secildi = Signal()
    adlar = {}

    def __init__(self):
        super().__init__()
        self.setFixedHeight(168)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(C("Karşılaşma jeneriğini oynatmak için tıklayın"))
        self.m = None
        self.no = ()

    def doldur(self, m, R_, alt="", sonra="", no=()):
        """R_: {takım: sıralama kaydı}; alt: saat ve saha yazısı; sonra: ardından gelen maçlar."""
        self.m, self.R, self.alt, self.sonra, self.no = m, R_, alt, sonra, no
        self.update()

    def mousePressEvent(self, _):
        if self.m:
            self.secildi.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H, m = float(self.width()), float(self.height()), self.m
        p.fillRect(self.rect(), QColor(tema.PANEL))
        if m is None:
            _yazi(p, QRectF(24, 0, W - 48, H), C("Sıradaki maç henüz yayımlanmadı"), 18, tema.SOLUK, SOL)
            return
        p.fillRect(QRectF(0, 0, W, 34), QColor(tema.KUTU))
        poli(p, tema.SARI, (0, 0), (150, 0), (138, 34), (0, 34))
        _yazi(p, QRectF(14, 0, 118, 34), C("SIRADAKİ MAÇ"), 16, "#2b2308", SOL)
        _yazi(p, QRectF(166, 0, W * .5 - 166, 34), tur_adi(m), 17, tema.BASLIK, SOL)
        _yazi(p, QRectF(W * .5, 0, W * .5 - 16, 34), self.alt, 14, tema.YAZI, SAG)
        yan = W * .32
        for sol, L, kim, yz in ((True, m["kirmizi"], "kirmizi", tema.KIRMIZI_YAZI), (False, m["mavi"], "mavi", tema.MAVI_YAZI)):
            hz = SOL if sol else SAG
            p.fillRect(QRectF(0 if sol else W - 6, 34, 6, H - 34), QColor(RENK[kim][0]))
            sat = (H - 40) / max(2, len(L))
            for i, n in enumerate(L):
                y, x, r = 38 + i * sat, 20 if sol else W - 20 - yan, self.R.get(n)
                _yazi(p, QRectF(x, y, yan, sat * .56), n, 25, yz, hz)
                g = QFontMetricsF(tema.baslik(25)).horizontalAdvance(n) + 12
                if self.adlar.get(n) and yan - g > 60:
                    _yazi(p, QRectF(x + g if sol else x, y + 2, yan - g, sat * .56), self.adlar[n], 16, tema.YAZI, hz)
                t = C("{s}. sıra   {g}-{m}-{b}   ort. {p}", s=r["sira"], g=r["g"], m=r["m"], b=r["b"], p="-" if r["ortalama"] is None else sayi(r["ortalama"], 1)) if r else ""
                _yazi(p, QRectF(x, y + sat * .54, yan, sat * .34), t, 14, tema.SOLUK, hz, False)
                if n in self.no:
                    p.fillRect(QRectF(x if sol else x + yan - 60, y + sat * .54 - 1, 60, 2), QColor(tema.SARI))
        # ortada iki ittifak yan yana: takımların ortalaması
        v = [[self.R[n] for n in L if n in self.R] for L in (m["kirmizi"], m["mavi"])]
        ort = lambda L, a: (lambda D: sum(D) / len(D) if D else None)([r[a] for r in L if r.get(a) is not None])
        x0, w = yan + 40, W - 2 * yan - 80
        satir = [(C("Ortalama puan"), ort(v[0], "ortalama"), ort(v[1], "ortalama")), (C("En yüksek puan"), ort(v[0], "en_yuksek"), ort(v[1], "en_yuksek")),
                 (C("Galibiyet"), ort(v[0], "g"), ort(v[1], "g"))]
        for i, (ad, a, b) in enumerate(satir if v[0] or v[1] else ()):      # istatistik yoksa orta boş
            y = 42 + i * 32
            _yazi(p, QRectF(x0, y, w, 16), ad, 13, tema.SOLUK, Qt.AlignCenter, False)
            top, en = max(a or 0, b or 0, .001), w / 2 - 6
            for sol, n, kim in ((True, a, "kirmizi"), (False, b, "mavi")):
                g = en * .72 * (n or 0) / top
                p.fillRect(QRectF(W / 2 - 3 - g if sol else W / 2 + 3, y + 17, g, 9), QColor(RENK[kim][0]))
                _yazi(p, QRectF(W / 2 - 11 - g - 60 if sol else W / 2 + 11 + g, y + 11, 60, 20), "-" if n is None else sayi(n, 1), 15, tema.BASLIK, SAG if sol else SOL)
        _yazi(p, QRectF(x0 - 50, H - 30, w + 100, 22), self.sonra, 13, tema.SOLUK, Qt.AlignCenter, False)


class Akis(Giris, QWidget):
    """Her maç bir satır: ortadan iki yana puan çubukları. Yeni sonuçların çubuğu büyüyerek gelir."""
    secildi = Signal(object)
    SATIR = 44
    adlar = {}

    def __init__(self):
        super().__init__()
        self.satirlar, self.no, self.sec, self.yeni, self.ust = [], (), None, set(), 1
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.uzeri = None
        self.giris_kur()
        self.saat, self.zam = QElapsedTimer(), QTimer(self)
        self.zam.timeout.connect(self._tik)

    def doldur(self, L, no=(), sec=None, yeni=()):
        """L: maçlar (saatine göre). Oynananlar yeniden eskiye, altında sıradakiler."""
        oyn = [m for m in L if m["oynandi"]]
        self.satirlar = oyn[::-1] + [m for m in L if not m["oynandi"]]
        self.no, self.sec, self.ust = set(no), sec, max([100] + [max(m["pk"], m["pm"]) for m in oyn])
        self.setFixedHeight(max(1, len(self.satirlar)) * self.SATIR + 8)
        if yeni:
            self.yeni = set(yeni)
            self.saat.start()
            self.zam.start(16)
        self.update()

    def _tik(self):
        if self.saat.elapsed() > 2600:
            self.zam.stop()
            self.yeni = set()
        self.update()

    def _satir(self, y):
        i = int(y // self.SATIR)
        return i if 0 <= i < len(self.satirlar) else None

    def mouseMoveEvent(self, e):
        i = self._satir(e.position().y())
        if i != self.uzeri:
            self.uzeri = i
            self.setCursor(Qt.PointingHandCursor if i is not None else Qt.ArrowCursor)
            self.setToolTip(self.satirlar[i]["etkinlik_ad"] if i is not None else "")
            self.update()

    def leaveEvent(self, _):
        self.uzeri = None
        self.update()

    def mousePressEvent(self, e):
        i = self._satir(e.position().y())
        if i is not None:
            self.secildi.emit(self.satirlar[i]["id"])

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Up, Qt.Key_Down) and self.satirlar:
            i = next((i for i, m in enumerate(self.satirlar) if m["id"] == self.sec), 0) + (1 if e.key() == Qt.Key_Down else -1)
            self.secildi.emit(self.satirlar[min(len(self.satirlar) - 1, max(0, i))]["id"])
        else:
            super().keyPressEvent(e)

    def paintEvent(self, ev):
        p = QPainter(self)
        W, h = self.width(), self.SATIR
        if not self.satirlar:
            _yazi(p, QRectF(0, 0, W, h), C("Henüz maç yok"), 14, tema.SOLUK, SOL, False)
            return
        bas, tk, pn = 168, min(230, W * .19), 46             # tur ve saat, takımlar, puan sütunları
        x = bas + (W - 12 - bas) / 2
        en = max(20., (W - 12 - bas) / 2 - tk - pn - 8)
        s = _yum(self.saat.elapsed() / 1000 / 1.1)
        for i in range(max(0, ev.rect().top() // h), min(len(self.satirlar), ev.rect().bottom() // h + 1)):
            m, y = self.satirlar[i], i * h
            k, yeni = kazanan(m), m["id"] in self.yeni
            if m["id"] == self.sec or i == self.uzeri:
                p.fillRect(QRectF(0, y, W, h), QColor(tema.SECIM))
            if self.no & (set(m["kirmizi"]) | set(m["mavi"])):
                p.fillRect(QRectF(0, y + 6, 3, h - 12), QColor(tema.SARI))
            _yazi(p, QRectF(12, y + 3, bas - 16, 19), tur_adi(m), 14, tema.SARI if m["tur"] in ELEME and tema.AD == "koyu" else tema.BASLIK if k else tema.SOLUK, SOL)
            d = R.tarih(m["saat"])
            _yazi(p, QRectF(12, y + 20, bas - 16, 16), d.astimezone().strftime("%d.%m %H:%M") if d else "", 12, tema.SOLUK, SOL, False)
            for yan, L, puan, kim, ana, soluk, yz in ((-1, m["kirmizi"], m["pk"], "kirmizi", tema.KIRMIZI, tema.KIRMIZI_KOYU, tema.KIRMIZI_YAZI),
                                                      (1, m["mavi"], m["pm"], "mavi", tema.MAVI, tema.MAVI_KOYU, tema.MAVI_YAZI)):
                kaz = k in (kim, "berabere")
                hz = (Qt.AlignRight if yan < 0 else Qt.AlignLeft) | Qt.AlignVCenter
                if k:
                    g = en * puan / self.ust * (s if yeni else self.pay(i))
                    p.fillRect(QRectF(x - 1 - g if yan < 0 else x + 1, y + 9, g, h - 18), QColor(ana if kaz else soluk))
                    _yazi(p, QRectF(x - 9 - g - pn if yan < 0 else x + 9 + g, y, pn, h), str(round(puan * (s if yeni else self.pay(i)))), 18, tema.BASLIK if kaz else tema.SOLUK, hz)
                ad, xt, hz = isimler(L, self.adlar), x - en - pn - tk - 8 if yan < 0 else x + en + pn + 8, SOL if yan < 0 else SAG
                _yazi(p, QRectF(xt, y + (4 if ad else 0), tk, 19 if ad else h), "  ".join(L), 14, yz if kaz or not k else tema.SOLUK, hz)
                if ad:
                    _yazi(p, QRectF(xt, y + 22, tk, 17), ad, 12, tema.SOLUK, hz, False)
            if k is None:
                _yazi(p, QRectF(x - 80, y, 160, h), C("oynanmadı"), 13, tema.SOLUK, Qt.AlignCenter, False)
            p.fillRect(QRectF(0, y + h - 1, W, 1), QColor(tema.CIZGI))


class Seyir(Giris, QWidget):
    """Takımın maç maç puan farkı: kazandıkları çizginin üstünde, kaybettikleri altında; renk oynadığı ittifak."""

    def __init__(self):
        super().__init__()
        self.L = []
        self.giris_kur()
        self.setFixedHeight(170)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def doldur(self, L, no):
        self.L = [(m, no in m["kirmizi"], (m["pk"] - m["pm"]) * (1 if no in m["kirmizi"] else -1)) for m in L if m["oynandi"] and no in m["kirmizi"] + m["mavi"]]
        self.setVisible(bool(self.L))
        self.update()

    def paintEvent(self, _):
        if not self.L:
            return
        p = QPainter(self)
        W, H = self.width(), self.height()
        L, orta, sol = self.L[-24:], H / 2, 96
        ust, g = max([20] + [abs(f) for *_, f in L]), min(64., (W - sol) / len(L))
        for y, t in ((orta - 34, C("Kazandığı")), (orta + 14, C("Kaybettiği"))):
            _yazi(p, QRectF(0, y, sol - 8, 20), t, 13, tema.SOLUK, SOL, False)
        p.fillRect(QRectF(sol, orta, W - sol, 1), QColor(tema.KENAR))
        for i, (m, kir, f) in enumerate(L):
            x, h = sol + i * g, max(3., abs(f) / ust * (H / 2 - 24) * self.pay(i))
            p.fillRect(QRectF(x + 4, orta - h if f > 0 else orta + 1 if f < 0 else orta - 2, g - 8, h), QColor((tema.KIRMIZI if kir else tema.MAVI) if f else tema.SARI))
            _yazi(p, QRectF(x, orta - h - 20 if f >= 0 else orta + h + 2, g, 18), f"{f:+d}" if f else "0", 13, tema.BASLIK)


class SkillsListesi(Giris, QWidget):
    """Takım başına bir satır: otonom ve sürücü puanı uç uca, toplam sağda."""
    SATIR = 44
    adlar = {}

    def __init__(self):
        super().__init__()
        self.L, self.no = [], ()
        self.giris_kur()

    def doldur(self, L, no=()):
        """L: [dict(ad, otonom, surucu, sira)] büyükten küçüğe."""
        self.L, self.no = L, set(no)
        self.setFixedHeight((len(L) + 1) * self.SATIR + 8 if L else 60)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        W, h = self.width(), self.SATIR
        if not self.L:
            _yazi(p, QRectF(0, 0, W, h), C("Henüz Skills puanı yok"), 14, tema.SOLUK, SOL, False)
            return
        ad = min(320., W * .3) if any(len(x["ad"]) > 9 for x in self.L) else min(210., W * .24)
        bas, son = 48 + ad, 76
        en, ust = W - bas - son, max(1, max((x["otonom"] or 0) + (x["surucu"] or 0) for x in self.L))
        gx = bas
        for t, renk in ((C("Otonom"), tema.SARI), (C("Sürücü"), tema.PASIF)):
            p.fillRect(QRectF(gx, h / 2 - 5, 10, 10), QColor(renk))
            _yazi(p, QRectF(gx + 16, 0, 90, h), t, 13, tema.SOLUK, SOL, False)
            gx += 110
        _yazi(p, QRectF(W - son, 0, son - 8, h), C("Toplam"), 13, tema.SOLUK, SAG, False)
        for i, x in enumerate(self.L, 1):
            y = i * h
            if y > ev.rect().bottom() or y + h < ev.rect().top():
                continue
            if x["ad"] in self.no:
                p.fillRect(QRectF(0, y + 6, 3, h - 12), QColor(tema.SARI))
            _yazi(p, QRectF(10, y, 32, h), str(x["sira"] or "-"), 16, tema.BASLIK if (x["sira"] or 9) <= 3 else tema.SOLUK, SOL)
            isim = self.adlar.get(x["ad"], "")
            _yazi(p, QRectF(46, y + (4 if isim else 0), ad - 8, 21 if isim else h), x["ad"], 16 if isim else 15, tema.BASLIK, SOL)
            if isim:
                _yazi(p, QRectF(46, y + 23, ad - 8, 17), isim, 13, tema.SOLUK, SOL, False)
            gx = bas
            for n, renk, yz in ((x["otonom"], tema.SARI, "#2b2308"), (x["surucu"], tema.PASIF, "#ffffff" if tema.AD == "koyu" else "#0c0f14")):
                g = en * (n or 0) / ust * self.pay(i)
                p.fillRect(QRectF(gx, y + 8, g, h - 16), QColor(renk))
                if g > 26:
                    _yazi(p, QRectF(gx + 7, y, g - 8, h), str(n), 14, yz, SOL)
                gx += g
            _yazi(p, QRectF(W - son, y, son - 8, h), str(round(((x["otonom"] or 0) + (x["surucu"] or 0)) * self.pay(i))), 20, tema.BASLIK, SAG)
            p.fillRect(QRectF(0, y + h - 1, W, 1), QColor(tema.CIZGI))


class SiraListesi(Giris, QWidget):
    """Sıralama: galibiyet-mağlubiyet-beraberlik, son maçların biçimi ve ortalama puan çubuğu."""
    SATIR = 46
    adlar = {}

    def __init__(self):
        super().__init__()
        self.L, self.no, self.form = [], (), {}
        self.giris_kur()

    def doldur(self, L, maclar=(), no=()):
        self.L, self.no, self.form = L, set(no), {}
        for m in maclar:                                     # takımın son beş maçı: g | b | m
            if m["oynandi"] and m["tur"] != 1:
                k = kazanan(m)
                for kim in ("kirmizi", "mavi"):
                    for n in m[kim]:
                        self.form.setdefault(n, []).append("b" if k == "berabere" else "g" if k == kim else "m")
        self.setFixedHeight((len(L) + 1) * self.SATIR + 8 if L else 60)
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, h = float(self.width()), self.SATIR
        if not self.L:
            _yazi(p, QRectF(0, 0, W, h), C("Henüz sıralama yok"), 14, tema.SOLUK, SOL, False)
            return
        x_g, x_f, x_w, x_c = 270, 355, 480, 670
        en, ust = max(40., W - x_c - 150), max(1., max(r["ortalama"] or 0 for r in self.L))
        for x, w, t, hz in ((12, 40, C("Sıra"), SOL), (66, 110, C("Takım"), SOL), (x_g, 80, C("G-M-B"), SOL), (x_f, 120, C("Son 5 maç"), SOL), (x_w, 56, "WP", SOL), (x_w + 62, 56, "AP", SOL),
                            (x_w + 124, 56, "SP", SOL), (x_c, 160, C("Ortalama puan"), SOL), (W - 96, 84, C("En yüksek"), SAG)):
            _yazi(p, QRectF(x, 0, w, h), t, 13, tema.SOLUK, hz, False)
        for i, r in enumerate(self.L):
            y = (i + 1) * h
            if y > ev.rect().bottom() or y + h < ev.rect().top():
                continue
            q = self.pay(i)
            if r["takim"] in self.no:
                p.fillRect(QRectF(0, y, W, h), QColor(tema.SECIM))
                p.fillRect(QRectF(0, y + 6, 3, h - 12), QColor(tema.SARI))
            if (r["sira"] or 99) <= 3:                       # ilk üç sarı eğik kutuda
                poli(p, tema.SARI, (14, y + 7), (48, y + 7), (42, y + h - 7), (8, y + h - 7))
            _yazi(p, QRectF(10, y, 36, h), str(r["sira"] or "-"), 19, "#2b2308" if (r["sira"] or 99) <= 3 else tema.SOLUK)
            isim = self.adlar.get(r["takim"], "")
            _yazi(p, QRectF(66, y + (4 if isim else 0), 194, 23 if isim else h), r["takim"], 19, tema.BASLIK, SOL)
            if isim:
                _yazi(p, QRectF(66, y + 25, 194, 17), isim, 13, tema.SOLUK, SOL, False)
            _yazi(p, QRectF(x_g, y, 84, h), f"{r['g']}-{r['m']}-{r['b']}", 17, tema.BASLIK, SOL)
            for j, f in enumerate(self.form.get(r["takim"], [])[-5:]):
                p.fillRect(QRectF(x_f + j * 20, y + h / 2 - (8 if f == "g" else 3 if f == "b" else 0), 14, 6 if f == "b" else 8), QColor(dict(g=tema.IYI, b=tema.SARI, m=tema.HATA)[f]))
            for j, n in enumerate((r["wp"], r["ap"], r["sp"])):
                _yazi(p, QRectF(x_w + j * 62, y, 56, h), str(n), 16, tema.YAZI, SOL)
            g = en * (r["ortalama"] or 0) / ust * q
            p.fillRect(QRectF(x_c, y + 13, g, h - 26), QColor(tema.SARI if i < 3 else tema.PASIF))
            _yazi(p, QRectF(x_c + g + 8, y, 60, h), "-" if r["ortalama"] is None else sayi(r["ortalama"] * q, 1), 16, tema.BASLIK, SOL)
            _yazi(p, QRectF(W - 76, y, 64, h), str(r["en_yuksek"] if r["en_yuksek"] is not None else "-"), 18, tema.BASLIK, SAG)
            p.fillRect(QRectF(0, y + h - 1, W, 1), QColor(tema.CIZGI))


class YanTablo(QWidget):
    """Tam ekranda sağdaki özet: varsa son final turu, ilk sıralar ve en iyi Skills puanları."""
    adlar = {}

    def __init__(self):
        super().__init__()
        self.setFixedWidth(330)
        self.S, self.K, self.no, self.F = [], [], (), []

    def doldur(self, sira, skills, no=(), final=()):
        """final: son turun maçları (varsa)."""
        self.S, self.K, self.no, self.F = sira, skills, set(no), list(final)[-8:]
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = float(self.width()), float(self.height())
        p.fillRect(self.rect(), QColor(tema.PANEL))
        y = 0.
        if self.F:
            p.fillRect(QRectF(0, 0, W, 38), QColor(ALTIN))
            _yazi(p, QRectF(18, 0, W - 30, 38), C(R.TURLAR[self.F[-1]["tur"]]), 18, "#2b2308", SOL)
            y = 38.
            for m in self.F:
                k = kazanan(m)
                for i, (L, puan, kim) in enumerate(((m["kirmizi"], m["pk"], "kirmizi"), (m["mavi"], m["pm"], "mavi"))):
                    q = QRectF(0, y + 3 + i * 22, W, 21)
                    p.fillRect(QRectF(0, q.y(), 6, 21), QColor(RENK[kim][0]))
                    _yazi(p, QRectF(16, q.y(), W - 90, 21), "  ".join(L), 16, tema.BASLIK if k in (None, kim, "berabere") else tema.SOLUK, SOL)
                    _yazi(p, QRectF(W - 74, q.y(), 60, 21), str(puan) if k else "-", 17, tema.BASLIK if k == kim else tema.SOLUK, SAG)
                p.fillRect(QRectF(0, y + 48, W, 1), QColor(tema.CIZGI))
                y += 49
            y += 8
        n = max(3, int((H - y - 84) / 42))                   # sığan satır; üçte biri Skills'e
        ks = min(len(self.K), max(3, n // 3)) if n > 6 else 0
        for baslik, L in ((C("SIRALAMA"), [(r["sira"], r["takim"], f"{r['g']}-{r['m']}-{r['b']}", "-" if r["ortalama"] is None else sayi(r["ortalama"], 1)) for r in self.S[:n - ks]]),
                          ("SKILLS", [(i, x["ad"], f"{x['otonom'] or 0} + {x['surucu'] or 0}", (x["otonom"] or 0) + (x["surucu"] or 0)) for i, x in enumerate(self.K[:ks], 1)])):
            if not L:
                continue
            p.fillRect(QRectF(0, y, W, 38), QColor(tema.KUTU))
            poli(p, tema.SARI, (0, y), (8, y), (0, y + 38))
            _yazi(p, QRectF(18, y, W - 30, 38), baslik, 18, tema.BASLIK, SOL)
            y += 38
            for s, ad, a, b in L:
                if ad in self.no:
                    p.fillRect(QRectF(0, y + 6, 3, 30), QColor(tema.SARI))
                _yazi(p, QRectF(14, y, 32, 42), str(s or "-"), 18, tema.SARI if (s or 99) <= 3 and tema.AD == "koyu" else tema.SOLUK, SOL)
                isim = self.adlar.get(ad, "")
                _yazi(p, QRectF(50, y + (2 if isim else 0), 134, 22 if isim else 42), ad, 19, tema.BASLIK, SOL)
                if isim:
                    _yazi(p, QRectF(50, y + 23, 134, 16), isim, 12, tema.SOLUK, SOL, False)
                _yazi(p, QRectF(190, y, 66, 42), a, 15, tema.SOLUK, SOL)
                _yazi(p, QRectF(W - 84, y, 70, 42), str(b), 20, tema.BASLIK, SAG)
                p.fillRect(QRectF(0, y + 41, W, 1), QColor(tema.CIZGI))
                y += 42
            y += 8


class Anlati(QWidget):
    """Tabeladaki maçın yazılı anlatımı; yeni metin harf harf yazılır."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(50)
        self.t, self.saat, self.zam = "", QElapsedTimer(), QTimer(self)
        self.zam.timeout.connect(self._tik)

    def goster(self, t):
        if t != self.t:
            self.t = t
            self.setAccessibleName(t)
            self.setToolTip(t)
            self.saat.start()
            self.zam.start(30)
            self.update()

    def _tik(self):
        if self.saat.elapsed() > len(self.t) * 16 + 200:
            self.zam.stop()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        n = int(self.saat.elapsed() / 16) if self.zam.isActive() else len(self.t)
        W, h = self.width(), self.height()
        p.fillRect(self.rect(), QColor(tema.PANEL))
        p.fillRect(QRectF(0, 0, 4, h), QColor(tema.SARI))
        # boyut tüm metne göre seçilir, yazılırken harfler küçülmesin
        px, hz = 16, int(SOL | Qt.TextWordWrap)
        while px > 12 and QFontMetricsF(tema.metin(px)).boundingRect(QRectF(0, 0, W - 32, 500), hz, self.t).height() > h - 4:
            px -= 1
        f = tema.metin(px)
        p.setFont(f)
        p.setPen(QColor(tema.BASLIK))
        p.drawText(QRectF(18, 0, W - 32, h), hz, self.t[:n])


class Agac(Giris, QWidget):
    """Final ağacı: Son 16'dan kupaya. Yayımlanmamış maça önceki turu geçenler yazılır, tahmin yapılmaz."""
    secildi = Signal(object)
    adlar = {}

    def __init__(self):
        super().__init__()
        self.E, self.samp, self.no, self.sirada, self.yer = {}, None, set(), None, []
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.giris_kur()
        self.saat, self.zam = QElapsedTimer(), QTimer(self)
        self.saat.start()
        self.zam.timeout.connect(self.update)

    def doldur(self, L, no=()):
        self.E, self.samp, self.no = R.eleme(L), R.sampiyon(L), set(no)
        bek = [m for m in R.siradakiler(L) if m["tur"] in ELEME]
        self.sirada = bek[0]["id"] if bek else None
        self.T = [t for t in ELEME if t in self.E]
        self.T = list(ELEME[ELEME.index(self.T[0]):]) if self.T else []
        self.setMinimumHeight(60 + 2 ** (len(self.T) - 1) * 62 if self.T else 260)
        self.update()

    def showEvent(self, _):
        self.zam.start(60)

    def hideEvent(self, _):
        self.zam.stop()

    def _vuran(self, e):
        return next((i for r, i in self.yer if r.contains(e.position())), None)

    def mouseMoveEvent(self, e):
        self.setCursor(Qt.PointingHandCursor if self._vuran(e) is not None else Qt.ArrowCursor)

    def mousePressEvent(self, e):
        i = self._vuran(e)
        if i is not None:
            self.secildi.emit(i)

    def _gecen(self, c, k):
        """Bir önceki turun k numaralı serisini geçen takımlar ya da None."""
        s = self.E.get(self.T[c], {}).get(k) if c >= 0 else None
        return s[s["kazanan"]] if s and s["kazanan"] else None

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H, t = float(self.width()), float(self.height()), self.saat.elapsed() / 1000
        self.yer = []
        if not self.T:
            kupa(p, W / 2, 100 + 4 * math.sin(t * 1.6), 120)
            _yazi(p, QRectF(0, 180, W, 34), C("Final maçları bekleniyor"), 24, tema.BASLIK)
            _yazi(p, QRectF(0, 214, W, 26), C("Eşleşmeler VEX Events'te yayımlanınca final ağacı burada kurulur."), 15, tema.SOLUK, Qt.AlignCenter, False)
            return
        n, ara, ust = len(self.T), 34., 44.
        g = (W - ara * (n - 1) - 8) / n
        kutu = lambda c, k: (4 + c * (g + ara), ust + (k - .5) * (H - ust - 8) / 2 ** (n - 1 - c))
        bh = min(76., (H - ust - 8) / 2 ** (n - 1) - 6)
        for c, tur in enumerate(self.T):                     # bağlantılar
            x, _y = kutu(c, 1)
            _yazi(p, QRectF(x, 4, g, 30), C(R.TURLAR[tur]), 18, tema.SARI if tur == 5 and tema.AD == "koyu" else tema.BASLIK)
            if c == n - 1:
                break
            for k in range(1, 2 ** (n - 1 - c) + 1):
                if c == 0 and k not in self.E.get(tur, {}):
                    continue
                (x0, y0), (x1, y1) = kutu(c, k), kutu(c + 1, (k + 1) // 2)
                bitti = self._gecen(c, k) is not None
                p.setPen(QPen(QColor(ALTIN if bitti else tema.KENAR), 3 if bitti else 1.5))
                xm, q = x0 + g + ara / 2, self.pay(c * 4 + 3)
                p.drawLine(int(x0 + g), int(y0), int(xm), int(y0))
                if q > .3:
                    p.drawLine(int(xm), int(y0), int(xm), int(y1))
                if q > .6:
                    p.drawLine(int(xm), int(y1), int(x1), int(y1))
        for c, tur in enumerate(self.T):
            for k in range(1, 2 ** (n - 1 - c) + 1):
                s = self.E.get(tur, {}).get(k)
                if s is None and c == 0:                     # bu turu oynamadan geçen ittifak
                    continue
                x, y = kutu(c, k)
                y -= bh / 2
                q = self.pay(c * 4 + k % 4)
                p.setOpacity(q)
                x += (1 - q) * 40
                p.fillRect(QRectF(x, y, g, bh), QColor(tema.PANEL))
                m = s["maclar"][-1] if s else None
                if m:
                    self.yer.append((QRectF(x, y, g, bh), m["id"]))
                cok = bool(s) and len(s["maclar"]) > 1
                for i, kim in enumerate(("kirmizi", "mavi")):
                    L = s[kim] if s else self._gecen(c - 1, 2 * k - 1 + i)
                    kaz, r = bool(s) and s["kazanan"] == kim, QRectF(x, y + i * bh / 2, g, bh / 2)
                    if kaz:
                        p.fillRect(r, QColor(RENK[kim][0]))
                    p.fillRect(QRectF(x, r.y(), 6, bh / 2), QColor(RENK[kim][0] if s else tema.KENAR))
                    if not L:
                        _yazi(p, r.adjusted(16, 0, -8, 0), C("belli değil"), 13, tema.SOLUK, SOL, False)
                        continue
                    renk, ad = "#ffffff" if kaz else tema.SOLUK if s and s["kazanan"] else tema.BASLIK, isimler(L, self.adlar)
                    iki = bh / 2 >= 30 and ad
                    _yazi(p, QRectF(x + 14, r.y() + (2 if iki else 0), g - 70, bh / 4 + 2 if iki else bh / 2), "  ".join(L), 16, renk, SOL)
                    if iki:
                        _yazi(p, QRectF(x + 14, r.y() + bh / 4 + 2, g - 70, bh / 4 - 2), ad, 12, "#ffffff" if kaz else tema.SOLUK, SOL, False)
                    if s and (cok or m["oynandi"]):          # seride kazanılan maç, tek maçta puan
                        _yazi(p, QRectF(x + g - 54, r.y(), 44, bh / 2), str(s["g"][kim] if cok else m["pk"] if kim == "kirmizi" else m["pm"]), 21, renk, SAG)
                    if self.no & set(L):
                        p.fillRect(QRectF(x + 14, r.bottom() - 3, 60, 2), QColor(tema.SARI))
                p.setBrush(Qt.NoBrush)
                if m and m["id"] == self.sirada:             # sıradaki maç nabız gibi atar
                    a = .5 + .5 * math.sin(t * 4)
                    p.setPen(QPen(QColor(ALTIN), 2 + 2.5 * a))
                else:
                    p.setPen(QPen(QColor(ALTIN if tur == 5 else tema.KENAR), 2 if tur == 5 else 1))
                p.drawRect(QRectF(x, y, g, bh))
                p.setOpacity(1)
        x, y = kutu(n - 1, 1)
        if y - bh / 2 > 150:                                 # finalin üstünde kupa
            h = min(150., y - bh / 2 - 70)
            kupa(p, x + g / 2, y - bh / 2 - 16 - h / 2 + (3 * math.sin(t * 1.6)), h)
        if self.samp and H - y - bh / 2 > 80:
            _yazi(p, QRectF(x, y + bh / 2 + 10, g, 34), C("ŞAMPİYON"), 28, ALTIN if tema.AD == "koyu" else tema.BASLIK)
            _yazi(p, QRectF(x, y + bh / 2 + 44, g, 26), "  ".join(self.samp), 18, tema.BASLIK)
