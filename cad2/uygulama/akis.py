"""Zaman akışı: robotların hangi işi ne zaman ve hangi kod satırlarıyla yaptığını izler, 15 (Skills: 60) saniyelik şeritte gösterir.

Yalnız okur: maçın olay listesi ve programların çalışan satırları izlenir, simülasyona hiçbir şey yazılmaz.
Görev = bir toggle'ı çevirmek, pin/yığın almak ya da goal'e koymak. Görevin kodu, autonomous() içindeki deyimlerden bulunur:
olay sırasında çalışan deyim ve onunla aynı paragraftakiler (boş satır ya da yorumla ayrılan bölüm). Yardımcı fonksiyonların
çalışan satırları da göreve eklenir.
"""
import bisect
import re

import numpy as np
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QPainter
from PySide6.QtWidgets import QToolTip, QWidget

from uygulama import tema
from uygulama.adlar import RENK_AD, YER_AD, bas_buyuk, goal_adi
from uygulama.dil import C, sayi
from vexsim.vexcode.pyrun import DOSYA

KARE_S = 0.05                  # geri sarma kaydının aralığı (s)
COK_ZIYARET = 5000

OLAY = ((re.compile(r"r(\d) \(\w+\): (left|right|top|bottom) toggle'a çarptı"), "tg"),
        (re.compile(r"r(\d): (.+?) kavrandı"), "al"),
        (re.compile(r"r(\d): (.+?) (\w+) goal'üne oturdu"), "koy"),
        (re.compile(r"r(\d): kıskaç kapandı, (\w+) KAVRANAMADI"), "alamadi"),
        (re.compile(r"r(\d): kıskaç açıldı, (.+?) OTURMADI"), "dustu"))
TOGGLE = re.compile(r"(left|right|top|bottom) toggle (KIRMIZI|MAVİ) konuma oturdu")


class Gorev:
    """no: 1'den başlar. t0-t1: süre. ust: autonomous() içindeki satırlar, satirlar: çalışan bütün satırlar. durum: iyi | kotu | suruyor | son"""

    def __init__(self, no, tur, nesne="", hedef="", t0=0.0, t1=0.0, ust=(), satirlar=(), durum="iyi"):
        self.no, self.tur, self.nesne, self.hedef, self.t0, self.t1 = no, tur, nesne, hedef, t0, t1
        self.ust, self.satirlar, self.durum = set(ust), set(satirlar) | set(ust), durum

    @property
    def ad(self):
        n = nesne_adi(self.nesne)
        if self.tur == "tg":
            return bas_buyuk(C("{yer} toggle", yer=YER_AD(self.hedef)))
        if self.tur == "koy":
            return f"{n}, {C('{ad} goal', ad=goal_adi(self.hedef))}"
        if self.tur == "al":
            return C("{ad} al", ad=n)
        if self.tur == "alamadi":
            return C("{ad} alınamadı", ad=n)
        if self.tur == "dustu":
            return C("{ad} düştü", ad=n)
        if self.tur == "gec":
            return C("Ara nokta")
        return C("Son hareketler") if self.tur == "son" else C("Sürüyor")

    def satir_yazisi(self):
        """'satır 83-94' (autonomous içindeki yer)."""
        s = sorted(self.ust)
        return "" if not s else C("satır {a}", a=s[0]) if s[0] == s[-1] else C("satır {a}-{b}", a=s[0], b=s[-1])


def nesne_adi(x):
    m = re.match(r"stack(\d+)", x)
    if m:
        return C("Yığın {n}", n=m[1])
    m = re.match(r"pin(\d+)", x)
    return C("Pin {n}", n=m[1]) if m else C("Yığın") if x.startswith(("yığın", "stack")) else C("Bardak") if x.startswith(("cup", "bardak")) else C("Pin")


def skor_al(m):
    """Maçın o anki skoru, düz veri olarak."""
    ittifak = {}
    for al in ((1, -1) if m.ikili else (1,)):
        goller = [(q["name"], *m.goal_score(q, al)) for q in (m.goals if m.skills else m.own[al])]
        y, g = (sum(q[2] for q in goller), sum(q[2] > 0 for q in goller)) if m.skills else m.awp_counts(al)
        ittifak[al] = dict(puan=m.points(al), yarim=y, goal=g, goller=goller,
                           ceza=al in m.ihlal or any(m.alliance[i] == al for i in m.devrik))
    return dict(t=m.t, sure=m.seconds, esik=(m.cfg.awp_halves, m.cfg.awp_goals), toggles=dict(m.toggles), sonuc=m.result, skills=m.skills, ortada=m.ortada, **{"ittifak": ittifak})


