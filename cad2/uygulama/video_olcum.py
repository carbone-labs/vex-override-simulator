"""Ölçüm videosu: başlangıç ve bitiş karesini işaretle, geçen süreyi ölçüm alanına yaz.

Video ffmpeg ile küçültülmüş karelere açılır. Süre kare sayısından değil, her karenin videodaki kendi zamanından hesaplanır
(telefonlar kare hızını çekim sırasında değiştirebilir). Video dosyası kopyalanmaz, değiştirilmez, bir yere gönderilmez.
"""
import os
import re
import subprocess
import threading

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QListWidget, QMessageBox, QPushButton, QSlider,
                               QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.dil import C, sayi

EN_COK_S, EN_COK_KARE, GEN = 120, 9000, 960
_PTS = re.compile(rb"pts_time:\s*(-?[\d.]+)")
NEREDE = {"iki_metre": ("Robotun kımıldadığı ilk kare", "Ön kenarının 2 metre çizgisine değdiği kare"),
          "donus": ("Dönmeye başladığı ilk kare", "Tam turu tamamladığı kare"),
          "kaldirma": ("Kaldırmanın kımıldadığı ilk kare", "En üste vardığı kare"),
          "kiskac": ("Kıskacın kımıldadığı ilk kare", "Tam kapandığı kare")}


def ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


class Okuyucu:
    """Videoyu arka planda karelere açar: kareler [jpg], zaman [s]. hata: metin ya da None."""

    def __init__(self, yol):
        self.kareler, self.zaman, self.hata, self.bitti, self._dur = [], [], None, False, False
        komut = [ffmpeg(), "-hide_banner", "-nostdin", "-threads", "2", "-t", str(EN_COK_S), "-i", yol, "-an", "-sn", "-map", "0:v:0", "-fps_mode", "passthrough",
                 "-vf", f"scale='min({GEN},iw)':-2,showinfo", "-frames:v", str(EN_COK_KARE), "-q:v", "4", "-f", "image2pipe", "-c:v", "mjpeg", "-"]
        self.p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._son = b""
        for fn in (self._resim, self._bilgi):
            threading.Thread(target=fn, daemon=True).start()

    def _bilgi(self):
        for s in self.p.stderr:
            m = _PTS.search(s)
            if m:
                self.zaman.append(float(m[1]))
            elif s.strip():
                self._son = s

    def _resim(self):
        b = b""
        while not self._dur:
            x = self.p.stdout.read1(1 << 16)
            if not x:
                break
            b += x
            while (j := b.find(b"\xff\xd9")) >= 0:
                self.kareler.append(b[b.find(b"\xff\xd8"):j + 2])
                b = b[j + 2:]
        kod = self.p.wait()
        if not self._dur and not self.kareler:
            self.hata = (self._son.decode("utf8", "replace").strip() or f"ffmpeg {kod}")
        self.bitti = True

    @property
    def n(self):
        return min(len(self.kareler), len(self.zaman))

    def kapat(self):
        self._dur = True
        if self.p.poll() is None:
            self.p.kill()


class Kare(QWidget):
    def __init__(self):
        super().__init__()
        self.im, self.yazi = None, ""
        self.setMinimumSize(560, 330)

    def goster(self, jpg):
        self.im = QImage.fromData(jpg) if jpg else None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(tema.ARKA))
        if self.im is None or self.im.isNull():
            p.setPen(QColor(tema.SOLUK))
            p.drawText(self.rect(), int(Qt.AlignCenter | Qt.TextWordWrap), self.yazi)
            return
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        k = min(self.width() / self.im.width(), self.height() / self.im.height())
        w, h = self.im.width() * k, self.im.height() * k
        p.drawImage(QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h), self.im)


class Isaretli(QSlider):
    """Zaman çubuğu; işaretlenen iki kare çizgiyle görünür."""

    def __init__(self):
        super().__init__(Qt.Horizontal)
        self.isaret = [None, None]

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        n = max(1, self.maximum())
        for i in self.isaret:
            if i is not None:
                x = 6 + (self.width() - 12) * i / n
                p.fillRect(QRectF(x - 1, 0, 2, self.height()), QColor(tema.BASLIK))


