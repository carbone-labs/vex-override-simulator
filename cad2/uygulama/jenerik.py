"""Gerçek maçlar bölümünün jenerikleri: maç sonucu, karşılaşma (VS), manşet, etkinlik açılışı ve sekme geçişi. Yalnız QPainter ile çizilir."""
import math
import os
import random

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from uygulama import tema
from uygulama.dil import C
from vexsim import gercek as R

RENK = dict(mavi=("#1f55b0", "#3f7be0", "#ffffff"), kirmizi=("#b3262e", "#dc4850", "#ffffff"), berabere=("#e8c23e", "#f4dc7c", "#2b2308"),
            sari=("#e8c23e", "#f4dc7c", "#2b2308"), koyu=("#12161d", "#364152", "#ffffff"))      # zemin, öncü şerit, yazı; iki temada da aynı
ALTIN = "#e8c23e"
SURE = dict(sonuc=5.6, vs=6.4, manset=5., acilis=2.6, gecis=.55, sampiyon=11.)


def kazanan(m):
    """"kirmizi" | "mavi" | "berabere" | None (oynanmadı)."""
    if not m["oynandi"]:
        return None
    return "berabere" if m["pk"] == m["pm"] else "kirmizi" if m["pk"] > m["pm"] else "mavi"


def yum(x):                                                  # hızlı başlar, yumuşak durur
    x = min(1., max(0., x))
    return 1 - (1 - x) ** 4


def yazi(p, r, t, px, renk, hiza=Qt.AlignCenter, baslik=True):
    """Alana sığmayan yazı küçülür, en son "..." ile kısalır."""
    px = int(px)
    f = tema.baslik(px) if baslik else tema.metin(px)
    en = QFontMetricsF(f).horizontalAdvance(t)
    if en > r.width() and px > 11:
        px = max(11, int(px * r.width() / en))
        f = tema.baslik(px) if baslik else tema.metin(px)
    t = QFontMetricsF(f).elidedText(t, Qt.ElideRight, max(1., r.width() + 1))
    p.setFont(f)
    p.setPen(QColor(renk))
    p.drawText(r, int(hiza), t)


def poli(p, renk, *xy):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(renk))
    p.drawPolygon(QPolygonF([QPointF(*a) for a in xy]))


def carpan(p, r, t, px, renk, gecen):
    """Harfleri tek tek büyükten yerine çarpan başlık."""
    f = tema.baslik(int(px))
    en = QFontMetricsF(f).horizontalAdvance(t)
    if en > r.width():
        f = tema.baslik(max(11, int(px * r.width() / en)))
    m = QFontMetricsF(f)
    x, y = r.center().x() - m.horizontalAdvance(t) / 2, r.center().y() + m.capHeight() / 2
    p.setFont(f)
    p.setPen(QColor(renk))
    o0 = p.opacity()
    for i, h in enumerate(t):
        q, g = yum((gecen - i * .028) / .3), m.horizontalAdvance(h)
        if q > 0 and h != " ":
            if q >= 1:
                p.drawText(QPointF(x, y), h)
            else:
                p.save()
                p.setOpacity(o0 * q)
                p.translate(x + g / 2, y - m.capHeight() / 2)
                p.scale(1 + (1 - q) * 1.6, 1 + (1 - q) * 1.6)
                p.drawText(QPointF(-g / 2, m.capHeight() / 2), h)
                p.restore()
        x += g


def kupa(p, x, y, h, renk=ALTIN, koyu="#a8841a"):
    """Ortası (x, y), yüksekliği h olan kupa."""
    p.save()
    p.translate(x, y - h / 2)
    p.setPen(QPen(QColor(renk), h * .055))
    p.setBrush(Qt.NoBrush)
    for s in (-1, 1):
        p.drawEllipse(QPointF(s * h * .3, h * .2), h * .13, h * .15)
    y_ = QPainterPath(QPointF(-h * .3, 0))
    y_.lineTo(h * .3, 0)
    y_.cubicTo(h * .3, h * .42, h * .14, h * .52, 0, h * .56)
    y_.cubicTo(-h * .14, h * .52, -h * .3, h * .42, -h * .3, 0)
    p.fillPath(y_, QColor(renk))
    poli(p, koyu, (h * .12, h * .06), (h * .24, h * .06), (h * .14, h * .4), (h * .06, h * .44))
    poli(p, renk, (-h * .05, h * .54), (h * .05, h * .54), (h * .07, h * .76), (-h * .07, h * .76))
    poli(p, koyu, (-h * .2, h * .76), (h * .2, h * .76), (h * .24, h * .9), (-h * .24, h * .9))
    poli(p, renk, (-h * .3, h * .9), (h * .3, h * .9), (h * .3, h), (-h * .3, h))
    p.restore()


