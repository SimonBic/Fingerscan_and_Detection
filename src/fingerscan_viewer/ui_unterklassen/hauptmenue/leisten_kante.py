from PySide6.QtCore import Qt, QPointF, Signal
from PySide6.QtGui import QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import QWidget, QAbstractButton

import konstanten as k


class PfeilKnopf(QAbstractButton):
    #Blaue Lasche mit einem Pfeil, der zeigt, wohin die Leiste beim Klick
    #faehrt. Unten "^" solange sie klein ist, umgedreht wenn sie offen ist.
    #Links (senkrecht) "‹" solange sie offen ist, sonst "›".

    def __init__(self, eltern=None, senkrecht=False):
        super().__init__(eltern)
        self.offen = False
        self.senkrecht = senkrecht
        self.setCursor(Qt.PointingHandCursor)
        # Sonst kommt beim Ueberfahren kein Neuzeichnen und der Hover fehlt
        self.setAttribute(Qt.WA_Hover)
        if senkrecht:
            self.setFixedSize(k.LEISTE_KANTE_HOEHE, k.LEISTE_PFEIL_BREITE)
        else:
            self.setFixedSize(k.LEISTE_PFEIL_BREITE, k.LEISTE_KANTE_HOEHE)

    def paintEvent(self, event):
        maler = QPainter(self)
        maler.setRenderHint(QPainter.Antialiasing)
        breite, hoehe = self.width(), self.height()
        if not self.isEnabled():
            # Gesperrt, z.B. die Leiste links in den Untermenues
            farbe = "#C7CDD4"
        else:
            farbe = "#3A73AD" if self.underMouse() else "#4A90D9"
        maler.fillRect(0, 0, breite, hoehe, QColor(farbe))
        stift = QPen(QColor("#FFFFFF"), 2)
        stift.setCapStyle(Qt.RoundCap)
        stift.setJoinStyle(Qt.RoundJoin)
        maler.setPen(stift)
        mitte_x, mitte_y = breite / 2, hoehe / 2
        # Nach der schmalen Seite der Lasche, dann ist der Pfeil in beiden
        # Richtungen gleich gross
        dicke = min(breite, hoehe)
        halb_breit, halb_hoch = dicke * 0.4, dicke * 0.2
        if self.senkrecht:
            # Spitze nach links, wenn die Leiste offen ist und beim Klick schmal wird
            richtung = -1 if self.offen else 1
            punkte = [(-richtung * halb_hoch, -halb_breit), (richtung * halb_hoch, 0),
                      (-richtung * halb_hoch, halb_breit)]
        else:
            richtung = 1 if self.offen else -1
            punkte = [(-halb_breit, -richtung * halb_hoch), (0, richtung * halb_hoch),
                      (halb_breit, -richtung * halb_hoch)]
        maler.drawPolyline(QPolygonF([QPointF(mitte_x + x, mitte_y + y) for x, y in punkte]))


class LeistenKante(QWidget):
    #Der Streifen zwischen Viewer und Leiste mit dem blauen Strich an der
    #Leiste und in der Mitte dem Pfeil-Knopf. seite="unten" liegt waagrecht
    #ueber der Zeitleiste, seite="links" senkrecht rechts neben der
    #Knopfleiste. Beide Leisten haben nur zwei Groessen, der Knopf schaltet
    #um. Meldet nur per Signal, das HauptFenster faehrt die Leiste.

    umschalten = Signal()

    def __init__(self, eltern=None, seite="unten"):
        super().__init__(eltern)
        self.seite = seite
        if seite == "links":
            self.setFixedWidth(k.LEISTE_KANTE_HOEHE)
        else:
            self.setFixedHeight(k.LEISTE_KANTE_HOEHE)
        self.knopf = PfeilKnopf(self, senkrecht=(seite == "links"))
        self.knopf.clicked.connect(self.umschalten)
        self.setze_offen(False)

    def setze_offen(self, offen, gesperrt=False):
        # gesperrt: der Knopf ist grau und schaltet nicht, z.B. links im Untermenue
        self.knopf.offen = offen
        self.knopf.setEnabled(not gesperrt)
        if self.seite == "links":
            if gesperrt:
                tipp = "In den Untermenüs bleibt die Leiste offen"
            elif offen:
                tipp = "Leiste schmal machen, dann sind nur die Icons zu sehen"
            else:
                tipp = "Leiste aufklappen, dann stehen die Namen neben den Icons"
        else:
            tipp = ("Leiste wieder verkleinern" if offen
                    else "Leiste vergrößern, dann ist der ganze Baum der Untersuchungen zu sehen")
        self.knopf.setToolTip(tipp)
        self.knopf.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.seite == "links":
            self.knopf.move(0, (self.height() - self.knopf.height()) // 2)
        else:
            self.knopf.move((self.width() - self.knopf.width()) // 2, 0)

    def paintEvent(self, event):
        maler = QPainter(self)
        maler.fillRect(self.rect(), QColor(k.LADE_HINTERGRUND))
        # Der Strich direkt an der weissen Leiste: unten bzw. links
        strich = k.VERWALTUNG_STRICH
        if self.seite == "links":
            maler.fillRect(0, 0, strich, self.height(), QColor("#4A90D9"))
        else:
            maler.fillRect(0, self.height() - strich, self.width(), strich, QColor("#4A90D9"))
