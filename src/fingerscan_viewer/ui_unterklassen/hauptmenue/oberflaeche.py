from PySide6.QtCore import Qt, QTimer, QFileSystemWatcher, QVariantAnimation, QEasingCurve, QAbstractAnimation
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
from ui_unterklassen.hauptmenue.seiten_leiste import SeitenKnopf, SeitenFeld, SeitenAbstand
from ui_unterklassen.hauptmenue.kopf_knopf import IconKopfKnopf


class UI_Aufbau_Mixin:
    # Alles, was Widgets erzeugt und anordnet. HauptFenster erbt davon.

    def _software_aufbauen(self):
        # Erst beim ersten gewaehlten Patienten, der VTK-Viewer braucht eine
        # Weile. Kommt als zweiter Bildschirm neben den Title Screen, der
        # bleibt fuer 'Patient wechseln' erhalten.
        zentral_widget = QWidget()
        self.hauptansicht = zentral_widget
        self.bildschirme.addWidget(zentral_widget)
        # Oben die Leiste links und der Viewer, darunter ueber die ganze
        # Fensterbreite die Verwaltungsleiste. Beide Leisten haben einen
        # blauen Strich mit Pfeil-Knopf, der zwischen zwei Groessen umschaltet.
        zentral_layout = QVBoxLayout(zentral_widget)
        zentral_layout.setContentsMargins(0, 0, 0, 0)
        zentral_layout.setSpacing(0)
        arbeitsbereich = QWidget()
        haupt_layout = QHBoxLayout(arbeitsbereich)
        # Die Leiste links liegt buendig am Fensterrand wie die Leiste unten.
        # Den bisherigen Rand oben bekommt die Viewer-Spalte, dann bleibt der
        # Viewer, wo er war.
        _, rand_oben, _, _ = haupt_layout.getContentsMargins()
        haupt_layout.setContentsMargins(0, 0, 0, 0)
        haupt_layout.setSpacing(0)
        zentral_layout.addWidget(arbeitsbereich, stretch=1)

        self.knopf_spalte = QWidget()
        self.knopf_spalte.setObjectName("knopf_spalte")
        self.knopf_layout = QVBoxLayout(self.knopf_spalte)
        # Alle Felder so breit wie die Leiste und direkt untereinander,
        # Abstand nur oben und unten
        self.knopf_layout.setContentsMargins(0, k.SEITEN_RAND, 0, k.SEITEN_RAND)
        self.knopf_layout.setSpacing(0)

        # --- Patient oben links ---
        # Wer gerade offen ist, und der Weg zurueck zur Patientenauswahl
        self.patient_kopf = QWidget()
        patient_kopf_layout = self._seiten_layout(self.patient_kopf)
        # Nur eine Anzeige ohne Rahmen, ein langer Name bricht um. Der volle
        # Pfad steht im Tooltip.
        self.patient_feld = SeitenFeld("", "person.svg")
        self.patient_feld.setObjectName("patient_feld")
        self._seiten_widget_merken(self.patient_feld, k.SEITEN_FELD_BREITE, k.SEITEN_FELD_HOEHE)
        patient_kopf_layout.addWidget(self.patient_feld)
        self.button_patient_wechseln = self._knopf(
            "Patient wechseln", self.patient_wechseln_klick, patient_kopf_layout, icon="haus.svg")
        self.button_patient_wechseln.setToolTip("Zurück zur Patientenauswahl. Geht nur im Hauptmenü.")
        # Gehoert zum Patienten, nicht zu den Funktionen: ohne Linien und mit
        # Abstand nach unten. Der Abstand waechst mit "Knöpfe links" und
        # schrumpft, wenn es eng wird, statt die Leiste scrollen zu lassen.
        self.button_patient_wechseln.ohne_linie()
        self.knopf_layout.addWidget(self.patient_kopf)
        patient_abstand = SeitenAbstand(k.SEITEN_PATIENT_ABSTAND)
        self._seiten_widget_merken(patient_abstand, None, k.SEITEN_PATIENT_ABSTAND)
        self.knopf_layout.addWidget(patient_abstand)

        # --- Hauptmenue ---
        # Nur hier gibt es Icons, deshalb laesst sich die Leiste nur im
        # Hauptmenue schmal machen
        self.haupt_buttons_container = QWidget()
        haupt_buttons_layout = self._seiten_layout(self.haupt_buttons_container)
        self.button_isolieren = self._knopf(
            "Finger isolieren", self.isolieren_klick, haupt_buttons_layout, icon="finger.svg")
        self.button_zeichnen = self._knopf(
            "Bereich einzeichnen", self.zeichnen_klick, haupt_buttons_layout, icon="stift.svg")
        self.button_vermessen = self._knopf(
            "Scan vermessen", self.vermessen_klick, haupt_buttons_layout, icon="vermessen.svg")
        self.button_heatmap = self._knopf(
            "2D Heatmap /\nGenesungsverlauf", self.heatmap_klick, haupt_buttons_layout, icon="heatmap2D.svg")
        self.button_genesungsverlauf = self._knopf(
            "3D Heatmap /\nGenesungsverlauf", self.genesungsverlauf_3d_klick, haupt_buttons_layout,
            icon="heatmap3D.svg")
        self.knopf_layout.addWidget(self.haupt_buttons_container)

        # --- Isolieren-Wahl ---
        self.isolieren_wahl_container = QWidget()
        wahl_layout = self._seiten_layout(self.isolieren_wahl_container)
        self.button_automatisch = self._knopf("Automatische\nEinstellungen", self.automatisch_klick, wahl_layout)
        self.button_manuell = self._knopf("Selbst justieren", self.manuell_klick, wahl_layout)

        self.ebene_einstellen_container = QWidget()
        ebene_layout = self._seiten_layout(self.ebene_einstellen_container)
        # Beschriftungen und Schieberegler mit etwas Abstand zum Rand, der
        # Bestaetigen-Knopf darunter wieder buendig wie alle Felder
        regler = QWidget()
        regler_layout = QVBoxLayout(regler)
        regler_layout.setContentsMargins(k.SEITEN_TEXT_RAND, 6, k.SEITEN_TEXT_RAND, k.SEITEN_TEXT_RAND)
        ebene_layout.addWidget(regler)
        abstand = k.ISOLIEREN_STANDARD_WERTE["schnitt_abstand"]
        # Geschuetzte Leerzeichen, dann bricht der Text nie zwischen Zahl und Einheit um
        self.label_abstand = QLabel(f"Abstand über der Falte: {abstand:.0f}\u00a0mm")
        self.slider_abstand = self._ebenen_slider(
            k.ISOLIEREN_ABSTAND_MIN, k.ISOLIEREN_ABSTAND_MAX, int(abstand), regler_layout, self.label_abstand)
        self.slider_abstand.setToolTip(
            "Wie weit über der Zwischenfingerfalte entlang der Fingerachse geschnitten wird. "
            "Hängt der Nachbarfinger nach dem Schnitt noch dran, den Abstand vergrößern. "
            f"Unter {k.ISOLIEREN_ZYLINDER_OBEN:.0f} mm trennt die Ebene trotzdem dort, darunter geht es "
            "nur in einem Zylinder um den Finger weiter, z. B. wenn eine Markierung unter die Falte ragt."
        )
        self.label_pca_radius = QLabel(f"Achsen-Radius: {k.PCA_RADIUS:.0f}\u00a0mm")
        self.slider_pca_radius = self._ebenen_slider(
            int(k.PCA_RADIUS_MIN), int(k.PCA_RADIUS_MAX), int(k.PCA_RADIUS),
            regler_layout, self.label_pca_radius)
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

        # --- Malen-Wahl (manuell oder schwarzer Stift) ---
        # Erst die Wahl, das Malen startet erst mit "Manuell einzeichnen".
        # Waehrend gemalt wird, steht nur noch "Fertig" da.
        self.malen_wahl_container = QWidget()
        malen_wahl_layout = self._seiten_layout(self.malen_wahl_container)
        self.button_weiter_malen = self._knopf("Fertig manuell\ngezeichnet", self.weiter_klick_malen, malen_wahl_layout)
        self.button_weiter_malen.setVisible(False)
        self.button_manuell_einzeichnen = self._knopf(
            "Manuell einzeichnen", self.manuell_einzeichnen_klick, malen_wahl_layout)
        # Schwarzer Stift auf heller Haut. Braucht weder Pipette noch
        # Farbwahl, weil Schwellwert und Bildaufbereitung fest sind. Das
        # alte "Automatisch einzeichnen" mit Farbwahl ist raus, es ging nicht
        # gut.
        self.button_stift_einzeichnen = self._knopf(
            k.STIFT_KNOPF_TEXT, self.stift_einzeichnen_klick, malen_wahl_layout)
        self.button_stift_einzeichnen.setToolTip(k.STIFT_KNOPF_HILFE)

        self.knopf_layout.addWidget(self.malen_wahl_container)
        self.malen_wahl_container.setVisible(False)

        # --- Vermessen-Malen (mehrere Flaechen nacheinander) ---
        self.vermessen_malen_container = QWidget()
        vermessen_malen_layout = self._seiten_layout(self.vermessen_malen_container)
        self._knopf("Messung(en)\nspeichern", self.vermessungen_speichern_klick, vermessen_malen_layout)
        self._knopf("Letzte Fläche\nzurücknehmen", self.letzte_flaeche_zuruecknehmen, vermessen_malen_layout)
        # Anteil an der Fingerflaeche - nur sinnvoll bei einem isolierten Finger,
        # sonst waere der Bezugswert die halbe Hand
        self.checkbox_anteil = QCheckBox(k.ANTEIL_CHECKBOX_TEXT)
        self.checkbox_anteil.setObjectName("anteil_checkbox")
        vermessen_malen_layout.addWidget(self.checkbox_anteil)
        self.knopf_layout.addWidget(self.vermessen_malen_container)
        self.vermessen_malen_container.setVisible(False)

        # --- Strecken vermessen (mehrere Strecken mit beliebig vielen Punkten) ---
        # Punkte setzt der Rechtsklick, abgeschlossen wird hier
        self.strecken_container = QWidget()
        strecken_layout = self._seiten_layout(self.strecken_container)
        self._knopf("Strecke abschließen", self.strecke_abschliessen_klick, strecken_layout)
        self._knopf("Letzten Punkt\nzurücknehmen", self.strecke_punkt_zuruecknehmen, strecken_layout)
        self._knopf("Letzte Strecke\nzurücknehmen", self.letzte_strecke_zuruecknehmen, strecken_layout)
        self._knopf("Messung(en)\nspeichern", self.strecken_speichern_klick, strecken_layout)
        self.knopf_layout.addWidget(self.strecken_container)
        self.strecken_container.setVisible(False)

        # --- Farbe-Wahl (Untersuchungs-Farbe beim manuellen Speichern) ---
        self.farbe_wahl_container = QWidget()
        farbe_wahl_layout = self._seiten_layout(self.farbe_wahl_container)
        num_untersuchung = 1
        for name, farbe in [("rot", "rot"), ("orange", "orange"), ("gelb", "gelb"), ("grün", "grün"), ("blau", "blau")]:
            self._knopf(f"Untersuchung {num_untersuchung} \n{name}", lambda checked=False, f=farbe: self.farbenwahl(f), farbe_wahl_layout)
            num_untersuchung = num_untersuchung + 1
        num_untersuchung = 1
        self.knopf_layout.addWidget(self.farbe_wahl_container)
        self.farbe_wahl_container.setVisible(False)

        # --- Vermessen-Wahl ---
        self.vermessung_wahl_container = QWidget()
        vermessung_wahl_layout = self._seiten_layout(self.vermessung_wahl_container)
        self._knopf("Strecken\nvermessen", self.strecken_vermessen_start, vermessung_wahl_layout, icon="Strecke.svg")
        self._knopf("Flächen\nvermessen", self.bereich_vermessen_start, vermessung_wahl_layout, icon="flache.svg")
        self._knopf("Volumen\nvermessen", self.volumen_messen_klick, vermessung_wahl_layout, icon="volumen.svg")
        self.knopf_layout.addWidget(self.vermessung_wahl_container)
        self.vermessung_wahl_container.setVisible(False)

        # --- Volumen-Container ---
        self.volumen_container = QWidget()
        volumen_layout = self._seiten_layout(self.volumen_container)
        self._knopf("Gesamtes Volumen\nberechnen", self.volumen_ganzes_mesh_messen_klick, volumen_layout)
        self._knopf("Volumen über der\nmarkierten Fläche", self.volumen_alles_ueber_markierung, volumen_layout)
        self._knopf("Volumen ab\nGummiring berechnen", self.volumen_ueber_ring, volumen_layout)
        self._knopf("Volumen ab der\nZwischenfingerfalte", self.volumen_ab_fingerzwischenfalte_klick, volumen_layout)

        self.markierung_farbwahl = FarbAuswahlWidget(standard_farbe="#DD11ED")
        self.markierung_farbwahl.button_pipette.clicked.connect(
            lambda: self.pipette_aktivieren(self.markierung_farbwahl))
        self._farbwahl_merken(self.markierung_farbwahl)
        volumen_layout.addSpacing(k.SEITEN_GRUPPEN_ABSTAND)
        volumen_layout.addWidget(self.markierung_farbwahl)

        self.knopf_layout.addWidget(self.volumen_container)
        self.volumen_container.setVisible(False)

        # --- Volumen-Ergebnis: das Untermenue nach jeder Volumen-Messung ---
        # Bei "Gesamtes Volumen" und "ueber der markierten Flaeche" mit einem
        # Regler, der die Schnittebene live verschiebt, sonst nur Speichern.
        self.volumen_ergebnis_container = QWidget()
        ergebnis_layout = self._seiten_layout(self.volumen_ergebnis_container)
        self.volumen_regler = QWidget()
        volumen_regler_layout = QVBoxLayout(self.volumen_regler)
        volumen_regler_layout.setContentsMargins(k.SEITEN_TEXT_RAND, 6, k.SEITEN_TEXT_RAND, k.SEITEN_TEXT_RAND)
        # Kleine Schrift mit Umbruch wie bei den Reglern beim Isolieren
        self.label_volumen_ebene = QLabel("")
        self.label_volumen_ebene.setObjectName("seiten_text")
        self.label_volumen_ebene.setWordWrap(True)
        volumen_regler_layout.addWidget(self.label_volumen_ebene)
        # In Zehntel mm, Bild auf/ab springt um 1 mm
        self.slider_volumen_ebene = QSlider(Qt.Horizontal)
        self.slider_volumen_ebene.setSingleStep(1)
        self.slider_volumen_ebene.setPageStep(10)
        self.slider_volumen_ebene.setToolTip(
            "Verschiebt die gelbe Schnittebene. Gezählt wird alles, was darüber liegt.")
        self.slider_volumen_ebene.valueChanged.connect(lambda wert: self._volumen_bei_versatz(wert / 10.0))
        volumen_regler_layout.addWidget(self.slider_volumen_ebene)
        ergebnis_layout.addWidget(self.volumen_regler)
        # Speichert den aktuellen Stand als eigenen Scan
        self._knopf("Volumen\nspeichern", self.volumen_speichern_klick, ergebnis_layout)
        self.knopf_layout.addWidget(self.volumen_ergebnis_container)
        self.volumen_ergebnis_container.setVisible(False)

        self.knopf_layout.addStretch(1)

        # --- Navigation ---
        # Ganz unten in der Leiste, hinter dem Stretch. Sichtbar genau dann,
        # wenn das Hauptmenue weg ist, das regelt der eventFilter auf
        # haupt_buttons_container in userinterface.py, sonst niemand.
        self.navigatecontainer = QWidget()
        navigate_layout = self._seiten_layout(self.navigatecontainer)
        self.button_hauptmenue = self._knopf(
            "Zurück zum\nHauptmenü", self.lade_main_menu, navigate_layout, icon="zurueck.svg")
        self.knopf_layout.addWidget(self.navigatecontainer)
        self.navigatecontainer.setVisible(False)

        # --- Leiste ganz links ins Haupt-Layout ---
        # Die Knopf-Spalte in einer Scroll-Flaeche: bei grossen Knoepfen wuerde
        # sie sonst hoeher als der Bildschirm und das Fenster gleich mit.
        # Rechts daneben der blaue Strich mit dem Pfeil, der die Leiste
        # zwischen offen (Name und Icon) und schmal (nur Icon) umschaltet.
        self.knopf_bereich = QScrollArea()
        self.knopf_bereich.setFrameShape(QFrame.NoFrame)
        self.knopf_bereich.setWidgetResizable(True)
        self.knopf_bereich.setWidget(self.knopf_spalte)
        self.seiten_kante = LeistenKante(seite="links")
        self.seiten_kante.umschalten.connect(self._seitenleiste_umschalten)
        haupt_layout.addWidget(self.knopf_bereich)
        haupt_layout.addWidget(self.seiten_kante)
        # Offen ist Standard. In den Untermenues ist sie immer offen, dort
        # gibt es keine Icons.
        self._seitenleiste_offen = self.einstellungen.value(k.SEITENLEISTE_OFFEN_SCHLUESSEL, True, type=bool)
        self._seiten_animation = QVariantAnimation(self)
        self._seiten_animation.setDuration(k.LEISTE_ANIMATION_MS)
        self._seiten_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self._seiten_animation.valueChanged.connect(lambda wert: self.knopf_bereich.setFixedWidth(int(wert)))
        self._seiten_animation.finished.connect(self._seitenleiste_scrollleisten_setzen)
        # Wird links ein anderer Container sichtbar oder aendert sich eine
        # Knopfgroesse, die Breite der Spalte neu rechnen
        self.knopf_spalte.installEventFilter(self)
        # Wird die Leiste niedriger oder hoeher (Leiste unten faehrt auf oder
        # zu), kann die Scrollleiste kommen oder gehen und damit die Breite
        self.knopf_bereich.installEventFilter(self)
        # Hauptmenue weg heisst Untermenue, dann faehrt die Leiste auf, und
        # zurueck im Hauptmenue wieder zu, wenn sie vorher schmal war
        self.haupt_buttons_container.installEventFilter(self)

        # --- Viewer ---
        self.viewer_spalte = QWidget()
        viewer_layout = QVBoxLayout(self.viewer_spalte)
        rand_l, rand_o, rand_r, rand_u = viewer_layout.getContentsMargins()
        viewer_layout.setContentsMargins(rand_l, rand_o + rand_oben, rand_r, rand_u)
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
        # Das Zahnrad als SVG, das Textzeichen sah unter Windows ganz anders aus
        self.button_einstellungen = self._kopf_knopf(
            None, "Einstellungen", self.einstellungen_oeffnen, kopf_hoehe, icon="einstellungen.svg")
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

    def _knopf(self, text: str, funktion, ziel_layout, icon=None) -> SeitenKnopf:
        # Ein Feld der Leiste links, alle gleich gross. Mit Icon steht der Name
        # auch im Tooltip, schmal ist sonst nur das Icon zu sehen.
        button = SeitenKnopf(text, icon)
        if icon:
            button.setToolTip(" ".join(text.split()))
        self._seiten_widget_merken(button, k.SEITEN_FELD_BREITE, k.SEITEN_FELD_HOEHE)
        button.clicked.connect(funktion)
        ziel_layout.addWidget(button)
        return button

    def _seiten_layout(self, container) -> QVBoxLayout:
        # Ohne Rand und Abstand, dann liegen die Felder direkt untereinander
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        return layout

    def _kopf_knopf(self, text, tooltip, funktion, hoehe, icon=None) -> QToolButton:
        # Kleiner Knopf ohne Rahmen oben rechts, wie das Zahnrad. Mit icon ein
        # SVG statt Text.
        if icon:
            knopf = IconKopfKnopf(icon, k.ZAHNRAD_ICON)
        else:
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
        # Kleine Schrift mit Umbruch, sonst wird die Leiste breiter als die Felder
        label.setObjectName("seiten_text")
        label.setWordWrap(True)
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
        # Name im obersten Feld links, das Icon malt das Feld selbst
        self.patient_feld.setText(self.patient_ordner.name if self.patient_ordner else "")
        self.patient_feld.setToolTip(str(self.patient_ordner) if self.patient_ordner else "")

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
        # Ohne Hoehe nur die Breite, die Hoehe ergibt sich dann aus der Schrift,
        # ohne Breite nur die Hoehe, die Breite ergibt sich aus der Leiste.
        self._seiten_widgets.append((widget, breite, hoehe))
        self._seiten_widget_groesse_setzen(widget, breite, hoehe)

    def _seiten_widget_groesse_setzen(self, widget, breite, hoehe):
        if isinstance(widget, SeitenKnopf):
            # Felder haben nur eine feste Hoehe, die Breite faehrt mit der Leiste
            widget.setze_groesse(self._skaliert(breite, "links"), self._skaliert(hoehe, "links"))
        elif isinstance(widget, SeitenAbstand):
            widget.setze_hoehe(self._skaliert(hoehe, "links"))
        elif breite is None:
            widget.setFixedHeight(self._skaliert(hoehe, "links"))
        elif hoehe is None:
            widget.setFixedWidth(self._skaliert(breite, "links"))
        else:
            widget.setFixedSize(self._skaliert(breite, "links"), self._skaliert(hoehe, "links"))

    def _farbwahl_merken(self, farbwahl):
        # Die Pipette ist ein Feld wie alle anderen, die Vorschau fuellt die
        # Breite der Leiste bis auf den Rand
        farbwahl.setObjectName("seiten_farbwahl")
        self._seiten_widget_merken(farbwahl.vorschau, None, 40)
        self._seiten_widget_merken(farbwahl.button_pipette, k.SEITEN_FELD_BREITE, k.SEITEN_FELD_HOEHE)

    # ---------- Leiste links: offen oder schmal ----------

    def _seitenleiste_wirklich_offen(self):
        # Ohne Hauptmenue ist ein Untermenue offen, dort gibt es keine Icons
        return self._seitenleiste_offen or self.haupt_buttons_container.isHidden()

    def _seitenleiste_ziel_breite(self):
        # Offen so breit wie ein Feld, schmal so breit wie hoch. Die
        # senkrechte Scrollleiste nur, wenn der Inhalt nicht in die Hoehe
        # passt. Hoechstens SEITENSPALTE_MAX_ANTEIL der Fensterbreite, sonst
        # wuerden grosse Knoepfe das Fenster ueber den Bildschirm hinaus aufziehen.
        feld = k.SEITEN_FELD_BREITE if self._seitenleiste_wirklich_offen() else k.SEITEN_FELD_HOEHE
        breite = self._skaliert(feld, "links")
        if self.knopf_spalte.minimumSizeHint().height() > self.knopf_bereich.height():
            breite += self.knopf_bereich.verticalScrollBar().sizeHint().width()
        return min(breite, int(self.width() * k.SEITENSPALTE_MAX_ANTEIL))

    def _seitenleiste_umschalten(self):
        self._seitenleiste_offen = not self._seitenleiste_offen
        self.einstellungen.setValue(k.SEITENLEISTE_OFFEN_SCHLUESSEL, self._seitenleiste_offen)
        print("Left bar opened" if self._seitenleiste_offen else "Left bar made narrow")
        self._seitenleiste_breite_anwenden(animiert=True)

    def _seitenleiste_breite_anwenden(self, animiert=False):
        # Ohne animiert sofort, z.B. beim Start, bei neuer Fenstergroesse oder
        # neuen Knopfgroessen. Laeuft gerade eine Fahrt, nur ihr Ziel
        # nachziehen, sonst wuerde sie abgebrochen und die Leiste springen.
        if getattr(self, "knopf_bereich", None) is None:
            return
        ziel = self._seitenleiste_ziel_breite()
        offen = self._seitenleiste_wirklich_offen()
        self.seiten_kante.setze_offen(offen, gesperrt=self.haupt_buttons_container.isHidden())
        if self._seiten_animation.state() == QAbstractAnimation.Running:
            self._seiten_animation.setEndValue(ziel)
            return
        if not animiert or not self.knopf_bereich.isVisible() or self.knopf_bereich.width() == ziel:
            self.knopf_bereich.setFixedWidth(ziel)
            self._seitenleiste_scrollleisten_setzen()
            return
        # Waehrend der Fahrt keine waagrechte Scrollleiste, die wuerde sonst
        # kurz aufblitzen, solange die Leiste schmaler als ihr Inhalt ist
        self.knopf_bereich.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._seiten_animation.setStartValue(self.knopf_bereich.width())
        self._seiten_animation.setEndValue(ziel)
        self._seiten_animation.start()

    def _seitenleiste_scrollleisten_setzen(self):
        # Waagrecht scrollen nur offen, falls die Leiste an der Obergrenze
        # haengt. Schmal sind ohnehin nur die Icons zu sehen.
        if self._seitenleiste_wirklich_offen():
            self.knopf_bereich.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        else:
            self.knopf_bereich.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

    def _seitenleiste_faehrt(self):
        return self._seiten_animation.state() == QAbstractAnimation.Running

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # Die Obergrenze haengt an der Fensterbreite
        self._seitenleiste_breite_anwenden()

    def _knopf_groessen_anwenden(self, neu_bauen=True):
        for widget, breite, hoehe in self._seiten_widgets:
            self._seiten_widget_groesse_setzen(widget, breite, hoehe)
        # Die Schriften haengen am App-Stylesheet, also das neu setzen
        QApplication.instance().setStyleSheet(QSS + knopf_groessen_qss(self.knopf_groessen))
        self._seitenleiste_breite_anwenden()
        if neu_bauen:
            # Zeitleiste und Avatar lesen ihre Groesse beim Bauen, also neu
            # bauen. Die Kacheln der Patientenauswahl bauen sich bei jedem
            # Anzeigen ohnehin neu.
            self._patient_kopf_setzen()
            self._zeitleiste_aktualisieren()
        # Die kleine Hoehe haengt an Schrift und Piktogrammen
        if not self._leiste_faehrt():
            self._leiste_hoehe_anwenden()
