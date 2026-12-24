"""Görünüm: iki palet (koyu, açık), yazı tipleri ve ortak stil. Renkler buradan okunur; ayarla() paleti değiştirir.

Kırmızı, mavi ve sarı yalnız oyundaki anlamlarıyla (ittifak, nötr) kullanılır; seçili öğeler ve ana düğmeler beyaz/siyahtır.
"""
import os

from PySide6.QtGui import QColor, QFont, QPalette

BASLIK_YAZI = "Bahnschrift"
METIN_YAZI = "Segoe UI Variable Text"
KOD_YAZI = "Consolas"

ORTAK = dict(KIRMIZI="#b3262e", MAVI="#1f55b0", SARI="#e8c23e")
KOYU = dict(ARKA="#0c0f14", PANEL="#12161d", KUTU="#232b37", KUTU_UST="#2e3846", CIZGI="#242c38", KENAR="#364152", YAZI="#d9dee6", BASLIK="#ffffff",
            SOLUK="#8d97a6", SECIM="#1d2530", ETKIN="#f3f4f6", ETKIN_YAZI="#0c0f14", EDITOR="#0c0f14", BOS="#38414e", PASIF="#5b6675",
            CALISAN="#574a1b", GOREV="#1c2736", HATA_ARKA="#5a1d1d", HATA="#ff8a90", IYI="#6ccf8c", UYARI="#e8c23e", BILGI="#a9c7f7",
            KIRMIZI_YAZI="#ff8a90", MAVI_YAZI="#8ab4ff", KIRMIZI_KOYU="#5a1f25", MAVI_KOYU="#1c3d74", SARI_KOYU="#574a1b",
            ROBOT=["#ff8a90", "#ff8a90", "#8ab4ff", "#8ab4ff"],
            KOD=dict(anahtar="#7fb0f5", tur="#7fd0c0", sabit="#c3a6e8", sayi="#e8c23e", metin="#e39a78", yorum="#728094", onisleyici="#c3a6e8",
                     fonksiyon="#ffffff"))
ACIK = dict(ARKA="#e8ebef", PANEL="#f8f9fb", KUTU="#d9dfe7", KUTU_UST="#c9d1dc", CIZGI="#cdd4de", KENAR="#a9b4c2", YAZI="#222a35", BASLIK="#0c0f14",
            SOLUK="#566173", SECIM="#dbe3ee", ETKIN="#161c26", ETKIN_YAZI="#ffffff", EDITOR="#ffffff", BOS="#c3cbd6", PASIF="#98a3b2",
            CALISAN="#ffe58a", GOREV="#e3eaf4", HATA_ARKA="#ffd0d0", HATA="#b3262e", IYI="#1d7a43", UYARI="#8a6500", BILGI="#1f55b0",
            KIRMIZI_YAZI="#b3262e", MAVI_YAZI="#1f55b0", KIRMIZI_KOYU="#e9b9bc", MAVI_KOYU="#b9cdee", SARI_KOYU="#efdf9f",
            ROBOT=["#b3262e", "#b3262e", "#1f55b0", "#1f55b0"],
            KOD=dict(anahtar="#1f55b0", tur="#0f766e", sabit="#7a3ea8", sayi="#9a5b00", metin="#a8401a", yorum="#6b7686", onisleyici="#7a3ea8",
                     fonksiyon="#0c0f14"))
AD = "koyu"


def ayarla(ad):
    """Paleti seç ('koyu' | 'acik'). Açık pencereler yeniden kurulunca yeni renkleri alır."""
    global AD
    AD = "acik" if ad == "acik" else "koyu"
    globals().update(ORTAK, **(ACIK if AD == "acik" else KOYU))


ayarla("koyu")


def baslik(px, kalin=True):
    """Başlık ve sayı yazısı."""
    f = QFont(BASLIK_YAZI)
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    return f


def metin(px=14, kalin=False):
    f = QFont(METIN_YAZI)
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    return f


def kod(px=13):
    f = QFont(KOD_YAZI)
    f.setStyleHint(QFont.Monospace)
    f.setPixelSize(px)
    return f