class Jenerik(QWidget):
    """Üstüne konduğu alanı kaplayan sahne. Tıklayınca geçilir.

    Sahne sözlüğü: tip; sonuc: m, ust, alt, ozel, kutla / vs: m, ust, alt, bilgi {takım: yazı} / manset: renk, ust, baslik, alt / acilis: baslik, alt / sampiyon: takimlar [(no, ad)], ust, alt / gecis.
    İsteğe bağlı: eleme (final maçı: altın çerçeve, daha uzun), adlar {takım: ad}, giris (0 süpürme, 1 panjur, 2 çarpışma).
    """
    bitti = Signal()

    def __init__(self, parent):
        super().__init__(parent)
        self.hide()
        self.setCursor(Qt.PointingHandCursor)
        self.saat, self.s, self.sure = QElapsedTimer(), None, 3.
        self.zam = QTimer(self)
        self.zam.setTimerType(Qt.PreciseTimer)
        self.zam.timeout.connect(self._tik)

    def oynat(self, s, alan=None):
        self.s, self.sure = s, SURE[s["tip"]] + (1.9 if s.get("ozel") else 0) + (1.2 if s.get("kutla") else 0) + (.8 if s.get("eleme") else 0)
        self.sure = max(self.sure, s.get("en_az", 0))              # sesli anlatım bitene kadar
        z = random.Random(7)
        self.kagit = [(z.random(), z.uniform(0, 1.6), z.uniform(.3, .75), z.uniform(-4, 4), z.uniform(7, 16), z.choice(("#ffffff", "#e8c23e", "#0c0f14"))) for _ in range(170)] if s.get("kutla") else []
        self.kivilcim = [(z.uniform(0, math.tau), z.uniform(.25, 1.), z.uniform(1.5, 5)) for _ in range(46)]
        self.fisek = [(z.uniform(.1, .9), z.uniform(.1, .5), 1. + i * .42 + z.uniform(0, .2), z.choice(("#ffffff", ALTIN, "#ff8a90", "#8ab4ff")), z.uniform(.7, 1.3)) for i in range(24)] if s.get("kutla") else []
        self.setAttribute(Qt.WA_TransparentForMouseEvents, s["tip"] == "gecis")
        self.setAttribute(Qt.WA_OpaquePaintEvent, s["tip"] != "gecis")
        self.hide()
        self.setGeometry(alan or self.parentWidget().rect())
        self.cikti = s["tip"] == "gecis"
        self._arka_al()
        self.raise_()
        self.show()
        self.saat.start()
        self.zam.start(16)

    def _arka_al(self):
        """Altta kalan sayfanın resmi: sahne boyunca alttaki parçalar her karede yeniden çizilmesin."""
        self.arka = self.parentWidget().grab(self.geometry()) if self.s["tip"] != "gecis" else None

    def oynuyor(self):
        return self.zam.isActive()

    def _tik(self):
        t = self.saat.elapsed() / 1000
        if t >= self.sure:
            self.gec()
            return
        if not self.cikti and t > self.sure - .6:                # çıkışta sayfanın yeni hâli görünsün
            self.cikti = True
            self.hide()
            self._arka_al()
            self.show()
        self.update()

    def dur(self):
        self.zam.stop()
        self.hide()

    def gec(self):
        if self.zam.isActive():
            self.dur()
            self.bitti.emit()

    def mousePressEvent(self, _):
        self.gec()

    # ------------------------------------------------------------ parçalar
    def paintEvent(self, _):
        if self.s is None:
            return
        p = QPainter(self)
        self.kapali = self.s["tip"] != "gecis" and 1.15 < self.saat.elapsed() / 1000 < self.sure - .55      # sahne alanı tümüyle kaplıyor
        if self.arka is not None and not self.kapali:
            p.drawPixmap(0, 0, self.arka)
        p.setRenderHint(QPainter.Antialiasing)
        getattr(self, "_" + self.s["tip"])(p, float(self.width()), float(self.height()), self.saat.elapsed() / 1000)

    def _supur(self, p, W, H, t, k, renkler, cikis):
        """Zemini eğik şeritlerle kapat (mavi sağdan, kırmızı soldan, beraberlik iki yandan); çıkışta aynı yönde sil."""
        if self.kapali:
            p.fillRect(self.rect(), QColor(renkler[0]))
            return
        e = H * .35
        for gec, renk in zip((0, .08, .16), ("#ffffff", renkler[1], renkler[0])):
            a = yum((t - gec) / .5)
            if k in ("berabere", "sari"):
                y = (W / 2 + e) * a * (1 - cikis)
                poli(p, renk, (-e, 0), (y, 0), (y - e, H), (-e, H))
                poli(p, renk, (W + e, 0), (W - y + e, 0), (W - y, H), (W + e, H))
            elif k == "mavi":
                x0, x1 = W - (W + e) * a, W + e - (W + e) * cikis
                poli(p, renk, (x0 + e, 0), (x1, 0), (x1 - e, H), (x0, H))
            else:
                x0, x1 = (W + e) * cikis - e, (W + e) * a
                poli(p, renk, (x0 + e if cikis else 0, 0), (x1, 0), (x1 - e, H), (x0 if cikis else 0, H))

    def _zemin(self, p, W, H, t, k, renkler, cikis, giris):
        """Sahnenin gelişi. Çıkış hep süpürmedir. Dönen değer: yazıların başlama gecikmesi (sn)."""
        if self.kapali or cikis > 0 or giris == 0 or k in ("berabere", "sari"):
            self._supur(p, W, H, t, k, renkler, cikis)
            return 0.
        if giris == 1:                                       # panjur: eğik bantlar sırayla iner
            n, e = 9, H * .35
            g = (W + e) / n
            for i in range(n):
                j = i if k != "mavi" else n - 1 - i
                a, x = yum((t - i * .045) / .4), j * g - e
                yukari = i % 2
                y0, y1 = (H * (1 - a), H) if yukari else (0, H * a)
                ex = lambda y: e * (1 - y / H)
                poli(p, renkler[0] if a > .9 else renkler[1], (x + ex(y0), y0), (x + g + 1 + ex(y0), y0), (x + g + 1 + ex(y1), y1), (x + ex(y1), y1))
            return .1
        # çarpışma: iki renk ortada buluşur, kazanan öbürünü iter
        a = yum(t / .32)
        yon = 1 if k == "kirmizi" else -1
        it = yum((t - .5) / .45) * (W / 2 + H * .4) * yon
        titre = math.sin(t * 90) * H * .006 if .3 < t < .55 else 0
        e, x = H * .3, W / 2 + it + titre
        ac = (1 - a) * (W / 2 + e)
        poli(p, RENK["kirmizi"][0], (-e, 0), (x + e / 2 - ac, 0), (x - e / 2 - ac, H), (-e, H))
        poli(p, RENK["mavi"][0], (W + e, 0), (x + e / 2 + ac, 0), (x - e / 2 + ac, H), (W + e, H))
        if a > .95:
            poli(p, "#ffffff", (x + e / 2 - 5, 0), (x + e / 2 + 5, 0), (x - e / 2 + 5, H), (x - e / 2 - 5, H))
        self._sicra(p, W / 2, H / 2, H * .7, t, .3, "#ffffff")
        return .45

    def _sicra(self, p, x, y, r, t, an, renk):
        """Çarpma anında dışa fırlayan kıvılcımlar."""
        q = (t - an) / .75
        if not 0 < q < 1:
            return
        p.save()
        p.setOpacity(p.opacity() * (1 - q))
        for a, hiz, kal in self.kivilcim:
            d = yum(q) * r * hiz
            u, c, si = d * .75, math.cos(a), math.sin(a)
            p.setPen(QPen(QColor(renk), kal * (1 - q * .6), Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(x + c * u, y + si * u), QPointF(x + c * d, y + si * d))
        p.restore()

    def _huzme(self, p, W, H, t, renk="#ffffff", guc=.1):
        """Alttan yukarı salınan sahne ışıkları."""
        p.save()
        p.setOpacity(p.opacity() * guc)
        p.setRenderHint(QPainter.Antialiasing, False)
        for i, x in enumerate((.08, .36, .64, .92)):
            a = math.sin(t * (1.1 + i * .17) + i * 1.7) * .5
            x0, u = W * x, H * 1.5
            poli(p, renk, (x0 - 8, H + 5), (x0 + 8, H + 5), (x0 + math.sin(a + .1) * u, H - math.cos(a + .1) * u), (x0 + math.sin(a - .1) * u, H - math.cos(a - .1) * u))
        p.restore()

    def _havai(self, p, W, H, t):
        """Havai fişekler."""
        for x, y, an, renk, b in self.fisek:
            q = (t - an) / 1.1
            if 0 < q < 1:
                p.save()
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(renk))
                p.setOpacity(1 - q)
                r_, c = yum(q) * H * .2 * b, max(1.5, H * .006 * (1 - q * .5))
                for i in range(26):
                    a, k = math.tau * i / 26, 1 if i % 2 else .62
                    p.drawEllipse(QPointF(x * W + math.cos(a) * r_ * k, y * H + math.sin(a) * r_ * k + q * q * H * .06), c, c)
                p.restore()

    @staticmethod
    def _cerceve(p, W, H, t):
        """Final maçlarının altın köşe çerçevesi; çizilerek gelir."""
        a, k, u = yum((t - .5) / .6), max(4., H * .009), .34
        g, d, b = W * u * a, H * u * a, H * .03
        for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            x, y = W - b if sx else b, H - b if sy else b
            p.fillRect(QRectF(x - g if sx else x, y - k if sy else y, g, k), QColor(ALTIN))
            p.fillRect(QRectF(x - k if sx else x, y - d if sy else y, k, d), QColor(ALTIN))

    def _isik(self, p, W, H, t, guc=.08):
        """Zeminde akan eğik ışık şeritleri."""
        p.save()
        p.setOpacity(p.opacity() * guc)
        p.setRenderHint(QPainter.Antialiasing, False)
        adim, e = max(120., W * .13), H * .5
        x = -e - adim + (t * 170) % adim
        while x < W + e:
            poli(p, "#ffffff", (x + e, 0), (x + e + adim * .42, 0), (x + adim * .42, H), (x, H))
            x += adim
        p.restore()

    @staticmethod
    def _sars(t, an, guc):
        q = t - an
        return QPointF(0, 0) if q < 0 or q > .6 else QPointF(math.sin(q * 71) * guc * math.exp(-q * 8), math.cos(q * 57) * guc * .7 * math.exp(-q * 8))

    @staticmethod
    def _parla(p, W, H, t, an):
        q = 1 - (t - an) / .28
        if 0 < q <= 1:
            p.save()
            p.setOpacity(.55 * q)
            p.fillRect(QRectF(0, 0, W, H), QColor("#ffffff"))
            p.restore()

    # ------------------------------------------------------------ sahneler
    def _sonuc(self, p, W, H, t):
        s, m = self.s, self.s["m"]
        k, cikis = kazanan(m), yum((t - self.sure + .4) / .4)
        renk, buyuk = RENK[k], H > 380
        d = .45 if s.get("giris") == 2 and k != "berabere" else .1 if s.get("giris") == 1 else 0.
        self._zemin(p, W, H, t, k, renk, cikis, s.get("giris", 0))
        if t < .4 + d or cikis > .2:
            return
        p.setOpacity(1 - cikis * 5)
        self._isik(p, W, H, t)
        if buyuk:
            self._huzme(p, W, H, t)
            self._sicra(p, W / 2, H * .25, H * .75, t, .72 + d, "#ffffff")
        if s.get("eleme") and buyuk:
            self._cerceve(p, W, H, t)
        t_, t = t, t - d
        an = .55
        p.save()
        p.translate(self._sars(t, an + .3, H * .018))
        ad = {"mavi": C("MAVİ KAZANDI"), "kirmizi": C("KIRMIZI KAZANDI")}.get(k, C("BERABERE"))
        oz_an = 3.
        if s.get("ozel") and t > oz_an:
            ad, an = s["ozel"], oz_an
        sk = yum((t - .75) / 1.1)
        skor = (round(m["pk"] * sk), round(m["pm"] * sk))
        if buyuk:
            yazi(p, QRectF(W * .05, H * .06, W * .9, H * .07), s["ust"], H * .032, renk[2])
            carpan(p, QRectF(W * .05, H * .13, W * .9, H * .24), ad, H * .19, renk[2], t - an)
            self._skor_panosu(p, QRectF(W * .07, H * .41, W * .86, H * .36), m, k, skor, sk, t)
            A = [s["alt"]] + list(s.get("anlat") or ())            # alt yazılar sırayla: sonuç, sonra anlatım
            sur = max(1.1, (self.sure - d - 2.2) / len(A))
            i = min(len(A) - 1, max(0, int((t - 1.7) / sur)))
            q = yum((t - 1.7 - i * sur) / .35)
            p.setOpacity(q)
            yazi(p, QRectF(W * .07, H * .82 + (1 - q) * 30, W * .86, H * .09), A[i], H * .042, renk[2])
        else:
            yazi(p, QRectF(30, H * .05, W - 60, H * .15), f"{s['ust']}    {skor[0]} - {skor[1]}", max(14, H * .09), renk[2])
            carpan(p, QRectF(30, H * .2, W - 60, H * .48), ad, H * .4, renk[2], t - an)
            p.setOpacity(yum((t - 1.) / .4))
            yazi(p, QRectF(30, H * .7, W - 60, H * .18), s["alt"], max(15, H * .11), renk[2])
        p.restore()
        p.setOpacity(1)
        self._parla(p, W, H, t, an + .12)
        if s.get("ozel") and buyuk:
            self._sicra(p, W / 2, H * .25, H * .9, t, oz_an + .15, ALTIN if k != "berabere" else "#ffffff")
        self._havai(p, W, H, t_)
        self._konfeti(p, W, H, t_)

    def _skor_panosu(self, p, r, m, k, skor, sk, t):
        """Koyu pano: iki ittifakın takımları, skorları ve puanların çekişme çubuğu."""
        g = yum((t - .55) / .4)
        x, y, w, h = r.x(), r.y(), r.width(), r.height() * g
        p.fillRect(QRectF(x, y, w, h + 6), QColor("#0c0f14"))
        if g < .9:
            return
        nab = 1 + .05 * math.exp(-max(0., t - 1.85) * 5) * (t > 1.85)
        for sol, L, n, kim in ((True, m["kirmizi"], skor[0], "kirmizi"), (False, m["mavi"], skor[1], "mavi")):
            hz = (Qt.AlignLeft if sol else Qt.AlignRight) | Qt.AlignVCenter
            kaz = k in (kim, "berabere")
            a = QRectF(x + w * (.03 if sol else .52), y, w * .45, h)
            yazi(p, QRectF(a.x(), y + h * .06, a.width(), h * .17), "   ".join(L), h * .13, RENK[kim][1] if kaz else "#8d97a6", hz)
            yazi(p, QRectF(a.x(), y + h * .22, a.width(), h * .1), "   ".join(x for x in ((self.s.get("adlar") or {}).get(i, "") for i in L) if x), h * .07, "#d9dee6" if kaz else "#7d8796", hz)
            yazi(p, QRectF(a.x(), y + h * .3, a.width(), h * .52), str(n), h * .46 * (nab if kaz else 1), "#ffffff" if kaz else "#7d8796", hz)
        top, cy = max(1, m["pk"] + m["pm"]), y + h * .84
        pay = .5 + (m["pk"] / top - .5) * sk if m["pk"] + m["pm"] else .5
        p.fillRect(QRectF(x, cy, w * pay, h * .16), QColor(RENK["kirmizi"][0]))
        p.fillRect(QRectF(x + w * pay, cy, w * (1 - pay), h * .16), QColor(RENK["mavi"][0]))
        poli(p, "#ffffff", (x + w * pay + 6, cy - 4), (x + w * pay + 14, cy - 4), (x + w * pay - 6, y + h + 4), (x + w * pay - 14, y + h + 4))

    def _konfeti(self, p, W, H, t):
        p.setPen(Qt.NoPen)
        for x, gec, hiz, don, b, renk in self.kagit:
            q = (t - .9 - gec) * hiz
            if 0 < q < 1.1:
                p.save()
                p.translate(x * W + math.sin(q * 9 + x * 20) * 22, q * H * 1.05)
                p.rotate(q * 90 * don)
                p.setBrush(QColor(renk))
                p.drawRect(QRectF(-b / 2, -b / 4, b, b / 2 * abs(math.cos(q * 8 + x * 9)) + 1))
                p.restore()

    def _yarilar(self, p, W, H, a):
        """İki ittifak rengi yanlardan gelip eğik çizgide buluşur (a=1 kapalı)."""
        e, y = H * .3, (W / 2 + H * .15) * a
        poli(p, RENK["kirmizi"][0], (-e, 0), (y, 0), (y - e, H), (-e, H))
        poli(p, RENK["mavi"][0], (W + e, 0), (W - y + e, 0), (W - y, H), (W + e, H))

    def _vs(self, p, W, H, t):
        s, m = self.s, self.s["m"]
        cikis = yum((t - self.sure + .4) / .4)
        self._yarilar(p, W, H, yum(t / .4) * (1 - cikis))
        if t < .3 or cikis > .2:
            return
        p.save()
        self._isik(p, W, H, t, .06)
        buyuk = H > 380
        if buyuk:
            self._huzme(p, W, H, t, guc=.12)
        if s.get("eleme"):
            self._cerceve(p, W, H, t)
        self._sicra(p, W / 2, H / 2, H * .8, t, .72, ALTIN)
        if t > 1.4:                                          # VS'ten yayılan halka vuruşları
            h_ = (t - 1.4) % 1.3 / 1.3
            p.save()
            p.setOpacity(.35 * (1 - h_))
            p.setPen(QPen(QColor("#ffffff"), H * .008))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(W / 2, H / 2), H * (.2 + .45 * yum(h_)), H * (.2 + .45 * yum(h_)))
            p.restore()
        p.translate(self._sars(t, .72, H * .02))
        n = max(1, len(m["kirmizi"]), len(m["mavi"]))
        ust, sat = (H * .24, H * .52 / n) if buyuk else (H * .2, H * .64 / n)
        for sol, L in ((True, m["kirmizi"]), (False, m["mavi"])):
            hz = (Qt.AlignLeft if sol else Qt.AlignRight) | Qt.AlignVCenter
            for i, no in enumerate(L):
                q = yum((t - .4 - i * .12) / .45)
                p.setOpacity(q)
                x = (W * .05 if sol else W * .6) + (1 - q) * W * .2 * (-1 if sol else 1)
                yazi(p, QRectF(x, ust + i * sat, W * .35, sat * .62), no, sat * (.52 if buyuk else .56), "#ffffff", hz)
                yazi(p, QRectF(x, ust + i * sat + sat * .6, W * .35, sat * .3), s["bilgi"].get(no, ""), max(12, sat * .16 if buyuk else sat * .25), "#ffffff", hz)
        q = yum((t - .62) / .28)
        if q > 0:
            p.setOpacity(q)
            p.save()
            p.translate(W / 2, H * .5)
            b = (H * .17 if buyuk else H * .3) * (1 + (1 - q) * 1.8 + .02 * math.sin(t * 6))
            poli(p, "#0c0f14", (-b * .75, -b), (b * 1.25, -b), (b * .75, b), (-b * 1.25, b))
            poli(p, "#e8c23e", (-b * .62, -b * .86), (b * 1.07, -b * .86), (b * .62, b * .86), (-b * 1.07, b * .86))
            yazi(p, QRectF(-b, -b * .8, b * 2, b * 1.6), "VS", b * 1.05, "#2b2308")
            p.restore()
        p.setOpacity(yum((t - .9) / .4))
        yazi(p, QRectF(W * .05, H * (.05 if buyuk else .02), W * .9, H * (.12 if buyuk else .16)), s["ust"], H * (.06 if buyuk else .1), "#ffffff")
        A = [s["alt"]] + (list(s.get("anlat") or ()) if buyuk else [])
        alt = A[min(len(A) - 1, int(max(0., t - 1.6) / max(1.1, (self.sure - 2.2) / len(A))))]
        yazi(p, QRectF(W * .07, H * (.84 if buyuk else .85), W * .86, H * (.08 if buyuk else .14)), alt, max(13, H * (.035 if buyuk else .08)), "#ffffff")
        p.restore()
        self._parla(p, W, H, t, .72)

    def _manset(self, p, W, H, t):
        s = self.s
        renk, cikis = RENK[s["renk"]], yum((t - self.sure + .4) / .4)
        self._supur(p, W, H, t, s["renk"], renk, cikis)
        if t < .4 or cikis > .2:
            return
        p.setOpacity(1 - cikis * 5)
        self._isik(p, W, H, t, .12 if s["renk"] != "koyu" else .05)
        self._huzme(p, W, H, t, "#ffffff" if s["renk"] != "koyu" else ALTIN, .14)
        self._sicra(p, W / 2, H / 2, H * .9, t, .67, "#ffffff" if s["renk"] != "koyu" else ALTIN)
        if s.get("eleme"):
            self._cerceve(p, W, H, t)
        p.save()
        p.translate(self._sars(t, .85, H * .016))
        buyuk = H > 380
        yazi(p, QRectF(W * .05, H * (.2 if buyuk else .06), W * .9, H * .14), s["ust"], max(15, H * (.05 if buyuk else .1)), renk[2])
        carpan(p, QRectF(W * .05, H * (.34 if buyuk else .2), W * .9, H * (.32 if buyuk else .48)), s["baslik"], H * (.24 if buyuk else .38), renk[2], t - .55)
        p.setOpacity(yum((t - 1.1) / .4))
        yazi(p, QRectF(W * .05, H * .7, W * .9, H * .14), s["alt"], max(15, H * (.05 if buyuk else .11)), renk[2])
        p.restore()
        self._parla(p, W, H, t, .67)
        self._havai(p, W, H, t)
        self._konfeti(p, W, H, t)

    def _sampiyon(self, p, W, H, t):
        """Kupa: karanlık sahne, ışıklar, yükselen kupa, sonra takımlar; havai fişek ve konfeti."""
        s = self.s
        cikis = yum((t - self.sure + .4) / .4)
        self._supur(p, W, H, t, "koyu", RENK["koyu"], cikis)
        if t < .4 or cikis > .2:
            return
        p.setOpacity(1 - cikis * 5)
        self._huzme(p, W, H, t, ALTIN, .2)
        self._cerceve(p, W, H, t)
        an, buyuk = 1.9, H > 380
        # kupanın arkasında dönen ışınlar
        cx, cy = W / 2, H * .33
        p.save()
        p.setOpacity(p.opacity() * .16 * yum((t - .8) / .8))
        p.setRenderHint(QPainter.Antialiasing, False)
        for i in range(10):
            a = t * .35 + math.tau * i / 10
            poli(p, ALTIN, (cx, cy), (cx + math.cos(a - .09) * W, cy + math.sin(a - .09) * W), (cx + math.cos(a + .09) * W, cy + math.sin(a + .09) * W))
        p.restore()
        q = yum((t - .6) / 1.1)
        if q > 0:
            kupa(p, cx, cy + (1 - q) * H * .7 + math.sin(t * 2) * H * .006, H * .34)
        self._sicra(p, cx, cy, H, t, an, ALTIN)
        p.save()
        p.translate(self._sars(t, an + .3, H * .02))
        yazi(p, QRectF(W * .05, H * .05, W * .9, H * .07), s["ust"], max(13, H * .035), "#ffffff")
        carpan(p, QRectF(W * .05, H * .52, W * .9, H * .18), C("ŞAMPİYON"), H * .17, ALTIN, t - an)
        T = s["takimlar"]
        for i, (no, ad) in enumerate(T):
            g, w = yum((t - 3. - i * .35) / .5), W * .86 / max(1, len(T))
            p.setOpacity(g)
            x = W * .07 + i * w
            yazi(p, QRectF(x, H * .72 + (1 - g) * 40, w, H * .11), no, H * .1, "#ffffff")
            yazi(p, QRectF(x, H * .83 + (1 - g) * 40, w, H * .05), ad, max(12, H * .038), ALTIN)
        p.setOpacity(yum((t - 4.) / .5))
        yazi(p, QRectF(W * .07, H * .895, W * .86, H * .05), s["alt"], max(12, H * .03), "#d9dee6")
        p.restore()
        self._parla(p, W, H, t, an + .1)
        self._havai(p, W, H, t)
        self._konfeti(p, W, H, t)

    def _acilis(self, p, W, H, t):
        s = self.s
        cikis = yum((t - self.sure + .5) / .5)
        self._yarilar(p, W, H, yum(t / .4) * (1 - cikis))
        if t < .3 or cikis > .3:
            return
        self._isik(p, W, H, t, .06)
        q = yum((t - .3) / .4)
        p.setOpacity(1 - cikis * 3)
        e = H * .05
        poli(p, "#0c0f14", (W * .5 - W * .56 * q + e, H * .36), (W * .5 + W * .56 * q, H * .36), (W * .5 + W * .56 * q - e, H * .64), (W * .5 - W * .56 * q, H * .64))
        carpan(p, QRectF(W * .06, H * .39, W * .88, H * .13), s["baslik"], H * .085, "#ffffff", t - .45)
        p.setOpacity(yum((t - .9) / .3) * (1 - cikis * 3))
        yazi(p, QRectF(W * .06, H * .54, W * .88, H * .07), s["alt"], H * .032, "#e8c23e")

    def _gecis(self, p, W, H, t):
        """Sekme değişince geçen üç eğik şerit."""
        e, x = H * .35, -W * .5 - H * .35 + (W * 1.6 + H * .7) * (t / self.sure)
        for kay, g, renk in ((0, .22, RENK["kirmizi"][0]), (.22, .06, "#ffffff"), (.28, .22, RENK["mavi"][0])):
            a = x + W * kay
            poli(p, renk, (a + e, 0), (a + e + W * g, 0), (a + W * g, H), (a, H))


