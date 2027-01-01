"""Robot kaydı penceresi: sürüş, gövde, kaldırma (tek kol/4 bar, DR4B, asansör) ve kıskaç.

CAD aç -> sistem tekerleri ve yönleri önerir -> 3B görüntüde tıklayıp düzelt -> kaldırma ve kıskacı oynatıp sınırlarını işaretle -> kaydet.
Fare: tıkla = parça seç, Ctrl + tıkla = ekle/çıkar, Shift + sürükle = kutuyla seç, sol sürükle = döndür, sağ sürükle = kaydır,
tekerlek = yakınlaştır.
"""
import json
import math
import os
import re
import shutil
import sys
import tempfile

import mujoco
import numpy as np
from PySide6.QtCore import QProcess, QProcessEnvironment, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QProgressBar, QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
                               QAbstractItemView, QCheckBox, QGridLayout, QHeaderView, QSlider, QTabWidget)

from uygulama import tema
from uygulama import dil
from uygulama.dil import C, agaci_cevir, hata
from uygulama.olcu import OlcuKutusu
from uygulama.saha import Cizici
from vexsim.kayit import hareket as H
from vexsim.kayit import kaydet as K
from vexsim.kayit import tanima
from vexsim.kayit import basit
from vexsim.robots import kayitli
from vexsim.yer import KOK, PAKET

GOVDE, OMNI, DUZ, CIKAN, SECILI = (.66, .70, .76, 1), (.15, .70, .30, 1), (.30, .55, .95, 1), (.75, .20, .20, .12), (1, .75, .1, 1)
ROL_RENK = dict(kol=(.35, .50, .95, 1), orta=(.45, .80, .85, 1), ust=(.60, .40, .95, 1), tasiyici=(.95, .60, .15, 1),
                cene_sag=(1, .90, .35, 1), cene_sol=(.95, .45, .65, 1))
YONLER = list(tanima.EKSENLER)
DUZEN = ("duzen.npz", "duzen.json")                       # robot klasöründe: okunmuş CAD + penceredeki seçimler (sonradan düzenlemek için; paylaşım dosyasına girmez)
ALANLAR = ("yukari on motor kartus adet md td cap sol_p sag_p imu ad kutle ktur kduz k_motor k_kart k_md k_td k_mm k_sol k_sag "
           "ctur t_y t_z c_tol c_uc c_true c_motor c_kart c_md c_td c_port").split()


def cadsiz(kimlik):
    """Ölçülerden kurulmuş robot mu (aynı adla CAD'den yeniden kaydedildiyse artık değil)."""
    return basit.olculeri(kimlik) is not None and not os.path.exists(os.path.join(kayitli.ROBOT_KLASORU, kimlik, DUZEN[0]))


def duzenlenebilir(kimlik):
    return cadsiz(kimlik) or all(os.path.exists(os.path.join(kayitli.ROBOT_KLASORU, kimlik, n)) for n in DUZEN)


