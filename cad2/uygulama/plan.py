"""Sahanın ölçülü teknik planı: kılavuzdaki (Ek A) yönle üstten görünüş, robotların başlangıç yerleri ve köşeye uzaklıkları.

Ana sayfada, boş saha ekranlarında ve yazdırılan yerleşim föyünde aynı çizim kullanılır. Yerler saha dosyasından ve projeden okunur;
simülasyona dokunmaz. x sağa, y yukarı: sol = kırmızı duvarı, alt = kırmızının sağındaki duvar.
"""
import json
import math
import os

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from uygulama import tema
from uygulama import dil
from uygulama.dil import C, sayi

IC = 1.788                       # duvarın iç yüzü (m), vexsim.game.WALL_FACE ile aynı
ORTA = .612                      # orta saha: |x|+|y|
TG_BOY = .6602
# robot kimliği -> (arka, ön, sağ, sol): gövdenin robot eksenine göre uzantısı (m). Hazır robotlar simülasyondan ölçüldü; eklenenleri ayak_izi() doldurur.
AYAK = {"assembly2": (-.1522, .1379, -.2146, .2106), "axon": (-.195, .205, -.177, .18)}
_saha = None


def saha():
    """(goal'ler, pinler, bardaklar); goal: (x, y, 'R'|'B'|'Y')"""
    global _saha
    if _saha is None:
        from vexsim.game import _layout
        L = _layout()
        G = []
        for x, y, h in L["goals"]:
            r = "Y"
            if abs(h - .0825) < .01:                                  # alçak goal'ler ittifak renginde
                r = "R" if x + y < 0 else "B"
            G.append((x, y, r))
        ust = [i for i in L["items"] if i["kind"] == "pin"]
        _saha = (G, [(i["pos"][0], i["pos"][1], i["halves"], i["axis"]) for i in ust],
                 [(i["pos"][0], i["pos"][1]) for i in L["items"] if i["kind"] == "cup"])
    return _saha


def ayak_izi(mac, i, robot):
    """Yüklü maçtaki robotun tabandaki dikdörtgeni; bir kez ölçülür."""
    if robot in AYAK:
        return AYAK[robot]
    P = mac._corners(i)
    P = P[P[:, 2] < .30]
    if not len(P):
        return None
    (x, y, _), yaw = mac.robots[i].pose()
    c, s = math.cos(yaw), math.sin(yaw)
    a = (P[:, 0] - x) * c + (P[:, 1] - y) * s
    b = -(P[:, 0] - x) * s + (P[:, 1] - y) * c
    AYAK[robot] = tuple(float(v) for v in (a.min(), a.max(), b.min(), b.max()))
    return AYAK[robot]


def kose(robot, x, y, yaw):
    """Gövdenin sahadaki dört köşesi; ölçüsü bilinmeyen robotta None."""
    k = AYAK.get(robot)
    if k is None:
        return None
    c, s = math.cos(yaw), math.sin(yaw)
    return [(x + a * c - b * s, y + a * s + b * c) for a, b in ((k[0], k[2]), (k[1], k[2]), (k[1], k[3]), (k[0], k[3]))]


def olculer(robot, x, y, yaw):
    """Yerleştirirken ölçülecek uzaklıklar: [(eksen 0/1, duvar yönü -1/+1, mesafe m, duvarlar arası konum)].
    Duvara yaslı eksen ölçülmez (robot duvara dayanır)."""
    K = kose(robot, x, y, yaw) or [(x, y)]
    out = []
    for e in (0, 1):
        lo, hi = min(p[e] for p in K), max(p[e] for p in K)
        a, b = lo + IC, IC - hi
        yon, m = (-1, a) if a <= b else (1, b)
        if m > .015:
            out.append((e, yon, m, lo if yon < 0 else hi))
    return out


def mm(m):
    if dil.BIRIM == "in":
        return dil.uzunluk(m * 1000)
    return f"{round(m * 1000):,}".replace(",", " ") + " mm"


