"""Robotun sensörleri: proje.json'daki "sensorler" bölümü. Yer, robotun üstten ve yandan görünüşünde gösterilir; sensörün o an ne okuduğu altta yazar."""
import math

import mujoco
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QDialog, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel, QListWidget, QMenu, QPushButton, QVBoxLayout, QWidget)

from uygulama import tema
from uygulama.dil import C, hata, sayi, uzunluk
from uygulama.olcu import OlcuKutusu
from uygulama.skills_ayar import _dugmeler
from vexsim.vexcode import sensorler as Z

AD = {"mesafe": "Mesafe sensörü", "renk": "Renk sensörü", "donus": "Dönüş sensörü", "cizgi": "Çizgi sensörü", "dugme": "Basma düğmesi"}
KAYNAK = (("iz", "Yerdeki ölçüm tekeri"), ("sol", "Sol tekerler"), ("sag", "Sağ tekerler"), ("kaldirma", "Kaldırma mili"))
RENK = {"red": "kırmızı", "orange": "turuncu", "yellow": "sarı", "green": "yeşil", "cyan": "camgöbeği", "blue": "mavi", "purple": "mor", "white": "beyaz", "black": "siyah"}
CPP = dict(mesafe="distance", renk="optical", donus="rotation", cizgi="line", dugme="limit")
PY = dict(mesafe="Distance", renk="Optical", donus="Rotation", cizgi="Line", dugme="Limit")


def noktalar(mac, i, adet=260_000):
    """Robotun görünen yüzeyinden noktalar ve yüzey yönleri, robot çerçevesinde (x sağ, y ileri, z yerden; mm)."""
    m, d, r = mac.model, mac.data, mac.robots[i]
    (x, y, _), yaw = r.pose()
    c, s = math.cos(yaw), math.sin(yaw)
    B = np.array([[s, -c, 0], [c, s, 0], [0, 0, 1.0]])
    U = []
    for g in range(m.ngeom):
        if mac.body_robot[m.geom_bodyid[g]] != i or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH or m.geom_rgba[g][3] < .1 or m.geom_group[g] > 2:
            continue
        k = m.geom_dataid[g]
        V = m.mesh_vert[m.mesh_vertadr[k]:m.mesh_vertadr[k] + m.mesh_vertnum[k]]
        F = m.mesh_face[m.mesh_faceadr[k]:m.mesh_faceadr[k] + m.mesh_facenum[k]]
        P = (V @ d.geom_xmat[g].reshape(3, 3).T + d.geom_xpos[g] - [x, y, 0]) @ B.T
        U.append(P[F])
    if not U:
        return np.zeros((0, 3)), np.zeros((0, 3))
    U = np.concatenate(U) * 1000
    n = np.cross(U[:, 1] - U[:, 0], U[:, 2] - U[:, 0])
    alan = np.linalg.norm(n, axis=1)
    rng = np.random.default_rng(1)
    sec = rng.choice(len(U), adet, p=alan / alan.sum())
    a, b = rng.random((2, adet))
    a, b = np.where(a + b > 1, 1 - a, a), np.where(a + b > 1, 1 - b, b)
    T = U[sec]
    return T[:, 0] + a[:, None] * (T[:, 1] - T[:, 0]) + b[:, None] * (T[:, 2] - T[:, 0]), (n / np.maximum(alan, 1e-9)[:, None])[sec]


