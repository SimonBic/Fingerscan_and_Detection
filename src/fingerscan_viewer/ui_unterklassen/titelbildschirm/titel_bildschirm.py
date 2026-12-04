from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QStackedWidget)

from ui_unterklassen.titelbildschirm.netzhintergrund import NetzHintergrund
from ui_unterklassen.titelbildschirm.menue_seite import MenueSeite
from ui_unterklassen.titelbildschirm.patienten_seite import PatientenSeite
from ui_unterklassen.hilfe.how_to_seite import HowToSeite


class TitelBildschirm(QWidget):
    #meldet nur per Signal, was geklickt wurde.

    software_starten = Signal()
    root_ordner_bearbeiten = Signal()
    patient_gewaehlt = Signal(object)
    neuer_patient = Signal()

    def __init__(self, root_ordner="", groesse=None, eltern=None):
        # groesse wird an die Patientenseite durchgereicht, siehe dort
        super().__init__(eltern)
        aussen = QVBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)

        self.hintergrund = NetzHintergrund()
        aussen.addWidget(self.hintergrund)

        # Seiten liegen durchsichtig auf dem Netz
        auf_netz = QVBoxLayout(self.hintergrund)
        auf_netz.setContentsMargins(0, 0, 0, 0)
        self.seiten = QStackedWidget()
        self.seiten.setObjectName("titel_stapel")
        auf_netz.addWidget(self.seiten)

        self.menue = MenueSeite()
        self.howto = HowToSeite()
        self.patienten = PatientenSeite(groesse)
        self.seiten.addWidget(self.menue)
        self.seiten.addWidget(self.howto)
        self.seiten.addWidget(self.patienten)

        self.menue.knopf_start.clicked.connect(self.software_starten)
        self.menue.knopf_root.clicked.connect(self.root_ordner_bearbeiten)
        self.menue.knopf_howto.clicked.connect(self._zeige_howto)
        self.howto.knopf_zurueck.clicked.connect(self.zeige_menue)
        self.patienten.knopf_zurueck.clicked.connect(self.zeige_menue)
        self.patienten.patient_gewaehlt.connect(self.patient_gewaehlt)
        self.patienten.neuer_patient.connect(self.neuer_patient)

        self.setze_root_ordner(root_ordner)

    def _zeige_howto(self):
        self.howto.lade_anleitung()
        self.seiten.setCurrentWidget(self.howto)

    def zeige_menue(self):
        self.seiten.setCurrentWidget(self.menue)

    def zeige_patienten(self, root_ordner):
        self.patienten.aktualisieren(root_ordner)
        self.seiten.setCurrentWidget(self.patienten)

    def setze_root_ordner(self, pfad):
        self.menue.setze_root_ordner(pfad)
