"""Yol çizme: kullanıcı sahaya durak koyar ve her durakta ne yapılacağını seçer. Çıktı: vexsim/uretici/cizim.py'nin okuduğu düz veri."""
import json
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox, QToolButton, QVBoxLayout, QWidget)

from uygulama import plan, tema
from uygulama.adlar import YER_AD, bas_buyuk, goal_adi
from uygulama.dil import C

GOAL = ("neu_left", "neu_bottom", "red_left", "red_bottom")
TOGGLE = {"left": (-plan.IC, 0.0), "bottom": (0.0, -plan.IC)}
YAKIN = .10                     # tıklanan yere bu kadar yakın parça, goal ya da toggle seçilir (m)
DURUS = dict(arka=(0.0, 0), on=(math.pi, 1), sag=(-math.pi / 2, 2), sol=(math.pi / 2, 3))          # duvara bakan yüz: (arkası duvardakine göre dönüş, plan.AYAK sırası)
GERI = .38                      # işten sonra robotun çekildiği yaklaşık uzaklık; yalnız çizim için


def hedefler():
    """{(tür, ad): (x, y)}: robotun iş yapabileceği yerler (kendi yarı saha)."""
    from vexsim.uretici.plan import saha
    _, G, Y = saha()
    return {**{("al", k): v for k, v in Y.items()}, **{("koy", k): G[k] for k in GOAL}, **{("tg", k): v for k, v in TOGGLE.items()}}


def durak_adi(s):
    if s["tur"] == "gec":
        return C("Ara nokta")
    if s["tur"] == "al":
        return C("Yığın {n}", n=s["ad"][5:])
    if s["tur"] == "tg":
        return bas_buyuk(C("{yer} toggle", yer=YER_AD(s["ad"])))
    return bas_buyuk(C("{ad} goal", ad=goal_adi(s["ad"])))


