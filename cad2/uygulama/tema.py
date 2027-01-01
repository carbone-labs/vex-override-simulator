"""Görünüm: iki palet (koyu, açık), yazı tipleri ve ortak stil. Renkler buradan okunur; ayarla() paleti değiştirir.

Atölye görünümü: ince çizgili, köşeli teknik çizim. Zemin siyah ve gri; tıklanan ve seçili olan her şey mavi (VURGU), ölçü çizgileri kırmızı (OLCU).
Yeşil ve turuncu kullanılmaz. Sarı yalnız oyundaki nötr parçalar ve uyarılar içindir. ETKIN (beyaz/siyah) Gerçek maçlar sayfasınındır.
"""
import os

from PySide6.QtGui import QColor, QFont, QPalette

BASLIK_YAZI = ("Bahnschrift", "Segoe UI")
METIN_YAZI = ("Segoe UI Variable Text", "Segoe UI")      # ilki Windows 10'da yok
KOD_YAZI = "Consolas"

ORTAK = dict(KIRMIZI="#b3262e", MAVI="#1f55b0", SARI="#e8c23e")
KOYU = dict(ARKA="#101113", PANEL="#17191c", KUTU="#212428", KUTU_UST="#2c3035", CIZGI="#282b30", KENAR="#4b5058", YAZI="#d9dbdf", BASLIK="#f6f7f8",
            SOLUK="#999ea6", SECIM="#24272c", ETKIN="#f3f4f6", ETKIN_YAZI="#0c0f14", EDITOR="#101113", BOS="#3d4147", PASIF="#6b7078",
            VURGU="#2f6ee0", VURGU_UST="#4a84ec", VURGU_YAZI="#ffffff", OLCU="#ff7a80", CIZIM="#6fa0f7",
            CALISAN="#1f3c6e", GOREV="#202328", HATA_ARKA="#5a1d1d", HATA="#ff8a90", IYI="#8ab4ff", UYARI="#e8c23e", BILGI="#a9c7f7",
            KIRMIZI_YAZI="#ff8a90", MAVI_YAZI="#8ab4ff", KIRMIZI_KOYU="#5a1f25", MAVI_KOYU="#1c3d74", SARI_KOYU="#3d4147",
            ROBOT=["#ff8a90", "#ff8a90", "#8ab4ff", "#8ab4ff"],
            KOD=dict(anahtar="#7fb0f5", tur="#b4c6e4", sabit="#c5c9d0", sayi="#f6f7f8", metin="#ff9da2", yorum="#80858d", onisleyici="#c5c9d0",
                     fonksiyon="#ffffff"))
ACIK = dict(ARKA="#ebecee", PANEL="#f9f9fa", KUTU="#e0e2e5", KUTU_UST="#d2d5d9", CIZGI="#d4d6da", KENAR="#a6abb2", YAZI="#23262b", BASLIK="#0c0d10",
            SOLUK="#575c65", SECIM="#e1e4e9", ETKIN="#161c26", ETKIN_YAZI="#ffffff", EDITOR="#ffffff", BOS="#c5c8cd", PASIF="#969ba3",
            VURGU="#1f55b0", VURGU_UST="#17448f", VURGU_YAZI="#ffffff", OLCU="#b3262e", CIZIM="#1f55b0",
            CALISAN="#cfe0ff", GOREV="#eceef1", HATA_ARKA="#ffd0d0", HATA="#b3262e", IYI="#1f55b0", UYARI="#7d5c00", BILGI="#1f55b0",
            KIRMIZI_YAZI="#b3262e", MAVI_YAZI="#1f55b0", KIRMIZI_KOYU="#e9b9bc", MAVI_KOYU="#b9cdee", SARI_KOYU="#c9ccd1",
            ROBOT=["#b3262e", "#b3262e", "#1f55b0", "#1f55b0"],
            KOD=dict(anahtar="#1f55b0", tur="#3d5880", sabit="#4a4f57", sayi="#0c0d10", metin="#b3262e", yorum="#6a6f77", onisleyici="#4a4f57",
                     fonksiyon="#0c0d10"))
