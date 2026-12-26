"""Kod düzenleyici: satır numaraları, C++ renklendirme, çalışan satır (sarı), hatalı satır (kırmızı) ve görev etiketleri."""
from PySide6.QtCore import QPoint, QRect, QRegularExpression, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from uygulama import tema


def _fmt(color, bold=False, italic=False):
    f = QTextCharFormat()
    f.setForeground(QColor(color))
    if bold:
        f.setFontWeight(QFont.Bold)
    f.setFontItalic(italic)
    return f


class CppHighlighter(QSyntaxHighlighter):
    KEYWORDS = ("void int double float bool auto long unsigned char const if else while for do return break continue "
                "true false using namespace include struct class switch case default static").split()
    VEXTYPES = ("motor motor_group inertial smartdrive drivetrain gps digital_out pneumatics brain competition controller "
                "vex").split()
    VEXCONST = ("forward reverse percent degrees turns mm inches msec sec seconds brake coast hold primary velocityUnits "
                "rotationUnits distanceUnits timeUnits rpm dps ratio18_1 ratio36_1 ratio6_1 PORT\\d+").split()

    def __init__(self, doc):
        super().__init__(doc)
        self.rules = []
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.KEYWORDS) + r")\b"), _fmt(tema.KOD["anahtar"], True)))
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.VEXTYPES) + r")\b"), _fmt(tema.KOD["tur"], True)))
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.VEXCONST) + r")\b"), _fmt(tema.KOD["sabit"])))
        self.rules.append((QRegularExpression(r"\b\d+(\.\d+)?\b"), _fmt(tema.KOD["sayi"])))
        self.rules.append((QRegularExpression(r"^\s*#.*"), _fmt(tema.KOD["onisleyici"])))
        self.rules.append((QRegularExpression(r'"[^"\n]*"'), _fmt(tema.KOD["metin"])))
        self.rules.append((QRegularExpression(r"//[^\n]*"), _fmt(tema.KOD["yorum"], italic=True)))
        self.c_start, self.c_end = QRegularExpression(r"/\*"), QRegularExpression(r"\*/")
        self.c_fmt = _fmt(tema.KOD["yorum"], italic=True)

    def highlightBlock(self, text):
        for rx, f in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), f)
        self.setCurrentBlockState(0)
        start = 0 if self.previousBlockState() == 1 else text.find("/*")
        while start >= 0:
            end = text.find("*/", start + (0 if self.previousBlockState() == 1 and start == 0 else 2))
            if end < 0:
                self.setCurrentBlockState(1)
                self.setFormat(start, len(text) - start, self.c_fmt)
                break
            self.setFormat(start, end + 2 - start, self.c_fmt)
            start = text.find("/*", end + 2)


class PyHighlighter(QSyntaxHighlighter):
    KEYWORDS = ("def if elif else while for in return import from as True False None and or not break continue pass "
                "global nonlocal lambda is try except finally with class").split()
    VEXTYPES = ("Brain Motor MotorGroup SmartDrive DriveTrain Inertial Gps DigitalOut Pneumatics Competition Controller Ports "
                "GearSetting Thread").split()

    def __init__(self, doc):
        super().__init__(doc)
        self.rules = [
            (QRegularExpression(r"\b(" + "|".join(self.KEYWORDS) + r")\b"), _fmt(tema.KOD["anahtar"], True)),
            (QRegularExpression(r"\b(" + "|".join(self.VEXTYPES) + r")\b"), _fmt(tema.KOD["tur"], True)),
            (QRegularExpression(r"\b[A-Z][A-Z0-9_]{1,}\b"), _fmt(tema.KOD["sabit"])),
            (QRegularExpression(r"\b\w+(?=\()"), _fmt(tema.KOD["fonksiyon"])),
            (QRegularExpression(r"\b\d+(\.\d+)?\b"), _fmt(tema.KOD["sayi"])),
            (QRegularExpression(r"'[^'\n]*'|\"[^\"\n]*\""), _fmt(tema.KOD["metin"])),
            (QRegularExpression(r"#[^\n]*"), _fmt(tema.KOD["yorum"], italic=True)),
        ]

    def highlightBlock(self, text):
        for rx, f in self.rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), f)