class Gorunus(QWidget):
    """Robotun üstten (yan=False) ya da sağ yandan (yan=True) görünüşü; robotun önü sağda. Seçili sensör tıklanan ya da sürüklenen yere gider."""
    tasindi = Signal(float, float)          # üstten (x, y), yandan (y, z); mm
    secildi = Signal(int)

    def __init__(self, P, N, yan):
        super().__init__()
        self.P, self.N, self.yan, self.L, self.sec, self.img = P, N, yan, [], -1, None
        self.setMinimumSize(260, 260)
        self.setCursor(Qt.CrossCursor)

    def _olcek(self):
        u, v = (self.P[:, 1], self.P[:, 2] if self.yan else -self.P[:, 0]) if len(self.P) else (np.array([-200, 200.0]), np.array([-200, 200.0]))
        a, b, c, e = float(u.min()), float(u.max()), float(v.min()), float(v.max())
        k = min((self.width() - 60) / max(b - a, 1), (self.height() - 76) / max(e - c, 1))
        return k, self.width() / 2 - k * (a + b) / 2, (self.height() + 20) / 2 + k * (c + e) / 2

    def ekran(self, s):
        k, x0, y0 = self._olcek()
        return QPointF(x0 + k * s["y_mm"], y0 - k * (s["z_mm"] if self.yan else -s["x_mm"]))

    def _ciz(self):
        k, x0, y0 = self._olcek()
        w, h = self.width(), self.height()
        u = np.round(x0 + k * self.P[:, 1]).astype(int)
        v = np.round(y0 - k * (self.P[:, 2] if self.yan else -self.P[:, 0])).astype(int)
        der = self.P[:, 0] if self.yan else self.P[:, 2]
        ic = (u >= 0) & (u < w) & (v >= 0) & (v < h)
        sira = np.argsort(der[ic], kind="stable")
        t = .25 + .6 * np.abs(self.N[:, 0 if self.yan else 2])
        on, arka = (np.array(QColor(c).getRgb()[:3], float) for c in (tema.YAZI, tema.PANEL))
        I = np.tile(arka, (h, w, 1))
        u, v, t = u[ic][sira], v[ic][sira], t[ic][sira][:, None]
        renk = arka + (on - arka) * t
        for a, b in ((1, 1), (0, 1), (1, 0), (0, 0)):              # noktaların arası boş kalmasın
            I[np.minimum(v + a, h - 1), np.minimum(u + b, w - 1)] = renk
        self.img = QImage(I.astype(np.uint8).tobytes(), w, h, 3 * w, QImage.Format_RGB888).copy()

    def resizeEvent(self, e):
        self.img = None

    def paintEvent(self, _):
        if self.img is None:
            self._ciz()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.drawImage(0, 0, self.img)
        p.setPen(QPen(QColor(tema.KENAR), 1))
        p.drawRect(QRectF(.5, .5, self.width() - 1, self.height() - 1))
        p.setFont(tema.metin(13))
        p.setPen(QColor(tema.SOLUK))
        p.drawText(QPointF(12, 22), C("Yandan") if self.yan else C("Üstten"))
        on = C("ön")
        p.drawText(QPointF(self.width() - 14 - p.fontMetrics().horizontalAdvance(on), 22), on)
        if self.yan:
            k, x0, y0 = self._olcek()
            p.setPen(QPen(QColor(tema.KENAR), 1))
            p.drawLine(QPointF(14, y0), QPointF(self.width() - 14, y0))
        for i, s in sorted(enumerate(self.L), key=lambda t: t[0] == self.sec):
            q, secili = self.ekran(s), i == self.sec
            r = QColor(tema.OLCU if secili else tema.CIZIM)
            a, e = math.radians(s["yon"]), math.radians(s["egim"])
            u = QPointF(math.cos(a) * math.cos(e), -math.sin(e) if self.yan else math.sin(a) * math.cos(e))
            if s["tur"] == "donus" and s["kaynak"] != "iz":
                continue
            p.setPen(QPen(r, 1.6, Qt.SolidLine if s["tur"] != "donus" else Qt.DashLine))
            if abs(u.x()) + abs(u.y()) > .05:
                p.drawLine(q, q + u * (2000 if s["tur"] == "mesafe" else 34))
            p.setPen(QPen(QColor(tema.PANEL), 1.5))
            p.setBrush(r)
            p.drawRect(QRectF(q.x() - 6, q.y() - 6, 12, 12))
            p.setBrush(Qt.NoBrush)

    def _yer(self, e):
        k, x0, y0 = self._olcek()
        a, b = (e.position().x() - x0) / k, (y0 - e.position().y()) / k
        self.tasindi.emit(*((a, b) if self.yan else (-b, a)))

    def mousePressEvent(self, e):
        for i, s in enumerate(self.L):
            q = self.ekran(s) - e.position()
            if i != self.sec and math.hypot(q.x(), q.y()) < 9:
                self.secildi.emit(i)
                return
        self._yer(e)

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.LeftButton:
            self._yer(e)


