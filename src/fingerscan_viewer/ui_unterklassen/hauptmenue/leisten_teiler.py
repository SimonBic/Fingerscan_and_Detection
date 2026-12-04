from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QColor
from PySide6.QtWidgets import QSplitter, QSplitterHandle

import konstanten as k


class LeistenGriff(QSplitterHandle):
    #Der blaue Strich zwischen Viewer und Leiste. Daran laesst sich die
    #Leiste nach oben ziehen. Der Bereich zum Greifen ist etwas hoeher als
    #der Strich, die Lasche in der Mitte zeigt, dass man hier ziehen kann.

    def __init__(self, ausrichtung, teiler):
        super().__init__(ausrichtung, teiler)
        self.setToolTip("Ziehen, um die Leiste mit den Untersuchungen größer oder kleiner zu machen")
        self._ueber = False

    def enterEvent(self, event):
        self._ueber = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._ueber = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        maler = QPainter(self)
        breite, hoehe = self.width(), self.height()
        maler.fillRect(0, 0, breite, hoehe, QColor(k.LADE_HINTERGRUND))
        blau = QColor("#3A73AD" if self._ueber else "#4A90D9")
        # Der Strich unten, direkt ueber der weissen Leiste
        strich = k.VERWALTUNG_STRICH
        maler.fillRect(0, hoehe - strich, breite, strich, blau)
        # Lasche in der Mitte, eckig wie die Leiste
        lasche = k.LEISTE_GRIFF_BREITE
        maler.fillRect((breite - lasche) // 2, 0, lasche, hoehe, blau)


class LeistenTeiler(QSplitter):
    #Senkrechter Splitter mit dem LeistenGriff als Trenner

    def __init__(self, eltern=None):
        super().__init__(Qt.Vertical, eltern)
        self.setHandleWidth(k.LEISTE_GRIFF_HOEHE)
        self.setChildrenCollapsible(False)

    def createHandle(self):
        return LeistenGriff(self.orientation(), self)
