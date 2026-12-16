from pathlib import Path

from PySide6.QtCore import Qt, QSize, QTimer, Signal
from PySide6.QtGui import QIcon, QPainter, QPen, QColor
from PySide6.QtWidgets import (
    QScrollArea,
    QFrame,
    QWidget,
    QLabel,
    QMenu,
    QToolButton,
    QSizePolicy,
    QHBoxLayout,
    QVBoxLayout)

import konstanten as k
from logik.patientenordner import (
    untersuchungen_sammeln,
    untersuchung_meta,
    untersuchung_text,
    zeit_text,
    op_bezug,
    scan_baum,
    heatmaps_je_digitus)


# Zweite Zeile, wenn es keinen Namen gibt. Ein geschuetztes Leerzeichen,
# damit alle Piktogramme zwei Zeilen haben und die Icons auf einer Hoehe sitzen.
LEERE_ZEILE = " "


class Teilbaum(QWidget):
    #Ein Scan und darunter alles, was aus ihm entstanden ist. Oben das
    #Piktogramm, darunter nebeneinander die Teilbaeume der Kinder. Die
    #Verbindungslinien malt paintEvent.

    def __init__(self, knopf, kinder):
        super().__init__()
        self.setObjectName("zeitleiste_baum")
        self.knopf = knopf
        self.kinder = kinder
        spalte = QVBoxLayout(self)
        spalte.setContentsMargins(0, 0, 0, 0)
        spalte.setSpacing(k.LEISTE_EBENEN_ABSTAND)
        spalte.addWidget(knopf, alignment=Qt.AlignHCenter)
        if kinder:
            reihe = QHBoxLayout()
            reihe.setSpacing(k.LEISTE_ABSTAND)
            for kind in kinder:
                reihe.addWidget(kind, alignment=Qt.AlignTop)
            spalte.addLayout(reihe)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def paintEvent(self, event):
        # Von der Unterkante des Piktogramms senkrecht runter, waagrecht
        # ueber alle Kinder und von dort senkrecht zu jedem Kind
        if not self.kinder:
            return
        maler = QPainter(self)
        maler.setPen(QPen(QColor(k.LEISTE_LINIEN_FARBE), k.LEISTE_LINIE))
        oben = self.knopf.geometry()
        x_oben = oben.center().x()
        ziele = [kind.knopf.geometry().translated(kind.pos()) for kind in self.kinder]
        y_mitte = (oben.bottom() + min(ziel.top() for ziel in ziele)) // 2
        maler.drawLine(x_oben, oben.bottom() + 1, x_oben, y_mitte)
        x_werte = [ziel.center().x() for ziel in ziele]
        maler.drawLine(min(x_werte + [x_oben]), y_mitte, max(x_werte + [x_oben]), y_mitte)
        for ziel in ziele:
            maler.drawLine(ziel.center().x(), y_mitte, ziel.center().x(), ziel.top() - 1)