class YolSaha(QWidget):
    """Saha planı üstünde iki robotun yolu. Boş yere tıkla: ara nokta; parçaya, goal'e, toggle'a tıkla: o iş. Noktalar ve başlangıç sürüklenir."""
    degisti = Signal()
    CIKIS = False                               # True: yolu program arar; robotun duvardan çıkıp dönebileceği yerler gerekir
    uyari = Signal(str)                         # robot istenen yerde duramıyorsa nedeni; boş: sorun yok

    def __init__(self):
        super().__init__()
        self.sabit = None                       # otonomu sabit ortak: (sıra, (x, y, yön))
        self.tablo = {}                         # robot sırası -> vexsim.uretici.calis.bas_tablosu
        self.setMinimumSize(300, 300)
        self.setMouseTracking(True)
        self.H, self.i, self.robot, self.adlar = hedefler(), 0, ["assembly2", "assembly2"], {}
        self.yol = [dict(bas=None, durus="arka", durak=[]), dict(bas=None, durus="arka", durak=[])]
        self.acik, self.tasinan, self.ust = True, None, None

    # ------------------------------------------------------------ yer
    def _olc(self):
        pay = 54 if min(self.width(), self.height()) >= 330 else 24          # plan.ciz ile aynı ölçek
        en = min(self.width(), self.height()) - 2 * pay
        return en / (2 * plan.IC), self.width() / 2, self.height() / 2

    def _ekran(self, x, y):
        o, mx, my = self._olc()
        return QPointF(mx + x * o, my - y * o)

    def _saha(self, q):
        o, mx, my = self._olc()
        return (q.x() - mx) / o, (my - q.y()) / o

    def bas(self, i):
        """(x, y, yön): seçilen yüz duvarda, robotun durabildiği en yakın yerde; seçilmediyse orta bir yer. Üretilen kod da tam buradan başlar."""
        if i == self.sabit_i():
            return tuple(self.sabit[1])
        b, (don, k) = self.yol[i]["bas"], DURUS[self.yol[i]["durus"]]
        yon = math.remainder((math.pi / 2 if i == 0 else 0.0) + don, 2 * math.pi)
        t = -.9 if b is None else b[i]
        L = [q for q in self._yer(i) if q[3] is None]
        if L:
            _, x, y, _ = min(L, key=lambda q: abs(q[0] - t))
            return x, y, yon
        d = -(plan.IC - abs(plan.AYAK.get(self.robot[i], (-.2, .2, -.2, .2))[k]))     # robot ölçülene kadar
        t = max(-1.45, min(1.0, t))
        return (t, d, yon) if i == 0 else (d, t, yon)

    def bosluk(self, i):
        """Robot duvara değmeden (toggle'ın önünde) duruyorsa duvarla arası (mm), değilse None. SG1'e uymaz."""
        T = self.tablo.get(i)
        if not T or i == self.sabit_i():
            return None
        t = round(self.bas(i)[i], 2)
        return round(T["bosluk"][t] * 1000) if t in T["bosluk"] else None

    def bosluk_yazisi(self, i):
        mm = self.bosluk(i)
        return "" if mm is None else C("Duvara değmiyor, arası {mm} mm. SG1'e uymaz; maçta böyle başlatılmaz. Denemelerde ceza sayılmaz.", mm=mm)

    def sabit_i(self):
        return self.sabit[0] if self.sabit else None

    def _yer(self, i):
        """[(t, x, y, neden ya da None)]: duvar boyunca 1 cm aralıkla"""
        T = self.tablo.get(i)
        if not T:
            return []
        if not self.CIKIS:
            return T["yer"]
        k = set(T["kapali"])
        kapali = {"arka": "önünde çıkıp dönebileceği boşluk yok", "on": "arkasında çıkıp dönebileceği boşluk yok"}.get(self.yol[i]["durus"], "duvardan dönerek ayrılamıyor")
        return [(t, x, y, n or (kapali if t in k else None)) for t, x, y, n in T["yer"]]

    def hic_yok(self, i):
        """Bu duruşla hiçbir yerde başlayamıyorsa nedeni (önce çıkış engeli), yoksa None."""
        N = [q[3] for q in self._yer(i)]
        if not N or None in N:
            return None
        k = set(self.tablo[i]["kapali"]) if self.CIKIS else ()
        return next((n for (t, *_), n in zip(self.tablo[i]["yer"], N) if t in k), N[len(N) // 2])

    def neden(self, i, t):
        """Robot duvar boyunca t'de duramıyorsa nedeni, durabiliyorsa None."""
        L = self._yer(i)
        return min(L, key=lambda q: abs(q[0] - t))[3] if L else None

    def tablo_ver(self, i, T):
        self.tablo[i] = T
        if T:
            plan.AYAK.setdefault(self.robot[i], T["ayak"])
            b = self.yol[i]["bas"]
            if b is not None and self.neden(i, b[i]):                                # kayıtlı ya da başka robotla çizilmiş yer artık uygun değil
                self._oturt(i)
        self.update()

    def _oturt(self, i):
        """İstenen yer uygun değilse en yakın uygun yere geç ve nedenini bildir."""
        b = self.yol[i]["bas"]
        n = self.neden(i, b[i]) if b is not None else None
        if n and not self.hic_yok(i):
            x, y, _ = self.bas(i)
            self.uyari.emit(C("{r} orada başlayamaz: {n}. En yakın uygun yere kondu.", r=self.adlar.get(self.robot[i], self.robot[i]), n=C(n)))
            self.yol[i]["bas"] = (round(x, 3), round(y, 3))
        else:
            self.uyari.emit("")

    def _bantlar(self, p, i):
        """Duvar boyunca robotun merkezinin durabileceği (mavi), duvara değmeden durabileceği (içi boş mavi) ve duramayacağı (ince kırmızı kesik) yerler."""
        d, B = -(plan.IC - .035), []
        bosluk = (self.tablo.get(i) or {}).get("bosluk") or {}
        for t, _, _, n in self._yer(i):
            s = 0 if n else 2 if t in bosluk else 1
            if B and B[-1][2] == s:
                B[-1][1] = t
            else:
                B.append([B[-1][1] if B else t, t, s])
        for a, b, iyi in B:
            q = QPen(QColor(tema.VURGU if iyi else tema.OLCU), 6 if iyi else 2, Qt.SolidLine if iyi else Qt.DashLine)
            q.setCapStyle(Qt.FlatCap)
            u, v = (self._ekran(a, d), self._ekran(b, d)) if i == 0 else (self._ekran(d, a), self._ekran(d, b))
            if iyi == 2:
                p.setPen(QPen(QColor(tema.VURGU), 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawRect(QRectF(u, v).normalized().adjusted(*((0, -4, 0, 4) if i == 0 else (-4, 0, 4, 0))))
                continue
            p.setPen(q)
            p.drawLine(u, v)

    def noktalar(self, i):
        """[(durağın yeri, işten sonra robotun yeri)]"""
        x, y, _ = self.bas(i)
        out, p = [], (x, y)
        for s in self.yol[i]["durak"]:
            h = (s["x"], s["y"]) if s["tur"] == "gec" else self.H[(s["tur"], s["ad"])]
            if s["tur"] == "gec":
                p = h
            elif s["tur"] == "tg":
                p = (h[0] + GERI, h[1]) if s["ad"] == "left" else (h[0], h[1] + GERI)
            else:
                L = math.hypot(h[0] - p[0], h[1] - p[1]) or 1.0
                k = min(GERI, L) / L
                p = (h[0] - (h[0] - p[0]) * k, h[1] - (h[1] - p[1]) * k)
            out.append((h, p))
        return out

    def _bul(self, q):
        """Fare altındaki şey: ("bas",) | ("nokta", no) | ("hedef", anahtar) | None"""
        x, y = self._saha(q)
        for k, s in reversed(list(enumerate(self.yol[self.i]["durak"]))):
            if s["tur"] == "gec" and math.hypot(s["x"] - x, s["y"] - y) < .06:
                return ("nokta", k)
        bx, by, _ = self.bas(self.i)
        if math.hypot(bx - x, by - y) < .17:
            return ("bas",)
        en = None
        for a, (hx, hy) in self.H.items():
            d = math.hypot(hx - x, hy - y)
            if a[0] == "tg":                                            # toggle bir çubuktur
                u, v = (x - hx, y - hy) if a[1] == "left" else (y - hy, x - hx)
                d = math.hypot(u, max(0.0, abs(v) - plan.TG_BOY / 2))
            if d < YAKIN and (en is None or d < en[0]):
                en = (d, a)
        return ("hedef", en[1]) if en else None

    # ------------------------------------------------------------ fare
    def mousePressEvent(self, e):
        if not self.acik:
            return
        n = self._bul(e.position())
        if e.button() == Qt.RightButton:
            if n and n[0] == "nokta":
                del self.yol[self.i]["durak"][n[1]]
                self._bitti()
            return
        if e.button() != Qt.LeftButton:
            return
        if n and n[0] in ("bas", "nokta"):
            self.tasinan = n
            return
        x, y = self._saha(e.position())
        if n:
            self.yol[self.i]["durak"].append(dict(tur=n[1][0], ad=n[1][1]))
        elif max(abs(x), abs(y)) < plan.IC - .05 and x + y < 0:
            self.yol[self.i]["durak"].append(dict(tur="gec", x=round(x, 3), y=round(y, 3)))
        else:
            return
        self._bitti()

    def mouseMoveEvent(self, e):
        if not self.acik:
            return
        x, y = self._saha(e.position())
        if self.tasinan is None:
            n = self._bul(e.position())
            if n != self.ust:
                self.ust = n
                self.setCursor(Qt.SizeAllCursor if n and n[0] in ("bas", "nokta") else Qt.PointingHandCursor if n else Qt.CrossCursor)
                self.update()
            return
        if self.tasinan[0] == "bas":
            self.yol[self.i]["bas"] = (round(x, 3), round(y, 3))
            n = self.neden(self.i, (x, y)[self.i])
            self.uyari.emit(C("Orada duramaz: {n}.", n=C(n)) if n else "")
        elif x + y < 0 and max(abs(x), abs(y)) < plan.IC - .05:
            self.yol[self.i]["durak"][self.tasinan[1]].update(x=round(x, 3), y=round(y, 3))
        self.update()

    def mouseReleaseEvent(self, _):
        if self.tasinan is not None:
            if self.tasinan[0] == "bas":
                x, y, _ = self.bas(self.i)
                self.yol[self.i]["bas"] = (round(x, 3), round(y, 3))
            self.tasinan = None
            self._bitti()

    def _bitti(self):
        self.update()
        self.degisti.emit()

    # ------------------------------------------------------------ çizim
    def paintEvent(self, _):
        p = QPainter(self)
        R = []
        for i in (0, 1):
            x, y, a = self.bas(i)
            R.append(dict(robot=self.robot[i], baslangic=dict(x=x, y=y, yon_derece=math.degrees(a))))
        plan.ciz(p, QRectF(self.rect()), R, olcu=False if min(self.width(), self.height()) < 330 else True, adlar=self.adlar)
        p.setRenderHint(QPainter.Antialiasing)
        o = self._olc()[0]
        if self.acik:
            self._bantlar(p, self.i)
        if self.acik:                                                   # seçilebilen yerler
            for a, (x, y) in self.H.items():
                sec = self.ust == ("hedef", a)
                p.setPen(QPen(QColor(tema.VURGU), 2 if sec else 1, Qt.SolidLine if sec else Qt.DotLine))
                p.setBrush(Qt.NoBrush)
                if a[0] != "tg":
                    p.drawEllipse(self._ekran(x, y), YAKIN * o, YAKIN * o)
                elif sec:
                    b = plan.TG_BOY / 2 * o
                    c = self._ekran(x, y)
                    p.drawRect(QRectF(c.x() - 9, c.y() - b, 18, 2 * b) if a[1] == "left" else QRectF(c.x() - b, c.y() - 9, 2 * b, 18))
        for i in (1 - self.i, self.i):
            if i == self.sabit_i():
                continue
            renk = QColor(tema.VURGU if i == self.i else tema.SOLUK)
            x, y, _ = self.bas(i)
            once = self._ekran(x, y)
            p.setFont(tema.baslik(12))
            for k, ((h, sonra), s) in enumerate(zip(self.noktalar(i), self.yol[i]["durak"])):
                q = self._ekran(*h)
                p.setPen(QPen(renk, 2, Qt.DashLine if s.get("geri") else Qt.SolidLine))
                p.setBrush(Qt.NoBrush)
                p.drawLine(once, q)
                L = math.hypot(q.x() - once.x(), q.y() - once.y())
                if L > 30:                                              # gidiş yönü
                    u = ((q.x() - once.x()) / L, (q.y() - once.y()) / L)
                    m = QPointF((q.x() + once.x()) / 2, (q.y() + once.y()) / 2)
                    p.setBrush(renk)
                    p.drawPolygon(QPolygonF([QPointF(m.x() + 6 * u[0], m.y() + 6 * u[1]), QPointF(m.x() - 5 * u[0] - 5 * u[1], m.y() - 5 * u[1] + 5 * u[0]),
                                             QPointF(m.x() - 5 * u[0] + 5 * u[1], m.y() - 5 * u[1] - 5 * u[0])]))
                once = self._ekran(*sonra)
            for k, ((h, _), s) in enumerate(zip(self.noktalar(i), self.yol[i]["durak"])):      # numaralar çizgilerin üstünde
                q = self._ekran(*h)
                p.setPen(QPen(renk, 2))
                p.setBrush(QColor(tema.ARKA) if s["tur"] == "gec" else renk)
                kutu = QRectF(q.x() - 10, q.y() - 10, 20, 20)
                p.drawEllipse(kutu) if s["tur"] == "gec" else p.drawRect(kutu)
                p.setPen(renk if s["tur"] == "gec" else QColor(tema.VURGU_YAZI if i == self.i else tema.ARKA))
                p.drawText(kutu, Qt.AlignCenter, str(k + 1))


class YolCizici(QWidget):
    """Saha + seçili robotun durak listesi."""
    degisti = Signal()

    def __init__(self, adlar):
        super().__init__()
        self.saha = YolSaha()
        self.saha.adlar = adlar
        self.adlar = adlar
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(16)
        h.addWidget(self.saha, 1)
        sag = QWidget()
        self.sag = sag
        v = QVBoxLayout(sag)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)
        s = QHBoxLayout()
        s.setSpacing(0)
        self.b = []
        for i in (0, 1):
            b = QPushButton()
            b.setProperty("sekme", "1")
            b.setCheckable(True)
            b.clicked.connect(lambda _, i=i: self.robot_sec(i))
            s.addWidget(b, 1)
            self.b.append(b)
        v.addLayout(s)
        self.ipucu = QLabel(C("Sahada boş yere tıkla: robot oradan geçer. Yığına, goal'e ya da toggle'a tıkla: robot o işi yapar. Noktaları ve robotun başlangıcını sürükleyebilirsin; sağ tık noktayı siler."))
        self.ipucu.setWordWrap(True)
        self.ipucu.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        v.addWidget(self.ipucu)
        self.kay = QScrollArea()
        self.kay.setWidgetResizable(True)
        self.kay.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.kay, 1)
        s = QHBoxLayout()
        self.b_geri, self.b_sil = QPushButton(C("Son durağı sil")), QPushButton(C("Bu robotu temizle"))
        self.b_geri.clicked.connect(lambda: self._sil(-1))
        self.b_sil.clicked.connect(lambda: self._sil(None))
        s.addWidget(self.b_geri)
        s.addWidget(self.b_sil)
        v.addLayout(s)
        h.addWidget(sag)
        self.saha.degisti.connect(self._degisti)
        self.robot_sec(0)

    def robotlar(self, L):
        """L: [sağ, sol] kimlikleri."""
        for i, (a, b) in enumerate(zip(self.saha.robot, L)):
            if a != b:
                self.saha.tablo.pop(i, None)
        self.saha.robot = list(L)
        for b, r, t in zip(self.b, L, (C("Sağ robot"), C("Sol robot"))):
            b.setText(t)
            b.setToolTip(self.adlar.get(r, r))
        self.saha.update()

    def sabitle(self, s):
        """Otonomu sabit ortağın yolu çizilmez."""
        self.saha.sabit = s
        for k, b in enumerate(self.b):
            b.setEnabled(not s or k != s[0])
        if s and self.saha.i == s[0]:
            self.robot_sec(1 - s[0])
        self.saha.update()

    def robot_sec(self, i):
        self.saha.i = i
        for k, b in enumerate(self.b):
            b.setChecked(k == i)
        self._liste()
        self.saha.update()

    def veri(self):
        return json.loads(json.dumps(self.saha.yol))

    def uretim_verisi(self):
        """Sahada görünen başlangıçlarla birlikte: çizilen neyse o üretilir."""
        return [dict(y, bas=[round(v, 3) for v in self.saha.bas(i)[:2]]) for i, y in enumerate(self.veri())]

    def yukle(self, v):
        """Kayıtlı çizim; biçimi bozuksa boş başlar."""
        try:
            for i in (0, 1):
                for s in v[i]["durak"]:
                    if s["tur"] == "gec":
                        float(s["x"]), float(s["y"])
                    else:
                        self.saha.H[(s["tur"], s["ad"])]
                b = v[i].get("bas")
                v[i]["bas"] = (float(b[0]), float(b[1])) if b else None
            self.saha.yol = [dict(bas=v[i]["bas"], durus=v[i].get("durus") if v[i].get("durus") in DURUS else "arka", durak=list(v[i]["durak"])) for i in (0, 1)]
        except (KeyError, TypeError, ValueError, IndexError):
            return
        self._liste()
        self.saha.update()

    def dolu(self):
        return any(y["durak"] for i, y in enumerate(self.saha.yol) if i != self.saha.sabit_i())

    def etkin(self, on):
        self.saha.acik = on
        for w in (self.kay, self.b_geri, self.b_sil):
            w.setEnabled(on)
        self.saha.update()

    def _sil(self, k):
        L = self.saha.yol[self.saha.i]["durak"]
        if k is None:
            L.clear()
            self.saha.yol[self.saha.i]["bas"] = None
        elif L:
            del L[k]
        self._degisti()

    def _degisti(self):
        self._liste()
        self.saha.update()
        self.degisti.emit()

    def _tur(self, k, tur):
        """Olayı değiştir: iş <-> yalnız ara nokta (parçanın yanından geçmek için nokta hedefin 40 cm berisine konur)."""
        S = self.saha
        L = S.yol[S.i]["durak"]
        if tur == "gec" and L[k]["tur"] != "gec":
            x, y = S.noktalar(S.i)[k][1]
            L[k] = dict(tur="gec", x=round(x, 3), y=round(y, 3))
            self._degisti()

    def _liste(self):
        S = self.saha
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 8, 0)
        v.setSpacing(0)
        L = S.yol[S.i]["durak"]
        if not L:
            x = QLabel(C("Bu robotun yolu boş; yerinde durur."))
            x.setStyleSheet(f"color:{tema.SOLUK}; padding:10px 0")
            v.addWidget(x)
        for k, s in enumerate(L):
            k_ = QWidget()
            k_.setObjectName("durak")
            k_.setStyleSheet(f"#durak {{ border-bottom:1px solid {tema.CIZGI}; }}")
            a = QVBoxLayout(k_)
            a.setContentsMargins(0, 8, 0, 8)
            a.setSpacing(6)
            u = QHBoxLayout()
            n = QLabel(f"{k + 1}")
            n.setFixedWidth(20)
            n.setFont(tema.baslik(15))
            u.addWidget(n)
            c = QComboBox()
            c.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(8)
            if s["tur"] == "gec":
                c.addItem(C("Ara nokta"), "gec")
            else:
                c.addItem({"al": C("{ad} al", ad=durak_adi(s)), "koy": C("{ad}: parçayı koy", ad=durak_adi(s)), "tg": C("{ad}: çevir", ad=durak_adi(s))}[s["tur"]], s["tur"])
                c.addItem(C("Yalnız yanına git"), "gec")
            c.currentIndexChanged.connect(lambda _, k=k, c=c: self._tur(k, c.currentData()))
            u.addWidget(c, 1)
            x = QToolButton()
            x.setText("×")
            x.setToolTip(C("Durağı sil"))
            x.setAccessibleName(C("Durağı sil"))
            x.clicked.connect(lambda _, k=k: self._sil(k))
            u.addWidget(x)
            a.addLayout(u)
            u = QHBoxLayout()
            u.addSpacing(26)
            b = QSpinBox()
            b.setRange(0, 9000)
            b.setSingleStep(100)
            b.setSuffix(" ms")
            b.setFixedWidth(84)
            b.setValue(int(s.get("bekle", 0)))
            b.valueChanged.connect(lambda t, s=s: (s.update(bekle=t), self.degisti.emit()))
            y = QLabel(C("Önce bekle"))
            y.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
            u.addWidget(y)
            u.addWidget(b)
            if s["tur"] == "gec":
                g = QCheckBox(C("Geri geri"))
                g.setChecked(bool(s.get("geri")))
                g.toggled.connect(lambda t, s=s: (s.update(geri=t), S.update(), self.degisti.emit()))
                u.addWidget(g)
            u.addStretch()
            a.addLayout(u)
            v.addWidget(k_)
        v.addStretch()
        yer = self.kay.verticalScrollBar().value()
        self.kay.setWidget(w)
        self.kay.verticalScrollBar().setValue(yer if len(L) < 2 else max(yer, 10 ** 6 if self._son_uzun(len(L)) else yer))
        self.b_geri.setEnabled(bool(L) and S.acik)
        self.b_sil.setEnabled(bool(L) and S.acik)

    def _son_uzun(self, n):
        """Yeni durak eklendiyse listenin sonuna in."""
        uzadi, self._n = n > getattr(self, "_n", 0), n
        return uzadi
