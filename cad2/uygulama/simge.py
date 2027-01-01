"""Uygulamanın logosu ve sol menünün çizgi simgeleri. Simge düğmenin durumuna göre renk değiştirir (seçili: vurgu)."""
import os

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from uygulama import tema

CIZIM = dict(
    ana='<path d="M3 10l8-7 8 7v9H3z"/><path d="M9 19v-6h4v6"/>',
    kod='<path d="M7 6l-5 5 5 5M15 6l5 5-5 5"/>',
    mac='<path d="M2 5h18v12H2zM11 5v12"/><circle cx="11" cy="11" r="2.5"/>',
    sk='<circle cx="11" cy="12.5" r="7"/><path d="M11 12.5V8.5M9 2.5h4M11 2.5v3M16.5 6l1.3-1.3"/>',
    ur='<path d="M3 18V4M3 18h16"/><path d="M6 14l4-4 3 2 5-6"/>',
    rob='<path d="M5 9h12v8H5zM11 9V5M8 5h6"/><path d="M3 11v4M19 11v4"/>',
    tak='<circle cx="8" cy="7" r="3"/><path d="M2 18c0-3.5 2.5-5 6-5s6 1.5 6 5M15 4.5a3 3 0 010 5M16.5 13c2.3.6 3.5 2 3.5 5"/>',
    ger='<path d="M7 3h8v5a4 4 0 01-8 0zM7 5H3.5c0 3 1.5 4.5 3.8 4.5M15 5h3.5c0 3-1.5 4.5-3.8 4.5M11 12v4M7 19h8"/>',
    kil='<path d="M4 3h11a3 3 0 013 3v13H7a3 3 0 01-3-3z"/><path d="M8 8h6M8 12h6"/>',
    ay='<path d="M3 6h9M16 6h3M3 16h3M10 16h9"/><circle cx="14" cy="6" r="2"/><circle cx="8" cy="16" r="2"/>')


def logo_resmi(n):
    """gorsel/logo.svg, n x n piksel"""
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    QSvgRenderer(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gorsel", "logo.svg")).render(p)
    p.end()
    return pm


def logo():
    """Pencere ve görev çubuğu simgesi"""
    ic = QIcon()
    for n in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        ic.addPixmap(logo_resmi(n))
    return ic


def _resim(ad, renk, n=66):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 22 22" fill="none" stroke="{renk}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{CIZIM[ad]}</svg>'
    pm = QPixmap(n, n)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    return pm


def simge(ad):
    ic = QIcon()
    ic.addPixmap(_resim(ad, tema.SOLUK), QIcon.Normal, QIcon.Off)
    for m in (QIcon.Normal, QIcon.Active, QIcon.Selected):
        ic.addPixmap(_resim(ad, tema.CIZIM), m, QIcon.On)
    ic.addPixmap(_resim(ad, tema.BASLIK), QIcon.Active, QIcon.Off)
    return ic
