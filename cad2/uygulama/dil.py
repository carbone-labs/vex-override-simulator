"""Arayüz dili. Metinler kodda Türkçedir; C() İngilizce seçiliyse karşılığını verir (sözlük: ceviri_en.py).

C("{n} deneme", n=5) biçimindeki değişkenler çeviriden sonra yerine konur. Sözlükte olmayan metin Türkçe kalır.
"""
import re

DIL = "tr"
BIRIM = "mm"            # uzunlukların gösterildiği birim: mm | in


def ayarla(d):
    global DIL
    DIL = "en" if d == "en" else "tr"


def C(x, **k):
    if DIL == "en":
        from uygulama.ceviri_en import EN
        x = EN.get(x, x)
    return x.format(**k) if k else x


def sayi(x, hane=1, isaret=False):
    """Ondalık ayırıcısı dile uygun sayı."""
    s = f"{x:{'+' if isaret else ''}.{hane}f}"
    return s if DIL == "en" else s.replace(".", ",")


def uzunluk(mm, hane=0):
    """Milimetre -> seçili birimde yazı."""
    return sayi(mm / 25.4, 2) + " in" if BIRIM == "in" else sayi(mm, hane) + " mm"


def birim(x):
    """Simülasyonun iletisindeki mm değerlerini inç seçiliyse inçe çevir."""
    if BIRIM != "in":
        return x
    return re.sub(r"([+-]?\d+(?:[.,]\d+)?) mm\b", lambda m: sayi(float(m[1].replace(",", ".")) / 25.4, 2, m[1][0] == "+") + " in", x.replace(" (457 mm)", ""))


def hata(x):
    """Simülasyonun Türkçe hata ve durum iletisi -> seçili dil."""
    if DIL != "en":
        return str(x)
    from uygulama.ceviri_en import ileti
    return ileti(str(x))


def agaci_cevir(w):
    """Türkçe kurulmuş bir pencerenin sabit yazılarını çevir (açılır kutularda yalnız görünen yazı değişir, sıra ve veri aynı kalır)."""
    if DIL != "en":
        return
    from PySide6.QtWidgets import (QAbstractButton, QAbstractSpinBox, QComboBox, QGroupBox, QLabel, QLineEdit, QTableWidget, QTabWidget, QWidget)
    w.setWindowTitle(C(w.windowTitle()))
    for x in w.findChildren(QWidget):
        if x.toolTip():
            x.setToolTip(C(x.toolTip()))
        if isinstance(x, (QLabel, QAbstractButton)) and x.text():
            x.setText(C(x.text()))
        elif isinstance(x, QGroupBox):
            x.setTitle(C(x.title()))
        elif isinstance(x, QTabWidget):
            for i in range(x.count()):
                x.setTabText(i, C(x.tabText(i)))
        elif isinstance(x, QComboBox):
            for i in range(x.count()):
                x.setItemText(i, C(x.itemText(i)))
        elif isinstance(x, QTableWidget):
            for i in range(x.columnCount()):
                if x.horizontalHeaderItem(i):
                    x.horizontalHeaderItem(i).setText(C(x.horizontalHeaderItem(i).text()))
        elif isinstance(x, QLineEdit) and x.placeholderText():
            x.setPlaceholderText(C(x.placeholderText()))
        elif isinstance(x, QAbstractSpinBox) and hasattr(x, "suffix"):
            x.setSuffix(C(x.suffix()))
            x.setPrefix(C(x.prefix()))
            if x.specialValueText():
                x.setSpecialValueText(C(x.specialValueText()))
