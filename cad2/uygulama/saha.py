"""Gömülü 3B saha görünümü: MuJoCo ekransız çizim -> Qt resmi.

Fare: sol sürükle = döndür, sağ sürükle = kaydır, tekerlek = yakınlaştır.
Yerleşim modunda: robotu sol tuşla sürükle = taşı; robotun üstünde tekerlek = döndür (5°, Shift ile 1°).
"""
import math

import mujoco
import numpy as np
from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPainter, QColor, QFont
from PySide6.QtWidgets import QWidget

from uygulama.isci import KAMERA


class Cizici:
    """Tek GL bağlamı + MjrContext; boyut değişince yeniden kurulmaz (yalnız çizim dikdörtgeni değişir).
    Model değişince yalnız MjrContext yenilenir."""
    MAXW, MAXH = 1100, 800

    def __init__(self):
        from mujoco import gl_context
        self.gl = gl_context.GLContext(self.MAXW, self.MAXH)
        self.gl.make_current()
        self.model = self.con = self.scn = None

    def model_ayarla(self, model, golge):
        self.gl.make_current()
        if self.con is not None:
            self.con.free()
        g = model.vis.global_
        g.offwidth, g.offheight = max(g.offwidth, self.MAXW), max(g.offheight, self.MAXH)
        model.vis.quality.offsamples = 4 if golge else 2
        self.model = model
        self.scn = mujoco.MjvScene(model, maxgeom=10000)
        self.con = mujoco.MjrContext(model, mujoco.mjtFontScale.mjFONTSCALE_150)
        mujoco.mjr_setBuffer(mujoco.mjtFramebuffer.mjFB_OFFSCREEN, self.con)

    def ciz(self, data, cam, opt, w, h, golge):
        self.gl.make_current()
        mujoco.mjv_updateScene(self.model, data, opt, None, cam, mujoco.mjtCatBit.mjCAT_ALL, self.scn)
        self.scn.flags[mujoco.mjtRndFlag.mjRND_SHADOW] = self.scn.flags[mujoco.mjtRndFlag.mjRND_REFLECTION] = int(golge)
        rect = mujoco.MjrRect(0, 0, w, h)
        mujoco.mjr_render(rect, self.scn, self.con)
        out = np.empty((h, w, 3), np.uint8)
        mujoco.mjr_readPixels(out, None, rect, self.con)
        return np.flipud(out)

    def kapat(self):
        if self.con is not None:
            self.gl.make_current()
            self.con.free()
            self.con = None
        if self.gl is not None:
            self.gl.free()
            self.gl = None


