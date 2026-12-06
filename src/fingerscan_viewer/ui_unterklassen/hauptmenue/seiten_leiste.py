from PySide6.QtCore import Qt, QPoint, QPointF, QRect, QSize, QEvent
from PySide6.QtGui import QIcon, QColor, QPalette, QTextLayout, QTextOption
from PySide6.QtWidgets import QPushButton, QSizePolicy, QStyle, QStyleOptionButton, QStylePainter, QWidget

import konstanten as k


# Farben der oberen Linie, die das Feld selbst malt. Muessen zu
# QPushButton#seiten_knopf in theme.py passen, dort steht die Linie unten.
RAND_FARBE = "#4A90D9"
RAND_FARBE_HOVER = "#6AA8E8"
RAND_FARBE_GEDRUECKT = "#3A73AD"
RAND_FARBE_GESPERRT = "#C7CDD4"


class SeitenKnopf(QPushButton):
    #Ein Feld der Leiste links, so breit wie die Leiste: links der Name,
    #rechts das Icon. Ist die Leiste schmal, bleibt allein das Icon zu sehen.
    #Hintergrund und Linie unten kommen aus dem Theme, Text und Icon malt das
    #Feld selbst, sonst stuende der Text mittig und das Icon links davon.

    # Malt eine Linie unten. Darauf schaut das Feld darunter, ob es oben
    # selbst eine Linie braucht.
    hat_rahmen = True

    def __init__(self, text, icon_datei=None, eltern=None):
        super().__init__(text, eltern)
        self.setObjectName("seiten_knopf")
        self._icon = QIcon(str(k.ICON_ORDNER / icon_datei)) if icon_datei else None
        # Breite im offenen Zustand. Danach richtet sich der Umbruch des
        # Textes, beim Zuklappen bleibt er so und der Text verschwindet nur
        # unter dem Icon, statt bei jeder Breite neu umzubrechen.
        self.volle_breite = k.SEITEN_FELD_BREITE
        # Seitenlaenge des Quadrats rechts mit dem Icon, schmal ist das die
        # ganze Breite. Meist so hoch wie das Feld, nur der lange
        # Patientenname macht sein Feld hoeher.
        self.quadrat = k.SEITEN_FELD_HOEHE
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._hoehe_setzen()

    def setze_groesse(self, breite, hoehe):
        # Kommt von _seiten_widget_groesse_setzen, schon skaliert
        self.volle_breite = breite
        self.quadrat = hoehe
        self._hoehe_setzen()
        self.updateGeometry()
        self.update()

    def ohne_linie(self):
        # Fuer 'Patient wechseln': keine Linie oben und unten. Die Linie unten
        # nimmt theme.py ueber die Eigenschaft weg, die oben malt das Feld
        # dann nicht mehr, und das Feld darunter malt seine eigene.
        self.hat_rahmen = False
        self.setProperty("ohne_linie", True)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def _hoehe_setzen(self):
        self.setFixedHeight(self.quadrat)

    def sizeHint(self):
        return QSize(self.volle_breite, self.height())

    def minimumSizeHint(self):
        # Schmaler als das Quadrat mit dem Icon wird es nie
        return QSize(self.quadrat, self.height())

    def _faktor(self):
        # Das Quadrat ist schon mit "Knöpfe links" skaliert, Icon und Raender
        # wachsen im selben Verhaeltnis mit
        return self.quadrat / k.SEITEN_FELD_HOEHE

    def _icon_platz(self):
        # Von der rechten Kante bis zum linken Rand des Icons
        if self._icon is None:
            return 0
        icon = round(k.SEITEN_ICON * self._faktor())
        return (self.quadrat + icon) // 2

    def _text_masse(self):
        # (linker Rand, Breite des Textes bei offener Leiste, Luecke vor dem
        # Icon bzw. vor dem rechten Rand)
        text_rand = round(k.SEITEN_TEXT_RAND * self._faktor())
        icon_platz = self._icon_platz()
        luecke = text_rand // 2 if icon_platz else text_rand
        return text_rand, max(1, self.volle_breite - text_rand - icon_platz - luecke), luecke

    def _feld_darueber(self):
        # Liegt direkt ueber diesem Feld eines mit Linie unten, ist die Linie
        # dazwischen schon da. Ausgeblendete Felder findet childAt nicht.
        fenster = self.window()
        punkt = self.mapTo(fenster, QPoint(self.width() // 2, -1))
        widget = fenster.childAt(punkt)
        while widget is not None and widget is not fenster:
            if isinstance(widget, SeitenKnopf):
                return widget.hat_rahmen
            widget = widget.parentWidget()
        return False

    def _rand_farbe(self):
        if not self.isEnabled():
            return QColor(RAND_FARBE_GESPERRT)
        if self.isDown():
            return QColor(RAND_FARBE_GEDRUECKT)
        if self.underMouse():
            return QColor(RAND_FARBE_HOVER)
        return QColor(RAND_FARBE)

    def paintEvent(self, event):
        maler = QStylePainter(self)
        option = QStyleOptionButton()
        self.initStyleOption(option)
        # Nur Hintergrund und Linie aus dem Theme, ohne Text und Icon
        maler.drawControl(QStyle.CE_PushButtonBevel, option)

        breite, hoehe = self.width(), self.height()
        if self.hat_rahmen and not self._feld_darueber():
            maler.fillRect(0, 0, breite, k.SEITEN_RAHMEN, self._rand_farbe())

        if self._icon is not None:
            icon = round(k.SEITEN_ICON * self._faktor())
            # Immer im Quadrat ganz rechts, schmal ist das das ganze Feld
            icon_rechteck = QRect(breite - (self.quadrat + icon) // 2, (hoehe - icon) // 2, icon, icon)
            modus = QIcon.Normal if self.isEnabled() else QIcon.Disabled
            self._icon.paint(maler, icon_rechteck, Qt.AlignCenter, modus)

        # Der Text wird fuer die volle Breite gesetzt und nur abgeschnitten,
        # wo gerade das Icon beginnt
        text_rand, text_breite, luecke = self._text_masse()
        sichtbar_bis = breite - self._icon_platz() - luecke
        if sichtbar_bis <= text_rand:
            return
        gruppe = QPalette.Normal if self.isEnabled() else QPalette.Disabled
        maler.setPen(self.palette().color(gruppe, QPalette.ButtonText))
        maler.setClipRect(QRect(0, 0, sichtbar_bis, hoehe))
        self._text_malen(maler, QRect(text_rand, 0, text_breite, hoehe))

    def _text_malen(self, maler, rechteck):
        zeilen = "\n".join(zeile.strip() for zeile in self.text().split("\n"))
        maler.drawText(rechteck, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWordWrap, zeilen)

    def text_passt(self):
        # Fuer den Test: passt der umgebrochene Text in Breite und Hoehe?
        _, text_breite, _ = self._text_masse()
        zeilen = "\n".join(zeile.strip() for zeile in self.text().split("\n"))
        noetig = self.fontMetrics().boundingRect(
            QRect(0, 0, text_breite, 10000), Qt.AlignLeft | Qt.TextWordWrap, zeilen)
        return noetig.width() <= text_breite and noetig.height() <= self.height() - 2 * k.SEITEN_RAHMEN, noetig, text_breite


class SeitenAbstand(QWidget):
    #Luecke in der Leiste links, z.B. unter 'Patient wechseln'. So hoch wie
    #gewuenscht, solange Platz ist. Wird es eng, z.B. auf einem Laptop oder in
    #einem langen Untermenue, schrumpft sie bis auf ein Zehntel, bevor die
    #Leiste scrollen muss.

    def __init__(self, hoehe, eltern=None):
        super().__init__(eltern)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        self._hoehe = hoehe

    def setze_hoehe(self, hoehe):
        # Kommt von _seiten_widget_groesse_setzen, schon skaliert
        self._hoehe = hoehe
        self.updateGeometry()

    def sizeHint(self):
        return QSize(0, self._hoehe)

    def minimumSizeHint(self):
        return QSize(0, max(1, self._hoehe // 10))


class SeitenFeld(SeitenKnopf):
    #Nur eine Anzeige ohne Rahmen, der Name des Patienten mit dem Icon rechts.
    #Ein zu langer Name bricht um, zur Not auch mitten im Wort (Ordnernamen
    #haben oft keine Leerzeichen), und das Feld wird dafuer hoeher. Klicks
    #gehen ins Leere, der Tooltip bleibt.

    hat_rahmen = False

    def __init__(self, text, icon_datei=None, eltern=None):
        super().__init__(text, icon_datei, eltern)
        self.setFocusPolicy(Qt.NoFocus)

    def setText(self, text):
        super().setText(text)
        self._hoehe_setzen()

    def changeEvent(self, event):
        # Die Schriftgroesse kommt aus dem Stylesheet, danach neu messen
        super().changeEvent(event)
        if event.type() == QEvent.FontChange:
            self._hoehe_setzen()

    def _umbruch(self, breite):
        # Setzt den Text in Zeilen der gegebenen Breite. Gibt das Layout und
        # seine Hoehe zurueck.
        layout = QTextLayout(self.text(), self.font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        hoehe = 0.0
        layout.beginLayout()
        while True:
            zeile = layout.createLine()
            if not zeile.isValid():
                break
            zeile.setLineWidth(breite)
            zeile.setPosition(QPointF(0, hoehe))
            hoehe += zeile.height()
        layout.endLayout()
        return layout, hoehe

    def _hoehe_setzen(self):
        # Mindestens so hoch wie die anderen Felder, bei langem Namen hoeher
        text_rand, text_breite, _ = self._text_masse()
        _, text_hoehe = self._umbruch(text_breite)
        self.setFixedHeight(max(self.quadrat, round(text_hoehe) + 2 * text_rand))

    def _text_malen(self, maler, rechteck):
        layout, hoehe = self._umbruch(rechteck.width())
        layout.draw(maler, QPointF(rechteck.x(), rechteck.y() + (rechteck.height() - hoehe) / 2))

    def mousePressEvent(self, event):
        event.ignore()

    def mouseReleaseEvent(self, event):
        event.ignore()
