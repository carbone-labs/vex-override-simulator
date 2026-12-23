"""Robot kaydı penceresi (1. adım: sürüş + gövde).

CAD aç -> sistem tekerleri ve yönleri önerir -> 3B görüntüde tıklayıp düzelt -> form -> kaydet.
Fare: tıkla = parça seç, sol sürükle = döndür, sağ sürükle = kaydır, tekerlek = yakınlaştır.
"""
import os
import re
import sys
import tempfile

import mujoco
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, Qt, Signal
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
                               QAbstractItemView, QHeaderView)

from uygulama import tema
from uygulama.saha import Cizici
from vexsim.kayit import kaydet as K
from vexsim.kayit import tanima
from vexsim.robots import kayitli

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOVDE, OMNI, DUZ, CIKAN, SECILI = (.66, .70, .76, 1), (.15, .70, .30, 1), (.30, .55, .95, 1), (.75, .20, .20, .12), (1, .75, .1, 1)
YONLER = list(tanima.EKSENLER)


class CadGorunum(QWidget):
    """Parçaların 3B görünümü; tıklanan parçayı bildirir."""
    secildi = Signal(int, bool)            # parça (-1: boşluk), Ctrl basılı mı

    def __init__(self):
        super().__init__()
        self.setMinimumSize(480, 380)
        self.setFocusPolicy(Qt.ClickFocus)
        self.cizici = self.m = self.d = self.img = None
        self.cam, self.opt, self.bas = mujoco.MjvCamera(), mujoco.MjvOption(), None

    def yukle(self, cad):
        sp = mujoco.MjSpec()
        sp.visual.headlight.ambient[:] = .4
        sp.visual.headlight.diffuse[:] = .6
        kullan, kok = {}, sp.worldbody.add_body(name="kok")
        for b in sorted(set(int(x) for x in cad.bicim)):
            v, f = cad.v[b] * 1e-3, cad.f[b]
            if len(v) < 4 or not len(f):
                continue
            sp.add_mesh(name=f"b{b}", uservert=v.astype("f4").ravel(), userface=f.astype("i4").ravel(),
                        inertia=mujoco.mjtMeshInertia.mjMESH_INERTIA_SHELL)
            kullan[b] = True
        for k in range(cad.n):
            b = int(cad.bicim[k])
            if b not in kullan:
                continue
            q, A = np.zeros(4), cad.T[k][:3, :3]
            if np.linalg.det(A) < 0:
                A = -A
            mujoco.mju_mat2Quat(q, A.flatten())
            kok.add_geom(name=f"p{k}", type=mujoco.mjtGeom.mjGEOM_MESH, meshname=f"b{b}", pos=cad.T[k][:3, 3] * 1e-3, quat=q,
                                  contype=0, conaffinity=0, rgba=GOVDE)
        for n in ("ok_govde", "ok_sol", "ok_sag"):                # robotun önünü gösteren kırmızı ok
            sp.worldbody.add_geom(name=n, type=mujoco.mjtGeom.mjGEOM_BOX, size=[.004, .05, .004], contype=0, conaffinity=0, rgba=(1, .2, .2, 1))
        m = sp.compile()
        self.m, self.d = m, mujoco.MjData(m)
        mujoco.mj_forward(m, self.d)
        self.parca = {g: int(m.geom(g).name[1:]) for g in range(m.ngeom) if m.geom(g).name[0] == "p"}
        self.geom = {k: g for g, k in self.parca.items()}
        self.kose = np.concatenate([cad.koseler(k) for k in range(cad.n)]) * 1e-3
        if self.cizici is None:
            self.cizici = Cizici()
        self.cizici.model_ayarla(m, False)
        self.ilk = True

    def yonlendir(self, yukari, on):
        """Sahneyi robot çerçevesine döndür: yukarı = ekranda yukarı, ön = kırmızı ok."""
        z, y = (np.array(tanima.EKSENLER[e], float) for e in (yukari, on))
        R = np.stack([np.cross(y, z), y, z])
        q = np.zeros(4)
        mujoco.mju_mat2Quat(q, R.flatten())
        self.m.body_quat[self.m.body("kok").id] = q
        P = self.kose @ R.T
        lo, hi = P.min(0), P.max(0)
        x, y0, zz = (lo[0] + hi[0]) / 2, hi[1] + .03, lo[2] + .02
        c, s_ = np.cos(np.pi / 8), np.sin(np.pi / 8)
        for ad, pos, quat, boy in (("ok_govde", (x, y0 + .06, zz), (1, 0, 0, 0), .06), ("ok_sol", (x - .014, y0 + .105, zz), (c, 0, 0, -s_), .02),
                                   ("ok_sag", (x + .014, y0 + .105, zz), (c, 0, 0, s_), .02)):
            g = self.m.geom(ad).id
            self.m.geom_pos[g], self.m.geom_quat[g], self.m.geom_size[g] = pos, quat, (.004, boy, .004)
        mujoco.mj_forward(self.m, self.d)
        if self.ilk:
            self.ilk = False
            self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
            self.cam.lookat[:], self.cam.distance = (lo + hi) / 2, float(np.linalg.norm(hi - lo)) * 1.5
            self.cam.azimuth, self.cam.elevation = 230, -25

    def boya(self, renkler):
        for k, g in self.geom.items():
            self.m.geom_rgba[g] = renkler[k]
        self.ciz()

    def ciz(self):
        if self.m is None:
            return
        s = min(1.0, Cizici.MAXW / max(1, self.width()), Cizici.MAXH / max(1, self.height()))
        w, h = int(max(64, self.width()) * s), int(max(64, self.height()) * s)
        a = self.cizici.ciz(self.d, self.cam, self.opt, w, h, False)
        self.img = QImage(np.ascontiguousarray(a).data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.update()

    def sec(self, x, y):
        p, g, f, s = np.zeros(3), np.zeros(1, np.int32), np.zeros(1, np.int32), np.zeros(1, np.int32)
        self.cizici.gl.make_current()
        mujoco.mjv_select(self.m, self.d, self.opt, self.width() / max(1, self.height()), x / self.width(), 1 - y / self.height(),
                          self.cizici.scn, p, g, f, s)
        return self.parca.get(int(g[0]), -1) if g[0] >= 0 else -1

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.black)
        p.setPen(Qt.gray)
        if self.img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self.rect(), self.img)
        else:
            p.drawText(self.rect(), Qt.AlignCenter, "CAD dosyası açın (STEP ya da STL)")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.ciz()

    def mousePressEvent(self, e):
        self.bas = [e.position(), e.position(), e.button(), False]

    def mouseMoveEvent(self, e):
        if self.bas is None or self.m is None:
            return
        ilk, son, dugme, _ = self.bas
        if not self.bas[3] and (e.position() - ilk).manhattanLength() < 5:
            return
        dx, dy = e.position().x() - son.x(), e.position().y() - son.y()
        self.bas[1], self.bas[3] = e.position(), True
        t = mujoco.mjtMouse.mjMOUSE_ROTATE_V if dugme == Qt.LeftButton else mujoco.mjtMouse.mjMOUSE_MOVE_V
        if dugme == Qt.LeftButton:
            self.cam.azimuth -= dx * .4
            self.cam.elevation = max(-89., min(89., self.cam.elevation - dy * .4))
        else:
            mujoco.mjv_moveCamera(self.m, t, dx / self.height(), dy / self.height(), self.cizici.scn, self.cam)
        self.ciz()

    def mouseReleaseEvent(self, e):
        if self.bas and not self.bas[3] and self.m is not None and self.bas[2] == Qt.LeftButton:
            self.secildi.emit(self.sec(e.position().x(), e.position().y()), bool(e.modifiers() & Qt.ControlModifier))
        self.bas = None

    def wheelEvent(self, e):
        if self.m is not None:
            self.cam.distance = max(.05, min(10., self.cam.distance * .9 ** (e.angleDelta().y() / 120)))
            self.ciz()

    def kapat(self):
        if self.cizici is not None:
            self.cizici.kapat()
            self.cizici = None


class RobotKayitDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Robot kaydı: sürüş + gövde")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.resize(1250, 780)
        self.cad = self.sur = self.kimlik = None
        self.dosyalar, self.secim, self.tekerler, self.cikan, self.duz, self.otomatik_cap = [], set(), set(), set(), set(), True
        self.gecici = tempfile.mkdtemp(prefix="vexsim_cad_")
        ana = QHBoxLayout(self)
        sol = QVBoxLayout()
        ana.addLayout(sol, 3)
        h = QHBoxLayout()
        self.b_ac = QPushButton("CAD aç (STEP / STL)...")
        self.b_ac.clicked.connect(self.dosya_sec)
        h.addWidget(self.b_ac)
        self.ilerleme = QProgressBar()
        self.ilerleme.hide()
        h.addWidget(self.ilerleme, 1)
        self.b_iptal = QPushButton("Durdur")
        self.b_iptal.clicked.connect(self.durdur)
        self.b_iptal.hide()
        h.addWidget(self.b_iptal)
        self.dosya = QLabel("STEP önerilir. STL'de tekerler ayrı dosya olmalı (birden çok dosya seçilebilir, birim mm).")
        self.dosya.setWordWrap(True)
        h.addWidget(self.dosya, 1)
        sol.addLayout(h)
        self.gor = CadGorunum()
        self.gor.secildi.connect(self.tiklandi)
        sol.addWidget(self.gor, 1)
        self.sec_yazi = QLabel(" ")
        self.sec_yazi.setStyleSheet(f"color:{tema.BILGI}")
        sol.addWidget(self.sec_yazi)
        h = QHBoxLayout()
        self.b_parca = []
        for t, tur, ipucu in (("Omni teker", "omni", "Seçili parçaları omni teker yap"),
                              ("Düz teker", "duz", "Seçili parçaları omni olmayan (kayma yapmayan) teker yap"),
                              ("Gövde", "govde", "Seçili parçaları gövdeye kat"),
                              ("Robota dahil değil", "cikan", "Montajda unutulmuş ya da robota ait olmayan parçalar")):
            b = QPushButton(t)
            b.setToolTip(ipucu)
            b.clicked.connect(lambda _, tur=tur: self.ata(tur))
            b.setEnabled(False)
            self.b_parca.append(b)
            h.addWidget(b)
        sol.addLayout(h)
        y = QLabel("Yeşil = omni teker, mavi = düz teker, gri = gövde, soluk kırmızı = dahil değil, sarı = seçili, "
                   "kırmızı ok = robotun önü. Ctrl + tıkla: çoklu seçim.")
        y.setWordWrap(True)
        sol.addWidget(y)
        self.sec_yazi.setWordWrap(True)

        sag = QVBoxLayout()
        ana.addLayout(sag, 2)
        g = QGroupBox("1. Yön ve tekerler")
        f = QFormLayout(g)
        self.yukari, self.on = QComboBox(), QComboBox()
        self.yukari.addItems(YONLER)
        self.yukari.setCurrentText("+Z")
        self.yukari.activated.connect(lambda: self.yon_degisti(True))
        self.on.activated.connect(lambda: self.yenile())
        f.addRow("Yukarı (CAD ekseni)", self.yukari)
        f.addRow("Robotun önü", self.on)
        self.tablo = QTableWidget(0, 4)
        self.tablo.setHorizontalHeaderLabels(["Yan", "Yer (sağ, ileri) mm", "Çap mm", "Tür"])
        self.tablo.verticalHeader().hide()
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tablo.setMaximumHeight(210)
        f.addRow(self.tablo)
        self.cap = QDoubleSpinBox()
        self.cap.setRange(40, 140)
        self.cap.setDecimals(2)
        self.cap.setSuffix(" mm")
        self.cap.setToolTip("CAD'den ölçülür. Makaraları CAD'de eksik tekerlerde gerçek çapı yazın.")
        self.cap.valueChanged.connect(lambda: setattr(self, "otomatik_cap", False))
        f.addRow("Teker çapı", self.cap)
        sag.addWidget(g)

        g = QGroupBox("2. Sürüş")
        f = QFormLayout(g)
        self.motor, self.kartus = QComboBox(), QComboBox()
        self.motor.addItems(["11W", "5.5W"])
        self.kartus.addItems(["100 rpm (kırmızı)", "200 rpm (yeşil)", "600 rpm (mavi)"])
        self.kartus.setCurrentIndex(1)
        self.motor.currentIndexChanged.connect(self._motor_degisti)
        f.addRow("Motor", self.motor)
        f.addRow("Kartuş", self.kartus)
        self.adet = QSpinBox()
        self.adet.setRange(1, 4)
        self.adet.setValue(2)
        self.adet.valueChanged.connect(self._portlari_oner)
        f.addRow("Yan başına motor", self.adet)
        h = QHBoxLayout()
        self.md, self.td = QSpinBox(), QSpinBox()
        for s in (self.md, self.td):
            s.setRange(6, 120)
            s.setValue(36)
            s.setSuffix(" diş")
            s.valueChanged.connect(self._hiz_yaz)
            h.addWidget(s)
        f.addRow("Motor dişlisi → teker dişlisi", h)
        self.hiz = QLabel()
        self.hiz.setStyleSheet(f"color:{tema.SOLUK}")
        f.addRow("Tam hız", self.hiz)
        self.kartus.currentIndexChanged.connect(self._hiz_yaz)
        self.cap.valueChanged.connect(self._hiz_yaz)
        self.sol_p, self.sag_p, self.imu = QLineEdit(), QLineEdit(), QSpinBox()
        self.imu.setRange(0, 21)
        self.imu.setValue(10)
        self.imu.setSpecialValueText("yok")
        f.addRow("Sol motor portları", self.sol_p)
        f.addRow("Sağ motor portları", self.sag_p)
        f.addRow("Inertial portu", self.imu)
        sag.addWidget(g)

        g = QGroupBox("3. Robot")
        f = QFormLayout(g)
        self.ad = QLineEdit()
        self.ad.setPlaceholderText("örn. 1234A Şampiyon")
        f.addRow("Robot adı", self.ad)
        self.kutle = QDoubleSpinBox()
        self.kutle.setRange(0, 15)
        self.kutle.setDecimals(2)
        self.kutle.setSuffix(" kg")
        self.kutle.setSpecialValueText("tartıp yazın")
        self.kutle.setToolTip("Bataryayla birlikte tartılan toplam kütle")
        f.addRow("Kütle", self.kutle)
        sag.addWidget(g)
        sag.addStretch()
        h = QHBoxLayout()
        self.b_kaydet = QPushButton("Kaydet ve sahada dene")
        self.b_kaydet.setDefault(True)
        self.b_kaydet.setEnabled(False)
        self.b_kaydet.clicked.connect(self.kaydet)
        b = QPushButton("Vazgeç")
        b.clicked.connect(self.reject)
        h.addWidget(b)
        h.addWidget(self.b_kaydet)
        sag.addLayout(h)
        for w in (self.b_ac, b, *self.b_parca):
            w.setAutoDefault(False)
        self._portlari_oner()
        self._hiz_yaz()

    # ------------------------------------------------------------------ CAD okuma
    def dosya_sec(self):
        ds, _ = QFileDialog.getOpenFileNames(self, "Robotun CAD dosyası", "", "CAD (*.step *.stp *.stl);;Tüm dosyalar (*)")
        if ds:
            self.oku(ds)

    def oku(self, dosyalar):
        uz = {os.path.splitext(d)[1].lower() for d in dosyalar}
        if len(dosyalar) > 1 and uz != {".stl"}:
            QMessageBox.warning(self, "CAD", "Tek bir STEP dosyası ya da birden çok STL seçin.")
            return
        self.dosyalar = dosyalar
        self.npz = os.path.join(self.gecici, "cad.npz")
        self.hata_metni, self.cikti = "", ""
        self.sur = p = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf8")
        p.setProcessEnvironment(env)
        p.setWorkingDirectory(KOK)
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.readyReadStandardOutput.connect(self._okunuyor)
        p.finished.connect(self._okundu)
        exe = os.path.join(os.path.dirname(sys.executable), "python.exe")
        p.start(exe if os.path.exists(exe) else sys.executable, ["-m", "vexsim.kayit.cad", self.npz, *dosyalar])
        self.b_ac.setEnabled(False)
        self.dosya.hide()
        self.ilerleme.setValue(0)
        self.ilerleme.show()
        self.b_iptal.show()

    def _okunuyor(self):
        self.cikti += bytes(self.sur.readAllStandardOutput()).decode("utf8", "replace")
        *satirlar, self.cikti = self.cikti.split("\n")
        for s in satirlar:
            if m := re.match(r"ILERLEME (\d+) (.*)", s.strip()):
                self.ilerleme.setValue(int(m[1]))
                self.ilerleme.setFormat(m[2] + "  %p%")
            elif s.startswith("HATA "):
                self.hata_metni = s[5:].strip()
            elif "MemoryError" in s or "bad_alloc" in s:
                self.hata_metni = "Bellek yetmedi. Öbür programları kapatıp yeniden deneyin."

    def durdur(self):
        if self.sur is not None:
            self.hata_metni = "durduruldu"
            self.sur.kill()

    def _okundu(self, kod, _durum):
        self.ilerleme.hide()
        self.b_iptal.hide()
        self.b_ac.setEnabled(True)
        self.dosya.show()
        self.sur = None
        if kod != 0 or not os.path.exists(self.npz):
            self.dosya.setText("Okunamadı: " + (self.hata_metni or "beklenmeyen hata"))
            return
        try:
            self.cad_ayarla(tanima.Cad(self.npz))
        except Exception as e:
            self.dosya.setText(f"Gösterilemedi: {e}")

    def cad_ayarla(self, cad):
        self.cad = cad
        self.gor.yukle(cad)
        o = tanima.oner(cad)
        self.tekerler, self.cikan, self.secim = set(o["tekerler"]), set(), set()
        self.duz = {k for k in self.tekerler if tanima.TEKER_ADI.search(cad.ad[k]) and not re.search("omni", cad.ad[k], re.I)}
        self.yukari.setCurrentText(o["yukari"])
        self.otomatik_cap = True
        ad = ", ".join(os.path.basename(d) for d in self.dosyalar[:2]) + ("..." if len(self.dosyalar) > 2 else "")
        self.dosya.setText(f"{ad}: {cad.n} parça. Öneri: {o['neden']}. Yanlışsa parçaya tıklayıp düzeltin; ön yönü ve düz tekerleri kontrol edin.")
        for b in self.b_parca:
            b.setEnabled(True)
        self.b_kaydet.setEnabled(True)
        self.yon_degisti(False)

    # ------------------------------------------------------------------ parça ve yön
    def yon_degisti(self, _):
        eski = self.on.currentText()
        sec = tanima.on_secenekleri(self.yukari.currentText(), self.cad, sorted(self.tekerler)) if self.cad else YONLER
        self.on.clear()
        self.on.addItems(sec)
        if eski in sec:
            self.on.setCurrentText(eski)
        self.yenile()

    def tiklandi(self, k, coklu):
        if k < 0:
            self.secim = set()
        elif coklu:
            self.secim ^= {k}
        else:
            self.secim = {k}
        self.yenile()

    def ata(self, tur):
        if tur in ("omni", "duz"):
            kotu = [self.cad.ad[k] for k in self.secim if self.cad.disk(k) is None]
            if kotu:
                QMessageBox.information(self, "Teker", f"'{kotu[0]}' yuvarlak bir disk değil; tekerin göbeği ya da dış parçası olan diski seçin.")
                return
        for k in self.secim:
            for s in (self.tekerler, self.cikan, self.duz):
                s.discard(k)
            if tur in ("omni", "duz"):
                self.tekerler.add(k)
            if tur == "duz":
                self.duz.add(k)
            if tur == "cikan":
                self.cikan.add(k)
        self.secim = set()
        self.yon_degisti(False)

    def yenile(self):
        c = self.cad
        if c is None:
            return
        renk = [SECILI if k in self.secim else CIKAN if k in self.cikan else DUZ if k in self.duz else OMNI if k in self.tekerler else GOVDE
                for k in range(c.n)]
        if self.on.currentText():
            self.gor.yonlendir(self.yukari.currentText(), self.on.currentText())
        self.gor.boya(renk)
        self.sec_yazi.setText("Seçili: " + ", ".join(c.ad[k] for k in sorted(self.secim))[:160] if self.secim else " ")
        W = []
        if self.tekerler and self.on.currentText():
            t = sorted(self.tekerler)
            R, o = tanima.cerceve(c, self.yukari.currentText(), self.on.currentText(), t)
            W = sorted(K.teker_bilgisi(c, R, o, t, self.duz), key=lambda w: (w["yan"], -w["pos"][1]))
        self.tablo.setRowCount(len(W))
        for i, w in enumerate(W):
            for j, t in enumerate(("Sol" if w["yan"] == "L" else "Sağ", f"{w['pos'][0] * 1000:+.0f}, {w['pos'][1] * 1000:+.0f}",
                                   f"{w['cap'] * 1000:.1f}", "omni" if w["omni"] else "düz")):
                self.tablo.setItem(i, j, QTableWidgetItem(t))
        if W and self.otomatik_cap:
            self.cap.setValue(max(w["cap"] for w in W) * 1000)
            self.otomatik_cap = True

    # ------------------------------------------------------------------ form
    def _motor_degisti(self):
        if self.motor.currentText() == "5.5W":
            self.kartus.setCurrentIndex(1)
        self.kartus.setEnabled(self.motor.currentText() == "11W")

    def _portlari_oner(self):
        n = self.adet.value()
        self.sol_p.setText(", ".join(str(i) for i in range(1, n + 1)))
        self.sag_p.setText(", ".join(str(i) for i in range(n + 1, 2 * n + 1)))

    def _hiz_yaz(self):
        rpm = int(self.kartus.currentText().split()[0]) * self.md.value() / self.td.value()
        self.hiz.setText(f"teker {rpm:.0f} rpm, {rpm / 60 * 3.14159 * self.cap.value() / 1000:.2f} m/s (yüksüz)")

    def surus(self):
        def port(e, ad):
            try:
                return [int(x) for x in re.split(r"[,\s]+", e.text().strip()) if x]
            except ValueError:
                raise ValueError(f"{ad} portları sayı olmalı (örn. 1, 2)") from None
        return dict(motor=self.motor.currentText(), kartus=self.kartus.currentText().split()[0], adet=self.adet.value(),
                    motor_dis=self.md.value(), teker_dis=self.td.value(), sol_port=port(self.sol_p, "Sol"), sag_port=port(self.sag_p, "Sağ"),
                    imu_port=self.imu.value())

    def kaydet(self):
        kimlik = K.kimlik_yap(self.ad.text())
        if kimlik and kimlik in kayitli.liste():
            if QMessageBox.question(self, "Robot var", f"'{self.ad.text()}' adlı robot zaten kayıtlı. Üzerine yazılsın mı?") != QMessageBox.Yes:
                return
        try:
            self.kimlik, uyari = K.kaydet(self.cad, self.ad.text(), self.yukari.currentText(), self.on.currentText(), sorted(self.tekerler),
                                          sorted(self.cikan), self.duz, self.surus(), self.kutle.value(),
                                          ", ".join(os.path.basename(d) for d in self.dosyalar),
                                          cap=None if self.otomatik_cap else self.cap.value() / 1000)
        except ValueError as e:
            QMessageBox.warning(self, "Kaydedilemedi", str(e))
            return
        if uyari:
            QMessageBox.information(self, "Kaydedildi", "Robot kaydedildi. Bilginize:\n\n" + "\n".join(uyari))
        self.accept()

    def done(self, r):
        if self.sur is not None:
            self.sur.finished.disconnect()
            self.sur.kill()
            self.sur.waitForFinished(2000)
            self.sur = None
        self.gor.kapat()
        for n in ("cad.npz",):
            try:
                os.remove(os.path.join(self.gecici, n))
            except OSError:
                pass
        try:
            os.rmdir(self.gecici)
        except OSError:
            pass
        super().done(r)