class SahaView(QWidget):
    robot_tasindi = Signal(int, float, float, float)     # robot, x, y, yaw (rad)
    tasima_bitti = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 240)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setMouseTracking(True)
        self.mac = None
        self.ren = None
        self.ren_size = None
        self.img = None
        self.cam = mujoco.MjvCamera()
        self.opt = mujoco.MjvOption()
        self.kamera_sifirla()
        self.yerlesim = False
        self.golge = False            # gölge + yansıma: tümleşik GPU'da kareyi ~4 kat yavaşlatır
        self.drag = None              # ("orbit"|"pan"|"robot", ...)
        self.ust_yazi = ""
        self.uyarilar = []
        self.etiketler = None         # fonksiyon -> [(dünya konumu, yazı, renk)]; robotların üstündeki adlar

    # ------------------------------------------------------------ kurulum
    def kamera_sifirla(self):
        self.cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        self.cam.lookat[:] = KAMERA["lookat"]
        self.cam.distance, self.cam.azimuth, self.cam.elevation = KAMERA["distance"], KAMERA["azimuth"], KAMERA["elevation"]
        self.update()

    def mac_ayarla(self, mac):
        self.mac = mac
        self._yeni_renderer()

    def _hedef_boyut(self):
        w, h = max(64, self.width()), max(64, self.height())
        s = min(1.0, Cizici.MAXW / w, Cizici.MAXH / h)            # büyük pencerede daha küçük çiz, ölçekle
        return int(w * s), int(h * s)

    def _yeni_renderer(self, zorla=True):
        """Model ya da gölge ayarı değişince: aynı GL bağlamında yeni MjrContext."""
        if self.mac is None:
            return
        if self.ren is None:
            self.ren = Cizici()
        self.ren.model_ayarla(self.mac.model, self.golge)
        self.ciz()

    def kapat(self):
        if self.ren is not None:
            self.ren.kapat()
            self.ren = None

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.ciz()

    # ------------------------------------------------------------ çizim
    def ciz(self):
        if self.ren is None or self.mac is None:
            return
        w, h = self._hedef_boyut()
        a = self.ren.ciz(self.mac.data, self.cam, self.opt, w, h, self.golge)
        self.img = QImage(np.ascontiguousarray(a).data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#111"))
        if self.img is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawImage(self.rect(), self.img)
        p.setFont(QFont("Consolas", 11, QFont.Bold))
        if self.ust_yazi:
            p.fillRect(0, 0, self.width(), 26, QColor(0, 0, 0, 170))
            p.setPen(QColor("white"))
            p.drawText(8, 18, self.ust_yazi)
        for konum, yazi, renk in (self.etiketler() if self.etiketler and self.img is not None else ()):
            q = self._ekran(konum)
            if q is None:
                continue
            en = p.fontMetrics().horizontalAdvance(yazi)
            p.fillRect(int(q[0] - en / 2 - 5), int(q[1] - 15), en + 10, 20, QColor(0, 0, 0, 170))
            p.setPen(QColor(renk))
            p.drawText(int(q[0] - en / 2), int(q[1]), yazi)
        y = 46
        if self.yerlesim:
            t = "YERLEŞİM: robotu sürükle = taşı, robotun üstünde tekerlek = döndür (Shift: 1°)"
            p.fillRect(4, y - 15, p.fontMetrics().horizontalAdvance(t) + 10, 20, QColor(0, 0, 0, 170))
            p.setPen(QColor("#ffe066"))
            p.drawText(8, y, t)
            y += 22
        for t in self.uyarilar:
            p.fillRect(4, y - 15, p.fontMetrics().horizontalAdvance("⚠ " + t) + 10, 20, QColor(120, 0, 0, 200))
            p.setPen(QColor("white"))
            p.drawText(8, y, "⚠ " + t)
            y += 22

    # ------------------------------------------------------------ geometri
    def _isin(self, px, py):
        """Ekran noktasından çıkan ışın: (başlangıç, yön)."""
        c = self.cam
        az, el = math.radians(c.azimuth), math.radians(c.elevation)
        fwd = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        up = np.array([-math.sin(el) * math.cos(az), -math.sin(el) * math.sin(az), math.cos(el)])
        right = np.cross(fwd, up)
        pos = np.array(c.lookat) - c.distance * fwd
        fovy = math.radians(self.mac.model.vis.global_.fovy)
        t = math.tan(fovy / 2)
        asp = self.width() / max(1, self.height())
        x = (2 * px / self.width() - 1) * t * asp
        y = (1 - 2 * py / self.height()) * t
        d = fwd + x * right + y * up
        return pos, d / np.linalg.norm(d)

    def _ekran(self, P):
        """Dünya noktasının ekrandaki yeri (_isin'in tersi); kameranın arkasındaysa None."""
        c = self.cam
        az, el = math.radians(c.azimuth), math.radians(c.elevation)
        fwd = np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
        up = np.array([-math.sin(el) * math.cos(az), -math.sin(el) * math.sin(az), math.cos(el)])
        d = np.asarray(P, float) - (np.array(c.lookat) - c.distance * fwd)
        z = float(d @ fwd)
        if z < .05:
            return None
        t = math.tan(math.radians(self.mac.model.vis.global_.fovy) / 2) * z
        return (float(d @ np.cross(fwd, up)) / (t * self.width() / max(1, self.height())) + 1) * self.width() / 2, (1 - float(d @ up) / t) * self.height() / 2

    def _zemin(self, px, py):
        pos, d = self._isin(px, py)
        if abs(d[2]) < 1e-6:
            return None
        s = -pos[2] / d[2]
        return None if s < 0 else pos + s * d

    def _robot_sec(self, px, py):
        """Tıklanan robotun sırası (yoksa None): önce MuJoCo seçimi, olmazsa zemindeki en yakın robot."""
        if self.ren is None:
            return None
        sel, gid, fid, sid = np.zeros(3), np.zeros(1, np.int32), np.zeros(1, np.int32), np.zeros(1, np.int32)
        try:
            b = mujoco.mjv_select(self.mac.model, self.mac.data, self.opt, self.width() / max(1, self.height()),
                                  px / self.width(), 1 - py / self.height(), self.ren.scn, sel, gid, fid, sid)
            if b >= 0 and self.mac.body_robot[b] >= 0:
                return int(self.mac.body_robot[b])
        except Exception:
            pass
        z = self._zemin(px, py)
        if z is None:
            return None
        best, bd = None, 0.25
        for i, r in enumerate(self.mac.robots):
            pos, _ = r.pose()
            dd = math.hypot(pos[0] - z[0], pos[1] - z[1])
            if dd < bd:
                best, bd = i, dd
        return best

    # ------------------------------------------------------------ fare
    def mousePressEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self.yerlesim and e.button() == Qt.LeftButton and self.mac is not None:
            i = self._robot_sec(x, y)
            if i is not None:
                z = self._zemin(x, y)
                pos, yaw = self.mac.robots[i].pose()
                if z is not None:
                    self.drag = ("robot", i, np.array(pos[:2]) - z[:2], yaw)
                    return
        self.drag = ("orbit" if e.button() == Qt.LeftButton else "pan", x, y)

    def mouseMoveEvent(self, e):
        if not self.drag:
            return
        x, y = e.position().x(), e.position().y()
        if self.drag[0] == "robot":
            _, i, off, yaw = self.drag
            z = self._zemin(x, y)
            if z is not None:
                self.robot_tasindi.emit(i, float(z[0] + off[0]), float(z[1] + off[1]), float(yaw))
            return
        kind, x0, y0 = self.drag
        dx, dy = x - x0, y - y0
        self.drag = (kind, x, y)
        if kind == "orbit":
            self.cam.azimuth -= dx * 0.3
            self.cam.elevation = max(-89.0, min(-5.0, self.cam.elevation - dy * 0.3))
        else:
            az = math.radians(self.cam.azimuth)
            k = self.cam.distance * 0.0015
            right = np.array([math.sin(az), -math.cos(az), 0])
            fwd = np.array([math.cos(az), math.sin(az), 0])
            self.cam.lookat[:] = np.array(self.cam.lookat) - right * dx * k + fwd * dy * k
        self.ciz()

    def mouseReleaseEvent(self, e):
        if self.drag and self.drag[0] == "robot":
            self.tasima_bitti.emit()
        self.drag = None

    def wheelEvent(self, e):
        steps = e.angleDelta().y() / 120
        if self.yerlesim and self.mac is not None:
            i = self._robot_sec(e.position().x(), e.position().y())
            if i is not None:
                pos, yaw = self.mac.robots[i].pose()
                step = math.radians(1 if e.modifiers() & Qt.ShiftModifier else 5)
                self.robot_tasindi.emit(i, float(pos[0]), float(pos[1]), float(yaw + steps * step))
                self.tasima_bitti.emit()
                return
        self.cam.distance = max(0.4, min(8.0, self.cam.distance * (0.9 ** steps)))
        self.ciz()