class Zeitleiste(QFrame):
    #Leiste unten: alle Untersuchungen des gewaehlten Patienten
    #nebeneinander, alt links und neu rechts. Unter jeder Untersuchung ihr
    #Baum, oben das Original, darunter was daraus entstand. Ganz rechts, was
    #den ganzen Patienten betrifft (Heatmaps, Neue Untersuchung). Nur die
    #Untersuchungen scrollen, der Teil des Patienten steht fest rechts oben,
    #sonst rutschte er beim Scrollen weg. Meldet nur per Signal, was geklickt
    #wurde, das HauptFenster entscheidet, was passiert.

    laden = Signal(object)              # Scan-Ordner
    vermessung = Signal(object)         # Ordner eines vermessenen Scans
    bild = Signal(object)               # png der 2D-Heatmap
    neuer_scan = Signal()
    bearbeiten = Signal(object, str, object)        # patient_ordner, untersuchung, scans
    loeschen = Signal(object)                       # Scan
    umbenennen = Signal(object)                     # Scan

    def __init__(self, groesse, eltern=None):
        # groesse(wert, gruppe) rechnet eine Groesse bei 100 % auf die
        # eingestellte Knopfgroesse um, siehe HauptFenster._skaliert
        super().__init__(eltern)
        self.setObjectName("zeitleiste")
        self._groesse = groesse
        self._patient = None
        self._piktos = {}           # aufgeloester Scan-Ordner -> Knopf
        self._geladen = None
        self._kopf_hoehe = 0
        self.setFrameShape(QFrame.NoFrame)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        reihe = QHBoxLayout(self)
        reihe.setContentsMargins(0, 0, 0, 0)
        reihe.setSpacing(0)
        # Links die Untersuchungen, nur die scrollen
        self._scroll = QScrollArea()
        self._scroll.setObjectName("zeitleiste_scroll")
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setWidgetResizable(True)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._scroll.horizontalScrollBar().ensurePolished()
        reihe.addWidget(self._scroll, stretch=1)
        # Rechts fest der Teil des Patienten, baut zeige_patient jedes Mal neu
        self._patient_bereich = QFrame()
        reihe.addWidget(self._patient_bereich)
        self.zeige_patient(None)

    # ---------- Aufbau ----------

    def zeige_patient(self, patient_ordner):
        # Baut alles neu, auch nach jeder Aenderung auf der Platte
        self._patient = Path(patient_ordner) if patient_ordner else None
        self._piktos = {}
        # Die Schrift kann sich mit den Knopfgroessen geaendert haben
        self._kopf_hoehe = 0

        inhalt = QWidget()
        inhalt.setObjectName("zeitleiste_inhalt")
        zeile = QHBoxLayout(inhalt)
        # Rechts kein Rand, da kommt gleich der Strich vor dem Patienten
        zeile.setContentsMargins(k.LEISTE_RAND, k.LEISTE_ABSTAND, 0, 0)
        zeile.setSpacing(0)

        if self._patient is not None:
            struktur = untersuchungen_sammeln(self._patient)
            for nummer, (untersuchung, scans) in enumerate(struktur.items()):
                if nummer:
                    self._trenner(zeile)
                zeile.addWidget(self._untersuchung_gruppe(untersuchung, scans))
            if not struktur:
                leer = QLabel("Noch keine Untersuchung. Über 'Neue Untersuchung' hinzufügen "
                              "oder den Scan-Ordner auf den Viewer ziehen.")
                leer.setObjectName("zeitleiste_leer")
                zeile.addWidget(leer, alignment=Qt.AlignTop)
            zeile.addStretch(1)

        # Der feste Teil rechts: Strich und die Gruppe des Patienten, oben
        # buendig mit den Untersuchungen
        patient = QFrame()
        patient.setObjectName("zeitleiste_patient")
        patient_zeile = QHBoxLayout(patient)
        patient_zeile.setContentsMargins(0, k.LEISTE_ABSTAND, k.LEISTE_RAND, 0)
        patient_zeile.setSpacing(0)
        if self._patient is not None:
            self._trenner(patient_zeile)
            patient_zeile.addWidget(self._patient_gruppe())
        else:
            patient.hide()

        # Das Alte nicht sofort loeschen: zeige_patient kann aus dem Klick
        # eines Knopfs darin kommen (Neue Untersuchung), der darf nicht
        # mitten in seinem eigenen Signal verschwinden
        alt = self._scroll.takeWidget()
        if alt is not None:
            alt.hide()
            alt.deleteLater()
        self._scroll.setWidget(inhalt)
        alt = self._patient_bereich
        self.layout().replaceWidget(alt, patient)
        alt.hide()
        alt.deleteLater()
        self._patient_bereich = patient
        self.markiere_geladen(self._geladen)

    def setze_offen(self, offen):
        # Klein ist nur die oberste Reihe zu sehen, dann ohne senkrechte
        # Scrollleiste und wieder ganz nach oben. Offen darf gescrollt werden,
        # wenn der Baum noch tiefer ist.
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded if offen else Qt.ScrollBarAlwaysOff)
        if not offen:
            self._scroll.verticalScrollBar().setValue(0)

    def hoehe_fuer_ebenen(self, ebenen):
        # So hoch muss die Leiste sein, damit Ueberschrift und 'ebenen' Reihen
        # Piktogramme ohne Scrollen passen. Mit 1 ist das die kleine Leiste.
        if not self._kopf_hoehe:
            probe = QLabel("U1")
            probe.setObjectName("zeitleiste_kopf")
            probe.ensurePolished()
            self._kopf_hoehe = probe.sizeHint().height()
        pikto = self._groesse(k.LEISTE_PIKTO_HOEHE, "pikto")
        leiste = self._scroll.horizontalScrollBar().sizeHint().height()
        return (k.LEISTE_ABSTAND + 2 * k.LEISTE_POLSTER + self._kopf_hoehe + k.LEISTE_ABSTAND
                + ebenen * pikto + (ebenen - 1) * k.LEISTE_EBENEN_ABSTAND + leiste)

    def _trenner(self, zeile):
        # Grauer Strich zwischen zwei Untersuchungen, mit Luft zu beiden
        # Seiten, damit man die Untersuchungen auf einen Blick auseinanderhaelt
        strich = QFrame()
        strich.setObjectName("zeitleiste_trenner")
        strich.setFixedWidth(k.LEISTE_TRENNER_BREITE)
        zeile.addSpacing(k.LEISTE_GRUPPEN_ABSTAND)
        zeile.addWidget(strich)
        zeile.addSpacing(k.LEISTE_GRUPPEN_ABSTAND)

    def _gruppe(self, titel, tooltip):
        gruppe = QFrame()
        gruppe.setObjectName("zeitleiste_gruppe")
        spalte = QVBoxLayout(gruppe)
        polster = k.LEISTE_POLSTER
        spalte.setContentsMargins(polster, polster, polster, polster)
        spalte.setSpacing(k.LEISTE_ABSTAND)
        kopf = QLabel(titel)
        kopf.setObjectName("zeitleiste_kopf")
        kopf.setToolTip(tooltip)
        spalte.addWidget(kopf)
        piktos = QHBoxLayout()
        piktos.setSpacing(k.LEISTE_ABSTAND)
        piktos.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        spalte.addLayout(piktos)
        # Alles nach oben, wenn die Leiste hoeher gezogen ist als der Baum
        spalte.addStretch(1)
        return gruppe, kopf, piktos

    def _untersuchung_gruppe(self, untersuchung, scans):
        meta = untersuchung_meta(scans)
        text = untersuchung_text(meta)
        if text:
            tooltip = (f"Untersuchung {meta['nummer']}; {zeit_text(meta)} {k.OP_BEZUG[op_bezug(meta)][0]}\n"
                       f"Ordner: {untersuchung}\nRechtsklick: Angaben bearbeiten")
        else:
            tooltip = f"Ordner: {untersuchung}\nNoch keine Angaben, Rechtsklick: Angaben bearbeiten"
            print(f"Examination {untersuchung} has no number and no time saved, listed as unknown")
        gruppe, kopf, piktos = self._gruppe(text or "U? · ohne Angabe", tooltip)

        # Rechtsklick irgendwo auf die Gruppe, nur nicht auf ein Piktogramm,
        # die haben ihr eigenes Menue
        gruppe.setContextMenuPolicy(Qt.CustomContextMenu)
        gruppe.customContextMenuRequested.connect(
            lambda pos, g=gruppe: self._menue(g, pos, [(
                "Angaben bearbeiten …",
                lambda: self.bearbeiten.emit(self._patient, untersuchung, scans))]))

        for wurzel in scan_baum(scans):
            piktos.addWidget(self._teilbaum(wurzel))
        return gruppe

    def _teilbaum(self, scan):
        return Teilbaum(self._scan_pikto(scan), [self._teilbaum(kind) for kind in scan.kinder])

    def _scan_pikto(self, scan):
        typ_name = k.SCAN_TYP_NAME[scan.typ]
        erste_zeile = f"{typ_name} · D{scan.digitus}" if scan.digitus else typ_name
        tooltip = [typ_name]
        if scan.digitus:
            herkunft = "" if scan.typ == "isoliert" else ", vom isolierten Finger"
            tooltip[0] += f" · Digitus {scan.digitus} ({k.DIGITUS_NAMEN[scan.digitus]}{herkunft})"
        if scan.name:
            tooltip.append(f"Name: {scan.name}")
        tooltip.append(f"Ordner: {scan.pfad.name}")
        if scan.typ == "original":
            tooltip.append("Rechtsklick: löschen")
        else:
            tooltip.append("Rechtsklick: Name / Digitus ändern oder löschen")

        signal = self.vermessung if scan.typ == "vermessen" else self.laden
        icon = k.ICON_ZU_MESSART.get(scan.messart) or k.ICON_ZU_TYP.get(scan.typ, "hand.svg")
        knopf = self._pikto(icon, erste_zeile, scan.name,
                            "\n".join(tooltip), lambda _=False, s=signal, pf=scan.pfad: s.emit(pf))

        eintraege = []
        if scan.typ != "original":
            text = "Name / Digitus ändern …" if scan.typ == "isoliert" else "Name ändern …"
            eintraege.append((text, lambda s=scan: self.umbenennen.emit(s)))
        eintraege.append((f"{scan.name or typ_name} löschen …", lambda s=scan: self.loeschen.emit(s)))
        knopf.setContextMenuPolicy(Qt.CustomContextMenu)
        knopf.customContextMenuRequested.connect(
            lambda pos, kn=knopf: self._menue(kn, pos, eintraege))
        self._piktos[scan.pfad.resolve()] = knopf
        return knopf

    def _patient_gruppe(self):
        gruppe, _, piktos = self._gruppe(f"Patient {self._patient.name}",
                                         f"Was den ganzen Patienten betrifft\nOrdner: {self._patient}")
        for digitus, arten in heatmaps_je_digitus(self._patient).items():
            finger = f"D{digitus}" if digitus is not None else ""
            ueber = f" für Digitus {digitus} ({k.DIGITUS_NAMEN.get(digitus, '?')})" if digitus is not None else ""
            if "3d" in arten:
                verlauf = arten["3d"]
                knopf = self._pikto("heatmap3D.svg", "3D-Verlauf", finger,
                                    f"3D-Genesungsverlauf{ueber}\nOrdner: {verlauf.name}",
                                    lambda _=False, pf=verlauf: self.laden.emit(pf))
                self._piktos[verlauf.resolve()] = knopf
                piktos.addWidget(knopf, alignment=Qt.AlignTop)
            if "2d" in arten:
                piktos.addWidget(self._pikto("heatmap2D.svg", "2D-Heatmap", finger,
                                             f"2D-Heatmap / Genesungsverlauf{ueber}",
                                             lambda _=False, pf=arten["2d"]: self.bild.emit(pf)),
                                 alignment=Qt.AlignTop)
        piktos.addWidget(self._pikto("plus.svg", "Neue", "Untersuchung",
                                     "Neue Untersuchung mit ihrem Scan hinzufügen (.obj, .mtl und Texturbilder).\n"
                                     "Geht auch per Drag-and-Drop des Scan-Ordners auf den Viewer.",
                                     lambda _=False: self.neuer_scan.emit()),
                         alignment=Qt.AlignTop)
        return gruppe

    def _pikto(self, icon_datei, erste_zeile, zweite_zeile, tooltip, slot):
        # Icon, darunter zwei Zeilen: der Typ und der Name. Lange Namen
        # werden in der Mitte gekuerzt, voll stehen sie im Tooltip.
        knopf = QToolButton()
        knopf.setObjectName("leiste_pikto")
        knopf.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        icon = self._groesse(k.LEISTE_PIKTO_ICON, "pikto")
        knopf.setIcon(QIcon(str(k.ICON_ORDNER / icon_datei)))
        knopf.setIconSize(QSize(icon, icon))
        knopf.ensurePolished()
        breite = self._groesse(k.LEISTE_NAME_BREITE_MAX, "pikto")
        zweite = knopf.fontMetrics().elidedText(zweite_zeile, Qt.ElideMiddle, breite) if zweite_zeile else LEERE_ZEILE
        knopf.setText(f"{erste_zeile}\n{zweite}")
        knopf.setToolTip(tooltip)
        # Breite nur als Untergrenze, laengere Namen machen den Knopf breiter
        knopf.setMinimumWidth(self._groesse(k.LEISTE_PIKTO_BREITE, "pikto"))
        knopf.setFixedHeight(self._groesse(k.LEISTE_PIKTO_HOEHE, "pikto"))
        knopf.setProperty("geladen", False)
        knopf.clicked.connect(slot)
        return knopf

    def _menue(self, widget, pos, eintraege):
        # eintraege: [(text, aktion)]. Erst nach dem Klick zeigen und die
        # Aktion erst nach dem Schliessen ausloesen. Sie baut die Leiste neu,
        # das Menue haengt deshalb an der Leiste und nicht am Knopf, der
        # dabei verschwindet.
        stelle = widget.mapToGlobal(pos)

        def zeigen():
            menue = QMenu(self)
            aktionen = [(menue.addAction(text), aktion) for text, aktion in eintraege]
            gewaehlt = menue.exec(stelle)
            for eintrag, aktion in aktionen:
                if gewaehlt is eintrag:
                    aktion()
        QTimer.singleShot(0, zeigen)

    # ---------- Geladenen Scan hervorheben ----------

    def markiere_geladen(self, ordner):
        # Der Scan im aktiven Viewer bekommt einen kraeftigeren Rand, damit
        # man beim Zeigen weiss, welche Untersuchung gerade zu sehen ist
        self._geladen = Path(ordner).resolve() if ordner else None
        for pfad, knopf in self._piktos.items():
            geladen = pfad == self._geladen
            if knopf.property("geladen") == geladen:
                continue
            knopf.setProperty("geladen", geladen)
            # Qt wertet den Selektor [geladen="true"] nur beim Polieren aus
            knopf.style().unpolish(knopf)
            knopf.style().polish(knopf)
