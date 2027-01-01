"""Gerçek robot ölçümü penceresi: takımın ölçtüğü kütle ve süreler -> simülasyon ayarı (vexsim/olcum.py)."""
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout

from uygulama import isci, tema
from uygulama.dil import C, hata, sayi
from vexsim import olcum as O

ALAN = (("kutle", "Kütle", " kg", 2, "Bataryayla birlikte tartın."),
        ("iki_metre", "2 metre", " sn", 2, "Robot dururken tam güç verin, 2 metre çizgisini geçtiği an durdurun. Frenleme sayılmaz."),
        ("donus", "360° dönüş", " sn", 2, "Yerinde, tam güçle. Tam turu geçtiği an durdurun."),
        ("kaldirma", "Kaldırma", " sn", 2, "En alttan en üste, tam hız, elde parça yokken."),
        ("kiskac", "Kıskaç", " sn", 2, "Tam açıktan tam kapalıya, boşken."))
NEDEN = {"hizli": "Simülasyondaki robot bu kadar hızlı olamıyor. Kartuşu, dişli oranını, teker çapını ve ölçümü kontrol edin.",
         "yavas": "Simülasyon bu süreye tam inemedi. Ölçümü bir kez daha yapın."}


class OlcumDialog(QDialog):
    def __init__(self, ana, robot, ad):
        super().__init__(ana)
        self.ana, self.robot = ana, robot
        self.setWindowTitle(C("Gerçek robot ölçümü") + f": {ad}")
        kayit = O.oku(robot) or {}
        self.ayar, self.sonuc, self.hesap = kayit.get("ayar"), kayit.get("sonuc") or {}, kayit.get("olcu")
        self.is_, self.tur = None, None
        v = QVBoxLayout(self)
        x = QLabel(C("Ölçümleri dolu bataryayla, karo zeminde yapın. Her süreyi üç kez ölçüp ortalamasını yazın. Bilmediğiniz alan 0 kalabilir."))
        x.setWordWrap(True)
        v.addWidget(x)
        g = QGridLayout()
        g.setHorizontalSpacing(24)
        g.setVerticalSpacing(8)
        for k, t in enumerate(("", "Sizin ölçümünüz", "Ayarsız simülasyon", "Ayarlı simülasyon")):
            y = QLabel(C(t))
            y.setStyleSheet(f"color:{tema.SOLUK}")
            g.addWidget(y, 0, k)
        self.s, self.once, self.sonra, self.satir = {}, {}, {}, {}
        for i, (k, t, ek, hane, ipucu) in enumerate(ALAN, 1):
            y = QLabel(C(t))
            s = self.s[k] = QDoubleSpinBox()
            s.setDecimals(hane)
            s.setRange(0, O.SINIR[k][1])
            s.setSingleStep(.05)
            s.setSuffix(C(ek))
            s.setSpecialValueText(C("ölçülmedi"))
            s.setValue(float((kayit.get("olcu") or {}).get(k) or 0))
            s.valueChanged.connect(self._bak)
            self.once[k], self.sonra[k] = QLabel("..."), QLabel("")
            for w in (y, s):
                w.setToolTip(C(ipucu))
            self.satir[k] = (y, s, self.once[k], self.sonra[k])
            for j, w in enumerate(self.satir[k]):
                g.addWidget(w, i, j)
        v.addLayout(g)
        self.ipucu = QLabel("\n".join(f"{C(t)}: {C(i)}" for _, t, _, _, i in ALAN))
        self.ipucu.setWordWrap(True)
        self.ipucu.setStyleSheet(f"color:{tema.SOLUK}")
        v.addWidget(self.ipucu)
        self.acik = QCheckBox(C("Bu ölçümleri simülasyonda kullan"))
        self.acik.setToolTip(C("Kapalıyken robot ölçümsüz haliyle çalışır; ölçümler silinmez."))
        self.acik.setChecked(bool(kayit.get("acik", True)))
        self.acik.toggled.connect(self._bak)
        v.addWidget(self.acik)
        self.durum = QLabel()
        self.durum.setWordWrap(True)
        self.durum.setMinimumHeight(40)
        v.addWidget(self.durum)
        h = QHBoxLayout()
        self.b_sil = QPushButton(C("Ölçümü sil"))
        self.b_sil.setEnabled(bool(kayit))
        self.b_sil.clicked.connect(self._sil)
        self.b_ayar = QPushButton(C("Simülasyonu ayarla"))
        self.b_ayar.clicked.connect(self._ayarla)
        self.b_kaydet = QPushButton(C("Kaydet"))
        self.b_kaydet.setProperty("ana", "1")
        self.b_kaydet.clicked.connect(self._kaydet)
        kapat = QPushButton(C("Vazgeç"))
        kapat.clicked.connect(self.reject)
        self.b_video = QPushButton(C("Videodan ölç..."))
        self.b_video.setToolTip(C("Çektiğiniz videoda başlangıç ve bitiş karesini işaretleyin, süreyi program hesaplasın."))
        self.b_video.clicked.connect(lambda: self._video())
        h.addWidget(self.b_sil)
        h.addWidget(self.b_video)
        h.addStretch()
        for b in (self.b_ayar, self.b_kaydet, kapat):
            h.addWidget(b)
        v.addLayout(h)
        self.setMinimumWidth(640)
        self.zam = QTimer(self)
        self.zam.timeout.connect(self._yokla)
        self._sonuc_yaz()
        self._basla("simdi", isci.olcum_simdiki, robot)
        self._bak()

    # ------------------------------------------------------------ durum
    def olcu(self):
        return {k: round(s.value(), 3) for k, s in self.s.items() if s.value() > 0 and s.isVisibleTo(self)}

    def _yaz(self, t, kotu=False):
        self.durum.setText(t)
        self.durum.setStyleSheet(f"color:{tema.HATA if kotu else tema.SOLUK}")

    def _bak(self, *_):
        o, mesgul = self.olcu(), self.is_ is not None
        hazir = bool(self.ayar is not None and self.hesap and o == {k: round(float(x), 3) for k, x in self.hesap.items()})
        for s in (*self.s.values(), self.acik):
            s.setEnabled(not (mesgul and self.tur == "ayar"))
        self.b_ayar.setEnabled(bool(o) and not mesgul and not hazir)
        self.b_kaydet.setEnabled(hazir and not mesgul)
        if not hazir:
            for w in self.sonra.values():
                w.setText("")
        if mesgul:
            return
        if not o:
            self._yaz(C("En az bir ölçüm yazın."))
        elif not hazir:
            self._yaz(C("Simülasyonu ayarla düğmesine basın. Yaklaşık yarım dakika sürer."))
        else:
            self._sonuc_yaz()

    def _sonuc_yaz(self):
        kotu = []
        for k, t, ek, hane, _ in ALAN:
            r = self.sonuc.get(k)
            if not r:
                continue
            self.sonra[k].setText(C("ulaşamadı") if r["sonra"] is None else sayi(r["sonra"], hane) + C(ek))
            self.sonra[k].setStyleSheet("" if r["uydu"] else f"color:{tema.HATA}")
            if not r["uydu"]:
                kotu.append(f"{C(t)}: {C(NEDEN.get(r['neden'], NEDEN['yavas']))}")
        if self.sonuc:
            self._yaz("\n".join(kotu) if kotu else C("Ayarlı simülasyon ölçümlerinize uyuyor."), bool(kotu))

    # ------------------------------------------------------------ arka plan
    def _basla(self, tur, fn, *a):
        self.tur = tur
        try:
            self.is_ = self.ana._havuz().submit(fn, *a)
        except Exception as e:
            self.is_ = None
            self._yaz(str(e), True)
            return
        self.zam.start(150)

    def _yokla(self):
        if self.is_ is None or not self.is_.done():
            return
        f, self.is_ = self.is_, None
        self.zam.stop()
        try:
            r = f.result()
        except BaseException as e:                                       # iptal ya da kapanan süreç de buraya düşer
            self._bak()
            self._yaz(C("Hesaplanamadı:") + f" {hata(e)}", True)
            return
        if self.tur == "simdi":
            for k, t, ek, hane, _ in ALAN:
                if k in r:
                    self.once[k].setText(sayi(r[k], hane) + C(ek))
                else:                                                    # bu robotta o mekanizma yok
                    for w in self.satir[k]:
                        w.hide()
            self._bak()
        else:
            self.hesap, (self.ayar, self.sonuc) = self.istek, r
            self._bak()

    def _video(self):
        from uygulama.video_olcum import VideoOlcum
        d = VideoOlcum(self, [(k, C(t)) for k, t, *_ in ALAN if k != "kutle" and self.s[k].isVisibleTo(self)])
        if d.exec():
            for k, x in d.sonuc.items():
                self.s[k].setValue(x)

    def _ayarla(self):
        self.istek = self.olcu()
        try:
            O.denetle(self.istek)
        except ValueError:
            for k, t, ek, hane, _ in ALAN:
                a, b = O.SINIR[k]
                if k in self.istek and not a <= self.istek[k] <= b:
                    self._yaz(C("{ad} {a} ile {b} arasında olmalı.", ad=C(t), a=sayi(a, hane), b=sayi(b, hane)), True)
            return
        self._basla("ayar", isci.olcum_ayarla, self.robot, self.istek)
        self._bak()
        self._yaz(C("Simülasyon ölçümlerinize göre ayarlanıyor..."))

    # ------------------------------------------------------------ bitiş
    def _kaydet(self):
        try:
            O.kaydet(self.robot, self.hesap, self.ayar, self.sonuc, self.acik.isChecked())
        except OSError as e:
            self._yaz(str(e), True)
            return
        self.accept()

    def _sil(self):
        if QMessageBox.question(self, C("Ölçümü sil"), C("Bu robotun ölçümleri silinsin mi? Robot ölçümsüz haline döner.")) == QMessageBox.Yes:
            O.sil(self.robot)
            self.accept()

    def done(self, r):
        self.zam.stop()
        super().done(r)
