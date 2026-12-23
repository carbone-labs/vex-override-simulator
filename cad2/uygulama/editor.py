"""Kod düzenleyici: satır numaraları, C++ renklendirme, çalışan satır (sarı) ve hatalı satır (kırmızı)."""
from PySide6.QtCore import QRect, QRegularExpression, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from uygulama import tema

SARI = QColor(tema.CALISAN)
KIRMIZI = QColor(tema.HATA_ARKA)
K = tema.KOD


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
    VEXTYPES = ("motor motor_group inertial smartdrive drivetrain digital_out pneumatics brain competition controller "
                "vex").split()
    VEXCONST = ("forward reverse percent degrees turns mm inches msec sec seconds brake coast hold primary velocityUnits "
                "rotationUnits distanceUnits timeUnits rpm dps ratio18_1 ratio36_1 ratio6_1 PORT\\d+").split()

    def __init__(self, doc):
        super().__init__(doc)
        self.rules = []
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.KEYWORDS) + r")\b"), _fmt(K["anahtar"], True)))
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.VEXTYPES) + r")\b"), _fmt(K["tur"], True)))
        self.rules.append((QRegularExpression(r"\b(" + "|".join(self.VEXCONST) + r")\b"), _fmt(K["sabit"])))
        self.rules.append((QRegularExpression(r"\b\d+(\.\d+)?\b"), _fmt(K["sayi"])))
        self.rules.append((QRegularExpression(r"^\s*#.*"), _fmt(K["onisleyici"])))
        self.rules.append((QRegularExpression(r'"[^"\n]*"'), _fmt(K["metin"])))
        self.rules.append((QRegularExpression(r"//[^\n]*"), _fmt(K["yorum"], italic=True)))
        self.c_start, self.c_end = QRegularExpression(r"/\*"), QRegularExpression(r"\*/")
        self.c_fmt = _fmt(K["yorum"], italic=True)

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
    VEXTYPES = ("Brain Motor MotorGroup SmartDrive DriveTrain Inertial DigitalOut Pneumatics Competition Controller Ports "
                "GearSetting Thread").split()

    def __init__(self, doc):
        super().__init__(doc)
        self.rules = [
            (QRegularExpression(r"\b(" + "|".join(self.KEYWORDS) + r")\b"), _fmt(K["anahtar"], True)),
            (QRegularExpression(r"\b(" + "|".join(self.VEXTYPES) + r")\b"), _fmt(K["tur"], True)),
            (QRegularExpression(r"\b[A-Z][A-Z0-9_]{1,}\b"), _fmt(K["sabit"])),
            (QRegularExpression(r"\b\w+(?=\()"), _fmt(K["fonksiyon"])),
            (QRegularExpression(r"\b\d+(\.\d+)?\b"), _fmt(K["sayi"])),
            (QRegularExpression(r"'[^'\n]*'|\"[^\"\n]*\""), _fmt(K["metin"])),
            (QRegularExpression(r"#[^\n]*"), _fmt(K["yorum"], italic=True)),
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


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        f = QFont("Consolas", 10)
        f.setStyleHint(QFont.Monospace)
        self.setFont(f)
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
        return 10 + self.fontMetrics().horizontalAdvance("9") * max(3, len(str(self.blockCount())))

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
                p.setPen(QColor(tema.HATA) if line == self.err_line else (QColor("#ffffff") if line == self.run_line else QColor("#6e7681")))
                p.drawText(0, top, self.area.width() - 5, h, Qt.AlignRight, str(line))
            b = b.next()
            top += h
            n += 1

    # ---------------------------------------------------------- vurgular
    def set_marks(self, run_line=None, err_line=None, follow=True):
        if run_line == self.run_line and err_line == self.err_line:
            return
        self.run_line, self.err_line = run_line, err_line
        sels = []
        for line, col in ((err_line, KIRMIZI), (run_line, SARI)):
            if not line:
                continue
            blk = self.document().findBlockByNumber(line - 1)
            if not blk.isValid():
                continue
            s = QTextEdit.ExtraSelection()
            s.format.setBackground(col)
            s.format.setProperty(QTextFormat.FullWidthSelection, True)
            s.cursor = QTextCursor(blk)
            sels.append(s)
        self.setExtraSelections(sels)
        target = run_line or err_line
        if follow and target:
            self._show_line(target)
        self.area.update()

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
