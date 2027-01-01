"""Koşu karşılaştırma: projenin iki halini yan yana oynatır, iş iş farkı ve kod farkını gösterir."""
import bisect
import datetime
import difflib
import json
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QSlider, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from uygulama import isci, plan, tema
from uygulama.dil import C, hata, sayi
from vexsim import gecmis

DENEME = 20


class Kosu(QWidget):
    """Plan üzerinde bir koşu: robotların izi ve o anki yeri."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(300, 300)
        self.k, self.robotlar, self.adlar, self.t, self.yazi = None, [], {}, 0.0, ""

    def goster(self, k, robotlar, adlar, yazi=""):
        self.k, self.robotlar, self.adlar, self.yazi = k, robotlar, adlar, yazi
        self.update()

    def git(self, t):
        self.t = t
        self.update()

    def puan(self):
        return self.k["puan"][self._no()] if self.k else 0

    def _no(self):
        return max(0, bisect.bisect_right(self.k["t"], self.t + 1e-6) - 1)

    def paintEvent(self, _):
        p = QPainter(self)
        r = QRectF(0, 0, self.width(), self.height())
        R, gizli, donen = self.robotlar, (), ()
        if self.k:
            n = self._no()
            gizli = {(round(q["ilk"][0], 2), round(q["ilk"][1], 2)) for q in self.k["parca"]}
            donen = {ad for t, ad in self.k["toggle"] if t <= self.t}
            R = [dict(r_, baslangic=dict(x=x, y=y, yon_derece=math.degrees(a))) for r_, (x, y, a) in zip(R, self.k["poz"][n])]
        plan.ciz(p, r, R, olcu=False, adlar=self.adlar, gizli=gizli, donen=donen)
        if self.k:
            p.setRenderHint(QPainter.Antialiasing)
            o = (min(r.width(), r.height()) - 48) / (2 * plan.IC)                  # plan.ciz ile aynı ölçek
            N = lambda x, y: QPointF(r.center().x() + x * o, r.center().y() - y * o)
            for q in self.k["parca"]:                                                # yerinden oynayan parçalar o anki yerinde
                _, x, y = q["T"][max(0, bisect.bisect_right([a[0] for a in q["T"]], self.t + 1e-6) - 1)]
                p.setPen(QPen(QColor({"R": tema.KIRMIZI_YAZI, "B": tema.MAVI_YAZI}.get(q["renk"], tema.SARI)), 1.4))
                p.setBrush(QColor(tema.ARKA))
                if q["tur"] != "pin":
                    p.drawRect(QRectF(N(x, y).x() - .038 * o, N(x, y).y() - .038 * o, .076 * o, .076 * o))
                p.drawEllipse(N(x, y), .022 * o, .022 * o)
            p.setBrush(Qt.NoBrush)
            for i in range(len(R)):
                p.setPen(QPen(QColor(tema.CIZIM if i == 0 else tema.OLCU), 1.6))
                p.drawPolyline(QPolygonF([QPointF(r.center().x() + q[i][0] * o, r.center().y() - q[i][1] * o) for q in self.k["poz"][:n + 1:2] + [self.k["poz"][n]]]))
        if self.yazi:
            p.setFont(tema.metin(14))
            p.fillRect(QRectF(0, r.center().y() - 18, r.width(), 36), QColor(tema.PANEL))
            p.setPen(QColor(tema.BASLIK))
            p.drawText(QRectF(8, r.center().y() - 18, r.width() - 16, 36), Qt.AlignCenter, self.yazi)


def esle(A, B):
    """İki koşunun işleri: [(robot, görev A ya da None, görev B ya da None)]; aynı iş aynı sıradaki tekrarıyla eşleşir."""
    out = []
    for i in range(max(len(A), len(B))):
        def anahtarla(G):
            d, say = {}, {}
            for g in G[i] if i < len(G) else []:
                if g.tur in ("son", "suruyor"):
                    continue
                tur = {"alamadi": "al", "dustu": "koy"}.get(g.tur, g.tur)
                k = (tur, "" if tur in ("tg", "koy") else g.nesne, g.hedef if tur != "koy" or g.tur == "koy" else "?")
                say[k] = say.get(k, 0) + 1
                d[(*k, say[k])] = g
            return d
        a, b = anahtarla(A), anahtarla(B)
        for k in [*a, *(k for k in b if k not in a)]:
            out.append((i, a.get(k), b.get(k)))
    return out


def kod_farki(a, b, baglam=2):
    """[(işaret ' ' | '-' | '+' | '@', satır)]"""
    out = []
    for s in difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=baglam):
        if s.startswith(("---", "+++")):
            continue
        out.append(("@", "") if s.startswith("@@") else (s[0], s[1:]))
    return out


class KarsilastirPenceresi(QDialog):
    def __init__(self, ana):
        super().__init__(ana)
        self.ana, self.pr = ana, ana.pr
        from uygulama.ana import ROBOT_AD
        self.adlar = ROBOT_AD
        self.setWindowTitle(C("Koşu karşılaştırma") + f": {C(self.pr.ad)}")
        self.setAttribute(Qt.WA_DeleteOnClose)
        g = self.screen().availableGeometry()
        self.resize(min(1180, g.width() - 40), min(800, g.height() - 60))
        simdi = dict(t=None, veri=json.loads(json.dumps(self.pr.veri)), kaynaklar=ana.kaynaklar(), sonuc=None)
        self.H = [simdi] + gecmis.liste(self.pr.klasor)
        if len(self.H) > 1 and gecmis._oz(self.H[1]) == gecmis._oz(simdi):
            simdi["sonuc"] = self.H.pop(1)["sonuc"]
        self.onbellek, self.isler, self.deneme = {}, {}, {}
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 16)
        h = QHBoxLayout()
        h.setSpacing(16)
        self.sec, self.plan, self.ozet, self.don = [], [], [], []
        for n in (0, 1):
            k = QVBoxLayout()
            s = QHBoxLayout()
            c = QComboBox()
            for x in self.H:
                c.addItem(self._hal_adi(x))
            c.setCurrentIndex(0 if n else min(1, len(self.H) - 1))
            c.currentIndexChanged.connect(lambda _, n=n: self._sec_degisti(n))
            s.addWidget(c, 1)
            b = QPushButton(C("Bu hale dön"))
            b.clicked.connect(lambda _=False, n=n: self.geri_don(n))
            s.addWidget(b)
            k.addLayout(s)
            p = Kosu()
            k.addWidget(p, 1)
            y = QLabel()
            y.setFont(tema.baslik(17))
            y.setStyleSheet(f"color:{tema.BASLIK}")
            k.addWidget(y)
            h.addLayout(k, 1)
            self.sec.append(c)
            self.plan.append(p)
            self.ozet.append(y)
            self.don.append(b)
        v.addLayout(h, 3)
        h = QHBoxLayout()
        self.b_oyna = QPushButton(C("Başlat"))
        self.b_oyna.setProperty("ana", "1")
        self.b_oyna.setFixedWidth(110)
        self.b_oyna.clicked.connect(self.oynat)
        h.addWidget(self.b_oyna)
        self.surgu = QSlider(Qt.Horizontal)
        self.surgu.setRange(0, int(self.pr.sure * 100))
        self.surgu.valueChanged.connect(self._git)
        h.addWidget(self.surgu, 1)
        self.y_t = QLabel()
        self.y_t.setFixedWidth(64)
        h.addWidget(self.y_t)
        self.b_dene = QPushButton(C("{n} denemede karşılaştır", n=DENEME))
        self.b_dene.setToolTip(C("İki hali aynı gerçek şart farklarıyla oynatır: hangisi daha güvenilir?"))
        self.b_dene.clicked.connect(self.dene)
        h.addWidget(self.b_dene)
        v.addLayout(h)
        self.sonuc = QLabel()
        self.sonuc.setWordWrap(True)
        v.addWidget(self.sonuc)
        self.sekme = QTabWidget()
        self.tablo = QTableWidget(0, 5)
        self.tablo.setHorizontalHeaderLabels([C("Robot"), C("Görev"), C("Solda"), C("Sağda"), C("Fark")])
        self.tablo.verticalHeader().hide()
        self.tablo.setEditTriggers(QTableWidget.NoEditTriggers)
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tablo.cellClicked.connect(self._satira_git)
        self.sekme.addTab(self.tablo, C("İş iş fark"))
        self.kod = QPlainTextEdit()
        self.kod.setReadOnly(True)
        self.kod.setFont(tema.kod(12))
        self.kod.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.sekme.addTab(self.kod, C("Kod farkı"))
        v.addWidget(self.sekme, 2)
        self.zam = QTimer(self, interval=33)
        self.zam.timeout.connect(self._ilerle)
        self.bak = QTimer(self, interval=150)
        self.bak.timeout.connect(self._isler)
        if len(self.H) == 1:
            self.sonuc.setText(C("Bu projenin henüz eski hali yok. Kodu değiştirip sonuna kadar oynattıkça ya da kaydettikçe burada birikir."))
        for n in (0, 1):
            self._sec_degisti(n)
        self._git(0)

    @staticmethod
    def _hal_adi(h):
        ad = C("Şu anki kod") if h["t"] is None else datetime.datetime.fromisoformat(h["t"]).strftime("%d.%m.%Y %H:%M:%S")
        s = h.get("sonuc")
        return ad + (", " + C("{p} puan", p=s["puan"]) + (", AWP" if s["awp"] else "") if s else ", " + C("oynatılmadı") if h["t"] else "")

    # ------------------------------------------------------------------ koşular
    def _sec_degisti(self, n):
        i = self.sec[n].currentIndex()
        self.don[n].setEnabled(self.H[i]["t"] is not None)
        if i not in self.onbellek and i not in self.isler:
            if self.pr.onaysiz:
                self.onbellek[i] = dict(hata_=C("Bu projenin kodu henüz onaylanmadı."))
            else:
                self.isler[i] = self.ana._havuz().submit(isci.kosu_kaydi, self.pr.klasor, self.H[i]["veri"], self.H[i]["kaynaklar"])
                self.bak.start()
        self._yaz()

    def _isler(self):
        for i, f in list(self.isler.items()):
            if f.done():
                del self.isler[i]
                try:
                    k = self.onbellek[i] = f.result()
                    plan.AYAK.update(k["ayak"])
                except Exception as e:
                    self.onbellek[i] = dict(hata_=hata(e))
                self._yaz()
        for n, L in list(self.deneme.items()):
            if isinstance(L, list) and all(f.done() for f in L):
                try:
                    R = [x for f in L for x in f.result()]
                    self.deneme[n] = (sum(self._basarili(r) for _, _, r in R), len(R), sum(r["puan"] for _, _, r in R) / len(R))
                except Exception as e:
                    self.deneme[n] = ()
                    self.sonuc.setText(hata(e))
                    continue
                self._yaz()
        if not self.isler and not any(isinstance(L, list) for L in self.deneme.values()):
            self.bak.stop()
            self.b_dene.setEnabled(True)

    def _basarili(self, r):
        return bool(r["puan"]) if self.pr.skills else bool(r["awp"])

    def _k(self, n):
        k = self.onbellek.get(self.sec[n].currentIndex())
        return k if k and "hata_" not in k else None

    def _yaz(self):
        K = [self._k(0), self._k(1)]
        for n in (0, 1):
            i = self.sec[n].currentIndex()
            y = "" if K[n] else self.onbellek[i]["hata_"] if i in self.onbellek else C("Oynatılıyor...")
            self.plan[n].goster(K[n], self.H[i]["veri"]["robotlar"], self.adlar, y)
        self._tablo()
        self._kod()
        self._git(self.surgu.value())

    def _bitis(self, k):
        return max((g.t1 for G in k["gorevler"] for g in G if g.tur not in ("son", "suruyor")), default=0.0)

    def _tablo(self):
        A, B = self._k(0), self._k(1)
        self.tablo.setRowCount(0)
        if not (A and B):
            return
        self.satirlar = esle(A["gorevler"], B["gorevler"])
        R = self.H[self.sec[1].currentIndex()]["veri"]["robotlar"]
        eksik = []
        self.tablo.setRowCount(len(self.satirlar))
        for s, (i, a, b) in enumerate(self.satirlar):
            g = a or b
            iyi = lambda x: x is not None and x.durum == "iyi"
            y = lambda x: C("yapılmadı") if x is None else C("{t} s", t=sayi(x.t1, 1)) + ("" if iyi(x) else ", " + C("başarısız"))
            if iyi(a) and iyi(b):
                d = b.t1 - a.t1
                fark, renk = (C("aynı"), tema.SOLUK) if abs(d) < .05 else \
                    (C("sağda {t} s erken", t=sayi(-d, 1)), tema.IYI) if d < 0 else (C("sağda {t} s geç", t=sayi(d, 1)), tema.YAZI)
            elif iyi(a) or iyi(b):
                fark, renk = (C("yalnız solda oldu"), tema.HATA) if iyi(a) else (C("yalnız sağda oldu"), tema.IYI)
                eksik.append((g.ad, 0 if iyi(b) else 1))
            else:
                fark, renk = C("ikisinde de olmadı"), tema.HATA
            ad = self.adlar.get(R[i]["robot"], R[i]["robot"]) if i < len(R) else f"r{i}"
            for c, x in enumerate((ad, g.ad, y(a), y(b), fark)):
                h = QTableWidgetItem(x)
                if c == 4:
                    h.setForeground(QColor(renk))
                self.tablo.setItem(s, c, h)
        d, p = self._bitis(B) - self._bitis(A), B["sonuc"]["puan"] - A["sonuc"]["puan"]
        L = [C("İki halin puanı aynı.") if p == 0 else C("Sağdaki {p} puan fazla.", p=p) if p > 0 else C("Sağdaki {p} puan eksik.", p=-p)]
        if abs(d) >= .05:
            L.append(C("Son işini {t} s daha erken bitiriyor.", t=sayi(-d, 1)) if d < 0 else C("Son işini {t} s daha geç bitiriyor.", t=sayi(d, 1)))
        for n, t in ((1, "Sağda olmayan: {liste}."), (0, "Solda olmayan: {liste}.")):
            if x := [a for a, m in eksik if m == n]:
                L.append(C(t, liste="; ".join(x)))
        D = [self.deneme.get(self.sec[n].currentIndex()) for n in (0, 1)]
        if all(isinstance(x, tuple) and x for x in D):
            bas = C("puan aldı") if self.pr.skills else "AWP"
            L.append(C("{n} denemede solda %{a} {bas}, ortalama {pa} puan; sağda %{b} {bas}, ortalama {pb} puan.", n=D[0][1], a=f"{100 * D[0][0] / D[0][1]:.0f}", b=f"{100 * D[1][0] / D[1][1]:.0f}",
                       bas=bas, pa=sayi(D[0][2], 0), pb=sayi(D[1][2], 0)))
        elif any(isinstance(x, list) for x in D):
            L.append(C("{n} deneme sürüyor...", n=DENEME))
        self.sonuc.setText(" ".join(L))

    def _kod(self):
        a, b = (self.H[self.sec[n].currentIndex()] for n in (0, 1))
        self.kod.clear()
        R, cur = b["veri"]["robotlar"], QTextCursor(self.kod.document())

        def yaz(t, renk, zemin=None):
            f = QTextCharFormat()
            f.setForeground(QColor(renk))
            if zemin:
                f.setBackground(QColor(zemin))
            cur.insertText(t + "\n", f)
        fark = False
        for i, r in enumerate(R):
            D = kod_farki(a["kaynaklar"].get(i, ""), b["kaynaklar"].get(i, ""))
            ba, bb = (next(iter(h["veri"]["robotlar"][i:i + 1]), {}).get("baslangic") for h in (a, b))
            if not D and ba == bb:
                continue
            fark = True
            yaz(f"{self.adlar.get(r['robot'], r['robot'])}, {r['kod']}", tema.BASLIK)
            if ba != bb and ba and bb:
                y = lambda q: f"x {q['x']} m, y {q['y']} m, {q['yon_derece']}°"
                yaz("- " + C("Başlangıç:") + " " + y(ba), tema.HATA)
                yaz("+ " + C("Başlangıç:") + " " + y(bb), tema.IYI)
            for s, t in D:
                yaz("..." if s == "@" else f"{s} {t}", {"-": tema.HATA, "+": tema.IYI}.get(s, tema.SOLUK))
        if not fark:
            yaz(C("İki halin kodu ve başlangıç yerleri aynı."), tema.SOLUK)
        self.kod.moveCursor(QTextCursor.Start)

    def dene(self):
        """İki hali aynı şart farklarıyla (aynı deneme numaraları) oynat."""
        self.b_dene.setEnabled(False)
        for n in (0, 1):
            i = self.sec[n].currentIndex()
            if not self.deneme.get(i) and self._k(n):
                T = list(range(1, DENEME + 1))
                self.deneme[i] = [self.ana._havuz().submit(isci.deneme, self.pr.klasor, self.H[i]["veri"], self.H[i]["kaynaklar"], T[j::4]) for j in range(4)]
        self.bak.start()
        self._tablo()

    # ------------------------------------------------------------------ oynatma
    def oynat(self):
        if self.zam.isActive():
            self.zam.stop()
        else:
            if self.surgu.value() >= self.surgu.maximum():
                self.surgu.setValue(0)
            self.an = (time.perf_counter(), self.surgu.value())
            self.zam.start()
        self.b_oyna.setText(C("Duraklat") if self.zam.isActive() else C("Başlat"))

    def _ilerle(self):
        x = self.an[1] + (time.perf_counter() - self.an[0]) * 100
        self.surgu.setValue(int(x))
        if x >= self.surgu.maximum():
            self.oynat()

    def _git(self, x):
        t = x / 100
        self.y_t.setText(C("{t} s", t=sayi(t, 1)))
        for n in (0, 1):
            p, k = self.plan[n], self._k(n)
            p.git(t)
            self.ozet[n].setText("" if not k else C("{p} puan", p=p.puan()) if x < self.surgu.maximum() else C("{p} puan", p=k["sonuc"]["puan"]) + (", AWP" if k["sonuc"]["awp"] else ""))

    def _satira_git(self, s, _):
        _, a, b = self.satirlar[s]
        if self.zam.isActive():
            self.oynat()
        self.surgu.setValue(int(min(g.t0 for g in (a, b) if g) * 100))

    # ------------------------------------------------------------------ geri dönüş
    def geri_don(self, n):
        h = self.H[self.sec[n].currentIndex()]
        if QMessageBox.question(self, C("Bu hale dön"), C("Kod ve başlangıç yerleri bu hale çevrilsin mi? Şu anki kod da eski hallere eklenir; proje dosyası sen kaydedene kadar değişmez.")) != QMessageBox.Yes:
            return
        gecmis.ekle(self.pr.klasor, self.pr.veri, self.ana.kaynaklar())
        self.ana.hale_don(h)
        self.close()

    def closeEvent(self, e):
        self.zam.stop()
        self.bak.stop()
        for f in [*self.isler.values(), *(f for L in self.deneme.values() if isinstance(L, list) for f in L)]:
            f.cancel()
        super().closeEvent(e)
