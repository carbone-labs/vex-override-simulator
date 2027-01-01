"""Uzunluk kutusu: değeri içeride hep mm (ya da m) tutar; ayarda inç seçiliyse inç gösterir ve inç okur."""
import re

from PySide6.QtGui import QValidator
from PySide6.QtWidgets import QDoubleSpinBox

from uygulama import dil


class OlcuKutusu(QDoubleSpinBox):
    """carpan: içerideki 1 birim kaç mm (mm için 1, metre için 1000)."""

    def __init__(self, carpan=1.0):
        super().__init__()
        self.inc, self.bol = dil.BIRIM == "in", 25.4 / carpan
        self.setSuffix(" mm" if carpan == 1 else " m")
        if self.inc:
            super().setDecimals(6)

    def setSuffix(self, s):
        super().setSuffix(" in" if self.inc and s.strip() in ("mm", "m") else s)

    def setDecimals(self, n):
        if not self.inc:                                       # inçte içerideki değer yuvarlanmasın
            super().setDecimals(n)

    def setSingleStep(self, x):
        super().setSingleStep(x if not self.inc else (.25 if x >= .15 * self.bol else .05) * self.bol)

    def textFromValue(self, x):
        if not self.inc:
            return super().textFromValue(x)
        return self.locale().toString(float(x / self.bol), "f", 2).replace(self.locale().groupSeparator(), "")

    def _oku(self, t):
        t = t.strip().removeprefix(self.prefix().strip()).removesuffix(self.suffix().strip()).strip().replace(",", ".")
        m = re.fullmatch(r"([+-]?)(\d*\.?\d*)(?:\s+(\d+)/(\d+))?", t)           # 12.5 ya da 12 1/2
        if not m or not (m[2].strip(".") or m[3]) or m[4] and not int(m[4]):
            return None
        x = float(m[2] if m[2].strip(".") else 0) + (int(m[3]) / int(m[4]) if m[3] else 0)
        return (-x if m[1] == "-" else x) * self.bol

    def valueFromText(self, t):
        if not self.inc:
            return super().valueFromText(t)
        x = self._oku(t)
        if x is None or abs(x - self.value()) < .0051 * self.bol:            # yazı değişmediyse eski değer aynen kalsın
            return self.value()
        return x

    def validate(self, t, yer):
        if not self.inc:
            return super().validate(t, yer)
        x = self._oku(t)
        if x is None:
            return (QValidator.Intermediate if re.fullmatch(r"[\d\s.,/+-]*", t.removeprefix(self.prefix()).removesuffix(self.suffix())) else QValidator.Invalid), t, yer
        p = .0051 * self.bol
        return (QValidator.Acceptable if self.minimum() - p <= x <= self.maximum() + p else QValidator.Intermediate), t, yer