def _renkler():
    return dict(cizgi=tema.KENAR, ince=tema.CIZGI, yazi=tema.SOLUK, guclu=tema.BASLIK, olcu=tema.OLCU, zemin=tema.ARKA, R=tema.KIRMIZI_YAZI, B=tema.MAVI_YAZI,
                Y=tema.UYARI, soluk=tema.PASIF)


KAGIT = dict(cizgi="#5b6068", ince="#d8dadd", yazi="#50555d", guclu="#0c0d10", olcu="#b3262e", zemin="#ffffff", R="#b3262e", B="#1f55b0", Y="#8a6500", soluk="#8d929a")


def ciz(p, r, robotlar=(), renk=None, olcu=True, adlar=None, birim=1.0, gizli=(), donen=()):
    """r dikdörtgenine sahayı çizer. robotlar: proje.json'daki robot kayıtları. birim: çizgi ve yazı ölçeği (yazdırırken büyür).
    gizli: yerinden oynadığı için burada çizilmeyecek parçaların ilk yerleri; donen: kırmızıya çevrilmiş toggle'lar (left, bottom, right, top)."""
    R = renk or _renkler()
    adlar = adlar or {}
    k = birim
    olcu = olcu and min(r.width(), r.height()) >= 330 * k           # küçük çizimde ölçüler üst üste biner
    pay = (54 if olcu else 24) * k
    en = min(r.width(), r.height()) - 2 * pay
    if en < 60 * k:
        return
    o = en / (2 * IC)
    mx, my = r.center().x(), r.center().y()

    def N(x, y):
        return QPointF(mx + x * o, my - y * o)

    def kalem(c, w=1.0, stil=Qt.SolidLine):
        q = QPen(QColor(c), w * k, stil)
        q.setCapStyle(Qt.FlatCap)
        p.setPen(q)
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(Qt.NoBrush)
    ic = QRectF(N(-IC, IC), N(IC, -IC))
    # karolar ve kenardaki bölge harfleri (6 x 6 karo)
    f = tema.baslik(max(1, round(11 * k)), False)
    p.setFont(f)
    kalem(R["ince"])
    for i in range(1, 6):
        t = -IC + i * 2 * IC / 6
        p.drawLine(N(t, -IC), N(t, IC))
        p.drawLine(N(-IC, t), N(IC, t))
    kalem(R["soluk"])
    h = 14 * k
    for i in range(6):
        t = -IC + (i + .5) * 2 * IC / 6
        a, b = N(t, IC), N(IC, t)
        p.drawText(QRectF(a.x() - 20 * k, ic.top() - h - 5 * k, 40 * k, h), Qt.AlignCenter, str(i + 1))
        p.drawText(QRectF(ic.right() + 5 * k, b.y() - h / 2, h, h), Qt.AlignCenter, "ABCDEF"[5 - i])
    # çizgiler
    kalem(R["cizgi"], 1, Qt.DashLine)
    p.drawLine(N(-IC, IC), N(IC, -IC))
    p.drawPolygon(QPolygonF([N(-ORTA, 0), N(0, ORTA), N(ORTA, 0), N(0, -ORTA)]))
    kalem(R["cizgi"], 2)
    p.drawRect(ic)
    # toggle'lar
    for (x, y), c in (((-IC, 0), "R"), ((0, -IC), "R"), ((IC, 0), "B"), ((0, IC), "B")):
        d = 5 * k
        a = N(x, y)
        b = TG_BOY * o / 2
        q = QRectF(a.x() - d, a.y() - b, 2 * d, 2 * b) if x else QRectF(a.x() - b, a.y() - d, 2 * b, 2 * d)
        ad = ("left" if x < 0 else "right") if x else "bottom" if y < 0 else "top"
        p.setBrush(QColor(R["R"] if ad in donen else R["zemin"]))
        kalem(R[c], 1.4)
        p.drawRect(q)
        p.setBrush(Qt.NoBrush)
    # parçalar ve goal'ler
    G, P, B = saha()
    p.setBrush(Qt.NoBrush)
    kalem(R["cizgi"])
    b = .038 * o
    for x, y in B:
        if (round(x, 2), round(y, 2)) in gizli:
            continue
        q = N(x, y)
        p.drawRect(QRectF(q.x() - b, q.y() - b, 2 * b, 2 * b))
    for x, y, yarim, ek in P:
        if (round(x, 2), round(y, 2)) in gizli:
            continue
        if abs(ek[2]) < .5:                                       # yatan pin: iki yarısı kendi renginde
            u = .0825
            kalem(R[yarim[0]] if yarim[0] in R else R["cizgi"], 2)
            p.drawLine(N(x, y), N(x + ek[0] * u, y + ek[1] * u))
            kalem(R[yarim[1]] if yarim[1] in R else R["cizgi"], 2)
            p.drawLine(N(x, y), N(x - ek[0] * u, y - ek[1] * u))
        else:
            ust = yarim[0 if ek[2] > 0 else 1]
            kalem(R.get(ust, R["cizgi"]), 1.2)
            p.drawEllipse(N(x, y), .02 * o, .02 * o)
    for x, y, c in G:
        kalem(R[c], 1.4)
        q = N(x, y)
        a = .085 * o
        p.drawPolygon(QPolygonF([QPointF(q.x() + a * math.cos(math.radians(60 * j)), q.y() + a * math.sin(math.radians(60 * j))) for j in range(6)]))
    # robotlar
    fy = tema.baslik(max(1, round(13 * k)))
    for rb in robotlar:
        s = rb["baslangic"]
        x, y, yaw = float(s["x"]), float(s["y"]), math.radians(float(s["yon_derece"]))
        K = kose(rb["robot"], x, y, yaw)
        p.setBrush(QColor(R["zemin"]))
        kalem(R["guclu"], 1.8)
        if K:
            p.drawPolygon(QPolygonF([N(*q) for q in K]))
        else:
            p.drawEllipse(N(x, y), .05 * o, .05 * o)
        p.setBrush(Qt.NoBrush)
        kalem(R["guclu"], 1.4)                                    # öne bakan ok
        on = AYAK.get(rb["robot"], (0, .15, 0, 0))[1]
        a, u = N(x, y), N(x + math.cos(yaw) * on * .82, y + math.sin(yaw) * on * .82)
        p.drawLine(a, u)
        for j in (2.6, -2.6):
            p.drawLine(u, QPointF(u.x() + 8 * k * math.cos(-yaw + j), u.y() + 8 * k * math.sin(-yaw + j)))
        p.setFont(fy)
        fm = p.fontMetrics()
        ad = adlar.get(rb["robot"], rb["robot"])
        w = fm.horizontalAdvance(ad) + 10 * k
        yk = fm.height() + 2 * k
        ust = min((N(*q).y() for q in K), default=a.y()) if K else a.y() - .05 * o
        yx = max(ic.left() + 4 * k, min(a.x() - w / 2, ic.right() - w - 4 * k))
        q = QRectF(yx, ust - yk - 4 * k, w, yk)
        if olcu and x > IC * .7:
            q.moveLeft(ic.right() - w - 4 * k)
        p.fillRect(q, QColor(R["zemin"]))
        kalem(R["guclu"])
        p.drawText(q, Qt.AlignCenter, ad)
        if not olcu:
            continue
        for e, yon, m, uc in olculer(rb["robot"], x, y, yaw):     # ölçü çizgisi sahanın dışında, robota yakın duvarda
            KK = K or [(x, y)]
            if e == 0:
                alt_ = y < 0
                ky = (ic.bottom() + 24 * k) if alt_ else ic.top() - 30 * k
                kn = min(q_[1] for q_ in KK) if alt_ else max(q_[1] for q_ in KK)
                x0, x1 = N(yon * IC, 0).x(), N(uc, 0).x()
                kalem(R["olcu"], .8)
                p.drawLine(QPointF(x1, N(0, kn).y()), QPointF(x1, ky + (5 if alt_ else -5) * k))
                p.drawLine(QPointF(x0, ic.bottom() if alt_ else ic.top()), QPointF(x0, ky + (5 if alt_ else -5) * k))
                _olcu(p, QPointF(x0, ky), QPointF(x1, ky), mm(m), R, k, f)
            else:
                sol_ = x < 0
                kx = ic.left() - 24 * k if sol_ else ic.right() + 34 * k
                kn = min(q_[0] for q_ in KK) if sol_ else max(q_[0] for q_ in KK)
                y0, y1 = N(0, yon * IC).y(), N(0, uc).y()
                kalem(R["olcu"], .8)
                p.drawLine(QPointF(N(kn, 0).x(), y1), QPointF(kx + (-5 if sol_ else 5) * k, y1))
                p.drawLine(QPointF(ic.left() if sol_ else ic.right(), y0), QPointF(kx + (-5 if sol_ else 5) * k, y0))
                _olcu(p, QPointF(kx, y0), QPointF(kx, y1), mm(m), R, k, f)
    p.restore()


