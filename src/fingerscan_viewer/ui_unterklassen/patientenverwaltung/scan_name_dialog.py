from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QButtonGroup,
    QDialogButtonBox,
    QMessageBox)

import konstanten as k


def digitus_knoepfe(zeile, eltern=None):
    # Fuenf umschaltbare Knoepfe D1 bis D5, hoechstens einer gedrueckt. Auch
    # fuer den Heatmap-Dialog. Gibt die QButtonGroup zurueck, die id ist der
    # Digitus.
    gruppe = QButtonGroup(eltern)
    gruppe.setExclusive(True)
    for digitus, name in k.DIGITUS_NAMEN.items():
        knopf = QPushButton(f"D{digitus}\n{name}")
        knopf.setObjectName("digitus_knopf")
        knopf.setCheckable(True)
        knopf.setMinimumSize(k.DIGITUS_KNOPF_BREITE, k.DIGITUS_KNOPF_HOEHE)
        knopf.setToolTip(f"Digitus {digitus}: {name}")
        gruppe.addButton(knopf, digitus)
        zeile.addWidget(knopf)
    return gruppe


class ScanNameDialog(QDialog):
    #Kommt nach jedem Speichern eines isolierten, markierten oder vermessenen
    #Scans und beim Rechtsklick 'Name / Digitus ändern'. Der Name steht in der
    #Zeitleiste unter dem Typ. Beim isolierten Finger zusaetzlich der Digitus,
    #alles darunter erbt ihn.

    def __init__(self, eltern, titel, typ, name, digitus=None):
        super().__init__(eltern)
        self.setWindowTitle(titel)
        # Breit genug fuer die fuenf Finger-Knoepfe nebeneinander
        self.setMinimumWidth(k.SCAN_NAME_DIALOG_BREITE)
        self._typ = typ
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(20, 18, 20, 14)
        aussen.setSpacing(10)

        aussen.addWidget(QLabel("Name des Scans:"))
        self.name = QLineEdit(name)
        self.name.setMaxLength(k.SCAN_NAME_MAX)
        self.name.setPlaceholderText(k.SCAN_TYP_NAME[typ])
        # Alles markiert, dann ersetzt Tippen den Vorschlag
        self.name.selectAll()
        aussen.addWidget(self.name)

        self.digitus_gruppe = None
        if typ == "isoliert":
            aussen.addWidget(QLabel("Welcher Finger ist das?"))
            zeile = QHBoxLayout()
            zeile.setSpacing(6)
            self.digitus_gruppe = digitus_knoepfe(zeile, self)
            if digitus in k.DIGITUS_NAMEN:
                self.digitus_gruppe.button(digitus).setChecked(True)
            aussen.addLayout(zeile)

        knoepfe = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        knoepfe.button(QDialogButtonBox.Ok).setText("Speichern")
        knoepfe.accepted.connect(self.accept)
        knoepfe.rejected.connect(self.reject)
        aussen.addWidget(knoepfe)

        # Die Beschriftungen haben sonst die 25px aus dem globalen QLabel-Stil
        for label in self.findChildren(QLabel):
            label.setStyleSheet("font-size: 14px;")
        self.name.setFocus()

    def werte(self):
        # (name, digitus), digitus nur beim isolierten Finger, sonst None
        name = self.name.text().strip() or k.SCAN_TYP_NAME[self._typ]
        digitus = None
        if self.digitus_gruppe is not None and self.digitus_gruppe.checkedId() in k.DIGITUS_NAMEN:
            digitus = self.digitus_gruppe.checkedId()
        return name, digitus

    def accept(self):
        # Ohne Digitus taucht der Finger bei keiner Heatmap auf. Nur
        # nachfragen, nicht erzwingen, er laesst sich spaeter nachtragen.
        if self.digitus_gruppe is not None and self.werte()[1] is None:
            antwort = QMessageBox.question(
                self, self.windowTitle(),
                "Es ist kein Finger gewählt. Ohne Digitus taucht dieser Scan bei den "
                "Heatmaps nicht auf, er lässt sich später per Rechtsklick nachtragen.\n\n"
                "Trotzdem ohne Digitus speichern?")
            if antwort != QMessageBox.Yes:
                return
        super().accept()