def uygula(app):
    tik = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gorsel", f"tik_{AD}.svg").replace(os.sep, "/")
    asagi = tik.replace(f"tik_{AD}", "asagi")
    app.setStyle("Fusion")
    app.setFont(metin())
    pal = QPalette()
    for rol, renk in ((QPalette.Window, ARKA), (QPalette.WindowText, YAZI), (QPalette.Base, EDITOR), (QPalette.AlternateBase, PANEL),
                      (QPalette.Text, YAZI), (QPalette.Button, KUTU), (QPalette.ButtonText, YAZI), (QPalette.Highlight, ETKIN),
                      (QPalette.HighlightedText, ETKIN_YAZI), (QPalette.ToolTipBase, PANEL), (QPalette.ToolTipText, YAZI),
                      (QPalette.PlaceholderText, SOLUK), (QPalette.Link, BILGI), (QPalette.BrightText, HATA), (QPalette.Light, KUTU_UST),
                      (QPalette.Midlight, KUTU), (QPalette.Mid, CIZGI), (QPalette.Dark, CIZGI), (QPalette.Shadow, "#000000")):
        pal.setColor(rol, QColor(renk))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, rol, QColor(PASIF))
    app.setPalette(pal)
    app.setStyleSheet(f"""
        QToolTip {{ color:{YAZI}; background:{PANEL}; border:1px solid {KENAR}; padding:4px; }}
        QPushButton, QToolButton {{ background:{KUTU}; color:{YAZI}; border:0; padding:0 14px; min-height:32px; }}
        QPushButton:hover, QToolButton:hover {{ background:{KUTU_UST}; }}
        QPushButton:pressed, QToolButton:pressed {{ background:{CIZGI}; }}
        QPushButton:focus, QToolButton:focus {{ outline:0; border:1px solid {SOLUK}; }}
        QPushButton:checked, QToolButton:checked, QPushButton[ana="1"], QToolButton[ana="1"] {{ background:{ETKIN}; color:{ETKIN_YAZI}; }}
        QPushButton[ana="1"], QToolButton[ana="1"] {{ font-weight:600; }}
        QPushButton:disabled, QToolButton:disabled {{ background:{PANEL}; color:{PASIF}; }}
        QToolButton::menu-indicator {{ image:none; width:0; }}
        QPushButton[menu="1"] {{ background:transparent; color:{SOLUK}; text-align:left; padding:0 4px 0 18px; min-height:48px; font-size:15px; }}
        QPushButton[menu="1"]:hover {{ color:{BASLIK}; }}
        QPushButton[menu="1"]:checked {{ background:{ETKIN}; color:{ETKIN_YAZI}; font-weight:600; }}
        QPushButton[sekme="1"] {{ background:transparent; color:{SOLUK}; border:0; border-bottom:3px solid transparent; min-height:38px; padding:0 14px;
                                  font-family:{BASLIK_YAZI}; font-size:15px; }}
        QPushButton[sekme="1"]:hover {{ color:{BASLIK}; }}
        QPushButton[sekme="1"]:checked {{ color:{BASLIK}; border-bottom:3px solid {ETKIN}; }}
        QPushButton[satir="1"] {{ background:transparent; text-align:left; padding:8px 12px; border-bottom:1px solid {CIZGI}; }}
        QPushButton[satir="1"]:hover {{ background:{SECIM}; }}
        QWidget[panel="1"] {{ background:{PANEL}; }}
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background:{EDITOR}; color:{YAZI}; border:1px solid {KENAR}; border-radius:0; padding:0 8px; min-height:30px; }}
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border:1px solid {ETKIN}; }}
        QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color:{PASIF}; border-color:{CIZGI}; }}
        QComboBox QAbstractItemView {{ background:{PANEL}; color:{YAZI}; border:1px solid {KENAR}; }}
        QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width:0; border:0; }}
        QComboBox::drop-down {{ border:0; width:26px; }}
        QComboBox::down-arrow {{ image:url("{asagi}"); width:12px; height:12px; }}
        QCheckBox {{ spacing:8px; }}
        QCheckBox::indicator, QListWidget::indicator, QMenu::indicator {{ width:15px; height:15px; background:{EDITOR}; border:1px solid {SOLUK}; }}
        QMenu::indicator {{ margin-left:8px; }}
        QCheckBox::indicator:checked, QListWidget::indicator:checked, QMenu::indicator:checked {{ background:{ETKIN}; border-color:{ETKIN}; image:url("{tik}"); }}
        QCheckBox::indicator:disabled {{ border-color:{CIZGI}; }}
        QListWidget, QTableWidget {{ font-size:14px; }}
        QListWidget, QTableWidget, QTextBrowser, QPlainTextEdit {{ background:{EDITOR}; border:0; }}
        QListWidget::item {{ padding:5px 8px; border-bottom:1px solid {CIZGI}; }}
        QListWidget::item:selected, QTableWidget::item:selected {{ background:{SECIM}; color:{BASLIK}; }}
        QListWidget[buyuk="1"] {{ background:transparent; }}
        QListWidget[buyuk="1"]::item {{ padding:11px 16px; }}
        QTableWidget {{ gridline-color:{CIZGI}; background:transparent; }}
        QTableWidget::item {{ padding:4px 8px; }}
        QHeaderView {{ background:transparent; }}
        QHeaderView::section {{ background:transparent; color:{SOLUK}; border:0; border-bottom:1px solid {KENAR}; padding:7px 8px; font-weight:400; }}
        QTableCornerButton::section {{ background:transparent; border:0; }}
        QSplitter::handle {{ background:{CIZGI}; }}
        QSplitter::handle:hover {{ background:{SOLUK}; }}
        QMenu {{ background:{PANEL}; color:{YAZI}; border:1px solid {KENAR}; }}
        QMenu::item {{ padding:8px 22px; }}
        QMenu::item:selected {{ background:{SECIM}; color:{BASLIK}; }}
        QStatusBar {{ background:{PANEL}; color:{SOLUK}; }}
        QStatusBar::item {{ border:0; }}
        QProgressBar {{ background:{KUTU}; border:0; color:{YAZI}; text-align:center; min-height:20px; }}
        QProgressBar::chunk {{ background:{KIRMIZI if AD == 'koyu' else MAVI_KOYU}; }}
        QTabWidget::pane {{ border:0; border-top:1px solid {CIZGI}; }}
        QTabBar::tab {{ background:transparent; color:{SOLUK}; padding:9px 14px; font-family:{BASLIK_YAZI}; font-size:15px; }}
        QTabBar::tab:selected {{ color:{BASLIK}; border-bottom:3px solid {ETKIN}; }}
        QGroupBox {{ border:1px solid {CIZGI}; margin-top:18px; padding-top:6px; }}
        QGroupBox::title {{ subcontrol-origin:margin; color:{BASLIK}; }}
        QSlider::groove:horizontal {{ height:4px; background:{BOS}; }}
        QSlider::handle:horizontal {{ background:{ETKIN}; width:12px; margin:-6px 0; }}
        QScrollBar:vertical {{ background:transparent; width:11px; margin:0; }}
        QScrollBar:horizontal {{ background:transparent; height:11px; margin:0; }}
        QScrollBar::handle {{ background:{BOS}; min-height:28px; min-width:28px; }}
        QScrollBar::handle:hover {{ background:{SOLUK}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
    """)
