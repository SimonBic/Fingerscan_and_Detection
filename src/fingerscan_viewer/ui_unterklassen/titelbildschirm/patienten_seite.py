from pathlib import Path

from PySide6.QtCore import Qt, QEvent, QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QLineEdit,
    QPushButton,
    QToolButton,
    QScrollArea,
    QGridLayout,
    QVBoxLayout,
    QHBoxLayout)

import konstanten as k
from logik.patientenordner import patienten_auflisten, patient_zusammenfassung


class PatientenSeite(QWidget):
    #Hier wird der Patient gewaehlt, bevor die eigentliche Software aufgeht.
    #Danach ist nur noch dieser Patient offen, die anderen gibt es erst
    #wieder ueber 'Patient wechseln'. Meldet nur per Signal, was geklickt
    #wurde, wie der Rest vom Title Screen. Gebaut wie die HowToSeite: eine
    #Karte auf dem Netz.

    patient_gewaehlt = Signal(object)
    neuer_patient = Signal()

    def __init__(self, groesse, eltern=None):
        # groesse(wert, gruppe) rechnet eine Groesse bei 100 % auf die
        # eingestellte Knopfgroesse um, siehe HauptFenster._skaliert
        super().__init__(eltern)
        self.setObjectName("titel_seite")
        self._groesse = groesse
        self._kacheln = []          # (name klein, knopf)
        self._neu_kachel = None

        # Eine breite Spalte in der Mitte, von ganz oben bis ganz unten, ohne
        # Rand nach aussen und ohne runde Ecken. Links und rechts davon
        # bleibt das Netz zu sehen.
        aussen = QHBoxLayout(self)
        aussen.setContentsMargins(0, 0, 0, 0)
        aussen.setSpacing(0)

        spalte = QFrame()
        spalte.setObjectName("patienten_spalte")
        innen = QVBoxLayout(spalte)
        innen.setContentsMargins(40, 36, 40, 28)
        innen.setSpacing(14)

        ueberschrift = QLabel("Patient auswählen")
        ueberschrift.setObjectName("howto_titel")
        innen.addWidget(ueberschrift)

        self.suche = QLineEdit()
        self.suche.setObjectName("patienten_suche")
        self.suche.setPlaceholderText("Patient suchen …")
        self.suche.setClearButtonEnabled(True)
        self.suche.textChanged.connect(self._filtern)
        # Enter oeffnet den Patienten, wenn die Suche nur noch einen zeigt
        self.suche.returnPressed.connect(self._einzigen_oeffnen)
        innen.addWidget(self.suche)

        self.hinweis = QLabel()
        self.hinweis.setObjectName("patienten_hinweis")
        self.hinweis.setWordWrap(True)
        self.hinweis.setVisible(False)
        innen.addWidget(self.hinweis)

        self.bereich = QScrollArea()
        self.bereich.setObjectName("patienten_bereich")
        self.bereich.setFrameShape(QFrame.NoFrame)
        self.bereich.setWidgetResizable(True)
        self.bereich.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.raster_widget = QWidget()
        self.raster_widget.setObjectName("patienten_raster")
        self.raster = QGridLayout(self.raster_widget)
        self.raster.setContentsMargins(0, 0, 0, 0)
        self.raster.setSpacing(k.KACHEL_ABSTAND)
        self.raster.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.bereich.setWidget(self.raster_widget)
        # Aendert sich die Breite der Karte, passen evtl. mehr oder weniger
        # Kacheln nebeneinander
        self.bereich.viewport().installEventFilter(self)
        innen.addWidget(self.bereich, stretch=1)

        zeile = QHBoxLayout()
        self.knopf_zurueck = QPushButton("Zurück")
        self.knopf_zurueck.setObjectName("titel_knopf")
        self.knopf_zurueck.setFixedSize(160, k.TITEL_KNOPF_HOEHE)
        zeile.addWidget(self.knopf_zurueck)
        zeile.addStretch()
        innen.addLayout(zeile)

        # Die Spalte nimmt die mittlere Haelfte der Breite, links und rechts
        # je ein Viertel Netz
        aussen.addStretch(1)
        aussen.addWidget(spalte, stretch=2)
        aussen.addStretch(1)

    def aktualisieren(self, root_ordner):
        # Bei jedem Anzeigen neu von der Platte lesen, es koennen inzwischen
        # Patienten dazugekommen sein
        # Erst verstecken, deleteLater raeumt erst beim naechsten
        # Durchlauf weg, bis dahin laegen die alten unter den neuen
        for knopf in [knopf for _, knopf in self._kacheln] + [self._neu_kachel]:
            if knopf is not None:
                self.raster.removeWidget(knopf)
                knopf.hide()
                knopf.deleteLater()
        self._kacheln = []
        self._neu_kachel = None

        if not root_ordner or not Path(root_ordner).is_dir():
            self._hinweis_zeigen("Noch kein gültiger Root-Ordner gewählt. Über 'Zurück' und "
                                 "'Root Ordner bearbeiten' den Ordner mit den Patienten wählen.")
            self.suche.setEnabled(False)
            self._anordnen()
            print("Patient selection is empty, no valid root folder")
            return

        self.suche.setEnabled(True)
        patienten = patienten_auflisten(root_ordner)
        for patient in patienten:
            info = patient_zusammenfassung(patient)
            anzahl = info["anzahl"]
            zeilen = [patient.name,
                      f"{anzahl} Untersuchung{'' if anzahl == 1 else 'en'}" if anzahl else "keine Untersuchung"]
            if info["letzte"]:
                zeilen.append(info["letzte"])
            knopf = self._kachel("person.svg", zeilen, f"{patient.name} öffnen\nOrdner: {patient}")
            knopf.clicked.connect(lambda _=False, p=patient: self.patient_gewaehlt.emit(p))
            self._kacheln.append((patient.name.lower(), knopf))

        self._neu_kachel = self._kachel("add_patient.svg", ["Neuer Patient"], "Neuen Patienten anlegen")
        self._neu_kachel.clicked.connect(self.neuer_patient)

        if patienten:
            self.hinweis.setVisible(False)
        else:
            self._hinweis_zeigen("Im Root-Ordner gibt es noch keine Patienten. Mit 'Neuer Patient' anlegen.")
        # clear() filtert und ordnet ueber textChanged, aber nur wenn vorher
        # etwas drin stand. Deshalb danach noch selbst anordnen.
        self.suche.clear()
        self._anordnen()
        self.suche.setFocus()
        print(f"Patient selection loaded with {len(patienten)} patients")

    def _hinweis_zeigen(self, text):
        self.hinweis.setText(text)
        self.hinweis.setVisible(True)

    def _kachel(self, icon_datei, zeilen, tooltip):
        # Gleich ins Raster-Widget, ohne Eltern waere eine Kachel, die die
        # Suche gerade ausblendet, beim naechsten Einblenden ein eigenes Fenster
        knopf = QToolButton(self.raster_widget)
        knopf.setObjectName("patient_kachel")
        knopf.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        icon = self._groesse(k.KACHEL_ICON, "nav")
        knopf.setIcon(QIcon(str(k.ICON_ORDNER / icon_datei)))
        knopf.setIconSize(QSize(icon, icon))
        breite = self._groesse(k.KACHEL_BREITE, "nav")
        knopf.setFixedSize(breite, self._groesse(k.KACHEL_HOEHE, "nav"))
        # Lange Namen in der Mitte kuerzen statt die Kachel zu sprengen, der
        # volle Name steht im Tooltip
        knopf.ensurePolished()
        metrik = knopf.fontMetrics()
        platz = breite - 2 * k.KACHEL_POLSTER
        knopf.setText("\n".join(metrik.elidedText(z, Qt.ElideMiddle, platz) for z in zeilen))
        knopf.setToolTip(tooltip)
        return knopf

    def _sichtbare_kacheln(self):
        # isHidden statt isVisible: solange die Seite selbst nicht zu sehen
        # ist, waere isVisible fuer jede Kachel False
        sichtbar = [knopf for _, knopf in self._kacheln if not knopf.isHidden()]
        return sichtbar + ([self._neu_kachel] if self._neu_kachel is not None else [])

    def _filtern(self, text):
        # Ohne Gross/klein, irgendwo im Namen. 'Neuer Patient' bleibt immer stehen.
        suche = text.strip().lower()
        for name, knopf in self._kacheln:
            knopf.setVisible(suche in name)
        self._anordnen()

    def _einzigen_oeffnen(self):
        treffer = [knopf for _, knopf in self._kacheln if not knopf.isHidden()]
        if len(treffer) == 1:
            treffer[0].click()

    def _anordnen(self):
        # So viele Spalten, wie Kacheln nebeneinander in die Karte passen.
        # removeWidget statt takeAt: das von PySide zurueckgegebene Item nimmt
        # beim Aufraeumen dem Knopf sein Eltern-Widget weg.
        for _, knopf in self._kacheln:
            self.raster.removeWidget(knopf)
        if self._neu_kachel is not None:
            self.raster.removeWidget(self._neu_kachel)
        kacheln = self._sichtbare_kacheln()
        if not kacheln:
            return
        abstand = self.raster.spacing()
        breite = kacheln[0].width()
        spalten = max(1, (self.bereich.viewport().width() + abstand) // (breite + abstand))
        for nummer, knopf in enumerate(kacheln):
            self.raster.addWidget(knopf, nummer // spalten, nummer % spalten)

    def eventFilter(self, obj, event):
        if obj is self.bereich.viewport() and event.type() == QEvent.Resize:
            self._anordnen()
        return super().eventFilter(obj, event)

    def showEvent(self, event):
        super().showEvent(event)
        # Erst jetzt steht die echte Breite fest
        self._anordnen()