class Izleyici:
    """Bir koşunun kaydı. Koşucu kurulunca oluşturulur; her tikten sonra adim() çağrılır."""

    def __init__(self, mac, kos, kaynaklar):
        self.mac, self.kos = mac, kos
        self.satir = [(kaynaklar.get(i) if isinstance(kaynaklar, dict) else kaynaklar[i]).splitlines() for i in range(len(kos.progs))]
        self.ziyaret = [[] for _ in kos.progs]          # robot -> [[t, üst satır, {satırlar}]]
        self.isler = [[] for _ in kos.progs]            # robot -> [[t, ziyaret sırası, tür, nesne, hedef]]
        self.bitti = [None] * len(kos.progs)
        self.toggles = [(0.0, dict(mac.toggles))]
        self.n_olay = 0
        self.kareler, self.kare_t = [], []
        for i, p in enumerate(kos.progs):
            if p is not None:
                self._bagla(i, p)
        self._kare()

    # ------------------------------------------------------------ kayıt
    def _bagla(self, i, p):
        """Programın kendi satır izini dinle (programın akışı değişmez)."""
        asil, lmap, V, mac = p._iz, getattr(p, "lmap", None), self.ziyaret[i], self.mac

        def iz(frame, event, arg):
            if event == "line":
                z, f = [], frame
                while f is not None and f.f_code.co_filename == DOSYA:
                    n = lmap.get(f.f_lineno) if lmap is not None else f.f_lineno
                    if n:
                        z.append(n)
                    f = f.f_back
                if z:
                    if not V or V[-1][1] != z[-1] and len(V) < COK_ZIYARET:
                        V.append([mac.t, z[-1], set(z)])
                    else:
                        V[-1][2].update(z)
            return asil(frame, event, arg)
        p._iz = iz

    def adim(self):
        m = self.mac
        while self.n_olay < len(m.events):
            t, x = m.events[self.n_olay]
            self.n_olay += 1
            if TOGGLE.match(x):
                self.toggles.append((t, dict(m.toggles)))
                continue
            for rx, tur in OLAY:
                k = rx.match(x)
                if not k:
                    continue
                i, L = int(k[1]), self.isler[int(k[1])]
                nesne, hedef = ("", k[2]) if tur == "tg" else (k[2], k[3] if tur == "koy" else "")
                if not (tur == "tg" and L and L[-1][2] == "tg" and L[-1][4] == hedef):     # aynı toggle'a art arda değme tek iştir
                    L.append([t, max(0, len(self.ziyaret[i]) - 1), tur, nesne, hedef])
                break
        for i, p in enumerate(self.kos.progs):
            if p is not None and p.done and self.bitti[i] is None:
                self.bitti[i] = m.t
        if m.t - self.kare_t[-1] >= KARE_S - 1e-6:
            self._kare()

    def _kare(self):
        m = self.mac
        self.kareler.append(dict(qpos=m.data.qpos.astype(np.float32), poz=[(tuple(map(float, r.pose()[0])), float(r.pose()[1])) for r in m.robots], skor=skor_al(m),
                                 satir=[p.current_line if p else None for p in self.kos.progs], durum=[p.status if p else "" for p in self.kos.progs],
                                 n_olay=len(m.events)))
        self.kare_t.append(m.t)

    def kare(self, t):
        """t anındaki kayıt."""
        return self.kareler[max(0, bisect.bisect_right(self.kare_t, t + 1e-6) - 1)]

    # ------------------------------------------------------------ görevler
    def _ara(self, i, a, b):
        """a ile b satırları arasında boş ya da yalnız yorum olan satır var mı (yeni paragraf)?"""
        return any(not x.strip() or x.strip().startswith(("//", "#", "/*")) for x in self.satir[i][a:b - 1])

    def gorevler(self, i):
        V, L = self.ziyaret[i], self.isler[i]
        if not V:
            return []
        simdi = self.bitti[i] if self.bitti[i] is not None else self.mac.t
        out, bas, t0 = [], 0, V[0][0]

        def ekle(tur, son, t1, nesne="", hedef="", durum="iyi"):
            """bas..son (dahil) ziyaretleri tek görev yap."""
            nonlocal t0
            Z = V[bas:son + 1]
            out.append(Gorev(len(out) + 1, tur, nesne, hedef, t0, t1, {z[1] for z in Z}, set().union(*(z[2] for z in Z)), durum))
            t0 = t1
        for k, (t, vi, tur, nesne, hedef) in enumerate(L):
            sonraki = L[k + 1][1] if k + 1 < len(L) else None
            if sonraki == vi:                                   # aynı deyimde iki iş: olay anından böl
                son, t1 = vi, t
            else:
                sinir = len(V) if sonraki is None else sonraki + 1
                if V[vi][2] - {V[vi][1]}:                       # fonksiyon çağrısı: deyimin kendisi tek görev
                    son = vi
                else:
                    son = next((j - 1 for j in range(vi + 1, sinir) if V[j][1] > V[vi][1] and self._ara(i, V[vi][1], V[j][1])), vi if sonraki is not None else len(V) - 1)
                t1 = V[son + 1][0] if son + 1 < len(V) else simdi
            durum = "kotu" if tur in ("alamadi", "dustu") else "iyi"
            ekle(tur, son, t1, nesne, hedef, durum)
            bas = son if sonraki == vi else son + 1
        if bas < len(V) and not (L and L[-1][1] >= len(V)):
            if self.bitti[i] is None and not self.kos.over:
                ekle("suruyor", len(V) - 1, simdi, durum="suruyor")
            elif simdi - V[bas][0] > .3:
                ekle("son", len(V) - 1, simdi, durum="son")
        return out