# ---------------------------------------------------------------- ses
def _wav(yol, k):
    """Jenerik sesi (kazandi, berabere, vs, manset) hesaplanarak üretilir; hazır ses dosyası kullanılmaz."""
    import wave

    import numpy as np
    n = 44100
    t = np.arange(int(n * dict(kazandi=3., vs=2.2, sampiyon=6.).get(k, 1.9))) / n
    s = np.zeros_like(t)
    g = np.random.default_rng(1).normal(size=t.size)
    pus = np.convolve(g, np.ones(24) / 24, "same")

    def vur(an, guc=1.):
        z = np.clip(t - an, 0, None)
        return guc * (np.sin(2 * np.pi * (45 * z + 10 * (1 - np.exp(-z * 18)))) * np.exp(-z * 6) + .25 * g * np.exp(-z * 45)) * (t >= an)

    def akor(an, notalar, guc=.2, son=2.4):
        z = np.clip(t - an, 0, None)
        return sum(guc * sum(np.sin(2 * np.pi * f * h * z * (1 + d)) / h ** 1.4 for h in range(1, 7) for d in (-.002, .002)) * (1 - np.exp(-z * 70)) * np.exp(-z * son) for f in notalar) * (t >= an) / 2
    s += 1.3 * pus * np.exp(-((t - .3) / .13) ** 2)
    if k == "kazandi":
        s += vur(.5) + vur(.86, .8) + vur(1.04, .8) + akor(.5, (196, 294, 392)) + akor(.86, (262, 392)) + akor(1.04, (294, 440)) + akor(1.22, (262, 392, 523, 659, 784), .2, 1.3) + vur(1.22)
        kal = np.convolve(g, np.ones(9) / 9, "same") * (1 + .3 * np.sin(2 * np.pi * 5.3 * t))
        s += .5 * kal * np.clip((t - .9) / .6, 0, 1) * np.exp(-np.clip(t - 1.6, 0, None) * 1.4)     # tribün uğultusu
    elif k == "sampiyon":
        for i in range(10):
            s += vur(.45 + i * .14, .25 + i * .05)            # trampet yükselişi
        for an, no, son in ((1.9, (262, 392, 523), 2.), (2.35, (294, 440, 587), 2.), (2.7, (330, 494, 659), 2.), (3.1, (349, 523, 698, 880), 1.4), (3.7, (262, 392, 523, 659, 784, 1047), .7)):
            s += akor(an, no, .2, son) + vur(an)
        s += .5 * np.convolve(g, np.ones(9) / 9, "same") * np.clip((t - 1.9) / .8, 0, 1) * np.exp(-np.clip(t - 4., 0, None) * .8)
    elif k == "berabere":
        s += vur(.5) + vur(.95) + akor(.5, (330, 392, 494)) + akor(.95, (330, 392, 494))
    elif k == "vs":
        s += vur(.35) + vur(.7, 1.3) + akor(.35, (147, 220)) + akor(.7, (147, 220, 294, 349), .2, 1.8) + .5 * pus * np.clip((t - .75) / 1.2, 0, 1) ** 2
    else:
        s += vur(.55) + akor(.55, (262, 330, 392, 523), .2, 2.)
    s *= np.clip((t[-1] - t) / .25, 0, 1)
    s = (np.tanh(s / np.abs(s).max() * 1.6) * .6 * 32767).astype("<i2")
    with wave.open(yol + ".tmp", "wb") as w:
        w.setparams((1, 2, n, 0, "NONE", ""))
        w.writeframes(s.tobytes())
    os.replace(yol + ".tmp", yol)


def ses_cal(k):
    """Çalınamazsa sessiz kalır; jenerik yine oynar."""
    try:
        import winsound
        yol = os.path.join(R.KLASOR, f"ses3_{k}.wav")
        if not os.path.exists(yol):
            os.makedirs(R.KLASOR, exist_ok=True)
            _wav(yol, k)
        winsound.PlaySound(yol, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except (ImportError, OSError, RuntimeError):
        pass


def ses_dur():
    try:
        import winsound
        winsound.PlaySound(None, 0)
    except (ImportError, RuntimeError):
        pass