class SensorDialog(QDialog):
    """veri: proje kaydındaki liste. mac: başlangıç duruşundaki maç (yerler ve o anki okuma için). dolu: kullanılan portlar."""

    def __init__(self, parent, veri, robot, mac, i, dil="cpp", dolu=()):
        super().__init__(parent)
        self.setWindowTitle(C("Sensörler") + f": {robot}")
        self.mac, self.i, self.dil, self.dolu = mac, i, dil, set(dolu)
        self.L = [{**Z.VARSAYILAN, **s} for s in (veri or [])]
        g = self.screen().availableGeometry()
        self.resize(min(1080, g.width() - 40), min(680, g.height() - 60))
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 16)
        h = QHBoxLayout()
        h.setSpacing(18)
        v.addLayout(h, 1)
        sol = QWidget()
        sol.setFixedWidth(330)
        sv = QVBoxLayout(sol)
        sv.setContentsMargins(0, 0, 0, 0)
        self.liste = QListWidget()
        self.liste.setMaximumHeight(170)
        self.liste.currentRowChanged.connect(self._secildi)
        sv.addWidget(self.liste)
        s = QHBoxLayout()
        b = QPushButton(C("Sensör ekle"))
        menu = QMenu(b)
        for t in Z.TURLER:
            menu.addAction(C(AD[t])).triggered.connect(lambda _=False, t=t: self.ekle(t))
        b.setMenu(menu)
        s.addWidget(b, 1)
        self.b_sil = QPushButton(C("Çıkar"))
        self.b_sil.clicked.connect(self.cikar)
        s.addWidget(self.b_sil)
        sv.addLayout(s)
        self.form = QWidget()
        f = self.f = QFormLayout(self.form)
        f.setContentsMargins(0, 10, 0, 0)
        f.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        self.port = QComboBox()
        self.port.currentIndexChanged.connect(lambda: self._yaz("port", self.port.currentData()))
        f.addRow(C("Port"), self.port)
        self.kaynak = QComboBox()
        for k, t in KAYNAK:
            self.kaynak.addItem(C(t), k)
        self.kaynak.currentIndexChanged.connect(lambda: self._yaz("kaynak", self.kaynak.currentData()))
        f.addRow(C("Ne ölçüyor"), self.kaynak)
        self.takili = QComboBox()
        for k, t in (("govde", "Gövdeye"), ("kiskac", "Kıskaca")):
            self.takili.addItem(C(t), k)
        self.takili.currentIndexChanged.connect(lambda: self._yaz("takili", self.takili.currentData()))
        f.addRow(C("Nereye takılı"), self.takili)
        self.s = {}
        for k, t, ek in (("x_mm", "Yeri: sağa", " mm"), ("y_mm", "Yeri: ileri", " mm"), ("z_mm", "Yerden yükseklik", " mm"), ("yon", "Baktığı yön", "°"),
                         ("egim", "Aşağı / yukarı eğim", "°"), ("cap_mm", "Teker çapı", " mm")):
            w = self.s[k] = OlcuKutusu() if ek == " mm" else QDoubleSpinBox()
            w.setRange(*Z.SINIR[k])
            w.setDecimals(2 if k == "cap_mm" else 0)
            w.setSingleStep(15 if k in ("yon", "egim") else 5)
            w.setSuffix(ek)
            w.valueChanged.connect(lambda x, k=k: self._yaz(k, x))
            f.addRow(C(t), w)
        sv.addWidget(self.form)
        self.okuma = QLabel()
        self.okuma.setWordWrap(True)
        self.okuma.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sv.addWidget(self.okuma)
        sv.addStretch()
        h.addWidget(sol)
        P, N = noktalar(mac, i)
        sag = QVBoxLayout()
        self.ust, self.yan = Gorunus(P, N, False), Gorunus(P, N, True)
        self.ust.tasindi.connect(lambda x, y: self._tasi(x_mm=x, y_mm=y))
        self.yan.tasindi.connect(lambda y, z: self._tasi(y_mm=y, z_mm=z))
        for w in (self.ust, self.yan):
            w.secildi.connect(self.liste.setCurrentRow)
        s = QHBoxLayout()
        s.addWidget(self.ust, 1)
        s.addWidget(self.yan, 1)
        sag.addLayout(s, 1)
        x = QLabel(C("Sensörü seçip robotta takılı olduğu yere tıkla ya da sürükle. Yön: 0 ileri, 90 sağ, 180 geri. Eğim: -90 aşağı, 90 yukarı. Sensör duvarı, goal'leri, parçaları, "
                     "toggle'ları ve öbür robotları görür; kendi robotunu görmez. 100 denemede VEX'in yazdığı ölçüm hatası da eklenir."))
        x.setWordWrap(True)
        x.setStyleSheet(f"color:{tema.SOLUK}; font-size:13px")
        sag.addWidget(x)
        h.addLayout(sag, 1)
        self.sorun = QLabel()
        self.sorun.setStyleSheet(f"color:{tema.HATA}")
        v.addWidget(self.sorun)
        _dugmeler(self, v)
        self._liste_yaz(0)

    # ------------------------------------------------------------------ liste
    def _ad(self, s):
        p = s["port"] if isinstance(s["port"], str) else f"PORT{s['port']}"
        return f"{C(AD[s['tur']])}, {p}"

    def _liste_yaz(self, sec):
        self.liste.blockSignals(True)
        self.liste.clear()
        for s in self.L:
            self.liste.addItem(self._ad(s))
        self.liste.setCurrentRow(min(sec, len(self.L) - 1))
        self.liste.blockSignals(False)
        self._secildi(self.liste.currentRow())

    def _bos_port(self, tur):
        kul = {s["port"] for s in self.L} | self.dolu
        return next(p for p in (list("ABCDEFGH") if tur in ("cizgi", "dugme") else list(range(21, 0, -1))) if p not in kul or p in ("H", 1))

    def ekle(self, tur):
        yer = dict(mesafe=dict(y_mm=120, z_mm=100), renk=dict(takili="kiskac", y_mm=120, z_mm=150), donus=dict(x_mm=0, y_mm=0, z_mm=35),
                   cizgi=dict(y_mm=60, z_mm=8, egim=-90), dugme=dict(y_mm=-150, z_mm=100, yon=180))[tur]
        self.L.append({**Z.VARSAYILAN, **yer, "tur": tur, "port": self._bos_port(tur)})
        self._liste_yaz(len(self.L) - 1)

    def cikar(self):
        i = self.liste.currentRow()
        if i >= 0:
            del self.L[i]
            self._liste_yaz(max(0, i - 1))

    def _secildi(self, i):
        self._sessiz = True
        var = 0 <= i < len(self.L)
        self.form.setVisible(var)
        self.b_sil.setEnabled(var)
        if var:
            s = self.L[i]
            self.port.clear()
            for p in list("ABCDEFGH") if s["tur"] in ("cizgi", "dugme") else list(range(1, 22)) + (list("ABCDEFGH") if s["tur"] == "donus" else []):
                self.port.addItem(p if isinstance(p, str) else f"PORT{p}", p)
            self.port.setCurrentIndex(self.port.findData(s["port"]))
            self.kaynak.setCurrentIndex(self.kaynak.findData(s["kaynak"]))
            self.takili.setCurrentIndex(self.takili.findData(s["takili"]))
            for k, w in self.s.items():
                w.setValue(s[k])
        self._sessiz = False
        self._goster()

    # ------------------------------------------------------------------ değişiklik
    def _yaz(self, k, x):
        i = self.liste.currentRow()
        if self._sessiz or i < 0 or x is None:
            return
        self.L[i][k] = x
        if k == "port":
            self.liste.item(i).setText(self._ad(self.L[i]))
        self._goster()

    def _tasi(self, **yer):
        if 0 <= self.liste.currentRow() < len(self.L):
            for k, x in yer.items():
                self.s[k].setValue(round(x))

    def _goster(self):
        i = self.liste.currentRow()
        s = self.L[i] if 0 <= i < len(self.L) else None
        if s:
            iz, don = s["tur"] == "donus" and s["kaynak"] == "iz", s["tur"] == "donus"
            for w, ac in ((self.kaynak, don), (self.takili, not don), (self.s["x_mm"], not don or iz), (self.s["y_mm"], not don or iz), (self.s["z_mm"], not don),
                          (self.s["yon"], not don or iz), (self.s["egim"], not don), (self.s["cap_mm"], iz)):
                self.f.setRowVisible(w, ac)
        for w in (self.ust, self.yan):
            w.L, w.sec = self.L, i
            w.update()
        x = self._sorun()
        self.sorun.setText(x)
        self.b_kaydet.setEnabled(not x)
        self.okuma.setText("" if x or not s else self._okuma(s))

    def _sorun(self):
        try:
            Z.oku(self.L)
        except ValueError as e:
            return hata(e)
        p = next((s["port"] for s in self.L if s["port"] in self.dolu), None)
        return "" if p is None else C("{p} portunda başka bir cihaz var.", p=p if isinstance(p, str) else f"PORT{p}")

    def _okuma(self, s):
        """Sensörün başlangıç yerindeki okuması ve koda yazılacak satır."""
        class Yer:
            match, robot, idx, hw = self.mac, self.mac.robots[self.i], self.i, dict(motors={})
        o = Z.Sensor(Yer, Z.oku([s])[0], 0)
        o.hata = 0.0
        t = s["tur"]
        if t == "mesafe":
            x = o.mesafe()
            y = uzunluk(x) if x else C("cisim yok")
        elif t in ("renk", "cizgi"):
            r = o.renk(Z.RENK_UZAK if t == "renk" else Z.CIZGI_UZAK)
            y = C("yakında cisim yok") if r is None else C(RENK[Z.renk_adi(r)]) if t == "renk" else f"%{r[2]:.0f}"
        else:
            y = (C("basılı") if o.basili() else C("basılı değil")) if t == "dugme" else "0°"
        p = s["port"]
        n = f"{PY[t] if self.dil != 'cpp' else CPP[t].capitalize()}1"
        tur = (CPP if self.dil == "cpp" else PY)[t]
        if t == "donus" and isinstance(p, str):
            tur = "encoder" if self.dil == "cpp" else "Encoder"
        if self.dil == "cpp":
            kod = f"{tur} {n} = {tur}({'Brain.ThreeWirePort.' + p if isinstance(p, str) else f'PORT{p}'});"
        else:
            kod = f"{n.lower()} = {tur}({'brain.three_wire_port.' + p.lower() if isinstance(p, str) else f'Ports.PORT{p}'})"
        return f"{C('Başlangıçta okuduğu:')} <b style='color:{tema.BASLIK}'>{y}</b><br><span style='color:{tema.SOLUK}'>{C('Koda yaz:')}</span> <span style='font-family:{tema.kod().family()}'>{kod}</span>"

    def deger(self):
        return [{k: s[k] for k in Z.VARSAYILAN if s[k] != Z.VARSAYILAN[k] or k in ("tur", "port")} for s in self.L] or None