class VideoOlcum(QDialog):
    """alanlar: [(anahtar, ad)]. Bitince sonuc: {anahtar: ortalama saniye}."""

    def __init__(self, parent, alanlar, ilk=None):
        super().__init__(parent)
        self.setWindowTitle(C("Videodan süre ölç"))
        self.resize(980, 720)
        self.ok_, self.i, self.sonuc, self.olcumler = None, 0, {}, {k: [] for k, _ in alanlar}
        self.adlar = dict(alanlar)
        h0 = QHBoxLayout(self)
        h0.setSpacing(18)
        v = QVBoxLayout()
        self.kare = Kare()
        self.kare.yazi = C("Videoyu aç. Robotu yandan, kamera sabitken çekilmiş bir video en iyi sonucu verir.")
        v.addWidget(self.kare, 1)
        self.cubuk = Isaretli()
        self.cubuk.setEnabled(False)
        self.cubuk.valueChanged.connect(self._git)
        v.addWidget(self.cubuk)
        h = QHBoxLayout()
        self.adimlar = []
        for t, d in (("-10", -10), ("-1", -1), ("+1", 1), ("+10", 10)):
            b = QPushButton(t)
            b.setToolTip(C("{n} kare", n=t))
            b.setAutoRepeat(True)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _, d=d: self._git(self.i + d))
            self.adimlar.append(b)
            h.addWidget(b)
        self.yer = QLabel()
        self.yer.setStyleSheet(f"color:{tema.SOLUK}")
        h.addSpacing(10)
        h.addWidget(self.yer, 1)
        v.addLayout(h)
        h0.addLayout(v, 1)

        s = QVBoxLayout()
        s.setSpacing(8)
        b = QPushButton(C("Video aç..."))
        b.setProperty("ana", "1")
        b.setAutoDefault(False)
        b.clicked.connect(lambda: self._sec())
        s.addWidget(b)
        g = QGridLayout()
        self.c_alan, self.c_kat = QComboBox(), QComboBox()
        for k, t in alanlar:
            self.c_alan.addItem(t, k)
        if ilk:
            self.c_alan.setCurrentIndex(max(0, self.c_alan.findData(ilk)))
        self.c_alan.currentIndexChanged.connect(self._ipucu)
        for t, x in ((C("Yok"), 1), ("2x", 2), ("4x", 4), ("8x", 8)):
            self.c_kat.addItem(t, x)
        self.c_kat.setToolTip(C("Video ağır çekimde kaydedildiyse kaç kat yavaş oynadığını seçin: 240 kare/s çekilip 30 kare/s oynayan video 8x yavaştır."))
        self.c_kat.currentIndexChanged.connect(self._hesap)
        for k, (t, w) in enumerate(((C("Ölçülen"), self.c_alan), (C("Ağır çekim"), self.c_kat))):
            g.addWidget(QLabel(t), k, 0)
            g.addWidget(w, k, 1)
        g.setColumnStretch(1, 1)
        s.addLayout(g)
        self.isaretler = []
        for k, t in enumerate((C("Başlangıç karesi (A)"), C("Bitiş karesi (B)"))):
            y = QLabel()
            y.setWordWrap(True)
            y.setStyleSheet(f"color:{tema.SOLUK}")
            s.addSpacing(6)
            s.addWidget(y)
            b = QPushButton(t)
            b.setShortcut("AB"[k])
            b.setAutoDefault(False)
            b.clicked.connect(lambda _, k=k: self._isaretle(k))
            s.addWidget(b)
            self.isaretler.append((y, b))
        self.sure = QLabel("-")
        self.sure.setFont(tema.baslik(30))
        self.sure.setStyleSheet(f"color:{tema.BASLIK}")
        s.addSpacing(8)
        s.addWidget(self.sure)
        self.pay = QLabel()
        self.pay.setWordWrap(True)
        self.pay.setStyleSheet(f"color:{tema.SOLUK}")
        s.addWidget(self.pay)
        self.b_ekle = QPushButton(C("Bu ölçümü ekle"))
        self.b_ekle.setAutoDefault(False)
        self.b_ekle.clicked.connect(lambda: self._ekle())
        s.addWidget(self.b_ekle)
        self.liste = QListWidget()
        self.liste.setToolTip(C("Çift tıkla: ölçümü sil"))
        self.liste.itemDoubleClicked.connect(self._cikar)
        s.addWidget(self.liste, 1)
        x = QLabel(C("Aynı ölçümü üç kez ekleyin, ortalaması alınır. Çift tıklanan ölçüm silinir."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}")
        s.addWidget(x)
        h = QHBoxLayout()
        self.b_kullan = QPushButton(C("Süreleri kullan"))
        self.b_kullan.setProperty("ana", "1")
        self.b_kullan.clicked.connect(self._kullan)
        b = QPushButton(C("Vazgeç"))
        b.setAutoDefault(False)
        b.clicked.connect(self.reject)
        h.addWidget(self.b_kullan, 1)
        h.addWidget(b)
        s.addLayout(h)
        w = QWidget()
        w.setLayout(s)
        w.setFixedWidth(290)
        s.setContentsMargins(0, 0, 0, 0)
        h0.addWidget(w)
        self.zam = QTimer(self, interval=120, timeout=self._yokla)
        self._ipucu()
        self._hesap()
        self._liste()

    # ------------------------------------------------------------ video
    def _sec(self):
        yol, _ = QFileDialog.getOpenFileName(self, C("Ölçüm videosu"), os.path.expanduser("~"), C("Video") + " (*.mp4 *.mov *.m4v *.avi *.mkv *.webm *.3gp)")
        if yol:
            self.ac(yol)

    def ac(self, yol):
        if self.ok_ is not None:
            self.ok_.kapat()
        self.cubuk.isaret = [None, None]
        self.i = 0
        self.kare.goster(None)
        self.kare.yazi = C("Video açılıyor...")
        self.cubuk.setEnabled(False)
        self._hesap()
        try:
            self.ok_ = Okuyucu(yol)
        except OSError as e:
            self.ok_ = None
            QMessageBox.warning(self, C("Video açılamadı"), str(e))
            return
        self.zam.start()

    def _yokla(self):
        o = self.ok_
        if o.hata:
            self.zam.stop()
            self.kare.yazi = C("Bu video açılamadı. Başka bir biçimde (mp4) kaydedip yeniden deneyin.") + f"\n{o.hata}"
            self.kare.update()
            return
        if o.n and o.n - 1 != self.cubuk.maximum() or o.n and not self.cubuk.isEnabled():
            ilk = not self.cubuk.isEnabled()
            self.cubuk.setEnabled(True)
            self.cubuk.setMaximum(o.n - 1)
            if ilk:
                self._git(0)
        self._yer()
        if o.bitti:
            self.zam.stop()

    def _git(self, i):
        o = self.ok_
        if o is None or not o.n:
            return
        self.i = max(0, min(o.n - 1, i))
        if self.cubuk.value() != self.i:
            self.cubuk.blockSignals(True)
            self.cubuk.setValue(self.i)
            self.cubuk.blockSignals(False)
        self.kare.goster(o.kareler[self.i])
        self._yer()

    def _yer(self):
        o = self.ok_
        t = C("Kare {i}, {t} s", i=self.i + 1, t=sayi(o.zaman[self.i] - o.zaman[0], 3)) if o.n else ""
        if not o.bitti:
            t += "   " + C("açılıyor, {n} kare hazır", n=o.n)
        elif o.n and (o.zaman[o.n - 1] - o.zaman[0] > EN_COK_S - 1 or o.n >= EN_COK_KARE):
            t += "   " + C("videonun ilk {s} saniyesi açıldı", s=round(o.zaman[o.n - 1] - o.zaman[0]))
        self.yer.setText(t)

    # ------------------------------------------------------------ işaret ve süre
    def _ipucu(self, *_):
        for (y, _), t in zip(self.isaretler, NEREDE[self.c_alan.currentData()]):
            y.setText(C(t))
        self.cubuk.isaret = [None, None]
        self.cubuk.update()
        self._hesap()

    def _isaretle(self, k):
        if self.ok_ is None or not self.ok_.n:
            return
        self.cubuk.isaret[k] = self.i
        self.cubuk.update()
        self._hesap()

    def olculen(self):
        """(süre, ±pay) saniye; işaret eksik ya da tersse None. Pay: iki işaretin de bir kare kayabilmesi."""
        a, b = self.cubuk.isaret
        if a is None or b is None or b <= a:
            return None
        Z, k = self.ok_.zaman, self.c_kat.currentData()
        return (Z[b] - Z[a]) / k, max(Z[a + 1] - Z[a], Z[b] - Z[b - 1]) / k

    def _hesap(self, *_):
        o, (a, b) = self.olculen(), self.cubuk.isaret
        self.sure.setText(f"{sayi(o[0], 3)} s" if o else "-")
        self.pay.setText(C("Kare aralığından gelen pay: ±{p} s", p=sayi(o[1], 3)) if o else
                         C("Bitiş karesi başlangıçtan sonra olmalı.") if a is not None and b is not None else C("İki kareyi de işaretleyin."))
        self.b_ekle.setEnabled(o is not None)

    def _ekle(self):
        o = self.olculen()
        if o:
            self.olcumler[self.c_alan.currentData()].append(round(o[0], 3))
            self.cubuk.isaret = [None, None]
            self.cubuk.update()
            self._hesap()
            self._liste()

    def _liste(self):
        self.liste.clear()
        self.satir = []
        for k, L in self.olcumler.items():
            for j, x in enumerate(L):
                self.liste.addItem(f"{self.adlar[k]}: {sayi(x, 3)} s")
                self.satir.append((k, j))
            if len(L) > 1:
                self.liste.addItem(f"{self.adlar[k]}, {C('ortalama')}: {sayi(sum(L) / len(L), 3)} s")
                self.satir.append(None)
        self.b_kullan.setEnabled(bool(self.satir))

    def _cikar(self, it):
        s = self.satir[self.liste.row(it)]
        if s:
            self.olcumler[s[0]].pop(s[1])
            self._liste()

    def _kullan(self):
        self.sonuc = {k: sum(L) / len(L) for k, L in self.olcumler.items() if L}
        self.accept()

    def keyPressEvent(self, e):
        d = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_PageUp: -10, Qt.Key_PageDown: 10}.get(e.key())
        if d and self.ok_ is not None:
            self._git(self.i + d)
        else:
            super().keyPressEvent(e)

    def done(self, r):
        self.zam.stop()
        if self.ok_ is not None:
            self.ok_.kapat()
        super().done(r)
