from PySide6.QtCore import Qt, QSize, QRect
from PySide6.QtGui import QIcon, QPainter, QPixmap, QColor
from PySide6.QtWidgets import QToolButton

import konstanten as k


# Farben wie QToolButton#kopf_knopf in theme.py, damit das Icon zu "?" und
# ">_" daneben passt
FARBE = "#555555"
FARBE_HOVER = "#333333"
FARBE_GESPERRT = "#A0A6AE"


class IconKopfKnopf(QToolButton):
    #Knopf oben rechts mit einem SVG statt Text, z.B. das Zahnrad. Als
    #Textzeichen "⚙" kaeme es aus einer Ersatzschrift, Latin Modern hat es
    #nicht, und unter Windows saehe es ganz anders aus als unter Linux. Das
    #SVG wird in der Farbe der Textknoepfe daneben gemalt, beim Ueberfahren
    #dunkler wie diese.

    def __init__(self, icon_datei, groesse, eltern=None):
        super().__init__(eltern)
        self.setObjectName("kopf_knopf")
        self._icon = QIcon(str(k.ICON_ORDNER / icon_datei))
        self._groesse = groesse
        # Sonst kommt beim Ueberfahren kein Neuzeichnen
        self.setAttribute(Qt.WA_Hover)

    def _farbe(self):
        if not self.isEnabled():
            return QColor(FARBE_GESPERRT)
        return QColor(FARBE_HOVER if self.underMouse() else FARBE)

    def paintEvent(self, event):
        # Das SVG in der gewuenschten Groesse holen und einfaerben: ueberall,
        # wo es nicht durchsichtig ist, die Farbe drueber
        dpr = self.devicePixelRatioF()
        vorlage = self._icon.pixmap(QSize(self._groesse, self._groesse), dpr)
        bild = QPixmap(vorlage.size())
        bild.setDevicePixelRatio(vorlage.devicePixelRatio())
        bild.fill(Qt.transparent)
        faerber = QPainter(bild)
        faerber.drawPixmap(0, 0, vorlage)
        faerber.setCompositionMode(QPainter.CompositionMode_SourceIn)
        faerber.fillRect(QRect(0, 0, bild.width(), bild.height()), self._farbe())
        faerber.end()

        maler = QPainter(self)
        maler.setRenderHint(QPainter.SmoothPixmapTransform)
        breite = round(bild.width() / bild.devicePixelRatio())
        hoehe = round(bild.height() / bild.devicePixelRatio())
        maler.drawPixmap((self.width() - breite) // 2, (self.height() - hoehe) // 2, bild)
