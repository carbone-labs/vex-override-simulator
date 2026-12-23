"""Koyu tema: arayüz paleti ve uygulamanın her yerinde kullanılan renkler (tek yerde)."""
from PySide6.QtGui import QColor, QPalette

ARKA = "#1e1f22"        # pencere
PANEL = "#2b2d30"       # düğme, başlık
EDITOR = "#1e1e1e"      # kod alanı
YAZI = "#d4d4d4"
SOLUK = "#8b8b8b"
VURGU = "#3d6fb6"
CALISAN = "#4d4100"     # çalışan satır arka planı
HATA_ARKA = "#5a1d1d"   # hatalı satır arka planı
HATA = "#ff6b6b"        # hata yazısı
IYI = "#6ccf6c"
BILGI = "#9cdcfe"
ROBOT = ["#ff7b7b", "#6fa8ff", "#e0b050", "#7bd88f"]      # r0, r1, r2, r3

KOD = dict(anahtar="#569cd6", tur="#4ec9b0", sabit="#c586c0", sayi="#b5cea8", metin="#ce9178",
           yorum="#6a9955", onisleyici="#c586c0", fonksiyon="#dcdcaa")


def uygula(app):
    app.setStyle("Fusion")
    pal = QPalette()
    for rol, renk in ((QPalette.Window, ARKA), (QPalette.WindowText, YAZI), (QPalette.Base, EDITOR),
                      (QPalette.AlternateBase, PANEL), (QPalette.Text, YAZI), (QPalette.Button, PANEL),
                      (QPalette.ButtonText, YAZI), (QPalette.Highlight, VURGU), (QPalette.HighlightedText, "#ffffff"),
                      (QPalette.ToolTipBase, PANEL), (QPalette.ToolTipText, YAZI), (QPalette.PlaceholderText, SOLUK),
                      (QPalette.Link, BILGI), (QPalette.BrightText, HATA), (QPalette.Light, "#3c3f41"),
                      (QPalette.Midlight, "#343638"), (QPalette.Mid, "#2a2c2e"), (QPalette.Dark, "#151617"),
                      (QPalette.Shadow, "#000000")):
        pal.setColor(rol, QColor(renk))
    for rol in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, rol, QColor("#6b6b6b"))
    app.setPalette(pal)
    app.setStyleSheet(f"""
        QToolTip {{ color: {YAZI}; background: {PANEL}; border: 1px solid #555; }}
        QToolBar {{ background: {PANEL}; border: 0; spacing: 4px; padding: 2px; }}
        QToolBar QToolButton {{ padding: 3px 8px; border-radius: 3px; }}
        QToolBar QToolButton:hover {{ background: #3c3f41; }}
        QToolBar QToolButton:checked {{ background: {VURGU}; }}
        QSplitter::handle {{ background: #3a3c3f; }}
        QListWidget, QTableWidget {{ background: {EDITOR}; }}
        QHeaderView::section {{ background: {PANEL}; color: {YAZI}; border: 0; padding: 3px; }}
        QStatusBar {{ background: {PANEL}; }}
    """)