def _olcu(p, a, b, yazi, R, k, f):
    """İki uçta eğik çentikli ölçü çizgisi; yazı ortada."""
    p.setPen(QPen(QColor(R["olcu"]), 1.1 * k))
    p.drawLine(a, b)
    for q in (a, b):
        p.drawLine(QPointF(q.x() - 4 * k, q.y() + 4 * k), QPointF(q.x() + 4 * k, q.y() - 4 * k))
    ff = tema.baslik(max(1, round(13 * k)))
    p.setFont(ff)
    w, h = p.fontMetrics().horizontalAdvance(yazi) + 10 * k, p.fontMetrics().height()
    p.save()
    p.translate((a.x() + b.x()) / 2, (a.y() + b.y()) / 2)
    if abs(b.y() - a.y()) > abs(b.x() - a.x()):
        p.rotate(-90)
    p.fillRect(QRectF(-w / 2, -h / 2, w, h), QColor(R["zemin"]))
    p.drawText(QRectF(-w / 2, -h / 2, w, h), Qt.AlignCenter, yazi)
    p.restore()


def kunye(pr, adlar, sonuc=None):
    """Çizim antetindeki satırlar: yalnız projeden okunan bilgiler."""
    L = [(C("Proje"), C(pr.ad)), (C("Otonom"), C("Skills, 60 saniye") if pr.skills else C("Maç, 15 saniye")),
         (C("Son sonuç"), sonuc or C("henüz çalıştırılmadı"))]
    for r in pr.robotlar:
        b = r["baslangic"]
        L.append((f"{adlar.get(r['robot'], r['robot'])}", C("{taraf} taraf, yön {a}°", taraf=C(r["taraf"]), a=sayi(float(b["yon_derece"]), 0))))
    return L