# ============================================================================= şerit
class ZamanAkisi(QWidget):
    """Robot başına bir şerit, altında toggle'lar. Göreve tıkla: kodu işaretlenir. Zaman çizgisine tıkla: maç o ana sarılır."""
    gorev_secildi = Signal(int, int)             # robot, görev no
    zamana_git = Signal(float)
    SOL, UST = 138, 28

    def __init__(self, sure=15.0):
        super().__init__()
        self.sure, self.t = sure, 0.0
        self.seritler = []                       # [dict(ad, ittifak, gorevler, hayalet, durum)]
        self.toggles = []                        # [(ad, [(t0, t1, yazı, renk)])]
        self.secili = None                       # (robot, no)
        self.sarilabilir = True
        self._yer = []
        self._surukle = False
        self.setMouseTracking(True)
        self.setMinimumHeight(110)

    def ayarla(self, t, seritler, toggles, secili=None, sure=None):
        self.t, self.seritler, self.toggles, self.secili = t, seritler, toggles, secili
        self.sure = sure or self.sure
        self.update()

    def _x(self, t):
        return self.SOL + (self.width() - self.SOL - 20) * min(t, self.sure) / self.sure

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tema.PANEL))
        W, n = self.width(), len(self.seritler) + len(self.toggles)
        p.setFont(tema.metin(13))
        p.setPen(QColor(tema.SOLUK))
        p.drawText(QRectF(14, 0, self.SOL, self.UST), Qt.AlignVCenter, C("Zaman (s)"))
        p.setFont(tema.baslik(13, False))
        for s in range(0, int(self.sure) + 1, 1 if self.sure <= 20 else 5):
            p.drawText(QRectF(self._x(s) - 20, 0, 40, self.UST), Qt.AlignCenter, str(s))
        h = min(46.0, (self.height() - self.UST - 4) / max(1, n))
        self._yer = []
        if not n:                                    # maç kurulmadı: yalnız zaman cetveli
            p.setPen(QColor(tema.CIZGI))
            p.drawLine(int(self.SOL), self.UST, W - 20, self.UST)
            return
        for k, s in enumerate(self.seritler):
            y = self.UST + k * h
            kir = s["ittifak"] == 1
            self._ad(p, y, h, s["ad"], tema.KIRMIZI if kir else tema.MAVI)
            for g in s["gorevler"]:
                sec = self.secili == (k, g.no)
                renk = tema.KIRMIZI_KOYU if kir else tema.MAVI_KOYU
                yazi, on = f"{g.no}  {g.ad}", tema.BASLIK
                if g.durum == "suruyor":
                    renk, on, yazi = tema.KUTU_UST, tema.BASLIK, f"{g.no}  {s.get('durum') or g.ad}"
                elif g.durum == "son":
                    renk, on = tema.KUTU, tema.YAZI
                if sec:
                    renk, on = tema.VURGU, tema.VURGU_YAZI
                self._blok(p, y, h, g.t0, max(g.t1, g.t0 + .05), yazi, renk, on, kenar=tema.HATA if g.durum == "kotu" else None)
                self._yer.append((QRectF(self._x(g.t0), y, self._x(g.t1) - self._x(g.t0), h), k, g))
            for g in s.get("hayalet") or ():
                if g.t1 > self.t + .05:
                    self._blok(p, y, h, max(g.t0, self.t), g.t1, f"{g.no}  {g.ad}", None, tema.SOLUK, kenar=tema.KENAR)
                    self._yer.append((QRectF(self._x(max(g.t0, self.t)), y, self._x(g.t1) - self._x(max(g.t0, self.t)), h), k, g))
        for k, (ad, L) in enumerate(self.toggles, len(self.seritler)):
            y = self.UST + k * h
            self._ad(p, y, h, ad, tema.PASIF)
            for a, b, yazi, renk in L:
                self._blok(p, y, h, a, b, yazi, dict(k=tema.KIRMIZI_KOYU, m=tema.MAVI_KOYU, n=tema.SARI_KOYU)[renk], tema.BASLIK)
        x = self._x(self.t)
        p.fillRect(QRectF(x - 1, 4, 2, self.height() - 4), QColor(tema.VURGU))
        p.fillRect(QRectF(x - 22, 3, 44, 21), QColor(tema.VURGU))
        p.setPen(QColor(tema.VURGU_YAZI))
        p.setFont(tema.baslik(14))
        p.drawText(QRectF(x - 22, 3, 44, 21), Qt.AlignCenter, sayi(min(self.t, self.sure), 1))
        p.setPen(QColor(tema.CIZGI))
        p.drawLine(0, 0, W, 0)

    def _ad(self, p, y, h, ad, renk):
        p.setPen(QColor(tema.CIZGI))
        p.drawLine(int(self.SOL), int(y), self.width() - 20, int(y))
        p.fillRect(QRectF(14, y + h / 2 - 9, 4, 18), QColor(renk))
        p.setPen(QColor(tema.YAZI))
        p.setFont(tema.metin(13))
        p.drawText(QRectF(26, y, self.SOL - 30, h), Qt.AlignVCenter, QFontMetrics(p.font()).elidedText(ad, Qt.ElideRight, self.SOL - 32))

    def _blok(self, p, y, h, a, b, yazi, renk, on, kenar=None):
        r = QRectF(self._x(a), y + 3, max(2.0, self._x(b) - self._x(a) - 2), h - 6)
        if renk:
            p.fillRect(r, QColor(renk))
        if kenar:
            p.setPen(QColor(kenar))
            p.drawRect(r.adjusted(.5, .5, -.5, -.5))
        p.setPen(QColor(on))
        p.setFont(tema.metin(13))
        if r.width() > 14:
            p.drawText(r.adjusted(6, 0, -3, 0), Qt.AlignVCenter, QFontMetrics(p.font()).elidedText(yazi, Qt.ElideRight, int(r.width() - 9)))

    def _bul(self, q):
        return next(((k, g) for r, k, g in self._yer if r.contains(q)), None)

    def _zaman(self, x):
        return max(0.0, min(self.sure, (x - self.SOL) / max(1, self.width() - self.SOL - 20) * self.sure))

    def mousePressEvent(self, e):
        q = e.position()
        b = self._bul(q)
        if b:
            self.gorev_secildi.emit(b[0], b[1].no)
        elif q.x() >= self.SOL - 6 and self.sarilabilir:
            self._surukle = True
            self.zamana_git.emit(self._zaman(q.x()))

    def mouseMoveEvent(self, e):
        if self._surukle:
            self.zamana_git.emit(self._zaman(e.position().x()))
            return
        b = self._bul(e.position())
        self.setCursor(Qt.PointingHandCursor if b or self.sarilabilir and e.position().x() >= self.SOL else Qt.ArrowCursor)
        if b:
            g = b[1]
            QToolTip.showText(e.globalPosition().toPoint(), f"{g.no}  {g.ad}\n{sayi(g.t0, 1)} - {sayi(g.t1, 1)} s\n{g.satir_yazisi()}".strip(), self)

    def mouseReleaseEvent(self, _):
        self._surukle = False


def toggle_seridi(kayit, adlar, t):
    """Kaydedilen toggle değişimleri -> şerit başına [(t0, t1, yazı, renk)]. adlar tekse bir şerit, hepsi bir arada yazılır."""
    out = []
    for grup in adlar:
        L, once = [], None
        for a, d in kayit:
            if a > t:
                break
            x = tuple(d[n] for n in grup)
            if x == once:
                continue
            if L:
                L[-1][1] = a
            if len(grup) == 1:
                yazi, renk = RENK_AD(x[0]), {1: "k", -1: "m"}.get(x[0], "n")
            else:
                yazi, renk = ", ".join(f"{YER_AD(n)} {RENK_AD(s)}" for n, s in zip(grup, x) if s) or C("dördü de nötr"), "n"
            L.append([a, t, yazi, renk])
            once = x
        out.append(L)
    return out
