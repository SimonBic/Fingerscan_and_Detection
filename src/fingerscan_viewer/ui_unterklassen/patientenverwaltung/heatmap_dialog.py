from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QWidget,
    QLabel,
    QCheckBox,
    QScrollArea,
    QFrame,
    QDialogButtonBox)

import konstanten as k
from logik.patientenordner import markierte_scans, untersuchung_meta, untersuchung_text
from ui_unterklassen.patientenverwaltung.scan_name_dialog import digitus_knoepfe


class HeatmapDialog(QDialog):
    #Vor der 2D- und 3D-Heatmap: fuer welchen Finger, und welche seiner
    #Markierungen. Oben D1 bis D5, waehlbar nur Finger mit Markierungen.
    #Darunter je Untersuchung die markierten Scans dieses Fingers, alle
    #angehakt.

    def __init__(self, eltern, titel, struktur, vorauswahl=None, ohne_digitus=0):
        super().__init__(eltern)
        self.setWindowTitle(titel)
        self.setMinimumSize(k.HEATMAP_DIALOG_BREITE, k.HEATMAP_DIALOG_HOEHE)
        self._struktur = struktur
        self._haken = []            # (checkbox, scan)

        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(20, 18, 20, 14)
        aussen.setSpacing(10)

        aussen.addWidget(QLabel("Für welchen Finger?"))
        zeile = QHBoxLayout()
        zeile.setSpacing(6)
        self.digitus_gruppe = digitus_knoepfe(zeile, self)
        aussen.addLayout(zeile)
        for digitus in k.DIGITUS_NAMEN:
            knopf = self.digitus_gruppe.button(digitus)
            if not markierte_scans(struktur, digitus):
                knopf.setEnabled(False)
                knopf.setToolTip(f"{knopf.toolTip()}\nNoch keine Markierung an diesem Finger")

        if ohne_digitus:
            hinweis = QLabel(
                f"{ohne_digitus} isolierte(r) Finger ohne Digitus. Er fehlt hier, bis er per "
                "Rechtsklick auf sein Piktogramm ('Name / Digitus ändern') nachgetragen ist.")
            hinweis.setObjectName("heatmap_hinweis")
            hinweis.setWordWrap(True)
            aussen.addWidget(hinweis)

        aussen.addWidget(QLabel("Diese Markierungen gehen ein:"))
        self.bereich = QScrollArea()
        self.bereich.setWidgetResizable(True)
        self.bereich.setFrameShape(QFrame.StyledPanel)
        aussen.addWidget(self.bereich, stretch=1)

        self.knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.knoepfe.button(QDialogButtonBox.Ok).setText("Erstellen")
        self.knoepfe.accepted.connect(self.accept)
        self.knoepfe.rejected.connect(self.reject)
        aussen.addWidget(self.knoepfe)

        # Die Beschriftungen haben sonst die 25px aus dem globalen QLabel-Stil
        for label in self.findChildren(QLabel):
            label.setStyleSheet("font-size: 14px;")

        self.digitus_gruppe.idToggled.connect(lambda _id, an: an and self._liste_bauen())
        start = vorauswahl if vorauswahl in k.DIGITUS_NAMEN and markierte_scans(struktur, vorauswahl) else None
        if start is None:
            start = next((d for d in k.DIGITUS_NAMEN if markierte_scans(struktur, d)), None)
        if start is not None:
            self.digitus_gruppe.button(start).setChecked(True)
        self._liste_bauen()

    def _liste_bauen(self):
        self._haken = []
        inhalt = QWidget()
        spalte = QVBoxLayout(inhalt)
        spalte.setAlignment(Qt.AlignTop)
        digitus = self.digitus()
        if digitus is None:
            leer = QLabel("Noch keine markierten Scans an einem isolierten Finger mit Digitus.")
            leer.setWordWrap(True)
            spalte.addWidget(leer)
        else:
            for untersuchung, scans in markierte_scans(self._struktur, digitus).items():
                kopf = QLabel(untersuchung_text(untersuchung_meta(self._struktur[untersuchung])) or untersuchung)
                kopf.setObjectName("heatmap_untersuchung")
                spalte.addWidget(kopf)
                for scan in scans:
                    haken = QCheckBox(scan.name or k.SCAN_TYP_NAME[scan.typ])
                    haken.setChecked(True)
                    haken.setToolTip(str(scan.pfad))
                    haken.toggled.connect(self._knopf_pruefen)
                    spalte.addWidget(haken)
                    self._haken.append((haken, scan))
        for label in inhalt.findChildren(QLabel):
            label.setStyleSheet("font-size: 14px;" + ("font-weight: 600;" if label.objectName() else ""))
        alt = self.bereich.takeWidget()
        if alt is not None:
            alt.deleteLater()
        self.bereich.setWidget(inhalt)
        self._knopf_pruefen()

    def _knopf_pruefen(self):
        self.knoepfe.button(QDialogButtonBox.Ok).setEnabled(bool(self.auswahl()))

    def digitus(self):
        gewaehlt = self.digitus_gruppe.checkedId()
        return gewaehlt if gewaehlt in k.DIGITUS_NAMEN else None

    def auswahl(self):
        # Die angehakten markierten Scans, in der Reihenfolge der Untersuchungen
        return [scan for haken, scan in self._haken if haken.isChecked()]
