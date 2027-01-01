"""Otonom üretici sayfasının sahaları: başlangıç ve görev şartlarının seçildiği plan, bulunan planı oynatan plan."""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from uygulama import plan, tema
from uygulama.dil import C, sayi
from uygulama.karsilastir import Kosu
from uygulama.yol import YAKIN, YolSaha, durak_adi, hedefler

SIRA = {None: "mutlaka", "mutlaka": "dokunma", "dokunma": None}         # hedefe her tıklamada


def skills_hedefleri():
    """Skills'te bütün saha: 9 goal, 4 toggle, bütün yığınlar."""
    from vexsim.game import _layout, _stacks
    from vexsim.uretici.plan import saha
    E, G, _ = saha()
    yer = {e[4]: e[:2] for e in E}
    return {**{("al", s["name"]): yer[s["name"]] for s in _stacks(_layout(), True) if s["name"] in yer}, **{("koy", k): v for k, v in G.items()},
            ("tg", "left"): (-plan.IC, 0.0), ("tg", "bottom"): (0.0, -plan.IC), ("tg", "right"): (plan.IC, 0.0), ("tg", "top"): (0.0, plan.IC)}


def hedef_adi(k):
    return durak_adi(dict(tur=k[0], ad=k[1]))


class SartSaha(YolSaha):
    """Robotları sürükle: başlangıç seçilir. Goal'e, toggle'a, yığına tıkla: mutlaka yap -> dokunma -> serbest."""

    CIKIS = True

    def __init__(self):
        super().__init__()
        self.sart, self.aktif = {}, (0, 1)

    def skills(self, on):
        """Skills: tek robot, sol duvar (1. yuva), bütün saha."""
        self.H, self.aktif = (skills_hedefleri(), (1,)) if on else (hedefler(), (0, 1))
        self.sart = {k: v for k, v in self.sart.items() if k in self.H}
        self.i = self.aktif[0]
        self.update()

    def secili(self, i):
        return self.yol[i]["bas"] is not None

    def birak(self, i):
        self.yol[i]["bas"] = None
        self.uyari.emit("")
        self._bitti()

    def _bul(self, q):
        x, y = self._saha(q)
        for i in self.aktif:
            bx, by, _ = self.bas(i)
            if i != self.sabit_i() and math.hypot(bx - x, by - y) < .17:
                return ("bas", i)
        n = super()._bul(q)
        return n if n and n[0] == "hedef" else None

    def mousePressEvent(self, e):
        n = self._bul(e.position()) if self.acik else None
        if n is None or e.button() not in (Qt.LeftButton, Qt.RightButton):
            return
        if n[0] == "bas":
            self.i = n[1]
            if e.button() == Qt.RightButton:
                self.birak(self.i)
            else:
                self.tasinan, self._ilk = n, e.position()
                self.update()
            return
        y = SIRA[self.sart.get(n[1])] if e.button() == Qt.LeftButton else None
        self.sart.pop(n[1], None)
        if y:
            self.sart[n[1]] = y
        self._bitti()

    def mouseMoveEvent(self, e):
        if self.tasinan is not None and not self.secili(self.i) and (e.position() - self._ilk).manhattanLength() < 5:
            return                                                       # yalnız tıklamak yer seçmez
        super().mouseMoveEvent(e)
        if self.tasinan is None:
            n = self.ust
            self.setToolTip("" if not n else C("Sürükle: başlangıç yerini seç") if n[0] == "bas" else
                            hedef_adi(n[1]) + ": " + C({None: "serbest", "mutlaka": "mutlaka yap", "dokunma": "dokunma"}[self.sart.get(n[1])]))

    def mouseReleaseEvent(self, e):
        if self.tasinan is not None and not self.secili(self.i):
            self.tasinan = None
            return
        super().mouseReleaseEvent(e)

    def paintEvent(self, _):
        p = QPainter(self)
        R = []
        for i in self.aktif:
            if self.secili(i) or i == self.sabit_i():
                x, y, a = self.bas(i)
                R.append(dict(robot=self.robot[i], baslangic=dict(x=x, y=y, yon_derece=math.degrees(a))))
        plan.ciz(p, QRectF(self.rect()), R, olcu=min(self.width(), self.height()) >= 330, adlar=self.adlar)
        p.setRenderHint(QPainter.Antialiasing)
        o = self._olc()[0]
        if self.acik and self.i != self.sabit_i():
            self._bantlar(p, self.i)
        for i in self.aktif:                                            # yeri programa bırakılan robot kesik çizgili
            if self.secili(i) or i == self.sabit_i():
                continue
            x, y, a = self.bas(i)
            K = plan.kose(self.robot[i], x, y, a) or []
            p.setBrush(QColor(tema.ARKA))
            p.setPen(QPen(QColor(tema.SOLUK), 1.4, Qt.DashLine))
            p.drawPolygon(QPolygonF([self._ekran(*q) for q in K]))
            p.setFont(tema.baslik(12))
            w = p.fontMetrics().horizontalAdvance(ad := f"{self.adlar.get(self.robot[i], self.robot[i])}?") + 8
            c = self._ekran(x, y)
            p.drawText(QRectF(c.x() - w / 2, c.y() - 9, w, 18), Qt.AlignCenter, ad)
        for k, (x, y) in self.H.items():
            s, ust = self.sart.get(k), self.ust == ("hedef", k) and self.acik
            renk = QColor(tema.VURGU if s != "dokunma" else tema.OLCU)
            p.setPen(QPen(renk, 3 if s else 2 if ust else 1, Qt.SolidLine if s or ust else Qt.DotLine))
            p.setBrush(Qt.NoBrush)
            c = self._ekran(x, y)
            if k[0] == "tg":
                if not (s or ust):
                    continue
                b = plan.TG_BOY / 2 * o
                p.drawRect(QRectF(c.x() - 10, c.y() - b, 20, 2 * b) if k[1] in ("left", "right") else QRectF(c.x() - b, c.y() - 10, 2 * b, 20))
            elif s or ust or self.acik:
                p.drawEllipse(c, YAKIN * o * .8, YAKIN * o * .8)
            if s:                                                       # işaret: tik ya da çarpı, hedefin yanında
                u = c + (QPointF(YAKIN * o * .8 + 2, -YAKIN * o * .8 - 2) if k[0] != "tg" else QPointF(22 if k[1] == "left" else -22 if k[1] == "right" else 0, 22 if k[1] == "top" else -22 if k[1] == "bottom" else 0))
                p.setPen(Qt.NoPen)
                p.setBrush(renk)
                p.drawRect(QRectF(u.x() - 8, u.y() - 8, 16, 16))
                p.setPen(QPen(QColor(tema.ARKA if s == "dokunma" else tema.VURGU_YAZI), 2))
                if s == "mutlaka":
                    p.drawPolyline(QPolygonF([u + QPointF(-4, 0), u + QPointF(-1, 4), u + QPointF(5, -4)]))
                else:
                    p.drawLine(u + QPointF(-4, -4), u + QPointF(4, 4))
                    p.drawLine(u + QPointF(-4, 4), u + QPointF(4, -4))