AD = "koyu"


def ayarla(ad):
    """Paleti seç ('koyu' | 'acik'). Açık pencereler yeniden kurulunca yeni renkleri alır."""
    global AD
    AD = "acik" if ad == "acik" else "koyu"
    globals().update(ORTAK, **(ACIK if AD == "acik" else KOYU))


ayarla("koyu")


def baslik(px, kalin=True):
    """Başlık ve sayı yazısı."""
    f = QFont()
    f.setFamilies(BASLIK_YAZI)
    f.setPixelSize(px)
    f.setWeight(QFont.DemiBold if kalin else QFont.Normal)
    return f


def metin(px=14, kalin=False):
    f = QFont()
    f.setFamilies(METIN_YAZI)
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
    izgara = tik.replace(f"tik_{AD}.svg", f"izgara_{AD}.png")
    app.setStyle("Fusion")
    app.setFont(metin())
    pal = QPalette()
    for rol, renk in ((QPalette.Window, ARKA), (QPalette.WindowText, YAZI), (QPalette.Base, EDITOR), (QPalette.AlternateBase, PANEL),
                      (QPalette.Text, YAZI), (QPalette.Button, KUTU), (QPalette.ButtonText, YAZI), (QPalette.Highlight, VURGU),
                      (QPalette.HighlightedText, VURGU_YAZI), (QPalette.ToolTipBase, PANEL), (QPalette.ToolTipText, YAZI),
                      (QPalette.PlaceholderText, SOLUK), (QPalette.Link, BILGI), (QPalette.BrightText, HATA), (QPalette.Light, KUTU_UST),
                      (QPalette.Midlight, KUTU), (QPalette.Mid, CIZGI), (QPalette.Dark, CIZGI), (QPalette.Shadow, "#000000")):
        pal.setColor(rol, QColor(renk))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, rol, QColor(PASIF))
    app.setPalette(pal)
    app.setStyleSheet(f"""
        QToolTip {{ color:{YAZI}; background:{PANEL}; border:1px solid {KENAR}; padding:4px; }}
        QPushButton, QToolButton {{ background:transparent; color:{YAZI}; border:1px solid {KENAR}; padding:0 13px; min-height:30px; }}
        QPushButton:hover, QToolButton:hover {{ background:{KUTU}; border-color:{SOLUK}; }}
        QPushButton:pressed, QToolButton:pressed {{ background:{KUTU_UST}; }}
        QPushButton:focus, QToolButton:focus {{ outline:0; border:1px solid {VURGU}; }}
        QPushButton:checked, QToolButton:checked {{ background:{KUTU_UST}; color:{BASLIK}; border-color:{VURGU}; }}
        QPushButton[ana="1"], QToolButton[ana="1"] {{ background:{VURGU}; color:{VURGU_YAZI}; border-color:{VURGU}; }}
        QPushButton[ana="1"]:hover, QToolButton[ana="1"]:hover {{ background:{VURGU_UST}; border-color:{VURGU_UST}; }}
        QPushButton[ana="1"]:focus, QToolButton[ana="1"]:focus {{ border-color:{BASLIK}; }}
        QPushButton[ana="1"], QToolButton[ana="1"] {{ font-weight:600; }}
        QPushButton:disabled, QToolButton:disabled, QPushButton[ana="1"]:disabled, QToolButton[ana="1"]:disabled {{ background:transparent; color:{PASIF}; border-color:{CIZGI}; }}
        QToolButton::menu-indicator {{ image:none; width:0; }}
        QPushButton[menu="1"] {{ background:transparent; color:{SOLUK}; text-align:left; padding:0 4px 0 15px; min-height:44px; font-size:15px;
                                 border:0; border-left:3px solid transparent; }}
        QPushButton[menu="1"]:hover {{ color:{BASLIK}; }}
        QPushButton[menu="1"]:hover, QPushButton[menu="1"]:focus {{ background:{SECIM}; border:0; border-left:3px solid {KENAR}; }}
        QPushButton[menu="1"]:checked {{ background:{SECIM}; color:{BASLIK}; font-weight:600; border-left-color:{VURGU}; }}
        QPushButton[sekme="1"] {{ background:transparent; color:{SOLUK}; border:0; border-bottom:3px solid transparent; min-height:38px; padding:0 14px;
                                  font-family:'Bahnschrift','Segoe UI'; font-size:15px; }}
        QPushButton[sekme="1"]:hover {{ color:{BASLIK}; }}
        QPushButton[sekme="1"]:hover, QPushButton[sekme="1"]:focus {{ background:{SECIM}; border:0; border-bottom:3px solid {KENAR}; }}
        QPushButton[sekme="1"]:checked {{ background:transparent; color:{BASLIK}; border:0; border-bottom:3px solid {VURGU}; }}
        QPushButton[satir="1"] {{ background:transparent; text-align:left; padding:8px 12px; border:0; border-bottom:1px solid {CIZGI}; }}
        QPushButton[kucuk="1"] {{ padding:2px 8px; min-height:20px; font-size:13px; }}
        QPushButton[satir="1"]:hover {{ background:{SECIM}; }}
        QWidget[panel="1"] {{ background:{PANEL}; }}
        QWidget[izgara="1"] {{ background:{ARKA} url("{izgara}"); }}
        QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background:{EDITOR}; color:{YAZI}; border:1px solid {KENAR}; border-radius:0; padding:0 8px; min-height:30px; }}
        QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{ border:1px solid {VURGU}; }}
        QLineEdit:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled, QComboBox:disabled {{ color:{PASIF}; border-color:{CIZGI}; }}
        QComboBox QAbstractItemView {{ background:{PANEL}; color:{YAZI}; border:1px solid {KENAR}; }}
        QSpinBox::up-button, QSpinBox::down-button, QDoubleSpinBox::up-button, QDoubleSpinBox::down-button {{ width:0; border:0; }}
        QComboBox::drop-down {{ border:0; width:26px; }}
        QComboBox::down-arrow {{ image:url("{asagi}"); width:12px; height:12px; }}
        QCheckBox {{ spacing:8px; }}
        QCheckBox::indicator, QListWidget::indicator, QMenu::indicator {{ width:15px; height:15px; background:{EDITOR}; border:1px solid {SOLUK}; }}
        QMenu::indicator {{ margin-left:8px; }}
        QCheckBox::indicator:checked, QListWidget::indicator:checked, QMenu::indicator:checked {{ background:{VURGU}; border-color:{VURGU}; image:url("{tik}"); }}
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
        QProgressBar {{ background:transparent; border:1px solid {KENAR}; color:{YAZI}; text-align:center; min-height:20px; }}
        QProgressBar::chunk {{ background:{'#24498a' if AD == 'koyu' else '#b9cdee'}; }}
        QTabWidget::pane {{ border:0; border-top:1px solid {CIZGI}; }}
        QTabBar::tab {{ background:transparent; color:{SOLUK}; padding:9px 14px; font-family:'Bahnschrift','Segoe UI'; font-size:15px; }}
        QTabBar::tab:selected {{ color:{BASLIK}; border-bottom:3px solid {VURGU}; }}
        QGroupBox {{ border:1px solid {CIZGI}; margin-top:18px; padding-top:6px; }}
        QGroupBox::title {{ subcontrol-origin:margin; color:{BASLIK}; }}
        QSlider::groove:horizontal {{ height:4px; background:{BOS}; }}
        QSlider::handle:horizontal {{ background:{VURGU}; width:12px; margin:-6px 0; }}
        QScrollBar:vertical {{ background:transparent; width:11px; margin:0; }}
        QScrollBar:horizontal {{ background:transparent; height:11px; margin:0; }}
        QScrollBar::handle {{ background:{BOS}; min-height:28px; min-width:28px; }}
        QScrollBar::handle:hover {{ background:{SOLUK}; }}
        QScrollBar::add-line, QScrollBar::sub-line {{ width:0; height:0; }}
        QScrollBar::add-page, QScrollBar::sub-page {{ background:transparent; }}
    """)
