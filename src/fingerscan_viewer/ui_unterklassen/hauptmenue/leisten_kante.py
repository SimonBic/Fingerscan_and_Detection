from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import QWidget, QAbstractButton

import konstanten as k


class PfeilKnopf(QAbstractButton):
    #Blaue Lasche mit einem Pfeil, der zeigt, wohin die Leiste beim Klick
    #faehrt: "^" solange sie klein ist, umgedreht wenn sie offen ist

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.offen = False
        self.setCursor(Qt.PointingHandCursor)
        # Sonst kommt beim Ueberfahren kein Neuzeichnen und der Hover fehlt
        self.setAttribute(Qt.WA_Hover)
        self.setFixedSize(k.LEISTE_PFEIL_BREITE, k.LEISTE_KANTE_HOEHE)

    def paintEvent(self, event):
        maler = QPainter(self)
        maler.setRenderHint(QPainter.Antialiasing)
        breite, hoehe = self.width(), self.height()
        maler.fillRect(0, 0, breite, hoehe, QColor("#3A73AD" if self.underMouse() else "#4A90D9"))
        stift = QPen(QColor("#FFFFFF"), 2)
        stift.setCapStyle(Qt.RoundCap)
        stift.setJoinStyle(Qt.RoundJoin)
        maler.setPen(stift)
        mitte_x, mitte_y = breite / 2, hoehe / 2
        halb_breit, halb_hoch = hoehe * 0.4, hoehe * 0.2
        richtung = 1 if self.offen else -1
        maler.drawPolyline(QPolygonF([
            QPointF(mitte_x - halb_breit, mitte_y - richtung * halb_hoch),
            QPointF(mitte_x, mitte_y + richtung * halb_hoch),
            QPointF(mitte_x + halb_breit, mitte_y - richtung * halb_hoch)]))


class LeistenKante(QWidget):
    #Der Streifen zwischen Viewer und Leiste: unten der blaue Strich, in der
    #Mitte der Pfeil-Knopf. Die Leiste hat nur zwei Hoehen, klein und offen,
    #der Knopf schaltet um. Meldet nur per Signal, das HauptFenster faehrt
    #die Leiste.

    umschalten = Signal()

    def __init__(self, eltern=None):
        super().__init__(eltern)
        self.setFixedHeight(k.LEISTE_KANTE_HOEHE)
        self.knopf = PfeilKnopf(self)
        self.knopf.clicked.connect(self.umschalten)
        self.setze_offen(False)

    def setze_offen(self, offen):
        self.knopf.offen = offen
        self.knopf.setToolTip("Leiste wieder verkleinern" if offen
                              else "Leiste vergrößern, dann ist der ganze Baum der Untersuchungen zu sehen")
        self.knopf.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.knopf.move((self.width() - self.knopf.width()) // 2, 0)

    def paintEvent(self, event):
        maler = QPainter(self)
        maler.fillRect(self.rect(), QColor(k.LADE_HINTERGRUND))
        # Der Strich unten, direkt ueber der weissen Leiste
        strich = k.VERWALTUNG_STRICH
        maler.fillRect(0, self.height() - strich, self.width(), strich, QColor("#4A90D9"))