class PlanKosu(Kosu):
    """Kosu + yolun tamamı soluk; karşılaştırılan planın robotları kesik çizgiyle."""

    def __init__(self):
        super().__init__()
        self.oteki = None

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.k:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        o = (min(self.width(), self.height()) - 48) / (2 * plan.IC)
        c = QRectF(0, 0, self.width(), self.height()).center()
        N = lambda q: QPointF(c.x() + q[0] * o, c.y() - q[1] * o)
        for k, kal in ((self.k, Qt.DotLine), (self.oteki, Qt.DashLine)):
            if not k:
                continue
            for i in range(len(k["poz"][0])):
                r = QColor((tema.CIZIM if i == 0 else tema.OLCU) if k is self.k else tema.SOLUK)
                r.setAlphaF(.45 if k is self.k else .9)
                p.setPen(QPen(r, 1.2, kal))
                p.drawPolyline(QPolygonF([N(q[i]) for q in k["poz"][::3]]))
                if k is self.oteki:
                    n = min(len(k["t"]) - 1, self._no())
                    K = plan.kose(self.robotlar[i]["robot"], *k["poz"][n][i])
                    if K:
                        p.drawPolygon(QPolygonF([N(q) for q in K]))


class Oynatici2B(QWidget):
    """Plan sahası + oynatma çubuğu."""
    an = Signal(float)

    def __init__(self):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        self.saha = PlanKosu()
        v.addWidget(self.saha, 1)
        self.surgu = QSlider(Qt.Horizontal)
        self.surgu.setAccessibleName(C("Zaman (s)"))
        self.surgu.valueChanged.connect(lambda x: self._git(x / 100))
        v.addWidget(self.surgu)
        h = QHBoxLayout()
        self.b_oyna = QPushButton(C("Koşuyu oynat"))
        self.b_oyna.setProperty("ana", "1")
        self.b_oyna.setFixedWidth(128)
        self.b_oyna.clicked.connect(self.oynat)
        h.addWidget(self.b_oyna)
        self.hiz = QComboBox()
        for x in (.25, .5, 1, 2, 4):
            self.hiz.addItem(f"{sayi(x, 2).rstrip('0').rstrip(',.')}x", x)
        self.hiz.setCurrentIndex(2)
        self.hiz.setAccessibleName(C("Oynatma hızı"))
        h.addWidget(self.hiz)
        self.y = QLabel()
        self.y.setFont(tema.baslik(14))
        self.y.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        h.addWidget(self.y, 1)
        v.addLayout(h)
        self.zam = QTimer(self, interval=33, timeout=self._ilerle)
        self.sure = 15.0
        self.goster(None, [], {}, 15.0)

    def goster(self, k, robotlar, adlar, sure, yazi=""):
        """Yeni koşu; oynuyorsa baştan oynamayı sürdürür."""
        degisti = k is not self.saha.k
        self.sure = sure
        self.surgu.blockSignals(True)
        self.surgu.setRange(0, int(sure * 100))
        self.surgu.blockSignals(False)
        self.saha.goster(k, robotlar, adlar, yazi)
        for w in (self.b_oyna, self.surgu, self.hiz):
            w.setEnabled(k is not None)
        if k is None:
            self.dur()
        if degisti:
            self.surgu.setValue(0)
            self._git(0.0)

    def oynat(self):
        if self.zam.isActive():
            self.dur()
        elif self.saha.k:
            if self.saha.t >= self._son() - .02:
                self.surgu.setValue(0)
            self._t, self._an = self.saha.t, time.time()
            self.zam.start()
            self.b_oyna.setText(C("Duraklat"))

    def dur(self):
        self.zam.stop()
        self.b_oyna.setText(C("Koşuyu oynat"))

    def _son(self):
        return min(self.sure, self.saha.k["t"][-1]) if self.saha.k else 0.0

    def _ilerle(self):
        n = time.time()
        self._t += (n - self._an) * self.hiz.currentData()
        self._an = n
        self.surgu.setValue(int(min(self._t, self._son()) * 100))
        if self._t >= self._son():
            self.dur()

    def git(self, t):
        self._t = t
        self.surgu.setValue(int(t * 100))

    def _git(self, t):
        if self.zam.isActive() and abs(t - self._t) > .3:                 # oynarken sürgü elle çekildi
            self._t = t
        self.saha.git(t)
        self.y.setText(f"{sayi(t, 1)} / {self.sure:.0f} s   {C('{p} puan', p=self.saha.puan())}" if self.saha.k else "")
        self.an.emit(t)