class Plan(QWidget):
    """Plan + sağ altta antet. Tıklanınca tiklandi yayınlanır."""
    tiklandi = Signal()

    def __init__(self, antet=True):
        super().__init__()
        self.antet, self.robotlar, self.satirlar, self.adlar = antet, (), [], {}
        self.setMinimumSize(300, 260)

    def goster(self, robotlar, satirlar, adlar):
        self.robotlar, self.satirlar, self.adlar = robotlar, satirlar, adlar
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        W, H = self.width(), self.height()
        p.setPen(QPen(QColor(tema.KENAR), 1))
        p.drawRect(0, 0, W - 1, H - 1)
        var = self.antet and bool(self.satirlar)
        en = 236 if var and W > H + 200 else 0
        alt = 46 if var and not en else 0                          # dar yerde antet altta tek sıra
        ciz(p, QRectF(0, 0, W - en, H - alt), self.robotlar, adlar=self.adlar)
        if en:
            antet_ciz(p, QRectF(W - en, 0, en - 1, H - 1), self.satirlar)
        elif alt:
            u, x = (W - 1) / 4, 0.0
            for s, g in zip(self.satirlar[:3], (2, 1, 1)):         # proje adı iki göz genişliğinde
                antet_ciz(p, QRectF(x, H - 1 - alt, u * g, alt), [s])
                x += u * g

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.tiklandi.emit()