class CadGorunum(QWidget):
    """Parçaların 3B görünümü; tıklanan parçayı bildirir."""
    secildi = Signal(int, bool)            # parça (-1: boşluk), Ctrl basılı mı
    kutuyla = Signal(list)                 # Shift + sürükle: kutunun içindeki parçalar

    def __init__(self):
        super().__init__()
        self.setMinimumSize(480, 380)
        self.setFocusPolicy(Qt.ClickFocus)
        self.cizici = self.m = self.d = self.img = None
        self.cam, self.opt, self.bas = mujoco.MjvCamera(), mujoco.MjvOption(), None
        self.kutu = self.nokta = None
        self.D = {}

    def yukle(self, cad):
        sp = mujoco.MjSpec()
        sp.visual.headlight.ambient[:] = .4
        sp.visual.headlight.diffuse[:] = .6
        kullan, kok, self.A, self.t = {}, sp.worldbody.add_body(name="kok"), {}, {}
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
            self.A[k], self.t[k] = A.copy(), cad.T[k][:3, 3] * 1e-3
            mujoco.mju_mat2Quat(q, A.flatten())
            kok.add_geom(name=f"p{k}", type=mujoco.mjtGeom.mjGEOM_MESH, meshname=f"b{b}", pos=cad.T[k][:3, 3] * 1e-3, quat=q,
                                  contype=0, conaffinity=0, rgba=GOVDE)
        for n in ("ok_govde", "ok_sol", "ok_sag"):                # robotun önünü gösteren kırmızı ok
            sp.worldbody.add_geom(name=n, type=mujoco.mjtGeom.mjGEOM_BOX, size=[.004, .05, .004], contype=0, conaffinity=0, rgba=(1, .2, .2, 1))
        sp.worldbody.add_geom(name="hayalet", type=mujoco.mjtGeom.mjGEOM_CYLINDER, size=[.02, .0825, 0], contype=0, conaffinity=0, rgba=(1, .85, .1, 0))
        m = sp.compile()
        m.geom_sameframe[:] = 0                 # yerler çalışırken değişiyor: "gövdeyle aynı yerde" kısayolu kapalı
        self.m, self.d = m, mujoco.MjData(m)
        mujoco.mj_forward(m, self.d)
        self.parca = {g: int(m.geom(g).name[1:]) for g in range(m.ngeom) if m.geom(g).name[0] == "p"}
        self.geom = {k: g for g, k in self.parca.items()}
        self.kose = np.concatenate([cad.koseler(k) for k in range(cad.n)]) * 1e-3
        if self.cizici is None:
            self.cizici = Cizici()
        self.cizici.model_ayarla(m, False)
        self.ilk = True

    def yonlendir(self, R, o):
        """Parçaları robot çerçevesine yerleştir (x sağ, y ileri, z yukarı); kırmızı ok robotun önünde."""
        self.R, self.o = R, o
        P = self.kose @ R.T - o
        lo, hi = P.min(0), P.max(0)
        x, y0, zz = (lo[0] + hi[0]) / 2, hi[1] + .03, lo[2] + .02
        c, s_ = np.cos(np.pi / 8), np.sin(np.pi / 8)
        for ad, pos, quat, boy in (("ok_govde", (x, y0 + .06, zz), (1, 0, 0, 0), .06), ("ok_sol", (x - .014, y0 + .105, zz), (c, 0, 0, -s_), .02),
                                   ("ok_sag", (x + .014, y0 + .105, zz), (c, 0, 0, s_), .02)):
            g = self.m.geom(ad).id
            self.m.geom_pos[g], self.m.geom_quat[g], self.m.geom_size[g] = pos, quat, (.004, boy, .004)
        self.sinir = (lo, hi)
        if self.ilk:
            self.ilk = False
            self.durus({})
            self.bak(230, -25)

    def bak(self, az, el):
        G = list(self.geom.values())                    # o anki duruş (kaldırma kalkmış olabilir) ekrana sığsın
        X, r = self.d.geom_xpos[G], self.m.geom_rbound[G][:, None]
        lo, hi = np.minimum(self.sinir[0], (X - r).min(0)), np.maximum(self.sinir[1], (X + r).max(0))
        lo, hi = np.maximum(lo, self.sinir[0] - [.1, .3, 0]), hi
        self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.cam.lookat[:], self.cam.distance = (lo + hi) / 2, float(np.linalg.norm(hi - lo)) * 1.35
        self.cam.azimuth, self.cam.elevation = az, el

    def durus(self, D, tutma=None):
        """D: {parça: 4x4 dönüşüm} (olmayan parça yerinde). tutma: (konum, 4x4) hayalet pin ya da None."""
        q, E = np.zeros(4), np.eye(4)
        self.D = D
        for k, g in self.geom.items():
            T = D.get(k, E)
            A, t = T[:3, :3] @ self.R @ self.A[k], T[:3, :3] @ (self.R @ self.t[k] - self.o) + T[:3, 3]
            mid = int(self.m.geom_dataid[g])                         # MuJoCo mesh'i kendi ağırlık merkezine taşır
            mujoco.mju_mat2Quat(q, A.flatten())
            self.m.geom_pos[g] = A @ self.m.mesh_pos[mid] + t
            mujoco.mju_mulQuat(self.m.geom_quat[g], q, self.m.mesh_quat[mid])
        g = self.m.geom("hayalet").id
        self.m.geom_rgba[g][3] = .75 if tutma is not None else 0
        if tutma is not None:
            p, T = tutma
            self.m.geom_pos[g] = T[:3, :3] @ p + T[:3, 3]
            mujoco.mju_mat2Quat(self.m.geom_quat[g], T[:3, :3].flatten())
        mujoco.mj_forward(self.m, self.d)

    def ekranda(self, P):
        """(N,3) noktaların pencere konumu (piksel); kamera arkasındakiler NaN."""
        az, el = math.radians(self.cam.azimuth), math.radians(self.cam.elevation)
        ileri = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        yuk = np.array([-math.sin(el) * math.cos(az), -math.sin(el) * math.sin(az), math.cos(el)])
        v = P - (np.array(self.cam.lookat) - self.cam.distance * ileri)
        z = v @ ileri
        t = math.tan(math.radians(self.m.vis.global_.fovy) / 2) * np.where(z > 0, z, np.nan)
        return np.c_[(v @ np.cross(ileri, yuk) / (t * self.width() / max(1, self.height())) + 1) * self.width() / 2, (1 - v @ yuk / t) * self.height() / 2]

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
        k = self.parca.get(int(g[0]), -1) if g[0] >= 0 else -1
        if k >= 0:                                      # tıklanan nokta, CAD koordinatında (parça oynatılmış olsa da CAD duruşuna çevrilir)
            T = self.D.get(k, np.eye(4))
            self.nokta = (k, self.R.T @ (T[:3, :3].T @ (p - T[:3, 3]) + self.o))
        return k

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), Qt.black)
        p.setPen(Qt.gray)
        if self.img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self.rect(), self.img)
        else:
            p.drawText(self.rect(), Qt.AlignCenter, C("CAD dosyası açın (STEP ya da STL)"))
        if self.kutu is not None:
            p.setPen(QColor(tema.BILGI))
            p.setBrush(QColor(156, 220, 254, 40))
            p.drawRect(self.kutu)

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
        if dugme == Qt.LeftButton and (self.kutu is not None or e.modifiers() & Qt.ShiftModifier):
            self.kutu = QRectF(ilk, e.position()).normalized()
            self.update()
            return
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
        if self.kutu is not None:
            k, self.kutu = self.kutu, None
            G = sorted(self.geom.items())
            X = self.ekranda(np.array([self.d.geom_xpos[g] for _, g in G]))
            self.kutuyla.emit([p for (p, _), (x, y) in zip(G, X) if k.left() <= x <= k.right() and k.top() <= y <= k.bottom()])
            self.update()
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
        self.setWindowTitle("Robot kaydı")
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        ek = (parent.screen() if parent else QApplication.primaryScreen()).availableGeometry()
        self.resize(min(1300, ek.width() - 40), min(800, ek.height() - 60))
        self.cad = self.sur = self.kimlik = self.duzenlenen = self.npz = None
        self.dosyalar, self.secim, self.tekerler, self.cikan, self.duz, self.otomatik_cap = [], set(), set(), set(), set(), True
        self.rol, self.mil, self.tam, self.otomatik_tutma = {}, {}, {}, True      # rol: {parça: hareketli rol}, mil: {P/E/A/U/C/sag/sol: parça}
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
        self.gor.kutuyla.connect(self.kutu_secildi)
        sol.addWidget(self.gor, 1)
        self.sec_yazi = QLabel(" ")
        self.sec_yazi.setStyleSheet(f"color:{tema.BILGI}")
        sol.addWidget(self.sec_yazi)
        self.b_parca = []
        h = QHBoxLayout()
        for t, az, el in (("Eğik", 230, -25), ("Yandan", 180, 0), ("Önden", 270, 0), ("Üstten", 90, -89)):
            b = QPushButton(t)
            b.clicked.connect(lambda _, az=az, el=el: (self.gor.bak(az, el), self.gor.ciz()))
            self.b_parca.append(b)
            h.addWidget(b)
        b = QPushButton("Aynı parçaları da seç")
        b.setToolTip("Seçili parçanın montajdaki bütün kopyalarını seçer")
        b.clicked.connect(self.kopyalari_sec)
        self.b_parca.append(b)
        h.addWidget(b)
        sol.addLayout(h)
        y = QLabel("Tıkla = seç, Ctrl + tıkla = ekle/çıkar, Shift + sürükle = kutuyla seç. Sol sürükle = döndür, sağ sürükle = kaydır. "
                   "Yeşil omni, mavi düz teker, gri gövde, soluk kırmızı dahil değil, sarı seçili, kırmızı ok robotun önü.")
        y.setWordWrap(True)
        self.sec_yazi.setWordWrap(True)
        sol.addWidget(y)

        sag = QVBoxLayout()
        ana.addLayout(sag, 2)
        self.sekme = QTabWidget()
        sag.addWidget(self.sekme, 1)
        g = QWidget()
        self.sekme.addTab(g, "1. Yön + teker")
        f = QFormLayout(g)
        self.yukari, self.on = QComboBox(), QComboBox()
        self.yukari.addItems(YONLER)
        self.yukari.setCurrentText("+Z")
        self.yukari.activated.connect(lambda: self.yon_degisti(True))
        self.on.activated.connect(lambda: self.yenile())
        f.addRow("Yukarı (CAD ekseni)", self.yukari)
        f.addRow("Robotun önü", self.on)
        self.tablo = QTableWidget(0, 4)
        self.tablo.setHorizontalHeaderLabels(["Yan", "Yer (sağ, ileri) inç", "Çap inç", "Tür"] if dil.BIRIM == "in" else ["Yan", "Yer (sağ, ileri) mm", "Çap mm", "Tür"])
        self.tablo.verticalHeader().hide()
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tablo.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.tablo.setMaximumHeight(210)
        f.addRow(self.tablo)
        self.cap = OlcuKutusu()
        self.cap.setRange(40, 140)
        self.cap.setDecimals(2)
        self.cap.setSuffix(" mm")
        self.cap.setToolTip("CAD'den ölçülür. Makaraları CAD'de eksik tekerlerde gerçek çapı yazın.")
        self.cap.valueChanged.connect(lambda: setattr(self, "otomatik_cap", False))
        f.addRow("Teker çapı", self.cap)
        f.addRow(self._rol_dugmeleri((("Omni teker", "omni", "Seçili parçaları omni teker yap"),
                                      ("Düz teker", "duz", "Seçili parçaları omni olmayan teker yap"),
                                      ("Gövde", "govde", "Seçili parçaları gövdeye kat"),
                                      ("Dahil değil", "cikan", "Montajda unutulmuş ya da robota ait olmayan parçalar"))))

        g = QWidget()
        self.sekme.addTab(g, "2. Sürüş")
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
        self._kaldirma_sekmesi()
        self._kiskac_sekmesi()

        g = QGroupBox("Robot")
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
        h = QHBoxLayout()
        self.b_kaydet = QPushButton("Kaydet ve sahada dene")
        self.b_kaydet.setDefault(True)
        self.b_kaydet.setProperty("ana", "1")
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
        self._tur_degisti()
        self._kiskac_tur_degisti()
        agaci_cevir(self)
        for s in (self.k_kay, self.c_kay):
            s.yaz()

    # ------------------------------------------------------------------ sekmeler
    def _rol_dugmeleri(self, liste):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        for i, (t, rol, ipucu) in enumerate(liste):
            b = QPushButton(t)
            b.setToolTip(ipucu)
            b.clicked.connect(lambda _, rol=rol: self.ata(rol))
            self.b_parca.append(b)
            g.addWidget(b, i // 3, i % 3)
        return w

    def _mil_satiri(self, ad, ipucu):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        y = QLabel("seçilmedi")
        b = QPushButton("Seçili parça")
        b.setToolTip(ipucu)
        b.clicked.connect(lambda: self.mil_sec(ad))
        n = QPushButton("Tıklanan nokta")
        n.setToolTip("Milin CAD'de parçası yoksa: deliğin kenarına tıklayın, sonra buna basın")
        n.clicked.connect(lambda: self.mil_sec(ad, True))
        self.b_parca += [b, n]
        h.addWidget(y, 1)
        h.addWidget(b)
        h.addWidget(n)
        self.mil_yazi[ad] = y
        return w

    def _motor_satiri(self):
        """(motor, kartuş) kutuları: 5.5W seçilince kartuş 200'de kilitlenir."""
        m, k = QComboBox(), QComboBox()
        m.addItems(["11W", "5.5W"])
        k.addItems(["100 rpm", "200 rpm", "600 rpm"])
        k.setCurrentIndex(1)

        def degisti():
            if m.currentText() == "5.5W":
                k.setCurrentIndex(1)
            k.setEnabled(m.currentText() == "11W")
        m.currentIndexChanged.connect(degisti)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(m)
        h.addWidget(k)
        return w, m, k

    def _dis_satiri(self, a, b):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        out = []
        for v in (a, b):
            s = QSpinBox()
            s.setRange(6, 120)
            s.setValue(v)
            s.setSuffix(" diş")
            h.addWidget(s)
            out.append(s)
        return w, *out

    def _oynat(self, lo, hi, isaret_adlari, birim):
        """Kaydırıcı + sınır işaretleme. -> (widget, kaydırıcı, yazı, [sınırlar])"""
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(0)
        y = QLabel()
        sinir = [None, None]
        g.addWidget(s, 0, 0, 1, 3)

        def yaz():
            b = birim()
            f = lambda v: "?" if v is None else f"{v:g} {b}"
            y.setText(f"{C('Şimdi')} {f(s.value())}   |   {C(isaret_adlari[0])}: {f(sinir[0])}   |   {C(isaret_adlari[1])}: {f(sinir[1])}")

        def isaretle(i):
            sinir[i] = s.value()
            yaz()
        for i in (0, 1):
            b = QPushButton(f"{isaret_adlari[i]} = burası")
            b.clicked.connect(lambda _, i=i: isaretle(i))
            self.b_parca.append(b)
            g.addWidget(b, 1, i)
        b = QPushButton("CAD duruşu")
        b.clicked.connect(lambda: s.setValue(0))
        self.b_parca.append(b)
        g.addWidget(b, 1, 2)
        g.addWidget(y, 2, 0, 1, 3)
        s.valueChanged.connect(lambda _: (yaz(), self.oynat()))
        s.yaz = yaz
        yaz()
        return w, s, sinir

    def _kaldirma_sekmesi(self):
        g = QWidget()
        self.sekme.addTab(g, "3. Kaldırma")
        self.kf = f = QFormLayout(g)
        self.mil_yazi = {}
        self.ktur = QComboBox()
        for a, t in H.TURLER.items():
            self.ktur.addItem(t, a)
        self.ktur.currentIndexChanged.connect(self._tur_degisti)
        f.addRow("Tür", self.ktur)
        self.kduz = QCheckBox("Kıskaç düz kalır (4 bar)")
        self.kduz.setChecked(True)
        self.kduz.toggled.connect(self._tur_degisti)
        f.addRow("", self.kduz)
        self.k_rol = {r: self._rol_dugmeleri(((H.ROLLER[r], r, f"Seçili parçaları '{H.ROLLER[r]}' yap"),)) for r in ("kol", "orta", "ust", "tasiyici")}
        w = QWidget()
        h = QGridLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        for i, b in enumerate(self.k_rol.values()):
            h.addWidget(b, i // 2, i % 2)
        h.addWidget(self._rol_dugmeleri((("Gövdeye geri al", "govde", "Seçili parçalar hareket etmesin"),)), 2, 0)
        self.b_oner = QPushButton("Kolları öner")
        self.b_oner.setToolTip("Seçtiğiniz miller arasında uzanan kolları bulur")
        self.b_oner.clicked.connect(self.kollari_oner)
        self.b_parca.append(self.b_oner)
        h.addWidget(self.b_oner, 2, 1)
        for k in "PAUCE":
            f.addRow(H.MILLER[k], self._mil_satiri(k, "Bu milin geçtiği parçayı seçin: mil, dişli ya da vida"))
        f.addRow("Parçalar", w)
        w, self.k_kay, self.k_sinir = self._oynat(-360, 360, ("En alçak", "En yüksek"), lambda: "mm" if self.ktur.currentData() == "asansor" else "°")
        self.k_oynat = w
        f.addRow("Oynat", w)
        self.k_motor_w, self.k_motor, self.k_kart = self._motor_satiri()
        f.addRow("Motor", self.k_motor_w)
        self.k_dis_w, self.k_md, self.k_td = self._dis_satiri(12, 60)
        f.addRow("Motor → kol dişlisi", self.k_dis_w)
        self.k_mm = OlcuKutusu()
        self.k_mm.setRange(5, 600)
        self.k_mm.setValue(100)
        self.k_mm.setSuffix(" mm")
        self.k_mm.setToolTip("Motor 1 tur dönünce kıskaç kaç mm yükseliyor (kademeler dahil)")
        f.addRow("Motor 1 turda yükselme", self.k_mm)
        self.k_sol, self.k_sag = QLineEdit("5"), QLineEdit("6")
        f.addRow("Sol motor portları", self.k_sol)
        f.addRow("Sağ motor portları", self.k_sag)

    def _kiskac_sekmesi(self):
        g = QWidget()
        self.sekme.addTab(g, "4. Kıskaç")
        self.cf = f = QFormLayout(g)
        self.ctur = QComboBox()
        for a, t in (("yok", "Kıskaç yok"), ("pnomatik", "Pnömatik"), ("motorlu", "Motorlu")):
            self.ctur.addItem(t, a)
        self.ctur.currentIndexChanged.connect(self._kiskac_tur_degisti)
        f.addRow("Tür", self.ctur)
        self.c_rol = self._rol_dugmeleri((("Sağ çene", "cene_sag", "Seçili parçaları sağ çene yap"), ("Sol çene", "cene_sol", "Seçili parçaları sol çene yap"),
                                          ("Gövdeye geri al", "govde", "Seçili parçalar hareket etmesin")))
        f.addRow("Parçalar", self.c_rol)
        f.addRow("Sağ çene mili", self._mil_satiri("sag", "Sağ çenenin etrafında döndüğü mil. Yalnız bir çene hareketliyse öbürünü seçmeyin."))
        f.addRow("Sol çene mili", self._mil_satiri("sol", "Sol çenenin etrafında döndüğü mil. Yalnız bir çene hareketliyse öbürünü seçmeyin."))
        w, self.c_kay, self.c_sinir = self._oynat(-120, 120, ("Kapalı", "Açık"), lambda: "°")
        self.c_oynat = w
        f.addRow("Oynat", w)
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        self.t_y, self.t_z = OlcuKutusu(), OlcuKutusu()
        for s, ad in ((self.t_y, "ileri "), (self.t_z, "yükseklik ")):
            s.setRange(-600, 1200)
            s.setDecimals(0)
            s.setPrefix(ad)
            s.setSuffix(" mm")
            s.valueChanged.connect(self._tutma_elle)
            h.addWidget(s)
        w.setToolTip("Pin'in tutulduğu yer (sarı hayalet pin'in ortası). Çenelerin ortası önerilir; gerekirse düzeltin.")
        f.addRow("Pin'in ortası", w)
        self.c_tut = w
        self.c_tol = OlcuKutusu()
        self.c_tol.setRange(1, 40)
        self.c_tol.setValue(14)
        self.c_tol.setDecimals(1)
        self.c_tol.setSuffix(" mm")
        self.c_tol.setToolTip("Kıskaç bu kadar kaçık olsa bile parçayı tutar / goal'e oturtur. Robotunuzda denediğiniz değeri yazın.")
        f.addRow("Tutma toleransı", self.c_tol)
        self.c_uc, self.c_true = QComboBox(), QComboBox()
        self.c_uc.addItems(list("ABCDEFGH"))
        self.c_true.addItems(["true = açık", "true = kapalı"])
        f.addRow("3 telli port", self.c_uc)
        f.addRow("Kodda set(true)", self.c_true)
        self.c_motor_w, self.c_motor, self.c_kart = self._motor_satiri()
        self.c_motor.setCurrentText("5.5W")
        f.addRow("Motor", self.c_motor_w)
        self.c_dis_w, self.c_md, self.c_td = self._dis_satiri(12, 36)
        f.addRow("Motor → çene dişlisi", self.c_dis_w)
        self.c_port = QSpinBox()
        self.c_port.setRange(1, 21)
        self.c_port.setValue(9)
        f.addRow("Motor portu", self.c_port)

    def _tur_degisti(self):
        t, f = self.ktur.currentData(), self.kf
        f.setRowVisible(self.kduz, t == "tek_kol")
        gerek = H.mil_listesi(t, self.kduz.isChecked())
        for k in "PAUCE":
            f.setRowVisible(self.mil_yazi[k].parentWidget(), k in gerek)
        for r, b in self.k_rol.items():
            b.setVisible(r in H.TUR_ROL[t])
        self.b_oner.setVisible(t in ("tek_kol", "dr4b"))
        f.setRowVisible(self.b_oner.parentWidget(), t != "yok")
        for w in (self.k_oynat, self.k_motor_w, self.k_sol, self.k_sag):
            f.setRowVisible(w, t != "yok")
        f.setRowVisible(self.k_dis_w, t in ("tek_kol", "dr4b"))
        f.setRowVisible(self.k_mm, t == "asansor")
        self.k_kay.setRange(*((-300, 1500) if t == "asansor" else (-180, 180)))
        self.k_sinir[:] = [None, None]                        # birim değişti: sınırlar yeniden işaretlensin
        self.k_kay.setValue(0)
        self.k_kay.yaz()
        self.yenile()

    def _kiskac_tur_degisti(self):
        t, f = self.ctur.currentData(), self.cf
        for w in (self.c_rol, self.mil_yazi["sag"].parentWidget(), self.mil_yazi["sol"].parentWidget(), self.c_oynat, self.c_tut, self.c_tol):
            f.setRowVisible(w, t != "yok")
        for w in (self.c_uc, self.c_true):
            f.setRowVisible(w, t == "pnomatik")
        for w in (self.c_motor_w, self.c_dis_w, self.c_port):
            f.setRowVisible(w, t == "motorlu")
        self.yenile()

    # ------------------------------------------------------------------ hareket tanımı
    def _cerceve(self):
        return tanima.cerceve(self.cad, self.yukari.currentText(), self.on.currentText(), sorted(self.tekerler))

    def _nokta(self, k):
        """Mil seçimi -> robot çerçevesinde nokta. k: parça numarası (merkezi) ya da (parça, CAD noktası)."""
        R, o = self.gor.R, self.gor.o
        return [float(x) for x in (R @ k[1] if isinstance(k, tuple) else R @ self.cad.merkez(k) * 1e-3) - o]

    def tanim(self):
        """Pencereden (kaldırma, kıskaç) tanımı; birimler rad ve m."""
        t = self.ktur.currentData()
        b = .001 if t == "asansor" else math.radians(1)
        c = lambda v, b: None if v is None else v * b
        kal = dict(tur=t, duz=t == "tek_kol" and self.kduz.isChecked(), miller={k: self._nokta(self.mil[k]) for k in H.mil_listesi(t, self.kduz.isChecked()) if k in self.mil},
                   aralik=[c(v, b) for v in self.k_sinir])
        if t != "yok":
            kal.update(motor=self.k_motor.currentText(), kartus=self.k_kart.currentText().split()[0], motor_dis=self.k_md.value(), mek_dis=self.k_td.value(),
                       mm_tur=self.k_mm.value())
        kis = None
        if self.ctur.currentData() != "yok":
            m = {y: self.mil.get(y) for y in ("sag", "sol")}
            kis = dict(tur=self.ctur.currentData(), miller={y: self._nokta(k) if k is not None else None for y, k in m.items()},
                       eksen={y: [float(x) for x in tanima.mil_ekseni(self.cad, k[0] if isinstance(k, tuple) else k, self.gor.R)] if k is not None else None for y, k in m.items()},
                       aralik=[c(v, math.radians(1)) for v in self.c_sinir], tutma=[self._tutma_x(), self.t_y.value() / 1000, self.t_z.value() / 1000],
                       tol_mm=self.c_tol.value(), acik_true=self.c_true.currentIndex() == 0, motor=self.c_motor.currentText(),
                       kartus=self.c_kart.currentText().split()[0], motor_dis=self.c_md.value(), mek_dis=self.c_td.value(),
                       port=self.c_uc.currentText() if self.ctur.currentData() == "pnomatik" else self.c_port.value())
        return kal, kis

    def _ceneler(self):
        """Çene parçalarının CAD duruşundaki sınırları (lo, hi) ya da None."""
        K_ = [self.cad.koseler(k) for k, r in self.rol.items() if r in ("cene_sag", "cene_sol")]
        if not K_:
            return None
        P = np.concatenate(K_) * 1e-3 @ self.gor.R.T - self.gor.o
        return P.min(0), P.max(0)

    def _tutma_x(self):
        s = self._ceneler()
        return float((s[0][0] + s[1][0]) / 2) if s else 0.0

    def _tutma_elle(self):
        self.otomatik_tutma = False
        self.oynat()

    def _tutma_oner(self):
        s = self._ceneler()
        if s and self.otomatik_tutma:
            for w, i in ((self.t_y, 1), (self.t_z, 2)):
                w.blockSignals(True)
                w.setValue((s[0][i] + s[1][i]) / 2 * 1000)
                w.blockSignals(False)

    def oynat(self):
        """Kaydırıcıların gösterdiği duruşu çiz."""
        if self.cad is None or not hasattr(self.gor, "R"):
            return
        kal, kis = self.tanim()
        t = kal["tur"]
        if set(H.mil_listesi(t, kal["duz"])) - set(kal["miller"]):
            kal = dict(tur="yok", miller={})                    # miller tamamlanmadan kaldırma oynatılamaz
        q = self.k_kay.value() * (.001 if t == "asansor" else math.radians(1))
        T = H.donusumler(kal, kis, q, math.radians(self.c_kay.value()))
        D = {}
        for (r, z), ps in K.gruplar(self.cad, self.tam, kal, self.gor.R, self.gor.o).items():
            if r in T:
                M = H.kol_donusumu(kal, T, r, z)
                D.update({k: M for k in ps})
        self.gor.durus(D, (np.array(kis["tutma"]), T["tasiyici"]) if kis and self._ceneler() else None)
        self.gor.ciz()

    def mil_sec(self, ad, nokta=False):
        if len(self.secim) != 1 or nokta and (self.gor.nokta is None or self.gor.nokta[0] not in self.secim):
            QMessageBox.information(self, C("Mil"), C("Önce milin geçtiği tek bir parçayı tıklayın (mil, dişli ya da vida)."))
            return
        self.mil[ad] = self.gor.nokta if nokta else next(iter(self.secim))
        self.secim = set()
        self.yenile()

    def kollari_oner(self):
        t = self.ktur.currentData()
        ciftler = (("P", "E", "kol"),) if t == "tek_kol" else (("P", "A", "kol"), ("U", "C", "ust"))
        n = 0
        for a, b, r in ciftler:
            if a not in self.mil or b not in self.mil:
                QMessageBox.information(self, C("Kolları öner"), (C("Önce iki milin hepsini seçin.") if t == "tek_kol" else C("Önce dört milin hepsini seçin."))
                                        + ("" if t == "dr4b" or self.kduz.isChecked() else " " + C("(Düz tek kolda kolu elle seçin.)")))
                return
            for k in tanima.kol_oner(self.cad, self.gor.R, self.gor.o, self._nokta(self.mil[a]), self._nokta(self.mil[b]),
                                     self.tekerler | self.cikan | {k for k, x in self.rol.items() if x != r}):
                self.rol[k] = r
                n += 1
        self.sec_yazi.setText(C("{n} kol parçası önerildi; renklerine bakıp yanlışları 'Gövdeye geri al' ile düzeltin.", n=n))
        self.yenile(yazi=False)

    def kutu_secildi(self, ps):
        self.secim |= set(ps)
        self.yenile()

    def kopyalari_sec(self):
        b = {self.cad.bicim[k] for k in self.secim}
        self.secim = {k for k in range(self.cad.n) if self.cad.bicim[k] in b}
        self.yenile()

    # ------------------------------------------------------------------ CAD okuma
    def dosya_sec(self):
        ds, _ = QFileDialog.getOpenFileNames(self, C("Robotun CAD dosyası"), "", "CAD (*.step *.stp *.stl);;" + C("Tüm dosyalar") + " (*)")
        if ds:
            self.oku(ds)

    def oku(self, dosyalar):
        uz = {os.path.splitext(d)[1].lower() for d in dosyalar}
        if len(dosyalar) > 1 and uz != {".stl"}:
            QMessageBox.warning(self, "CAD", C("Tek bir STEP dosyası ya da birden çok STL seçin."))
            return
        self.dosyalar = dosyalar
        self.npz = os.path.join(self.gecici, "cad.npz")
        self.hata_metni, self.cikti = "", ""
        self.sur = p = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONIOENCODING", "utf8")
        p.setProcessEnvironment(env)
        p.setWorkingDirectory(KOK if not PAKET else self.gecici)
        p.setProcessChannelMode(QProcess.MergedChannels)
        p.readyReadStandardOutput.connect(self._okunuyor)
        p.finished.connect(self._okundu)
        if PAKET:                                                        # kurulu programda okuyucu ayrı bir .exe (vexsim/kayit/cad.py)
            p.start(os.path.join(os.path.dirname(sys.executable), "synapse-cad.exe"), [self.npz, *dosyalar])
        else:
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
                self.ilerleme.setFormat(hata(m[2]) + "  %p%")
            elif s.startswith("HATA "):
                self.hata_metni = s[5:].strip()
            elif "MemoryError" in s or "bad_alloc" in s:
                self.hata_metni = C("Bellek yetmedi. Öbür programları kapatıp yeniden deneyin.")

    def durdur(self):
        if self.sur is not None:
            self.hata_metni = C("durduruldu")
            self.sur.kill()

    def _okundu(self, kod, _durum):
        self.ilerleme.hide()
        self.b_iptal.hide()
        self.b_ac.setEnabled(True)
        self.dosya.show()
        self.sur = None
        if kod != 0 or not os.path.exists(self.npz):
            self.dosya.setText(C("Okunamadı:") + " " + (hata(self.hata_metni) or C("beklenmeyen hata")))
            return
        try:
            self.cad_ayarla(tanima.Cad(self.npz))
        except Exception as e:
            self.dosya.setText(f"{C('Gösterilemedi:')} {hata(e)}")

    def cad_ayarla(self, cad):
        self.cad = cad
        self.gor.yukle(cad)
        o = tanima.oner(cad)
        self.tekerler, self.cikan, self.secim = set(o["tekerler"]), set(), set()
        self.rol, self.mil, self.otomatik_tutma = {}, {}, True
        self.k_sinir[:], self.c_sinir[:] = [None, None], [None, None]
        for s_ in (self.k_kay, self.c_kay):
            s_.setValue(0)
            s_.yaz()
        self.duz = {k for k in self.tekerler if tanima.TEKER_ADI.search(cad.ad[k]) and not re.search("omni", cad.ad[k], re.I)}
        self.yukari.setCurrentText(o["yukari"])
        self.otomatik_cap = True
        ad = ", ".join(os.path.basename(d) for d in self.dosyalar[:2]) + ("..." if len(self.dosyalar) > 2 else "")
        self.dosya.setText(C("{ad}: {n} parça. Öneri: {neden}. Yanlışsa parçaya tıklayıp düzeltin; ön yönü ve düz tekerleri kontrol edin.", ad=ad, n=cad.n, neden=hata(o["neden"])))
        for b in self.b_parca:
            b.setEnabled(True)
        self.b_kaydet.setEnabled(True)
        self.yon_degisti(False)

    # ------------------------------------------------------------------ kayıtlı robotu düzenleme
    def _durum(self):
        """Penceredeki tüm seçimler (JSON'a yazılabilir)."""
        a = {}
        for n in ALANLAR:
            w = getattr(self, n)
            a[n] = w.currentText() if isinstance(w, QComboBox) and w.currentData() is None else w.currentData() if isinstance(w, QComboBox) else \
                w.text() if isinstance(w, QLineEdit) else w.isChecked() if isinstance(w, QCheckBox) else w.value()
        return dict(surum=1, dosyalar=[os.path.basename(d) for d in self.dosyalar], alan=a, tekerler=sorted(self.tekerler), cikan=sorted(self.cikan), duz=sorted(self.duz),
                    rol=[[int(k), r] for k, r in self.rol.items()], mil={k: [int(v[0]), [float(x) for x in v[1]]] if isinstance(v, tuple) else int(v) for k, v in self.mil.items()},
                    k_sinir=list(self.k_sinir), c_sinir=list(self.c_sinir), otomatik_cap=self.otomatik_cap, otomatik_tutma=self.otomatik_tutma)

    def _duzen_yaz(self):
        d = os.path.join(kayitli.ROBOT_KLASORU, self.kimlik)
        if self.npz and os.path.exists(self.npz):
            if os.path.abspath(self.npz) != os.path.abspath(os.path.join(d, DUZEN[0])):
                shutil.copyfile(self.npz, os.path.join(d, DUZEN[0]))
            with open(os.path.join(d, DUZEN[1]), "w", encoding="utf8") as f:
                json.dump(self._durum(), f, ensure_ascii=False)

    def duzenle(self, kimlik):
        """Kayıtlı robotu, kaydedildiği andaki seçimlerle aç."""
        d = os.path.join(kayitli.ROBOT_KLASORU, kimlik)
        with open(os.path.join(d, DUZEN[1]), encoding="utf8") as f:
            v = json.load(f)
        self.npz, self.dosyalar = os.path.join(d, DUZEN[0]), v["dosyalar"]
        self.cad_ayarla(tanima.Cad(self.npz))
        self.tekerler, self.cikan, self.duz = set(v["tekerler"]), set(v["cikan"]), set(v["duz"])
        self.rol = {k: r for k, r in v["rol"]}
        self.mil = {k: (x[0], np.array(x[1])) if isinstance(x, list) else x for k, x in v["mil"].items()}
        for n in ALANLAR:                                         # sıra önemli: adet portları, tür sınırları sıfırlar
            w, x = getattr(self, n), v["alan"][n]
            if isinstance(w, QComboBox):
                w.setCurrentIndex(max(0, w.findText(x) if w.currentData() is None else w.findData(x)))
                if n == "yukari":
                    self.yon_degisti(False)
            elif isinstance(w, QLineEdit):
                w.setText(x)
            elif isinstance(w, QCheckBox):
                w.setChecked(x)
            else:
                w.setValue(x)
        self.k_sinir[:], self.c_sinir[:] = v["k_sinir"], v["c_sinir"]
        self.otomatik_cap, self.otomatik_tutma = v["otomatik_cap"], v["otomatik_tutma"]
        for s in (self.k_kay, self.c_kay):
            s.yaz()
        self.duzenlenen = kimlik
        self.setWindowTitle(C("Robotu düzenle"))
        self.dosya.setText(C("Kayıttaki seçimler yüklendi. Adı değiştirirsen yeni bir robot olarak kaydedilir."))
        self.yenile()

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
                QMessageBox.information(self, C("Teker"), C("'{ad}' yuvarlak bir disk değil; tekerin göbeği ya da dış parçası olan diski seçin.", ad=kotu[0]))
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
            if tur in H.ROLLER:
                self.rol[k] = tur
            elif tur == "govde" and (self.rol or self.tam.get(k) in H.ROLLER):
                self.rol[k] = "govde"                         # küçük parça komşusuna da katılmasın
            else:
                self.rol.pop(k, None)
        self.secim = set()
        self.yon_degisti(False)

    def yenile(self, yazi=True):
        c = self.cad
        if c is None:
            return
        if self.on.currentText():
            self.gor.yonlendir(*self._cerceve())
        kullan = set(H.TUR_ROL[self.ktur.currentData()]) | ({"cene_sag", "cene_sol"} if self.ctur.currentData() != "yok" else set())
        tam = tanima.yapistir(c, {**{k: "teker" for k in self.tekerler}, **{k: "cikan" for k in self.cikan},
                                  **{k: r for k, r in self.rol.items() if k not in self.tekerler | self.cikan}})
        self.tam = {k: (r if r in kullan or r in ("teker", "cikan") else "govde") for k, r in tam.items()}
        miller = {v[0] if isinstance(v, tuple) else v: k for k, v in self.mil.items()}
        renk = [SECILI if k in self.secim else CIKAN if k in self.cikan else DUZ if k in self.duz else OMNI if k in self.tekerler
                else ROL_RENK.get(self.tam[k], GOVDE) for k in range(c.n)]
        for ad, y in self.mil_yazi.items():
            v = self.mil.get(ad)
            y.setText(C("seçilmedi") if v is None else C("tıklanan nokta") if isinstance(v, tuple) else c.ad[v][:26])
        self._tutma_oner()
        self.oynat()
        self.gor.boya(renk)
        if yazi:
            self.sec_yazi.setText(f"{C('Seçili')} ({len(self.secim)}): " + ", ".join(c.ad[k] + (f" [{C(H.MILLER.get(miller[k], 'çene mili'))}]" if k in miller else "")
                                                                             for k in sorted(self.secim)[:4])[:200] if self.secim else " ")
        W = []
        if self.tekerler and self.on.currentText():
            t = sorted(self.tekerler)
            R, o = tanima.cerceve(c, self.yukari.currentText(), self.on.currentText(), t)
            W = sorted(K.teker_bilgisi(c, R, o, t, self.duz), key=lambda w: (w["yan"], -w["pos"][1]))
        self.tablo.setRowCount(len(W))
        for i, w in enumerate(W):
            for j, t in enumerate((C("Sol") if w["yan"] == "L" else C("Sağ"), ", ".join(f"{q / 25.4:+.2f}" if dil.BIRIM == "in" else f"{q:+.0f}" for q in (w["pos"][0] * 1000, w["pos"][1] * 1000)),
                                   f"{w['cap'] * 1000 / 25.4:.2f}" if dil.BIRIM == "in" else f"{w['cap'] * 1000:.1f}", "omni" if w["omni"] else C("düz"))):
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
        self.hiz.setText(C("teker {r} rpm, {h} m/s (yüksüz)", r=f"{rpm:.0f}", h=f"{rpm / 60 * 3.14159 * self.cap.value() / 1000:.2f}"))

    @staticmethod
    def _port(e, ad):
        try:
            return [int(x) for x in re.split(r"[,\s]+", e.text().strip()) if x]
        except ValueError:
            raise ValueError(C("{ad} portları sayı olmalı (örn. 1, 2)", ad=C(ad))) from None

    def surus(self):
        port = self._port
        return dict(motor=self.motor.currentText(), kartus=self.kartus.currentText().split()[0], adet=self.adet.value(),
                    motor_dis=self.md.value(), teker_dis=self.td.value(), sol_port=port(self.sol_p, "Sol"), sag_port=port(self.sag_p, "Sağ"),
                    imu_port=self.imu.value())

    def kaydet(self):
        kimlik = K.kimlik_yap(self.ad.text())
        if kimlik and kimlik != self.duzenlenen and kimlik in kayitli.liste():
            if QMessageBox.question(self, C("Robot var"), C("'{ad}' adlı robot zaten kayıtlı. Üzerine yazılsın mı?", ad=self.ad.text())) != QMessageBox.Yes:
                return
        try:
            kal, kis = self.tanim()
            if kal["tur"] != "yok":
                kal.update(sol_port=self._port(self.k_sol, "Kaldırma sol"), sag_port=self._port(self.k_sag, "Kaldırma sağ"))
            self.kimlik, uyari = K.kaydet(self.cad, self.ad.text(), self.yukari.currentText(), self.on.currentText(), sorted(self.tekerler),
                                          sorted(self.cikan), self.duz, self.surus(), self.kutle.value(),
                                          ", ".join(os.path.basename(d) for d in self.dosyalar),
                                          cap=None if self.otomatik_cap else self.cap.value() / 1000,
                                          rol=self.rol, kaldirma=kal, kiskac=kis)
        except ValueError as e:
            QMessageBox.warning(self, C("Kaydedilemedi"), "\n".join(hata(x) for x in str(e).split("\n")))
            return
        try:
            self._duzen_yaz()
        except OSError:
            pass                                                  # robot kaydedildi; yalnız sonradan düzenlenemez
        if uyari:
            QMessageBox.information(self, C("Kaydedildi"), C("Robot kaydedildi. Bilginize:") + "\n\n" + "\n".join(map(hata, uyari)))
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