class _LineArea(QWidget):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed

    def sizeHint(self):
        return QSize(self.ed.line_area_width(), 0)

    def paintEvent(self, e):
        self.ed.paint_lines(e)

    def mousePressEvent(self, e):
        self.ed.satir_tiklandi(int(e.position().y()))


class CodeEditor(QPlainTextEdit):
    """Görev etiketleri: numara sütununun solundaki şerit görevin satırlarını, satır sonundaki etiket adını gösterir; seçili görevin satırları boyanır."""
    gorev_tiklandi = Signal(int)
    SERIT = 20

    def __init__(self, parent=None, punto=13):
        super().__init__(parent)
        self.setFont(tema.kod(punto))
        self.gorevler, self.secili, self._satir_gorev = [], None, {}
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * 2)
        self.area = _LineArea(self)
        self.hl = CppHighlighter(self.document())
        self.dil = "cpp"
        self.run_line = None
        self.err_line = None
        self.blockCountChanged.connect(lambda _: self.setViewportMargins(self.line_area_width(), 0, 0, 0))
        self.updateRequest.connect(self._upd_area)
        self.setViewportMargins(self.line_area_width(), 0, 0, 0)

    def dil_ayarla(self, dil):
        """'cpp' ya da 'py': renklendirme ve girinti."""
        if dil == self.dil:
            return
        self.dil = dil
        self.hl.setDocument(None)
        self.hl = (PyHighlighter if dil == "py" else CppHighlighter)(self.document())
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * (4 if dil == "py" else 2))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Tab and not e.modifiers():          # sekme yerine boşluk (Python girintisi bozulmasın)
            self.insertPlainText(" " * (4 if self.dil == "py" else 2))
            return
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not e.modifiers():   # önceki satırın girintisini koru
            line = self.textCursor().block().text()
            ind = line[:len(line) - len(line.lstrip())]
            if self.dil == "py" and line.rstrip().endswith(":"):
                ind += "    "
            elif self.dil == "cpp" and line.rstrip().endswith("{"):
                ind += "  "
            super().keyPressEvent(e)
            self.insertPlainText(ind)
            return
        super().keyPressEvent(e)

    # ---------------------------------------------------------- satır numaraları
    def line_area_width(self):
        return self.SERIT + 10 + self.fontMetrics().horizontalAdvance("9") * max(3, len(str(self.blockCount())))

    def _upd_area(self, rect, dy):
        if dy:
            self.area.scroll(0, dy)
        else:
            self.area.update(0, rect.y(), self.area.width(), rect.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cr = self.contentsRect()
        self.area.setGeometry(QRect(cr.left(), cr.top(), self.line_area_width(), cr.height()))

    def paint_lines(self, e):
        p = QPainter(self.area)
        p.fillRect(e.rect(), QColor(tema.PANEL))
        b = self.firstVisibleBlock()
        n = b.blockNumber()
        top = round(self.blockBoundingGeometry(b).translated(self.contentOffset()).top())
        h = round(self.blockBoundingRect(b).height())
        while b.isValid() and top <= e.rect().bottom():
            if b.isVisible() and top + h >= e.rect().top():
                line = n + 1
                g = self._satir_gorev.get(line)
                if g is not None:
                    sec = g.no == self.secili
                    p.fillRect(0, top, self.SERIT - 4, h, QColor(tema.ETKIN if sec else tema.KUTU_UST if g.no % 2 else tema.KUTU))
                    if line == min(g.ust):
                        p.setPen(QColor(tema.ETKIN_YAZI if sec else tema.BASLIK))
                        p.drawText(0, top, self.SERIT - 4, h, Qt.AlignCenter, str(g.no))
                p.setPen(QColor(tema.HATA) if line == self.err_line else (QColor(tema.BASLIK) if line == self.run_line else QColor(tema.PASIF)))
                p.drawText(0, top, self.area.width() - 5, h, Qt.AlignRight, str(line))
            b = b.next()
            top += h
            n += 1

    # ---------------------------------------------------------- görev etiketleri
    def etiketle(self, gorevler, secili=None, goster=False):
        """gorevler: [akis.Gorev]; secili: görev no. goster: seçili görevin ilk satırına kaydır."""
        yeni = [(g.no, g.ad, frozenset(g.ust), frozenset(g.satirlar)) for g in gorevler]
        if yeni != getattr(self, "_etiket_imza", None) or secili != self.secili:
            self._etiket_imza, self.gorevler, self.secili = yeni, gorevler, secili
            self._satir_gorev = {}
            for g in gorevler:
                if g.ust:                                   # görevin ilk satırından son satırına kadar (aradaki yorumlar dahil)
                    for n in range(min(g.ust), max(g.ust) + 1):
                        self._satir_gorev.setdefault(n, g)
            self._boya()
            self.viewport().update()
            self.area.update()
        if goster and secili:
            g = next((g for g in gorevler if g.no == secili), None)
            if g and g.ust:
                self._show_line(min(g.ust))

    def satir_tiklandi(self, y):
        g = self._satir_gorev.get(self.cursorForPosition(QPoint(0, y)).blockNumber() + 1)
        if g is not None:
            self.gorev_tiklandi.emit(g.no)

    def paintEvent(self, e):
        super().paintEvent(e)
        if not self.gorevler:
            return
        p = QPainter(self.viewport())
        p.setFont(tema.baslik(13))
        fm, W = p.fontMetrics(), self.viewport().width()
        for g in self.gorevler:
            if not g.ust:
                continue
            blk = self.document().findBlockByNumber(min(g.ust) - 1)
            onceki = blk.previous()
            if onceki.isValid() and (not onceki.text().strip() or onceki.text().strip().startswith(("//", "#"))):
                blk = onceki                                # görevin başındaki yorum satırına yaz, kodun üstünü örtme
            r = self.blockBoundingGeometry(blk).translated(self.contentOffset())
            if not blk.isValid() or r.bottom() < 0 or r.top() > self.viewport().height():
                continue
            yazi = f"{g.no}  {g.ad}"
            en = fm.horizontalAdvance(yazi) + 14
            son = self.document().documentMargin() + self.contentOffset().x() + self.fontMetrics().horizontalAdvance(blk.text()) + 12
            sec = g.no == self.secili
            k = QRect(int(min(max(son, 0), max(0, W - en - 4))), int(r.top()), en, int(r.height()))
            p.fillRect(k, QColor(tema.ETKIN if sec else tema.KUTU_UST))
            p.setPen(QColor(tema.ETKIN_YAZI if sec else tema.BASLIK))
            p.drawText(k, Qt.AlignCenter, yazi)

    # ---------------------------------------------------------- vurgular
    def set_marks(self, run_line=None, err_line=None, follow=True):
        if run_line == self.run_line and err_line == self.err_line:
            return
        self.run_line, self.err_line = run_line, err_line
        self._boya()
        target = run_line or err_line
        if follow and target:
            self._show_line(target)
        self.area.update()

    def _boya(self):
        g = next((g for g in self.gorevler if g.no == self.secili), None)
        renkler = [(n, tema.GOREV) for n in sorted(g.satirlar)] if g else []
        sels = []
        for line, col in (*renkler, (self.err_line, tema.HATA_ARKA), (self.run_line, tema.CALISAN)):
            if not line:
                continue
            blk = self.document().findBlockByNumber(line - 1)
            if not blk.isValid():
                continue
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(QColor(col))
            s.format.setProperty(QTextFormat.FullWidthSelection, True)
            s.cursor = QTextCursor(blk)
            sels.append(s)
        self.setExtraSelections(sels)

    def _show_line(self, line):
        """Satırı görünür alanın ortasına yakın tut (imleci oynatmadan)."""
        blk = self.document().findBlockByNumber(line - 1)
        if not blk.isValid():
            return
        first = self.firstVisibleBlock().blockNumber()
        rows = max(1, self.viewport().height() // max(1, self.fontMetrics().height()))
        if first + 2 <= line - 1 <= first + rows - 4:
            return
        sb = self.verticalScrollBar()
        sb.setValue(max(0, line - 1 - rows // 3))