def antet_ciz(p, r, satirlar, renk=None, k=1.0):
    """Teknik resim anteti: alttan yukarı dizilen etiketli kutular."""
    R = renk or _renkler()
    yk = 46 * k
    y = r.bottom() - yk * len(satirlar)
    p.setPen(QPen(QColor(R["cizgi"]), k))
    p.drawLine(QPointF(r.left(), max(r.top(), y)), QPointF(r.left(), r.bottom()))
    for a, b in satirlar:
        if y >= r.top():
            p.setPen(QPen(QColor(R["cizgi"]), k))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(R["yazi"]))
            p.setFont(tema.baslik(max(1, round(12 * k)), False))
            p.drawText(QRectF(r.left() + 12 * k, y + 5 * k, r.width() - 20 * k, 16 * k), Qt.AlignLeft | Qt.AlignVCenter, a)
            p.setPen(QColor(R["guclu"]))
            p.setFont(tema.baslik(max(1, round(15 * k)), False))
            fm = p.fontMetrics()
            p.drawText(QRectF(r.left() + 12 * k, y + 21 * k, r.width() - 20 * k, 20 * k), Qt.AlignLeft | Qt.AlignVCenter,
                       fm.elidedText(b, Qt.ElideRight, int(r.width() - 20 * k)))
        y += yk


def foy_yaz(yol, pr, adlar, sonuc=None):
    """Sahaya götürülecek A4 yerleşim föyü (PDF). True: yazıldı."""
    w = QPdfWriter(yol)
    w.setPageSize(QPageSize(QPageSize.A4))
    w.setPageOrientation(QPageLayout.Landscape)
    w.setPageMargins(QMarginsF(10, 10, 10, 10), QPageLayout.Millimeter)
    w.setResolution(300)
    w.setTitle(pr.ad)
    p = QPainter()
    if not p.begin(w):
        return False
    k = w.width() / 1060
    W, H = w.width(), w.height()
    p.setPen(QPen(QColor(KAGIT["cizgi"]), 1.5 * k))
    p.drawRect(0, 0, W, H)
    en = 290 * k
    ciz(p, QRectF(0, 0, W - en, H), pr.robotlar, KAGIT, adlar=adlar, birim=k)
    p.setPen(QColor(KAGIT["guclu"]))
    p.setFont(tema.baslik(round(22 * k)))
    p.drawText(QRectF(W - en + 12 * k, 18 * k, en - 24 * k, 60 * k), Qt.TextWordWrap, C("Robot yerleşim föyü"))
    p.setFont(tema.metin(round(12 * k)))
    p.setPen(QColor(KAGIT["yazi"]))
    p.drawText(QRectF(W - en + 12 * k, 84 * k, en - 24 * k, 150 * k), Qt.TextWordWrap,
               C("Robotu duvara daya, kırmızı ölçüyü köşeden gövdenin yakın kenarına kadar milimetreyle ölç. Ok robotun önünü gösterir. Ölçüler simülasyondaki gövdeye göredir; ilk yerleştirmede gerçek robotla karşılaştır."))
    antet_ciz(p, QRectF(W - en, 0, en, H), kunye(pr, adlar, sonuc), KAGIT, k)
    p.end()
    return os.path.exists(yol)


def karsi(robotlar):
    """Mavi ittifakta oynayan projenin robotları: sahada 180° döndürülmüş yerleri."""
    out = []
    for r in robotlar:
        b = r["baslangic"]
        out.append(dict(r, baslangic=dict(x=-float(b["x"]), y=-float(b["y"]), yon_derece=float(b["yon_derece"]) + 180)))
    return out


def ornek_oku(klasor):
    """proje.json'daki robot kayıtları; okunamıyorsa boş."""
    try:
        with open(os.path.join(klasor, "proje.json"), encoding="utf8") as f:
            return json.load(f)["robotlar"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
