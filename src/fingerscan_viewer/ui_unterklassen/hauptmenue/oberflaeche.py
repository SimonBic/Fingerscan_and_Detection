from PySide6.QtCore import Qt, QTimer, QFileSystemWatcher, QVariantAnimation, QEasingCurve, QAbstractAnimation
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QLabel,
    QPushButton,
    QToolButton,
    QCheckBox,
    QSlider,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QHBoxLayout,
    QApplication)

import konstanten as k
from theme import QSS, knopf_groessen_qss
from ui_unterklassen.hauptmenue.farbauswahl_widget import FarbAuswahlWidget
from ui_unterklassen.hauptmenue.hinweis_label import HinweisLabel, HinweisBereich
from ui_unterklassen.hauptmenue.viewer_raster import ViewerRaster
from ui_unterklassen.hauptmenue.zeitleiste import Zeitleiste
from ui_unterklassen.hauptmenue.leisten_kante import LeistenKante


class UI_Aufbau_Mixin:
    # Alles, was Widgets erzeugt und anordnet. HauptFenster erbt davon.

    def _software_aufbauen(self):
        # Erst beim ersten gewaehlten Patienten, der VTK-Viewer braucht eine
        # Weile. Kommt als zweiter Bildschirm neben den Title Screen, der
        # bleibt fuer 'Patient wechseln' erhalten.
        zentral_widget = QWidget()
        self.hauptansicht = zentral_widget
        self.bildschirme.addWidget(zentral_widget)
        # Oben Knopfspalte und Viewer, darunter ueber die ganze Fensterbreite
        # die Verwaltungsleiste. Dazwischen der blaue Strich mit dem
        # Pfeil-Knopf, der die Leiste zwischen klein und offen umschaltet.
        zentral_layout = QVBoxLayout(zentral_widget)
        zentral_layout.setContentsMargins(0, 0, 0, 0)
        zentral_layout.setSpacing(0)
        arbeitsbereich = QWidget()
        haupt_layout = QHBoxLayout(arbeitsbereich)
        # Rechts und unten bringt die Viewer-Spalte ihren eigenen Rand mit
        rand_links, rand_oben, _, _ = haupt_layout.getContentsMargins()
        haupt_layout.setContentsMargins(rand_links, rand_oben, 0, 0)
        zentral_layout.addWidget(arbeitsbereich, stretch=1)

        self.knopf_spalte = QWidget()
        self.knopf_layout = QVBoxLayout(self.knopf_spalte)

        # --- Patient oben links ---
        # Wer gerade offen ist, und der Weg zurueck zur Patientenauswahl
        self.patient_kopf = QWidget()
        # Raender wie bei den Containern darunter, dann sitzt 'Patient
        # wechseln' buendig ueber den Funktionsknoepfen
        patient_kopf_layout = QVBoxLayout(self.patient_kopf)
        patient_zeile = QWidget()
        patient_zeile_layout = QHBoxLayout(patient_zeile)
        patient_zeile_layout.setContentsMargins(0, 0, 0, 0)
        self.patient_avatar = QLabel()
        self.patient_avatar.setObjectName("patient_avatar")
        self.label_patient = QLabel()
        self.label_patient.setObjectName("patient_name")
        self.label_patient.setWordWrap(True)
        patient_zeile_layout.addWidget(self.patient_avatar)
        patient_zeile_layout.addWidget(self.label_patient, stretch=1)
        self._seiten_widget_merken(patient_zeile, k.KNOPF_BREITE)
        patient_kopf_layout.addWidget(patient_zeile)
        self.button_patient_wechseln = self._knopf(
            "Patient wechseln", self.patient_wechseln_klick, patient_kopf_layout, y=k.PATIENT_WECHSELN_HOEHE)
        self.button_patient_wechseln.setToolTip("Zurück zur Patientenauswahl. Geht nur im Hauptmenü.")
        trenner = QFrame()
        trenner.setObjectName("patient_trenner")
        trenner.setFrameShape(QFrame.HLine)
        patient_kopf_layout.addWidget(trenner)
        self.knopf_layout.addWidget(self.patient_kopf)

        # --- Hauptmenue ---
        self.haupt_buttons_container = QWidget()
        haupt_buttons_layout = QVBoxLayout(self.haupt_buttons_container)
        self.button_isolieren = self._knopf("Finger isolieren", self.isolieren_klick, haupt_buttons_layout)
        self.button_zeichnen = self._knopf("Bereich einzeichnen", self.zeichnen_klick, haupt_buttons_layout)
        self.button_vermessen = self._knopf("Bereich / Strecke \nvermessen", self.vermessen_klick, haupt_buttons_layout)
        self.button_heatmap = self._knopf("2D Heatmap /\nGenesungsverlauf\nerzeugen", self.heatmap_klick, haupt_buttons_layout)
        self.button_genesungsverlauf = self._knopf("3D Heatmap/\nGenesungsverlauf\nerzeugen", self.genesungsverlauf_3d_klick, haupt_buttons_layout)
        self.knopf_layout.addWidget(self.haupt_buttons_container)

        # --- Isolieren-Wahl ---
        self.isolieren_wahl_container = QWidget()
        wahl_layout = QVBoxLayout(self.isolieren_wahl_container)
        self.button_automatisch = self._knopf("Automatische\nEinstellungen\nverwenden", self.automatisch_klick, wahl_layout)
        self.button_manuell = self._knopf("Selbst justieren", self.manuell_klick, wahl_layout)

        self.ebene_einstellen_container = QWidget()
        ebene_layout = QVBoxLayout(self.ebene_einstellen_container)
        abstand = k.ISOLIEREN_STANDARD_WERTE["schnitt_abstand"]
        self.label_abstand = QLabel(f"Abstand über der Falte: {abstand:.0f} mm")
        self.slider_abstand = self._ebenen_slider(
            k.ISOLIEREN_ABSTAND_MIN, k.ISOLIEREN_ABSTAND_MAX, int(abstand), ebene_layout, self.label_abstand)
        self.slider_abstand.setToolTip(
            "Wie weit über der Zwischenfingerfalte entlang der Fingerachse geschnitten wird. "
            "Hängt der Nachbarfinger nach dem Schnitt noch dran, den Abstand vergrößern. "
            f"Unter {k.ISOLIEREN_ZYLINDER_OBEN:.0f} mm trennt die Ebene trotzdem dort, darunter geht es "
            "nur in einem Zylinder um den Finger weiter, z. B. wenn eine Markierung unter die Falte ragt."
        )
        self.label_pca_radius = QLabel(f"Achsen-Radius: {k.PCA_RADIUS:.0f} mm")
        self.slider_pca_radius = self._ebenen_slider(
            int(k.PCA_RADIUS_MIN), int(k.PCA_RADIUS_MAX), int(k.PCA_RADIUS),
            ebene_layout, self.label_pca_radius)
        self.slider_pca_radius.setToolTip(
            "Wie weit ab der Fingerkuppe ENTLANG DER OBERFLÄCHE Punkte für die "
            "Fingerachse gesammelt werden. Zu klein: die Achse wird instabil, weil "
            "nur die runde Kuppe erfasst ist. Zu groß: der Knöchel zieht die Achse schief."
        )
        self.button_ebene_bestaetigen = self._knopf("Bestätigen", self.ebene_bestaetigen_klick, ebene_layout)
        self.knopf_layout.addWidget(self.ebene_einstellen_container)
        self.ebene_einstellen_container.setVisible(False)

        self.button_weiter = self._knopf("Weiter", self.weiter_klick, wahl_layout)
        self.button_weiter.setVisible(False)
        # Nur solange die Fingerspitzen angeklickt werden
        self.button_markierung_zurueck = self._knopf(
            "Letzte Markierung\nzurücknehmen", self.isolieren_markierung_zurueck_klick, wahl_layout)
        self.button_markierung_zurueck.setVisible(False)
        self.knopf_layout.addWidget(self.isolieren_wahl_container)
        self.isolieren_wahl_container.setVisible(False)

        # --- Malen-Wahl (manuell + automatisch per Farberkennung) ---
        self.malen_wahl_container = QWidget()
        malen_wahl_layout = QVBoxLayout(self.malen_wahl_container)
        self.button_weiter_malen = self._knopf("Fertig manuell\ngemalt", self.weiter_klick_malen, malen_wahl_layout)
        self.button_weiter_malen.setVisible(False)
        # Der Standardfall: schwarzer Stift auf heller Haut. Braucht weder
        # Pipette noch Farbwahl, weil Schwellwert und Bildaufbereitung fest
        # sind. Steht deshalb ueber der allgemeinen Variante.
        self.button_stift_einzeichnen = self._knopf(
            k.STIFT_KNOPF_TEXT, self.stift_einzeichnen_klick, malen_wahl_layout)
        self.button_stift_einzeichnen.setToolTip(k.STIFT_KNOPF_HILFE)

        self.button_automatisch_einzeichnen = self._knopf(
            "Automatisch einzeichnen", self.automatisch_einzeichnen_klick, malen_wahl_layout)

        self.einzeichnen_farbwahl = FarbAuswahlWidget(standard_farbe="#000000")
        self.einzeichnen_farbwahl.button_pipette.clicked.connect(
            lambda: self.pipette_aktivieren(self.einzeichnen_farbwahl))
        self._farbwahl_merken(self.einzeichnen_farbwahl)
        malen_wahl_layout.addWidget(self.einzeichnen_farbwahl)

        self.knopf_layout.addWidget(self.malen_wahl_container)
        self.malen_wahl_container.setVisible(False)

        # --- Vermessen-Malen (mehrere Flaechen nacheinander) ---
        self.vermessen_malen_container = QWidget()
        vermessen_malen_layout = QVBoxLayout(self.vermessen_malen_container)
        self._knopf("Messung(en)\nspeichern", self.vermessungen_speichern_klick, vermessen_malen_layout)
        self._knopf("Letzte Fläche\nzurücknehmen", self.letzte_flaeche_zuruecknehmen, vermessen_malen_layout)
        # Anteil an der Fingerflaeche - nur sinnvoll bei einem isolierten Finger,
        # sonst waere der Bezugswert die halbe Hand
        self.checkbox_anteil = QCheckBox(k.ANTEIL_CHECKBOX_TEXT)
        self.checkbox_anteil.setObjectName("anteil_checkbox")
        self._seiten_widget_merken(self.checkbox_anteil, k.KNOPF_BREITE)
        vermessen_malen_layout.addWidget(self.checkbox_anteil)
        self.knopf_layout.addWidget(self.vermessen_malen_container)
        self.vermessen_malen_container.setVisible(False)

        # --- Farbe-Wahl (Untersuchungs-Farbe beim manuellen Speichern) ---
        self.farbe_wahl_container = QWidget()
        farbe_wahl_layout = QVBoxLayout(self.farbe_wahl_container)
        num_untersuchung = 1
        for name, farbe in [("rot", "rot"), ("orange", "orange"), ("gelb", "gelb"), ("grün", "grün"), ("blau", "blau")]:
            self._knopf(f"Untersuchung {num_untersuchung} \n{name}", lambda checked=False, f=farbe: self.farbenwahl(f), farbe_wahl_layout)
            num_untersuchung = num_untersuchung + 1
        num_untersuchung = 1
        self.knopf_layout.addWidget(self.farbe_wahl_container)
        self.farbe_wahl_container.setVisible(False)

        # --- Vermessen-Wahl ---
        self.vermessung_wahl_container = QWidget()
        vermessung_wahl_layout = QVBoxLayout(self.vermessung_wahl_container)
        self._knopf("Eingezeichneten \nBereich / Umfang\n / Volumen\nvermessen", self.bereich_vermessen_start, vermessung_wahl_layout)
        self._knopf("Eingezeichnete \nStrecke vermessen", self.strecke_messen_klick, vermessung_wahl_layout)
        self._knopf("Volumen \nvermessen", self.volumen_messen_klick, vermessung_wahl_layout)
        self.knopf_layout.addWidget(self.vermessung_wahl_container)
        self.vermessung_wahl_container.setVisible(False)

        # --- Volumen-Container ---
        self.volumen_container = QWidget()
        volumen_layout = QVBoxLayout(self.volumen_container)
        self._knopf("Gesamtes Volumen\nberechnen", self.volumen_ganzes_mesh_messen_klick, volumen_layout, x = 192, y = 60)
        self._knopf("Volumen über markierter\n Fläche berechnen", self.volumen_alles_ueber_markierung, volumen_layout, x = 192, y = 60)
        self._knopf("Volumen ab\nGummiring berechnen", self.volumen_ueber_ring, volumen_layout, x = 192, y = 60)
        self._knopf("Volumen ab Höhe der\nZwischnfingerfalte", self.volumen_ab_fingerzwischenfalte_klick, volumen_layout, x = 192, y = 60)

        self.markierung_farbwahl = FarbAuswahlWidget(standard_farbe="#DD11ED")
        self.markierung_farbwahl.button_pipette.clicked.connect(
            lambda: self.pipette_aktivieren(self.markierung_farbwahl))
        self._farbwahl_merken(self.markierung_farbwahl)
        volumen_layout.addWidget(self.markierung_farbwahl)

        self.knopf_layout.addWidget(self.volumen_container)
        self.volumen_container.setVisible(False)

        # --- Navigation ---
        self.navigatecontainer = QWidget()
        navigate_layout = QVBoxLayout(self.navigatecontainer)
        self._knopf("Zurück zum Hauptmenü", self.lade_main_menu, navigate_layout)
        self.knopf_layout.addWidget(self.navigatecontainer)
        self.navigatecontainer.setVisible(False)

        self.knopf_layout.addStretch(1)

        # --- Knopf-Spalte ganz links ins Haupt-Layout ---
        # In einer Scroll-Flaeche: bei grossen Knoepfen wuerde die Spalte sonst
        # hoeher oder breiter als der Bildschirm und das Fenster gleich mit
        self.knopf_bereich = QScrollArea()
        self.knopf_bereich.setFrameShape(QFrame.NoFrame)
        self.knopf_bereich.setWidgetResizable(True)
        self.knopf_bereich.setWidget(self.knopf_spalte)
        haupt_layout.addWidget(self.knopf_bereich)
        # Wird links ein anderer Container sichtbar oder aendert sich eine
        # Knopfgroesse, die Breite der Spalte neu rechnen
        self.knopf_spalte.installEventFilter(self)

        # --- Viewer ---
        self.viewer_spalte = QWidget()
        viewer_layout = QVBoxLayout(self.viewer_spalte)
        self.hinweis_label = HinweisLabel("")
        self.hinweis_label.setAlignment(Qt.AlignCenter)
        # ensurePolished() zieht die Schriftgroesse aus dem Stylesheet in die
        # Font-Metriken. Ohne das rechnet lineSpacing() noch mit der
        # Standardschrift und die Hoehen unten waeren zu klein.
        self.hinweis_label.ensurePolished()

        # Bei mehreren Messungen wird das Label mehrzeilig. Es soll mindestens
        # eine und hoechstens drei Zeilen hoch sein - alles darueber wird
        # scrollbar, damit der 3D-Viewer nicht immer weiter schrumpft.
        self.hinweis_bereich = HinweisBereich()
        self.hinweis_bereich.setWidget(self.hinweis_label)
        self.hinweis_bereich.setWidgetResizable(True)
        self.hinweis_bereich.setFrameShape(QFrame.NoFrame)
        self.hinweis_bereich.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        # Vertikal Fixed, damit das Layout genau den sizeHint von
        # HinweisBereich nimmt statt den Bereich auf die Maximalhoehe
        # aufzublasen.
        self.hinweis_bereich.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        zeilen_hoehe = self.hinweis_label.fontMetrics().lineSpacing()
        self.hinweis_bereich.setMinimumHeight(zeilen_hoehe + k.HINWEIS_RAND)
        self.hinweis_bereich.setMaximumHeight(zeilen_hoehe * k.HINWEIS_MAX_ZEILEN + k.HINWEIS_RAND)

        # Anleitung, Terminalausgabe und Einstellungen oben rechts neben dem
        # Hinweistext, alle drei im Stil des Zahnrads. So hoch wie die erste
        # Textzeile, dann sitzen sie auf Hoehe des Textes, auch wenn der
        # Hinweis mehrzeilig wird.
        kopf_hoehe = zeilen_hoehe + k.HINWEIS_RAND
        self.knopf_hilfe = self._kopf_knopf(
            k.HILFE_KNOPF_TEXT, k.HILFE_KNOPF_HILFE, self.zeige_anleitung, kopf_hoehe)
        self.terminal_knopf = self._kopf_knopf(
            ">_", "Hier sind die Terminalausgaben der Software nachzulesen",
            self.zeige_terminal_ausgabe, kopf_hoehe)
        self.terminal_knopf.setObjectName("kopf_knopf_terminal")
        self.button_einstellungen = self._kopf_knopf(
            "⚙", "Einstellungen", self.einstellungen_oeffnen, kopf_hoehe)
        kopf_knoepfe = QHBoxLayout()
        kopf_knoepfe.setContentsMargins(0, 0, 0, 0)
        kopf_knoepfe.setSpacing(0)
        for knopf in (self.knopf_hilfe, self.terminal_knopf, self.button_einstellungen):
            kopf_knoepfe.addWidget(knopf)

        kopf_zeile = QHBoxLayout()
        kopf_zeile.setContentsMargins(0, 0, 0, 0)
        # Links gleich viel Platz wie die Knoepfe rechts, sonst steht der
        # zentrierte Hinweistext nicht mehr ueber der Mitte des Viewers
        kopf_zeile.addSpacing(3 * k.ZAHNRAD_BREITE)
        kopf_zeile.addWidget(self.hinweis_bereich, stretch=1)
        # Oben ausrichten: der Hinweis kann bis zu drei Zeilen hoch werden,
        # die Knoepfe sollen trotzdem in der Ecke bleiben
        kopf_zeile.addLayout(kopf_knoepfe)
        kopf_zeile.setAlignment(kopf_knoepfe, Qt.AlignTop)
        viewer_layout.addLayout(kopf_zeile)

        # 1 bis 99 Viewer, self.plotter zeigt immer auf den aktiven
        self.viewer_raster = ViewerRaster(self.viewer_spalte, self._viewer_anzahl_lesen(),
                                          self._viewer_wechsel_erlaubt)
        self.viewer_raster.gewechselt.connect(self._viewer_gewechselt)
        viewer_layout.addWidget(self.viewer_raster)
        haupt_layout.addWidget(self.viewer_spalte, stretch=4)

        # --- Verwaltungsleiste unten, ueber die ganze Breite ---
        # Die Zeitleiste mit allen Untersuchungen des gewaehlten Patienten,
        # geladen wird in den aktiven Viewer
        self.zeitleiste = Zeitleiste(self._skaliert)
        self.zeitleiste.laden.connect(self._scan_laden_aus_pfad)
        self.zeitleiste.vermessung.connect(self._vermessung_anzeigen)
        self.zeitleiste.bild.connect(self._bild_zeigen)
        self.zeitleiste.neuer_scan.connect(self.neuer_scan_klick)
        self.zeitleiste.bearbeiten.connect(self.untersuchung_bearbeiten)
        self.zeitleiste.loeschen.connect(self.scan_loeschen)
        self.zeitleiste.umbenennen.connect(self.scan_umbenennen)
        self.leisten_kante = LeistenKante()
        self.leisten_kante.umschalten.connect(self._leiste_umschalten)
        zentral_layout.addWidget(self.leisten_kante)
        zentral_layout.addWidget(self.zeitleiste)
        # Nur zwei Hoehen: klein (Ueberschrift und eine Reihe Piktogramme) und
        # offen (LEISTE_OFFEN_ANTEIL des Fensters). Dazwischen faehrt die
        # Leiste weich, statt zu springen.
        self._leiste_offen = self.einstellungen.value(k.LEISTE_OFFEN_SCHLUESSEL, False, type=bool)
        self._leisten_animation = QVariantAnimation(self)
        self._leisten_animation.setDuration(k.LEISTE_ANIMATION_MS)
        self._leisten_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self._leisten_animation.valueChanged.connect(lambda wert: self.zeitleiste.setFixedHeight(int(wert)))
        # Faellt die Fensterhoehe anders aus, muss die offene Leiste mitwachsen
        zentral_widget.installEventFilter(self)

        # --- Buttons im Viewer, oben rechts ---
        self.overlay_buttons = []

        # self.button_speichere_genesungsverlauf_overlay = QPushButton("Genesungsverlauf\nspeichern", self.viewer_spalte)
        # self.button_speichere_genesungsverlauf_overlay.setFixedSize(160, 80)
        # self.button_speichere_genesungsverlauf_overlay.setVisible(False)
        # self.button_speichere_genesungsverlauf_overlay.clicked.connect(self.genesungsverlauf_speichern_klick)
        # self.overlay_buttons.append(self.button_speichere_genesungsverlauf_overlay)

        self.button_naechster_finger_overlay = QPushButton("Nächsten Finger\nmarkieren", self.viewer_spalte)
        self.button_naechster_finger_overlay.setFixedSize(160, 80)
        self.button_naechster_finger_overlay.clicked.connect(self.naechster_finger_markieren_klick)
        self.button_naechster_finger_overlay.setVisible(False)   
        self.overlay_buttons.append(self.button_naechster_finger_overlay)

        self.button_abbruch_overlay = QPushButton("Abbrechen", self.viewer_spalte)
        self.button_abbruch_overlay.setFixedSize(160, 80)
        self.button_abbruch_overlay.setVisible(False)
        self.button_abbruch_overlay.clicked.connect(self.lade_main_menu)
        self.overlay_buttons.append(self.button_abbruch_overlay)

        self.button_abbruch_overlay.setObjectName("overlay_button")
        self.button_naechster_finger_overlay.setObjectName("overlay_button")

        self.viewer_spalte.installEventFilter(self)
        # Die Kacheln im Raster haben ihre neue Groesse erst, wenn das Raster
        # selbst umgebaut ist, deshalb auch dessen Resize mitnehmen
        self.viewer_raster.installEventFilter(self)
        self._positioniere_overlay_buttons()

        # Beobachtet den gewaehlten Patienten auf der Platte: was dort neu
        # gespeichert wird (isolierter Finger, Markierung, Vermessung,
        # Genesungsverlauf, ...), taucht ohne Neustart in der Zeitleiste auf.
        self._patient_waechter = QFileSystemWatcher(self)
        self._patient_waechter.directoryChanged.connect(lambda _: self._waechter_timer.start())
        
        self._waechter_timer = QTimer(self)
        self._waechter_timer.setSingleShot(True)
        self._waechter_timer.setInterval(400)
        self._waechter_timer.timeout.connect(self._patienten_pruefen)

        # Groessen der Knopfspalte, Zeitleiste und Patientenkopf fuellt
        # danach patient_oeffnen
        self._knopf_groessen_anwenden(neu_bauen=False)

    def _knopf(self, text: str, funktion, ziel_layout, x = k.KNOPF_BREITE, y = k.KNOPF_HOEHE) -> QPushButton:
        button = QPushButton(text)
        # Ueber den Namen findet die Schriftgroesse aus knopf_groessen_qss den Knopf
        button.setObjectName("seiten_knopf")
        self._seiten_widget_merken(button, x, y)
        button.clicked.connect(funktion)
        ziel_layout.addWidget(button)
        return button

    def _kopf_knopf(self, text, tooltip, funktion, hoehe) -> QToolButton:
        # Kleiner Knopf ohne Rahmen oben rechts, wie das Zahnrad
        knopf = QToolButton()
        knopf.setObjectName("kopf_knopf")
        knopf.setText(text)
        knopf.setToolTip(tooltip)
        knopf.setFixedSize(k.ZAHNRAD_BREITE, hoehe)
        knopf.clicked.connect(funktion)
        return knopf

    def _ebenen_slider(self, minimum, maximum, start, ziel_layout, label) -> QSlider:
        slider = QSlider(Qt.Horizontal)
        slider.setRange(minimum, maximum)
        slider.setValue(start)
        slider.valueChanged.connect(self.aktualisiere_ebenen_vorschau)
        ziel_layout.addWidget(label)
        ziel_layout.addWidget(slider)
        return slider

    def _positioniere_overlay_buttons(self):
        # Oben rechts im aktiven Viewer, bei mehreren Viewern sonst ueber
        # einem ganz anderen Scan
        kachel = self.viewer_raster.aktiv
        oben_rechts = kachel.mapTo(self.viewer_spalte, kachel.rect().topRight())
        rand = 10 + k.VIEWER_RAND
        y = oben_rechts.y() + rand
        for button in self.overlay_buttons:
            button.move(oben_rechts.x() - button.width() - rand + 1, y)
            button.raise_()
            y += button.height() + rand

    # ---------- Knopfgroessen ----------
    # self.knopf_groessen: {"links": 100, "nav": 100, "pikto": 100} in Prozent

    def _skaliert(self, wert, gruppe):
        return max(1, round(wert * self.knopf_groessen[gruppe] / 100))

    def _patient_kopf_setzen(self):
        # Avatar und Name oben links, waechst mit den Knoepfen links
        groesse = self._skaliert(k.PATIENT_KOPF_ICON, "links")
        self.patient_avatar.setPixmap(QIcon(str(k.ICON_ORDNER / "person.svg")).pixmap(groesse, groesse))
        self.label_patient.setText(self.patient_ordner.name if self.patient_ordner else "")
        self.label_patient.setToolTip(str(self.patient_ordner) if self.patient_ordner else "")

    # ---------- Leiste unten: klein oder offen ----------

    def _leiste_ziel_hoehe(self):
        # Klein: Ueberschrift und eine Reihe Piktogramme. Offen: ein fester
        # Anteil des Fensters, der Viewer behaelt aber immer etwas Platz.
        klein = self.zeitleiste.hoehe_fuer_ebenen(1)
        if not self._leiste_offen:
            return klein
        gesamt = self.hauptansicht.height()
        offen = round(gesamt * k.LEISTE_OFFEN_ANTEIL)
        return max(klein, min(offen, gesamt - self.leisten_kante.height() - k.VIEWER_MIN_HOEHE))

    def _leiste_umschalten(self):
        self._leiste_offen = not self._leiste_offen
        self.einstellungen.setValue(k.LEISTE_OFFEN_SCHLUESSEL, self._leiste_offen)
        print("Bottom bar opened" if self._leiste_offen else "Bottom bar made small")
        self._leiste_hoehe_anwenden(animiert=True)

    def _leiste_hoehe_anwenden(self, animiert=False):
        # Ohne animiert sofort, z.B. beim Start oder wenn das Fenster seine
        # Groesse aendert
        ziel = self._leiste_ziel_hoehe()
        self.leisten_kante.setze_offen(self._leiste_offen)
        self.zeitleiste.setze_offen(self._leiste_offen)
        self._leisten_animation.stop()
        if not animiert or not self.zeitleiste.isVisible():
            self.zeitleiste.setFixedHeight(ziel)
            return
        self._leisten_animation.setStartValue(self.zeitleiste.height())
        self._leisten_animation.setEndValue(ziel)
        self._leisten_animation.start()

    def _leiste_faehrt(self):
        return self._leisten_animation.state() == QAbstractAnimation.Running

    def _seiten_widget_merken(self, widget, breite, hoehe=None):
        # Alles in der linken Spalte, was mit "Knoepfe links" mitwachsen soll.
        # Gemerkt wird die Groesse bei 100 %, damit man spaeter neu rechnen kann.
        # Ohne Hoehe nur die Breite, die Hoehe ergibt sich dann aus der Schrift.
        self._seiten_widgets.append((widget, breite, hoehe))
        self._seiten_widget_groesse_setzen(widget, breite, hoehe)

    def _seiten_widget_groesse_setzen(self, widget, breite, hoehe):
        if hoehe is None:
            widget.setFixedWidth(self._skaliert(breite, "links"))
        else:
            widget.setFixedSize(self._skaliert(breite, "links"), self._skaliert(hoehe, "links"))

    def _farbwahl_merken(self, farbwahl):
        # Vorschau und Pipette sind so breit wie die Knoepfe darueber und
        # sollen buendig bleiben. Die kleinen Farbfelder bleiben wie sie sind.
        farbwahl.button_pipette.setObjectName("seiten_knopf")
        self._seiten_widget_merken(farbwahl.vorschau, k.KNOPF_BREITE, 40)
        self._seiten_widget_merken(farbwahl.button_pipette, k.KNOPF_BREITE, 40)

    def _seitenspalten_breiten_setzen(self):
        # Knopfspalte so breit wie ihr Inhalt, aber hoechstens
        # SEITENSPALTE_MAX_ANTEIL der Fensterbreite. Was nicht passt, wird
        # gescrollt. Ohne Grenze wuerden grosse Knoepfe das Fenster ueber den
        # Bildschirm hinaus aufziehen.
        if getattr(self, "knopf_bereich", None) is None:
            return
        max_breite = int(self.width() * k.SEITENSPALTE_MAX_ANTEIL)
        # Platz fuer die senkrechte Leiste immer mitrechnen. Taucht sie auf,
        # wuerde sie sonst Breite wegnehmen und gleich noch eine waagrechte erzwingen.
        leiste = self.knopf_bereich.verticalScrollBar().sizeHint().width()
        knopf_inhalt = self.knopf_spalte.sizeHint().width() + leiste
        self.knopf_bereich.setFixedWidth(min(knopf_inhalt, max_breite))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Die Obergrenze haengt an der Fensterbreite
        self._seitenspalten_breiten_setzen()

    def _knopf_groessen_anwenden(self, neu_bauen=True):
        for widget, breite, hoehe in self._seiten_widgets:
            self._seiten_widget_groesse_setzen(widget, breite, hoehe)
        # Die Schriften haengen am App-Stylesheet, also das neu setzen
        QApplication.instance().setStyleSheet(QSS + knopf_groessen_qss(self.knopf_groessen))
        self._seitenspalten_breiten_setzen()
        if neu_bauen:
            # Zeitleiste und Avatar lesen ihre Groesse beim Bauen, also neu
            # bauen. Die Kacheln der Patientenauswahl bauen sich bei jedem
            # Anzeigen ohnehin neu.
            self._patient_kopf_setzen()
            self._zeitleiste_aktualisieren()
        # Die kleine Hoehe haengt an Schrift und Piktogrammen
        if not self._leiste_faehrt():
            self._leiste_hoehe_anwenden()
