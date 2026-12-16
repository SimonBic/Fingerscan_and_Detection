
import shutil
import time
import pyvista as p_v
import vtk
import numpy as np
from pathlib import Path
from scipy.spatial import cKDTree

from PySide6.QtWidgets import (
    QMainWindow, 
    QApplication, 
    QLabel,
    QVBoxLayout, 
    QPushButton, 
    QDialog,
    QFileDialog,
    QInputDialog,
    QMessageBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView)
from PySide6.QtCore import (
    Qt,
    QEvent,
    QSize,
    QSettings,
    QUrl,
    QTimer)
from PySide6.QtGui import (
    QIcon,
    QCursor,
    QDesktopServices,
    QPixmap)

from logik.utils import generator_bis_ende
from logik.farberkennung import textur_farbe_an_punkt
from logik.schwarzer_stift import markiere_strich
from logik.messungen import (
    berechne_flaeche_und_umfang, 
    volumen_ab_markierung,
    volumen_ab_ring, 
    volumen_ab_fingerzwischenfalte,
    flaeche_ab_fingerzwischenfalte,
    flaeche_oberhalb_falte,
    volumen_gesamtes_mesh,
    geodaetischer_abschnitt,
    offener_rand_ebene,
    volumen_auswahl,
    volumen_ueber_ebene,
    regler_bereich,
    schnitt_ebene_flaeche)
from ui_unterklassen.hauptmenue.farbauswahl_widget import FarbAuswahlWidget
from logik.isolate_finger import isolate_finger, berechne_schnitt
from logik.scan_laden_speichern import (
    rendere_teile,
    load_teilmeshe_mit_textur,
    lade_isolate_finger_parameter,
    speichere_isolate_finger_parameter,
    Vorlader)
from logik.scan_speicher import SPEICHER, volles_bild_vergessen
from logik.draw_area_on_scan import (
    draw_main, 
    save_drawn_area, 
    lese_markierungsfarbe)
from logik.vermessung_speichern import (
    baue_zahl_fuer_messung,
    speichere_vermessung,
    schreibe_ergebnis_liste,
    baue_zahl_fuer_strecke,
    baue_schlauch,
    speichere_strecken,
    schreibe_strecken_liste,
    volumen_darstellung,
    speichere_volumen,
    schreibe_volumen_liste)
from logik.heatmap3D import (
    speichere_genesungsverlauf,
    faerbe_genesungsverlauf_ein,
    lade_markierung_mesh,
    markierung_abtasten,
    gewinner_aus_treffern,
    nagel_oval,
    nagel_ansicht,
    ausrichtung_aus_ansicht)
from logik.heatmap2D import heatmap_main
from logik.patientenordner import (
    untersuchungen_sammeln,
    untersuchung_meta,
    untersuchung_text,
    heatmaps_je_digitus,
    meta_ordner,
    scan_info,
    scan_info_aendern,
    scan_typ,
    scan_finden,
    nachkommen,
    isolierter_vorfahr,
    markierte_scans,
    vom_isolierten_finger,
    obj_datei,
    meta_schreiben,
    nummer_pruefen,
    naechste_nummer,
    ordner_name_pruefen,
    scan_name_pruefen,
    scan_dateien_sammeln,
    scan_dateien_pruefen,
    scan_importieren,
    patient_anlegen,
    patient_signatur,
    papierkorb_ziel)
from ui_unterklassen.patientenverwaltung.untersuchungs_dialog import UntersuchungDialog
from ui_unterklassen.patientenverwaltung.loesch_dialog import LoeschDialog
from ui_unterklassen.patientenverwaltung.scan_name_dialog import ScanNameDialog
from ui_unterklassen.patientenverwaltung.heatmap_dialog import HeatmapDialog
from ui_unterklassen.hauptmenue.oberflaeche import UI_Aufbau_Mixin
from ui_unterklassen.titelbildschirm.titel_bildschirm import TitelBildschirm
from ui_unterklassen.hilfe.anleitungfenster import AnleitungFenster
from ui_unterklassen.terminal.terminal_fenster import TerminalFenster
from ui_unterklassen.hauptmenue.root_ordner_dialog import root_ordner_waehlen
from ui_unterklassen.hauptmenue.hintergrund_arbeit import Arbeiter, HauptthreadAufruf, PlotterVertreter
from ui_unterklassen.hauptmenue.ladeanzeige import Ladeanzeige
from theme import QSS, knopf_groessen_qss
import konstanten as k


class HauptFenster(UI_Aufbau_Mixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fingerscan-Viewer")
        self.setWindowIcon(QIcon(str(k.LOGO_PFAD)))
        self.resize(1920, 1080)
        # QMainWindow nimmt von sich aus Drops an. Auf dem Title Screen gibt es
        # aber noch keinen Plotter, dropEvent wuerde ins Leere greifen -
        # eingeschaltet wird es erst in _software_aufbauen
        self.setAcceptDrops(False)

        self.einstellungen = QSettings(k.EINSTELLUNGEN_FIRMA, k.EINSTELLUNGEN_APP)
        self.root_ordner = self.einstellungen.value(k.ROOT_ORDNER_SCHLUESSEL, "")
        self.knopf_groessen = self._knopf_groessen_lesen()
        self._seiten_widgets = []
        # Schon fuer die Patientenauswahl, die Kacheln wachsen mit "nav"
        QApplication.instance().setStyleSheet(QSS + knopf_groessen_qss(self.knopf_groessen))

        # Der gewaehlte Patient. Solange einer offen ist, zeigt die Software
        # nur ihn, andere erst nach 'Patient wechseln'.
        self.patient_ordner = None
        self._angezeigte_signatur = None
        # Die eigentliche Oberflaeche, gebaut beim ersten gewaehlten Patienten
        self.hauptansicht = None

        # aktueller_ordner, aktuelle_teile, aktuelles_hand_mesh und plotter
        # gehoeren jetzt dem aktiven Viewer, siehe Properties unten
        self.isolieren_ablauf = None
        self.automatisch_modus_aktiv = False
        self.zeichnungs_status = {"flaeche": None, "landmarken": None, "punkte_eingezeichnet": None,
                                  "auswahl": None, "auswahl_punkte": None, "mess_flaeche": None}
        # Mehrfach-Vermessung: je Eintrag
        # {"flaeche", "mess_flaeche", "flaeche_mm2", "umfang_mm", "actor",
        #  "zahl_actor", "auswahl", "auswahl_punkte"}. mess_flaeche ist die
        # feinere Flaeche nur fuer die Zahlen (draw_area_on_scan.mess_flaeche).
        # auswahl und auswahl_punkte sind das Selection-Feld ueber die ganze
        # Hand, damit faerbt speichere_vermessung die Hand genau an der
        # gezeichneten Linie ein.
        self.vermessungen = []
        # Strecken vermessen: die fertigen Strecken, je Eintrag {"pfad",
        # "laenge_mm", "teil_laengen", "punkte_anzahl", "actors"}, und die
        # gerade offene (siehe _neue_offene_strecke)
        self.strecken = []
        self._offene_strecke = None
        # Volumen: die zuletzt gemessene, die "Volumen speichern" speichert,
        # und der Stand des Reglers im Untermenue (gesamt / Markierung)
        self._letzte_volumen = None
        self._volumen_regler = None
        # Rot und Resthand erst neu, wenn der Regler kurz stillsteht
        self._volumen_nachlauf = QTimer(self)
        self._volumen_nachlauf.setSingleShot(True)
        self._volumen_nachlauf.setInterval(k.VOLUMEN_REGLER_NACHLAUF_MS)
        self._volumen_nachlauf.timeout.connect(self._volumen_nachlauf_fertig)
        self.ebenen_kontext = None
        self.isolieren_phase = None
        self.genesungsverlauf_warteschlange = []
        self.genesungsverlauf_digitus = None
        self.genesungsverlauf_index = 0
        self.genesungsverlauf_gewinner = {}
        self.genesungsverlauf_aktuell_rotiert = None
        self._genesungsverlauf_mesh_fuer_klick = None
        # Nagel ins Oval drehen, siehe _nagel_ausrichtung_starten
        self._nagel_ausrichtung_aktiv = False
        self._nagel_plotter = None
        self._nagel_oval_actor = None
        self._nagel_winkel = 0.0
        self._nagel_hoehe = 0.0
        self._nagel_hoehen_bereich = (0.0, 0.0)
        self._nagel_abstand = 0.0
        self._nagel_maus = None
        self._genesungsverlauf_referenz_ansicht = None
        self._genesungsverlauf_ausrichtungen = {}
        self._genesungsverlauf_2d = []
        # Je Farbe die getroffenen Punkte der Referenz, erst am Ende wird
        # daraus genesungsverlauf_gewinner (Loecher zu, dann der Rang)
        self._genesungsverlauf_treffer = {}
        self._genesungsverlauf_baum = None
        self._anleitung_fenster = None
        self._terminal_fenster = None
        # Laedt beim Oeffnen eines Patienten seine Scans im Hintergrund vor
        self._vorlader = Vorlader()
        # Rechnungen im Hintergrund (Finger isolieren), siehe _im_hintergrund
        self._hauptthread = HauptthreadAufruf(self)
        self._arbeiter = None
        self._ladeanzeige = None

        # Zuerst der Title Screen im selben Fenster, darueber geht es zur
        # Patientenauswahl. Die eigentliche Oberflaeche (mit dem teuren
        # VTK-Viewer) entsteht erst beim ersten gewaehlten Patienten, so ist
        # das Fenster sofort da. Beide liegen in einem Stapel, der Title
        # Screen bleibt fuer 'Patient wechseln' erhalten.
        self.titel_bildschirm = TitelBildschirm(self.root_ordner, self._skaliert)
        self.titel_bildschirm.software_starten.connect(self._software_starten)
        self.titel_bildschirm.root_ordner_bearbeiten.connect(self._titel_root_ordner)
        self.titel_bildschirm.patient_gewaehlt.connect(self.patient_oeffnen)
        self.titel_bildschirm.neuer_patient.connect(self.neuer_patient_klick)
        self.bildschirme = QStackedWidget()
        self.bildschirme.addWidget(self.titel_bildschirm)
        self.setCentralWidget(self.bildschirme)

    # ---------- Title Screen ----------

    def _software_starten(self):
        self._patientenauswahl_zeigen()

    def _titel_root_ordner(self):
        ergebnis = root_ordner_waehlen(self, self.root_ordner)
        if ergebnis is None:
            return
        pfad = ergebnis["pfad"]
        self.root_ordner = pfad
        self.einstellungen.setValue(k.ROOT_ORDNER_SCHLUESSEL, pfad)
        # Die Patientenauswahl liest den Root-Ordner bei jedem Anzeigen neu
        self.titel_bildschirm.setze_root_ordner(pfad)

    # ---------- Aktiver Viewer ----------
    # Der restliche Code arbeitet weiter mit self.plotter, self.aktueller_ordner
    # usw. Die zeigen ueber diese Properties immer auf den aktiven Viewer.
    # Auf dem Title Screen gibt es noch keinen, dann None.

    def _aktive_kachel(self):
        raster = getattr(self, "viewer_raster", None)
        return raster.aktiv if raster is not None else None

    @property
    def plotter(self):
        kachel = self._aktive_kachel()
        return kachel.plotter if kachel is not None else None

    @property
    def aktueller_ordner(self):
        kachel = self._aktive_kachel()
        return kachel.ordner if kachel is not None else None

    @aktueller_ordner.setter
    def aktueller_ordner(self, wert):
        self._aktive_kachel().ordner = wert

    @property
    def aktuelle_teile(self):
        kachel = self._aktive_kachel()
        return kachel.teile if kachel is not None else None

    @aktuelle_teile.setter
    def aktuelle_teile(self, wert):
        self._aktive_kachel().teile = wert

    @property
    def aktuelles_hand_mesh(self):
        kachel = self._aktive_kachel()
        return kachel.hand_mesh if kachel is not None else None

    @aktuelles_hand_mesh.setter
    def aktuelles_hand_mesh(self, wert):
        self._aktive_kachel().hand_mesh = wert

    def _knopf_groessen_lesen(self):
        groessen = {}
        for gruppe, schluessel in k.KNOPF_GROESSEN_SCHLUESSEL.items():
            try:
                wert = int(self.einstellungen.value(schluessel, 100))
            except (TypeError, ValueError):
                wert = 100
            # Ohne Fortgeschrittenen Modus nur 50 bis 200 %, auch wenn noch
            # ein Wert von frueher mit Haken gespeichert ist
            if self._fortgeschrittener_modus():
                untere, obere = k.KNOPF_GROESSE_FORTGESCHRITTEN_MIN, k.KNOPF_GROESSE_FORTGESCHRITTEN_MAX
            else:
                untere, obere = k.KNOPF_GROESSE_MIN, k.KNOPF_GROESSE_MAX
            groessen[gruppe] = min(max(wert, untere), obere)
        return groessen

    def _fortgeschrittener_modus(self):
        # Standardmaessig aus, dann gehen hoechstens 9 Viewer
        return self.einstellungen.value(k.FORTGESCHRITTEN_SCHLUESSEL, False, type=bool)

    def _viewer_anzahl_max(self):
        return k.VIEWER_ANZAHL_MAX if self._fortgeschrittener_modus() else k.VIEWER_ANZAHL_NORMAL_MAX

    def _viewer_anzahl_lesen(self):
        try:
            anzahl = int(self.einstellungen.value(k.VIEWER_ANZAHL_SCHLUESSEL, 1))
        except (TypeError, ValueError):
            anzahl = 1
        return min(max(anzahl, 1), self._viewer_anzahl_max())

    def _im_hauptmenue(self):
        # Der Arbeitszustand (Isolieren, Zeichnen, Vermessen ...) gibt es nur
        # einmal, er gehoert immer zum aktiven Viewer. Deshalb nur im
        # Hauptmenue wechseln. Der 3D-Genesungsverlauf laesst das Hauptmenue
        # sichtbar, laeuft aber noch, solange seine Overlay-Knoepfe da sind.
        return (self.haupt_buttons_container.isVisible()
                and not any(knopf.isVisible() for knopf in self.overlay_buttons)
                and not getattr(self, "_pipette_aktiv", False))

    def _viewer_wechsel_erlaubt(self):
        if self._im_hauptmenue():
            return True
        self.hinweis_label.setText(
            "Viewer wechseln geht nur im Hauptmenü. Erst den aktuellen Arbeitsschritt "
            "abschließen oder 'Zurück zum Hauptmenü'.")
        print("Switching the viewer is only possible in the main menu, finish or cancel the current step first")
        return False

    def _viewer_gewechselt(self, kachel):
        raster = self.viewer_raster
        if len(raster.kacheln) >= 2:
            nummer = raster.nummer(kachel)
            if kachel.ordner is not None:
                self.hinweis_label.setText(
                    f"Viewer {nummer} von {len(raster.kacheln)} gewählt: {Path(kachel.ordner).name}")
            else:
                self.hinweis_label.setText(
                    f"Viewer {nummer} von {len(raster.kacheln)} gewählt, noch kein Scan geladen")
            print(f"Viewer {nummer} of {len(raster.kacheln)} selected")
        # Die Zeitleiste zeigt, was im aktiven Viewer geladen ist
        if getattr(self, "zeitleiste", None) is not None:
            self.zeitleiste.markiere_geladen(kachel.ordner)
        # Die neuen Kachel-Groessen stehen sonst erst nach dem naechsten
        # Event-Durchlauf fest, die Overlay-Knoepfe saessen dann daneben
        raster.layout().activate()
        self._positioniere_overlay_buttons()

    def _viewer_anzahl_anwenden(self, anzahl):
        # True, wenn die Anzahl jetzt so stimmt, False wenn abgelehnt
        if anzahl == len(self.viewer_raster.kacheln):
            return True
        if not self._im_hauptmenue():
            self.hinweis_label.setText(
                "Die Anzahl der Viewer kann nur im Hauptmenü geändert werden. "
                "Erst den aktuellen Arbeitsschritt abschließen oder 'Zurück zum Hauptmenü'.")
            print("The number of viewers can only be changed in the main menu, nothing changed")
            return False
        self.einstellungen.setValue(k.VIEWER_ANZAHL_SCHLUESSEL, anzahl)
        self.viewer_raster.setze_anzahl(anzahl)
        return True

    # ---------- kleine Bau-Helfer ----------

    def zeige_anleitung(self):
        # Einmal bauen und behalten: so bleibt die Scrollposition erhalten,
        # wenn man zwischendurch etwas ausprobiert und wieder nachliest.
        if self._anleitung_fenster is None:
            self._anleitung_fenster = AnleitungFenster(self)
        self._anleitung_fenster.zeige()

    def zeige_terminal_ausgabe(self):
        # Zeigt dem User die Terminalausgabe. Wie bei der Anleitung einmal
        # bauen und behalten, so bleibt die Scrollposition erhalten.
        if self._terminal_fenster is None:
            self._terminal_fenster = TerminalFenster(self)
        self._terminal_fenster.zeige()

    # ---------- Drag & Drop / Laden / Einstellungen ----------

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and self.patient_ordner is not None:
            event.acceptProposedAction()

    def dropEvent(self, event):
        # Drei Faelle, je nachdem woher der Ordner kommt:
        # vom gewaehlten Patienten: in den Viewer laden, wie bisher.
        # von einem anderen Patienten im Root: ablehnen, es ist immer nur
        # ein Patient offen.
        # von ausserhalb des Root: als neuen Scan dieses Patienten uebernehmen.
        pfade = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if not pfade or self.patient_ordner is None:
            return
        ziel = self.viewer_raster.kachel_an(self.mapToGlobal(event.position().toPoint()))
        erster = pfade[0].resolve()
        patient = self.patient_ordner.resolve()
        root = Path(self.root_ordner).resolve()

        if erster == patient or patient in erster.parents:
            if not self._ziel_viewer_waehlen(ziel):
                return
            # Immer der Ordner, auch wenn eine einzelne Datei gezogen wurde. Alles
            # danach (Isolieren, Speichern ...) rechnet mit einem Scan-Ordner.
            ordner = pfade[0].parent if pfade[0].is_file() else pfade[0]
            self.aktueller_ordner = ordner
            self.lade_und_zeige(ordner)
            return

        if erster == root or root in erster.parents:
            teile = erster.relative_to(root).parts
            anderer = teile[0] if teile else root.name
            self.hinweis_label.setText(
                f"'{erster.name}' gehört zu {anderer}, offen ist {patient.name}. "
                "Andere Patienten erst über 'Patient wechseln' öffnen.")
            print(f"Dropped folder belongs to {anderer}, not to the open patient, refused")
            return

        # Erst nach dem Drop fragen: ein Dialog mitten im dropEvent haelt auf
        # manchen Systemen den Dateimanager fest, bis er zu ist
        QTimer.singleShot(0, lambda: self._nach_drop_importieren(pfade, ziel))

    def _nach_drop_importieren(self, pfade, ziel):
        neu = self._scan_importieren(scan_dateien_sammeln(pfade))
        # Gleich anzeigen, aber nur im Hauptmenue, mitten im Isolieren oder
        # Zeichnen wuerde das den Arbeitsschritt zerschiessen
        if neu is not None and self._im_hauptmenue() and self._ziel_viewer_waehlen(ziel):
            self.aktueller_ordner = neu
            self.lade_und_zeige(neu)

    def _ziel_viewer_waehlen(self, ziel):
        # In den Viewer, auf den der Scan fallen gelassen wurde. Darf gerade
        # nicht gewechselt werden, nicht stattdessen den aktiven ueberschreiben
        if ziel is not None and ziel is not self.viewer_raster.aktiv:
            self.viewer_raster.waehle(ziel)
        return ziel is None or self.viewer_raster.aktiv is ziel

    def _rendere_teile(self, teile: list) -> None:
        # Gemeinsame Funktion, damit die Screenshots der
        # Markierungserkennung exakt so aussehen wie der Viewer.
        rendere_teile(self.plotter, teile)

    def lade_und_zeige(self, pfad: Path):
        self.plotter.clear()
        teile = load_teilmeshe_mit_textur(pfad)

        if not teile:
            # Der Viewer ist jetzt leer, also darf auch nichts mehr auf den
            # alten Scan zeigen. Sonst glaubt z.B. Finger isolieren, es sei
            # ein Scan geladen, und stuerzt beim Zeichnen ab.
            self.aktueller_ordner = None
            self.aktuelle_teile = None
            self.aktuelles_hand_mesh = None
            self.hinweis_label.setText(
                f"In '{Path(pfad).name}' liegt kein Scan (.obj). Bitte direkt den Ordner "
                "eines Scans hineinziehen oder unten in der Zeitleiste wählen.")
            print(f"No valid meshes found in {pfad}, viewer cleared")
            self.zeitleiste.markiere_geladen(None)
            return

        self.aktuelle_teile = teile
        self.aktuelles_hand_mesh = p_v.merge([teil for teil, tex in teile])

        self._rendere_teile(teile)
        self.zeitleiste.markiere_geladen(pfad)

    def zeige_basis_mesh_neu(self):
        self.plotter.clear()
        self._rendere_teile(self.aktuelle_teile)

    def lade_main_menu(self):

        self.haupt_buttons_container.setVisible(True)
        self.isolieren_wahl_container.setVisible(False)
        self.malen_wahl_container.setVisible(False)
        self.vermessen_malen_container.setVisible(False)
        self.strecken_container.setVisible(False)
        self.farbe_wahl_container.setVisible(False)
        self.vermessung_wahl_container.setVisible(False)
        self.volumen_container.setVisible(False)
        self.vermessungen.clear()
        self.strecken = []
        self._offene_strecke = None
        self._letzte_volumen = None
        self._volumen_regler = None
        self._volumen_nachlauf.stop()
        self.volumen_ergebnis_container.setVisible(False)
        for button in (self.overlay_buttons):
            button.setVisible(False)
        # Abbrechen im 3D-Genesungsverlauf: Kamera und Maus wieder frei geben
        self._nagel_ausrichtung_beenden()
        # Direkt nach dem Oeffnen eines Patienten ist noch kein Scan geladen
        if self.aktueller_ordner is not None:
            self.lade_und_zeige(Path(self.aktueller_ordner))
        else:
            self.plotter.clear()
        self.plotter.disable_picking()
        self._isolieren_zuruecksetzen()
        self._pipette_aktiv = False
        self.plotter.interactor.removeEventFilter(self)
        self.plotter.interactor.unsetCursor()
        self.hinweis_label.setText(
            f"{self.patient_ordner.name}: Scan unten in der Zeitleiste wählen, dann links eine Funktion.")
        print("Main Menu loaded succesfully")

    def einstellungen_oeffnen(self):
        # Zahnrad in der laufenden Software, gleicher Dialog wie auf dem Title
        # Screen, nur zusaetzlich mit der Anzahl der Viewer
        ergebnis = root_ordner_waehlen(self, self.root_ordner,
                                       viewer_anzahl=len(self.viewer_raster.kacheln),
                                       fortgeschritten=self._fortgeschrittener_modus(),
                                       knopf_groessen=self.knopf_groessen,
                                       groessen_gekoppelt=self.einstellungen.value(
                                           k.KNOPF_GROESSEN_GEKOPPELT_SCHLUESSEL, False, type=bool))
        if ergebnis is None:
            return
        root_geaendert = ergebnis["pfad"] != self.root_ordner
        self.root_ordner = ergebnis["pfad"]
        self.einstellungen.setValue(k.ROOT_ORDNER_SCHLUESSEL, ergebnis["pfad"])
        self.titel_bildschirm.setze_root_ordner(ergebnis["pfad"])
        # Den Modus immer speichern, die Knopfgroessen haengen auch daran.
        # Wird die Anzahl gerade abgelehnt (Arbeitsschritt laeuft), bleiben
        # die Viewer bis zum naechsten Mal offen, beim Neustart wird dann
        # ohnehin auf die erlaubte Anzahl begrenzt.
        self.einstellungen.setValue(k.FORTGESCHRITTEN_SCHLUESSEL, ergebnis["fortgeschritten"])
        self._viewer_anzahl_anwenden(ergebnis["viewer_anzahl"])
        self.einstellungen.setValue(k.KNOPF_GROESSEN_GEKOPPELT_SCHLUESSEL, ergebnis["groessen_gekoppelt"])
        if ergebnis["knopf_groessen"] != self.knopf_groessen:
            self.knopf_groessen = ergebnis["knopf_groessen"]
            for gruppe, wert in self.knopf_groessen.items():
                self.einstellungen.setValue(k.KNOPF_GROESSEN_SCHLUESSEL[gruppe], wert)
            self._knopf_groessen_anwenden()
            print(f"Button sizes changed: {self.knopf_groessen}")
        print("settings loaded succesfully.")
        if root_geaendert:
            # Der offene Patient gehoert zum alten Root, also neu waehlen.
            # Mitten in einem Arbeitsschritt erst, wenn der fertig ist.
            if self._im_hauptmenue():
                print("Root folder changed, back to the patient selection")
                self._patient_schliessen()
                self._patientenauswahl_zeigen()
            else:
                self.hinweis_label.setText(
                    "Der neue Root-Ordner gilt ab dem nächsten 'Patient wechseln'.")
                print("Root folder changed during a work step, it applies from the next patient change")


    # ---------- Patient waehlen und wechseln ----------

    def _patientenauswahl_zeigen(self):
        self.titel_bildschirm.zeige_patienten(self.root_ordner)
        self.bildschirme.setCurrentWidget(self.titel_bildschirm)
        self.setWindowTitle("Fingerscan-Viewer")

    def patient_oeffnen(self, patient_ordner):
        neu_gebaut = self.hauptansicht is None
        if neu_gebaut:
            # Beim ersten Patienten die eigentliche Oberflaeche bauen, das
            # dauert kurz
            QApplication.setOverrideCursor(QCursor(Qt.WaitCursor))
            try:
                self._software_aufbauen()
            finally:
                QApplication.restoreOverrideCursor()

        self.patient_ordner = Path(patient_ordner)
        # Vom vorherigen Patienten darf in keinem Viewer mehr etwas zu sehen sein
        for kachel in self.viewer_raster.kacheln:
            kachel.leeren()
        self._patient_kopf_setzen()
        self.setWindowTitle(f"Fingerscan-Viewer · {self.patient_ordner.name}")
        self._zeitleiste_aktualisieren()
        self._vorladen_starten()
        self.lade_main_menu()
        self.bildschirme.setCurrentWidget(self.hauptansicht)
        if neu_gebaut:
            # Die offene Leiste haengt an der Fensterhoehe, die steht erst
            # nach dem Anzeigen fest
            QTimer.singleShot(0, self._leiste_hoehe_anwenden)
        # Erst jetzt: vorher gibt es keinen Patienten, zu dem etwas fallen koennte
        self.setAcceptDrops(True)
        print(f"Patient {self.patient_ordner.name} opened")

    def patient_wechseln_klick(self):
        # Nur im Hauptmenue, wie beim Viewer wechseln. Ein halber
        # Arbeitsschritt gehoert zum offenen Patienten.
        if not self._im_hauptmenue():
            self.hinweis_label.setText(
                "Patient wechseln geht nur im Hauptmenü. Erst den aktuellen Arbeitsschritt "
                "abschließen oder 'Zurück zum Hauptmenü'.")
            print("Changing the patient is only possible in the main menu, finish or cancel the current step first")
            return
        print(f"Patient {self.patient_ordner.name} closed")
        self._patient_schliessen()
        self._patientenauswahl_zeigen()

    def _patient_schliessen(self):
        # Vom alten Patienten soll nichts offen bleiben, auch kein
        # Nebenfenster mit seiner Heatmap oder Ergebnisliste
        if getattr(self, "_aktuelles_neben_fenster", None) is not None:
            self._aktuelles_neben_fenster.close()
        for kachel in self.viewer_raster.kacheln:
            kachel.leeren()
        self.patient_ordner = None
        # Die vorgeladenen Scans gehoeren zum alten Patienten, Platz frei machen
        self._vorlader.stoppen()
        SPEICHER.leeren()
        volles_bild_vergessen()
        self._zeitleiste_aktualisieren()
        self.setAcceptDrops(False)

    def _vorladen_starten(self):
        # Die Scans des Patienten im Hintergrund in den Speicher laden, dann
        # ist ein Klick in der Zeitleiste sofort da. Zuerst die neueste
        # Untersuchung, darin Original und isolierte Finger vor Markierungen
        # und Vermessungen. Was nicht mehr in den Speicher passt, bekommt
        # wenigstens seinen Zwischenspeicher auf der Platte.
        reihenfolge = {"original": 0, "isoliert": 1, "markiert": 2, "vermessen": 3}
        struktur = untersuchungen_sammeln(self.patient_ordner)

        def neueste_zuerst(eintrag):
            nummer = untersuchung_meta(eintrag[1]).get("nummer")
            return (nummer is None, -(nummer or 0), eintrag[0])
        ordner = []
        for _, scans in sorted(struktur.items(), key=neueste_zuerst):
            ordner += [s.pfad for s in sorted(scans, key=lambda s: (reihenfolge.get(s.typ, 9), s.pfad.name))]
        ordner += [arten["3d"] for arten in heatmaps_je_digitus(self.patient_ordner).values() if "3d" in arten]
        print(f"Preloading {len(ordner)} scan(s) of {self.patient_ordner.name} in the background")
        self._vorlader.starten(ordner)

    def neuer_patient_klick(self):
        root = Path(self.root_ordner)
        name = ""
        while True:
            name, ok = QInputDialog.getText(self, "Neuer Patient", "Name des Patienten:", text=name)
            if not ok:
                return
            name = name.strip()
            fehler = ordner_name_pruefen(root, name)
            if fehler is None:
                break
            QMessageBox.warning(self, "Neuer Patient", fehler)

        try:
            patient = patient_anlegen(root, name)
        except OSError as e:
            QMessageBox.warning(self, "Neuer Patient", f"Ordner konnte nicht angelegt werden:\n{e}")
            print(f"create patient failed, directory could not be created:\n{e}")
            return
        print("Patient created succesfully")
        # Wer einen Patienten anlegt, will gleich seinen ersten Scan ablegen
        self.patient_oeffnen(patient)
        self.hinweis_label.setText(f"Patient '{name}' angelegt, jetzt den ersten Scan hinzufügen.")

    # ---------- Zeitleiste aktuell halten ----------

    def _zeitleiste_aktualisieren(self):
        # Neu bauen und merken, welchen Stand sie zeigt, dagegen prueft der Waechter
        self.zeitleiste.zeige_patient(self.patient_ordner)
        # Geloeschte oder geaenderte Scans geben ihren Platz im Speicher frei
        SPEICHER.veraltete_entfernen()
        self._angezeigte_signatur = patient_signatur(self.patient_ordner) if self.patient_ordner else None
        self._patienten_beobachten()

    def _patienten_beobachten(self):
        #Waechter auf den gewaehlten Patienten und seine Unterordner stellen,
        #ohne Patienten auf gar nichts
        if not hasattr(self, "_patient_waechter"):
            return
        pfade = set()
        patient = self.patient_ordner
        if patient is not None and patient.is_dir():
            pfade.add(str(patient))
            for typ in (d for d in patient.iterdir() if d.is_dir()):
                pfade.add(str(typ))
                pfade.update(str(scan) for scan in typ.iterdir() if scan.is_dir())

        bisher = set(self._patient_waechter.directories())
        if bisher - pfade:
            self._patient_waechter.removePaths(list(bisher - pfade))
        if pfade - bisher:
            self._patient_waechter.addPaths(list(pfade - bisher))

    def _patienten_pruefen(self):
        #Weicht die Platte von dem ab, was die Zeitleiste zeigt?
        if self.patient_ordner is None:
            return
        if patient_signatur(self.patient_ordner) != self._angezeigte_signatur:
            self._zeitleiste_aktualisieren()      # baut neu und beobachtet dabei neu
        else:
            # Nichts Sichtbares neu, aber evtl. neue Unterordner, die ab
            # jetzt mitbeobachtet werden muessen
            self._patienten_beobachten()

    # ---------- Neuen Scan hinzufuegen ----------

    def neuer_scan_klick(self):
        dateien, _ = QFileDialog.getOpenFileNames(
            self, f"Scan für {self.patient_ordner.name} hinzufügen, bitte .obj, .mtl und Texturbilder auswählen",
            str(Path.home()),
            "Scan-Dateien (*.obj *.mtl *.png *.jpg *.jpeg);;Alle Dateien (*)")
        if not dateien:
            print("no data found while creating new scan")
            return
        self._scan_importieren([Path(d) for d in dateien])

    def _scan_importieren(self, dateien):
        # Gemeinsam fuer 'Neue Untersuchung' und Drag-and-Drop von ausserhalb.
        # Gibt den neuen Scan-Ordner zurueck, None bei Abbruch oder Fehler.
        patient = self.patient_ordner
        fehler = scan_dateien_pruefen(dateien)
        if fehler:
            QMessageBox.warning(
                self, "Scan unvollständig",
                "Der Scan kann so nicht hinzugefügt werden:\n\n"
                + "\n".join(f"•  {f}" for f in fehler))
            print("Missing data in scan\n" + "\n".join(f"•  {f}" for f in fehler))
            return None

        # Nummer, Zeit nach OP und Ordnername abfragen
        ziel_eltern = patient / "originale_scans"
        dialog = UntersuchungDialog(
            self, f"Neue Untersuchung für {patient.name}",
            {"nummer": naechste_nummer(patient)},
            lambda nummer, ordner: (nummer_pruefen(patient, nummer)
                                    or ordner_name_pruefen(ziel_eltern, ordner)
                                    or scan_name_pruefen(ordner)),
            ordnername="")
        if dialog.exec() != QDialog.Accepted:
            print("Data while creating new scan was not accepted")
            return None

        try:
            ziel = scan_importieren(patient, dateien, dialog.ordner(), dialog.meta())
        except OSError as e:
            QMessageBox.warning(self, "Neue Untersuchung", f"Kopieren fehlgeschlagen:\n{e}")
            print(f"Copying data for new scan failed {e}")
            return None
        print(f"New scan created succesfully in {ziel}")

        self._zeitleiste_aktualisieren()
        self.hinweis_label.setText(f"Scan '{ziel.name}' zu {patient.name} hinzugefügt.")
        return ziel

    # ---------- Scans benennen, loeschen, Angaben bearbeiten ----------

    def _scan_benennen(self, ordner):
        #Direkt nach dem Speichern: Name und beim isolierten Finger der
        #Digitus. Gespeichert ist der Scan schon, Abbrechen behaelt den
        #Vorschlag aus der scan.json.
        ordner = Path(ordner)
        info = scan_info(ordner)
        typ = info.get("typ") or scan_typ(ordner)
        titel = {"isoliert": "Isolierter Finger gespeichert", "markiert": "Markierung gespeichert",
                 "vermessen": "Vermessung gespeichert"}.get(typ, "Scan gespeichert")
        dialog = ScanNameDialog(self, titel, typ, info.get("name", ""), info.get("digitus"))
        if dialog.exec() == QDialog.Accepted:
            self._scan_info_speichern(ordner, *dialog.werte())
        else:
            print(f"Naming {ordner.name} was skipped, it keeps the suggested name")
        self._zeitleiste_aktualisieren()

    def scan_umbenennen(self, scan):
        #Rechtsklick in der Zeitleiste: Name, beim isolierten Finger auch der
        #Digitus. Alles, was aus dem Finger entstanden ist, erbt den neuen.
        typ_name = k.SCAN_TYP_NAME[scan.typ]
        dialog = ScanNameDialog(self, f"{typ_name}: Name ändern", scan.typ,
                                scan.name or typ_name, scan.digitus)
        if dialog.exec() != QDialog.Accepted:
            print("Renaming the scan was cancelled")
            return
        self._scan_info_speichern(scan.pfad, *dialog.werte())
        self._zeitleiste_aktualisieren()

    def _scan_info_speichern(self, ordner, name, digitus):
        try:
            scan_info_aendern(ordner, name, digitus)
        except OSError as e:
            QMessageBox.warning(self, "Scan benennen", f"Speichern fehlgeschlagen:\n{e}")
            print(f"Writing the scan name failed: {e}")
            return
        finger = f", digitus {digitus}" if digitus else ""
        print(f"Scan {Path(ordner).name} is now called '{name}'{finger}")

    def _loesch_art_abfragen(self, scan_ordner, frage, mitgeloescht=()):
        #Gibt "papierkorb", "endgueltig" oder None bei Abbruch zurueck
        return LoeschDialog(scan_ordner, frage, self, mitgeloescht).frage_stellen()

    def scan_loeschen(self, scan):
        #Mit dem Scan geht alles, was aus ihm entstanden ist, sonst hingen
        #die Kinder ohne Herkunft in der Luft. Beim Original ist das die
        #ganze Untersuchung.
        weg = [scan] + nachkommen(scan)
        typ_name = k.SCAN_TYP_NAME[scan.typ]
        if scan.typ == "original":
            scans = untersuchungen_sammeln(self.patient_ordner).get(scan.untersuchung, [])
            text = untersuchung_text(untersuchung_meta(scans)) or scan.untersuchung
            frage = f"Die ganze Untersuchung '{text}' mit {len(weg)} Scan(s) entfernen?"
        else:
            frage = f"Den Scan '{scan.name or typ_name}' ({typ_name}) entfernen?"
        mitgeloescht = [f"{k.SCAN_TYP_NAME[s.typ]}{f' · D{s.digitus}' if s.digitus else ''}: "
                        f"{s.name or s.pfad.name}" for s in weg[1:]]
        art = self._loesch_art_abfragen(scan.pfad, frage, mitgeloescht)
        if art is None:
            print("Removing the scan was cancelled")
            return

        #Die Ergebnisliste einer Vermessung liegt neben ihrem Ordner und geht mit
        pfade = []
        for s in weg:
            pfade.append(s.pfad)
            liste = s.pfad.parent / f"{s.pfad.name}.xlsx"
            if s.typ == "vermessen" and liste.is_file():
                pfade.append(liste)

        #Vor dem Entfernen pruefen: danach laesst sich der Pfad nicht mehr
        #sauber vergleichen. Kann in mehreren Viewern gleichzeitig offen sein
        weg_aufgeloest = {s.pfad.resolve() for s in weg}
        betroffene = [kachel for kachel in self.viewer_raster.kacheln
                      if kachel.ordner is not None and Path(kachel.ordner).resolve() in weg_aufgeloest]

        #Alles unter denselben Zeitstempel, dann liegt es im Papierkorb beieinander
        zeitstempel = time.strftime("%Y-%m-%d_%H-%M-%S")
        entfernt = 0
        try:
            for pfad in pfade:
                if art == LoeschDialog.ENDGUELTIG:
                    if pfad.is_dir():
                        shutil.rmtree(pfad)
                    else:
                        pfad.unlink()
                    print(f"Deleted for good: {pfad}")
                else:
                    ziel = papierkorb_ziel(self.root_ordner, pfad, zeitstempel)
                    ziel.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(pfad), str(ziel))
                    print(f"Moved to the trash: {ziel}")
                entfernt += 1
        except OSError as e:
            QMessageBox.warning(self, "Scan löschen", f"Entfernen fehlgeschlagen:\n{e}")
            print(f"Removing failed after {entfernt} of {len(pfade)} items: {e}")

        for kachel in betroffene:
            #Sonst zeigt der Viewer auf einen Ordner, den es nicht mehr
            #gibt, und der naechste Klick auf Einzeichnen laeuft ins Leere
            kachel.leeren()
            print(f"A removed scan was loaded in viewer {self.viewer_raster.nummer(kachel)}, viewer cleared")

        anzahl = f" und {len(weg) - 1} daraus erzeugte" if len(weg) > 1 else ""
        ort = "endgültig gelöscht" if art == LoeschDialog.ENDGUELTIG else "in den Papierkorb verschoben"
        if entfernt == len(pfade):
            self.hinweis_label.setText(f"'{scan.name or typ_name}'{anzahl} {ort}.")
        self._zeitleiste_aktualisieren()
        self.zeitleiste.markiere_geladen(self.aktueller_ordner)

    def untersuchung_bearbeiten(self, patient_ordner, basis, scans):
        #Nummer und Zeit nach OP nachtragen oder aendern, auch fuer Scans,
        #die angelegt wurden, bevor es diese Angaben gab
        meta = untersuchung_meta(scans)
        if "nummer" not in meta:
            # Vorschlag: naechste freie Nummer
            meta = {**meta, "nummer": naechste_nummer(patient_ordner)}
        dialog = UntersuchungDialog(
            self, f"Untersuchung bearbeiten: {basis}", meta,
            lambda nummer, _: nummer_pruefen(patient_ordner, nummer, ausser_basis=basis))
        if dialog.exec() != QDialog.Accepted:
            print("Editing the examination data was cancelled")
            return
        try:
            meta_schreiben(meta_ordner(scans), dialog.meta())
        except OSError as e:
            QMessageBox.warning(self, "Untersuchung bearbeiten", f"Speichern fehlgeschlagen:\n{e}")
            print(f"Writing the examination data failed {e}")
            return
        print(f"Examination data of {basis} updated")
        self._zeitleiste_aktualisieren()

    # ---------- Gespeicherte Ergebnisse zeigen ----------

    def _vermessung_anzeigen(self, pfad):
        """Vermessenen Scan laden und, falls vorhanden, die Ergebnisliste zeigen."""
        self._scan_laden_aus_pfad(pfad)
        liste = self._vermessungs_liste_finden(Path(pfad))
        if liste is None:
            print("No result list found next to this measured scan")
            return
        self._ergebnis_liste_zeigen(liste)

    def _vermessungs_liste_finden(self, scan_ordner):
        # schreibe_ergebnis_liste() legt die Liste neben den Scan-Ordner
        # (direkt in 'vermessene_scans'); im Ordner selbst nur als Rueckfall.
        for kandidat in (scan_ordner.parent / f"{scan_ordner.name}.xlsx",
                         scan_ordner / f"{scan_ordner.name}.xlsx"):
            if kandidat.is_file():
                return kandidat
        return None

    def _ergebnis_liste_zeigen(self, xlsx_pfad):
        """Zeigt die Excel-Liste in einem Nebenfenster."""
        try:
            from openpyxl import load_workbook
        except ImportError:
            # ohne openpyxl wenigstens im Standardprogramm oeffnen
            print("openpyxl is not installed, opening the result list in the default program instead")
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(xlsx_pfad)))
            return

        blatt = load_workbook(xlsx_pfad, read_only=True, data_only=True).active
        zeilen = [["" if w is None else str(w) for w in zeile]
                  for zeile in blatt.iter_rows(values_only=True)]

        fenster, layout = self._neben_fenster(xlsx_pfad.stem)

        tabelle = QTableWidget(len(zeilen), max((len(z) for z in zeilen), default=0))
        tabelle.setEditTriggers(QTableWidget.NoEditTriggers)
        tabelle.horizontalHeader().setVisible(False)
        tabelle.verticalHeader().setVisible(False)
        for r, zeile in enumerate(zeilen):
            for c, wert in enumerate(zeile):
                tabelle.setItem(r, c, QTableWidgetItem(wert))
        tabelle.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        layout.addWidget(tabelle)

        oeffnen = QPushButton("In Excel öffnen")
        oeffnen.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(xlsx_pfad))))
        layout.addWidget(oeffnen)

        fenster.resize(420, 320)
        fenster.show()
        print(f"Result list {xlsx_pfad.name} shown with {len(zeilen)} rows")

    def _bild_zeigen(self, png_pfad):
        """Zeigt ein gespeichertes Bild (2D-Heatmap) in einem Nebenfenster."""
        bild = QPixmap(str(png_pfad))
        if bild.isNull():
            self.hinweis_label.setText(f"Bild konnte nicht geladen werden:\n{png_pfad}")
            print(f"Image could not be loaded from {png_pfad}")
            return

        fenster, layout = self._neben_fenster(Path(png_pfad).parent.parent.name + " - 2D-Heatmap")
        anzeige = QLabel()
        anzeige.setAlignment(Qt.AlignCenter)
        # matplotlib speichert mit 150 dpi - fuer den Bildschirm verkleinern
        anzeige.setPixmap(bild.scaled(QSize(700, 800), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        layout.addWidget(anzeige)

        oeffnen = QPushButton("Im Bildbetrachter öffnen")
        oeffnen.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(png_pfad))))
        layout.addWidget(oeffnen)

        fenster.adjustSize()
        fenster.show()
        print(f"Image {Path(png_pfad).name} shown next to the viewer")

    def _neben_fenster(self, titel):
        """Nicht-modales Fenster neben dem Viewer (Excel-Liste, Heatmap), damit
        man den Scan daneben weiter drehen kann. Es gibt immer nur eins - ein
        altes wird geschlossen, sonst stapeln sie sich bei jedem Klick."""
        if getattr(self, "_aktuelles_neben_fenster", None) is not None:
            self._aktuelles_neben_fenster.close()

        fenster = QDialog(self)
        fenster.setWindowTitle(titel)
        fenster.setAttribute(Qt.WA_DeleteOnClose)
        self._aktuelles_neben_fenster = fenster
        # Das Loeschen passiert verzoegert - nur zuruecksetzen, wenn noch
        # kein neueres Fenster eingetragen ist.
        fenster.destroyed.connect(lambda _=None, f=fenster: self._neben_fenster_weg(f))
        return fenster, QVBoxLayout(fenster)

    def _neben_fenster_weg(self, fenster):
        if getattr(self, "_aktuelles_neben_fenster", None) is fenster:
            self._aktuelles_neben_fenster = None

    def _scan_laden_aus_pfad(self, pfad):
        ordner = Path(pfad)
        if not ordner.is_dir():
            self.hinweis_label.setText("Scan-Ordner existiert nicht mehr.")
            print(f"Scan folder does not exist anymore: {ordner}")
            return
        self.aktueller_ordner = ordner
        print(f"Loading scan from {ordner}")
        self.lade_und_zeige(ordner)

    # ---------- Finger isolieren ----------

    def _isolieren_zuruecksetzen(self):
        #Nach Abbruch oder Fehler darf nichts vom alten Durchlauf (Modus,
        #Phase, Weiter-Knopf, Ebenen-Regler) im naechsten haengen bleiben
        self.isolieren_ablauf = None
        self.automatisch_modus_aktiv = False
        self.isolieren_phase = None
        self.ebenen_kontext = None
        self.button_weiter.setText("Weiter")
        self.button_weiter.setVisible(False)
        self._markieren_beenden()
        self.ebene_einstellen_container.setVisible(False)

    def _markieren_beenden(self):
        # Die Fingerspitzen sind fertig angeklickt (oder abgebrochen), ab
        # jetzt gibt es nichts mehr zurueckzunehmen
        self._isolieren_punkt_entfernen = None
        self.button_markierung_zurueck.setVisible(False)
        # Sonst bleibt der Knopf beim naechsten Mal ausgegraut
        self.button_weiter.setEnabled(True)

    def _isolieren_hinweis_zeigen(self, anzahl, entfernt=False):
        # Immer nur der naechste Schritt: erst der verletzte Finger, dann der
        # Nachbar, dann 'Fertig markiert'. Nach dem Zuruecknehmen dasselbe,
        # nur mit "Markierung entfernt." davor.
        text = k.ISOLIEREN_HINWEISE.get(anzahl, k.ISOLIEREN_HINWEIS_ZU_VIELE)
        if entfernt:
            text = k.ISOLIEREN_HINWEIS_ENTFERNT + text
        self.hinweis_label.setText(text)
        # Wird bei jeder Aenderung der Anzahl gerufen, also hier auch gleich
        # den Knopf: 'Fertig markiert' geht nur bei genau zwei Punkten
        self.button_weiter.setEnabled(anzahl == 2)

    def _isolieren_punkt_gesetzt(self, anzahl):
        # Wird von isolate_finger nach jedem Klick auf eine Fingerspitze gerufen
        self._isolieren_hinweis_zeigen(anzahl)

    def _isolieren_punkt_abgelehnt(self, abstand):
        # Zweiter Punkt zu nah am ersten, isolate_finger hat ihn nicht gesetzt.
        # Es bleibt also ein Punkt, der Knopf bleibt grau.
        self.hinweis_label.setText(k.ISOLIEREN_ZU_NAH_HINWEIS.format(
            abstand=abstand, minimum=k.ISOLIEREN_MIN_ABSTAND_MM))

    def isolieren_markierung_zurueck_klick(self):
        entfernen = getattr(self, "_isolieren_punkt_entfernen", None)
        if entfernen is None:
            return
        uebrig = entfernen()
        if uebrig is None:
            self.hinweis_label.setText(
                "Es gibt keine Markierung zum Zurücknehmen. " + k.ISOLIEREN_HINWEISE[0])
            print("Nothing to take back, no fingertip marked yet")
            return
        self._isolieren_hinweis_zeigen(uebrig, entfernt=True)

    def _isolieren_fehlgeschlagen(self, fehler):
        #Zurueck ins Hauptmenue, sonst bleibt die Knopfleiste ausgeblendet
        print(f"Isolating the finger failed: {fehler}")
        self.lade_main_menu()
        self.hinweis_label.setText(f"Fehler: {fehler}")

    def isolieren_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Finger isolation needs a loaded scan")
            return
        # Nur vom Original, aus einem isolierten oder markierten Scan laesst
        # sich kein weiterer Finger herausschneiden. Beliebig viele Finger
        # aus demselben Original gehen, jeder bekommt einen eigenen Ordner.
        typ = scan_typ(self.aktueller_ordner)
        if typ != "original":
            self.hinweis_label.setText(
                f"Finger isolieren geht nur mit einem Original-Scan (Hand-Piktogramm), "
                f"geladen ist: {k.SCAN_TYP_NAME.get(typ, typ)}.")
            print(f"Finger isolation only works on an original scan, this one is: {typ}")
            return
        self.hinweis_label.setText("Finger isolieren: bitte Modus wählen (automatisch oder manuell)")
        print("Finger isolation started, choose automatic or manual settings")
        self.zeige_basis_mesh_neu()
        self.button_automatisch.setVisible(True)
        self.button_manuell.setVisible(True)
        self.isolieren_wahl_container.setVisible(True)
        self.haupt_buttons_container.setVisible(False)

    def automatisch_klick(self):
        self._isolieren_starten(manuell=False)

    def manuell_klick(self):
        self._isolieren_starten(manuell=True)

    def _isolieren_starten(self, manuell):
        # Gemeinsamer Start fuer "Automatische Einstellungen" und "Selbst
        # justieren". Unterschied: manuell kommen nach dem Markieren noch die
        # Regler fuer die Schnittebene, automatisch wird gleich mit den
        # gespeicherten Werten geschnitten.
        self.button_automatisch.setVisible(False)
        self.button_manuell.setVisible(False)
        ordner = Path(self.aktueller_ordner)
        gespeichert = lade_isolate_finger_parameter(ordner) or {}
        if gespeichert:
            print(f"Using the parameters saved for this patient: {gespeichert}")
        else:
            print("No parameters saved yet for this patient, using the defaults")
        if manuell:
            # Die Regler starten bei den Werten des Patienten, sonst beim Standard
            self._ebenen_regler_setzen(gespeichert)

        self.isolieren_ablauf = isolate_finger(
            str(ordner),
            # Der Ablauf laeuft teils im Hintergrund, seine Plotter-Aufrufe
            # gehen ueber den Vertreter in den Hauptthread
            plotter=PlotterVertreter(self.plotter, self._hauptthread),
            zeige_zwischenschritte=manuell,
            bei_punkt_gesetzt=self._isolieren_punkt_gesetzt,
            bei_punkt_abgelehnt=self._isolieren_punkt_abgelehnt,
            **gespeichert)
        self.automatisch_modus_aktiv = not manuell
        self.isolieren_phase = "picking" if manuell else None
        self.button_weiter.setText("Fertig markiert")
        self.button_weiter.setVisible(True)

        def fertig(entfernen, fehler):
            if fehler is not None:
                self._isolieren_fehlgeschlagen(fehler)
                return
            self._isolieren_punkt_entfernen = entfernen
            self.button_markierung_zurueck.setVisible(True)
            self._isolieren_hinweis_zeigen(0)
            print("Right click the hurt fingertip, then the neighbouring fingertip")

        # Erster Schritt: Scan laden und das Anklicken vorbereiten
        ablauf = self.isolieren_ablauf
        self._im_hintergrund(lambda: next(ablauf), fertig, k.ISOLIEREN_LADEN_HINWEIS)

    def _ebenen_regler_setzen(self, werte):
        # Fehlende Werte vom Standard. Signale aus, sonst wuerde jeder Regler
        # schon jetzt die Vorschau rechnen wollen, die es noch gar nicht gibt.
        werte = {**k.ISOLIEREN_STANDARD_WERTE, **werte}
        for regler, wert in ((self.slider_abstand, werte["schnitt_abstand"]),
                             (self.slider_pca_radius, werte["pca_radius"])):
            regler.blockSignals(True)
            regler.setValue(int(round(wert)))
            regler.blockSignals(False)

    def _ebenen_werte_lesen(self):
        return {
            "schnitt_abstand": float(self.slider_abstand.value()),
            "pca_radius": float(self.slider_pca_radius.value()),
        }

    def weiter_klick(self):
        # "Fertig markiert": beide Fingerspitzen sind gesetzt
        self.button_weiter.setText("Weiter")
        self.button_weiter.setVisible(False)
        self._markieren_beenden()
        ablauf = self.isolieren_ablauf

        if self.automatisch_modus_aktiv:
            self.automatisch_modus_aktiv = False
            print("Isolating the finger, this takes a moment")
            self._im_hintergrund(lambda: generator_bis_ende(ablauf), self._isolieren_fertig,
                                 k.ISOLIEREN_RECHNEN_HINWEIS)
            return

        # Manuell: erst die Falte rechnen, dann kommen die Regler
        self.isolieren_phase = "ebene"

        def fertig(kontext, fehler):
            if fehler is not None:
                self._isolieren_fehlgeschlagen(fehler)
                return
            self.ebenen_kontext = kontext
            self.ebene_einstellen_container.setVisible(True)
            self.hinweis_label.setText(k.ISOLIEREN_EBENE_HINWEIS)
            self.aktualisiere_ebenen_vorschau()
            print("Fingertips accepted, now adjust the cutting plane with the sliders")

        self._im_hintergrund(lambda: next(ablauf), fertig, k.ISOLIEREN_ACHSE_HINWEIS)

    def _isolieren_fertig(self, gespeicherter_obj_pfad, fehler, werte=None, original_ordner=None):
        # Ende von Automatik und Manuell. werte: die Regler-Werte, nur manuell.
        if fehler is not None:
            # Die Werte werden hier bewusst NICHT gespeichert. Sonst nimmt
            # die Automatik beim naechsten Mal genau die Werte, mit denen das
            # Schneiden gerade gescheitert ist.
            self._isolieren_fehlgeschlagen(fehler)
            return

        if werte is not None:
            # Erst jetzt, wo Schneiden und Speichern geklappt haben
            speichere_isolate_finger_parameter(original_ordner, **werte)
            print(f"Cutting values saved for the next isolation of this patient: {werte}")

        self.aktueller_ordner = Path(gespeicherter_obj_pfad)
        self.isolieren_phase = None
        self.isolieren_wahl_container.setVisible(False)
        # Bei "Selbst justieren" standen die Regler bis hierher noch da
        self.ebene_einstellen_container.setVisible(False)
        self.haupt_buttons_container.setVisible(True)
        print(f"Isolated finger saved in {gespeicherter_obj_pfad}")
        self.lade_und_zeige(Path(gespeicherter_obj_pfad))
        # Konnte der Finger nicht geladen werden, steht dessen Fehler schon da
        if self.aktueller_ordner is not None:
            self.hinweis_label.setText(k.ISOLIEREN_FERTIG_HINWEIS.format(name=Path(gespeicherter_obj_pfad).name))
        # Den Finger sieht man jetzt im Viewer, also erst jetzt nach Namen
        # und Digitus fragen
        self._scan_benennen(gespeicherter_obj_pfad)

    # ---------- Laengere Arbeit im Hintergrund ----------

    def _im_hintergrund(self, arbeit, fertig, hinweis):
        # arbeit() laeuft in einem eigenen Thread, damit die Oberflaeche nicht
        # einfriert und sich die Ladeanzeige drehen kann. fertig(ergebnis,
        # fehler) kommt danach wieder im Hauptthread. Bis dahin ist die
        # Bedienung gesperrt, sonst koennte man mitten in die Rechnung klicken.
        self.hinweis_label.setText(hinweis)
        self._bedienung_sperren(True)
        self._ladeanzeige_zeigen()
        arbeiter = Arbeiter(arbeit, self)

        def ende(ergebnis, fehler):
            self._ladeanzeige_verbergen()
            self._bedienung_sperren(False)
            self._arbeiter = None
            fertig(ergebnis, fehler)

        arbeiter.fertig.connect(ende)
        arbeiter.finished.connect(arbeiter.deleteLater)
        self._arbeiter = arbeiter
        arbeiter.start()

    def _bedienung_sperren(self, gesperrt):
        for widget in (self.knopf_bereich, self.zeitleiste, self.button_einstellungen, self.viewer_raster):
            widget.setEnabled(not gesperrt)
        # Ein hineingezogener Scan wuerde sonst mitten in der Rechnung geladen
        self.setAcceptDrops(not gesperrt)

    def _ladeanzeige_zeigen(self):
        self._ladeanzeige_verbergen()
        # Damit das Standbild den aktuellen Stand zeigt
        self.plotter.render()
        self._ladeanzeige = Ladeanzeige(self.viewer_raster.aktiv)

    def _ladeanzeige_verbergen(self):
        if self._ladeanzeige is not None:
            self._ladeanzeige.schliessen()
            self._ladeanzeige = None

    def closeEvent(self, event):
        # Mitten in der Rechnung schliessen wuerde den Thread abwuergen, und
        # ein halb geschriebener Finger bliebe liegen
        if self._arbeiter is not None:
            event.ignore()
            self.hinweis_label.setText("Bitte warten, bis die Berechnung fertig ist.")
            print("Closing is not possible while a calculation is running")
            return
        super().closeEvent(event)

    def aktualisiere_ebenen_vorschau(self):
        if self.ebenen_kontext is None:
            return
        werte = self._ebenen_werte_lesen()
        # Geschuetzte Leerzeichen, die Leiste links bricht sonst zwischen Zahl und Einheit um
        self.label_abstand.setText(f"Abstand über der Falte: {werte['schnitt_abstand']:.0f}\u00a0mm")
        #Der Kantengraph kommt fertig aus der Pipeline, Achse und Ebene neu zu
        #rechnen kostet damit nur wenige Millisekunden, das darf am Regler haengen.
        try:
            schnitt = berechne_schnitt(**self.ebenen_kontext, **werte)
        except ValueError as e:
            #Zu wenige Punkte fuer die PCA, im Regler-Callback lieber melden als abstuerzen
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Cutting plane could not be computed: {e}")
            return
        self.label_pca_radius.setText(
            f"Achsen-Radius: {werte['pca_radius']:.0f}\u00a0mm ({schnitt['pca_punkte']}\u00a0Punkte)")

        punkt, normale, tiefe = schnitt["punkt"], schnitt["normale"], schnitt["tiefe"]
        groesse = self.ebenen_kontext["hand"].length * k.ISOLIEREN_EBENE_ANTEIL
        #Feste Namen, dann ersetzt die neue Vorschau die alte
        self.plotter.add_mesh(
            p_v.Plane(center=punkt, direction=normale, i_size=groesse, j_size=groesse),
            color="darkcyan", opacity=0.4, pickable=False, name="isolieren_ebene", render=False)
        if tiefe > 0:
            #Verlaengerung unter die Trennebene, unten zu, damit man sieht, wo Schluss ist
            self.label_abstand.setText(f"Abstand über der Falte: {werte['schnitt_abstand']:.0f}\u00a0mm, "
                                       f"Zylinder r\u00a0=\u00a0{schnitt['radius']:.1f}\u00a0mm")
            self.plotter.add_mesh(
                p_v.Cylinder(center=punkt - normale * tiefe / 2, direction=normale,
                             radius=schnitt["radius"], height=tiefe, capping=True),
                color="darkorange", opacity=0.4, pickable=False, name="isolieren_zylinder", render=False)
        else:
            self.plotter.remove_actor("isolieren_zylinder", reset_camera=False, render=False)
        self.plotter.render()

    def ebene_bestaetigen_klick(self):
        werte = self._ebenen_werte_lesen()
        original_ordner = Path(self.aktueller_ordner)
        # Regler und Abbrechen bleiben waehrend des Schneidens stehen, gesperrt
        # sind sie ueber _bedienung_sperren sowieso. Die Beschriftungen der
        # Regler sind breiter als die Knoepfe, ausgeblendet wuerde die linke
        # Spalte schmaler und der Viewer breiter. Die Ladeanzeige hat aber
        # schon Groesse und Standbild vom alten Viewer und passt dann nicht
        # mehr. Weg kommen sie erst in _isolieren_fertig bzw. lade_main_menu.
        print(f"Cutting plane confirmed: {werte}")
        print("Cutting the finger out, this takes a moment")
        ablauf = self.isolieren_ablauf

        def schneiden():
            try:
                ablauf.send(werte)
            except StopIteration as e:
                return e.value
            raise RuntimeError("Unerwarteter weiterer Zwischenschritt beim Isolieren, nichts gespeichert. Bitte melden.")

        self._im_hintergrund(
            schneiden,
            lambda pfad, fehler: self._isolieren_fertig(pfad, fehler, werte, original_ordner),
            k.ISOLIEREN_RECHNEN_HINWEIS)

    # ---------- Zeichnen ----------

    def setze_zeichnungs_status_zurueck(self):
        # Sonst bleibt nach einem abgebrochenen (nicht geschlossenen) Strich
        # das Ergebnis des vorherigen Zeichenvorgangs stehen
        #Liste, weil mehrere Bereiche auf einmal eingekreist sein koennen.
        #Nach Groesse sortiert, der erste Eintrag ist Bereich 1.
        self.zeichnungs_status["flaeche"] = []
        self.zeichnungs_status["landmarken"] = None
        self.zeichnungs_status["punkte_eingezeichnet"] = None
        self.zeichnungs_status["auswahl"] = None
        self.zeichnungs_status["auswahl_punkte"] = None
        self.zeichnungs_status["mess_flaeche"] = None

    def zeichnen_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Drawing an area needs a loaded scan")
            return
        # Erst nur die Wahl, gemalt wird noch nicht. Die Knoepfe hier jedes
        # Mal setzen, sonst bleibt nach einem Abbruch mitten im Malen nur
        # "Fertig" stehen.
        print("Drawing menu opened, choose manual drawing or the black pen")
        self.setze_zeichnungs_status_zurueck()
        self.haupt_buttons_container.setVisible(False)
        self.button_weiter_malen.setVisible(False)
        self.button_manuell_einzeichnen.setVisible(True)
        self.button_stift_einzeichnen.setVisible(True)
        self.malen_wahl_container.setVisible(True)
        self.hinweis_label.setText(
            "Bereich einzeichnen: manuell einzeichnen oder den schwarzen Stift erkennen lassen.")

    def manuell_einzeichnen_klick(self):
        # Ab hier wird gemalt, bis "Fertig manuell gezeichnet" oder "Zurueck
        # zum Hauptmenue" (das schaltet das Picking wieder ab)
        print("Drawing started, right click to set points and close the loop on the first point")
        self.setze_zeichnungs_status_zurueck()
        self.button_manuell_einzeichnen.setVisible(False)
        self.button_stift_einzeichnen.setVisible(False)
        self.button_weiter_malen.setVisible(True)
        # Kurz halten, das Hinweisfeld bricht nicht um und schneidet ab
        self.hinweis_label.setText(
            "Mit Rechtsklick Punkte setzen, Klick auf den Startpunkt schließt die Fläche.")
        self.gezeichnete_flaeche = draw_main(str(self.aktueller_ordner), self.plotter, self.zeichnungs_status)

    def weiter_klick_malen(self):
        if not self.zeichnungs_status["flaeche"]:
            self.hinweis_label.setText("Noch keine Fläche gezeichnet!")
            print("No area drawn yet, nothing to continue with")
            return

        messwerte = self._messwerte_je_bereich()
        print(f"{len(messwerte)} area(s) drawn")
        for m in messwerte:
            print(f"   Area {m['nummer']}: {m['flaeche_mm2']:.1f} mm² surface, {m['umfang_mm']:.1f} mm perimeter")
        if len(messwerte) == 1:
            m = messwerte[0]
            self.hinweis_label.setText(
                f"Fläche: {m['flaeche_mm2']:.1f} mm² | Umfang: {m['umfang_mm']:.1f} mm")
        else:
            teile = "  ".join(f"{m['nummer']}: {m['flaeche_mm2']:.0f} mm²" for m in messwerte)
            self.hinweis_label.setText(f"{len(messwerte)} Bereiche  |  {teile}")
        self.malen_wahl_container.setVisible(False)

        # Nur noch der Einzeichnen-Weg landet hier; das Vermessen laeuft
        # ueber vermessungen_speichern_klick().
        self.haupt_buttons_container.setVisible(False)
        self.farbe_wahl_container.setVisible(True)

    def _heatmap_auswahl(self, titel):
        #Fuer welchen Finger und welche seiner Markierungen. Gibt (digitus,
        #struktur, [markierte Scans]) zurueck, None bei Abbruch.
        struktur = untersuchungen_sammeln(self.patient_ordner)
        ohne_digitus = sum(1 for scans in struktur.values() for s in scans
                           if s.typ == "isoliert" and s.digitus is None)
        if not any(markierte_scans(struktur, d) for d in k.DIGITUS_NAMEN):
            nachtragen = (f" {ohne_digitus} isolierte(r) Finger hat noch keinen Digitus, per Rechtsklick "
                          "auf das Piktogramm nachtragen." if ohne_digitus else "")
            self.hinweis_label.setText(
                "Noch keine Markierung an einem isolierten Finger mit Digitus. Erst den Finger "
                "isolieren und dabei den Digitus wählen, dann markieren." + nachtragen)
            print("No marking on an isolated finger with a digitus yet, nothing to build a heatmap from")
            return None
        geladen = scan_finden(struktur, self.aktueller_ordner)
        vorauswahl = geladen.digitus if geladen is not None else None
        dialog = HeatmapDialog(self, titel, struktur, vorauswahl, ohne_digitus)
        if dialog.exec() != QDialog.Accepted or not dialog.auswahl():
            print(f"{titel} cancelled")
            return None
        return dialog.digitus(), struktur, dialog.auswahl()

    def _messwerte_je_bereich(self):
        #Flaeche und Umfang je eingekreistem Bereich, durchnummeriert.
        #Die Liste ist schon nach Groesse sortiert, Bereich 1 ist der
        #groesste.
        messwerte = []
        flaechen = self.zeichnungs_status["flaeche"]
        # Von Hand gezeichnet ist es genau ein Bereich, dafuer gibt es die
        # feinere Flaeche fuer die Zahlen. Beim Stift nicht.
        mess = self.zeichnungs_status.get("mess_flaeche")
        for nummer, flaeche in enumerate(flaechen, start=1):
            gemessen = mess if mess is not None and len(flaechen) == 1 else flaeche
            flaecheninhalt, umfang = berechne_flaeche_und_umfang(
                gemessen, self.zeichnungs_status["punkte_eingezeichnet"])
            messwerte.append({"nummer": nummer, "flaeche": flaeche,
                              "flaeche_mm2": flaecheninhalt, "umfang_mm": umfang})
        return messwerte

    def _schreibe_markierungs_liste(self, gespeicherter_pfad):
        #Excel-Liste neben das gespeicherte OBJ, also in den
        #markierte_scans-Unterordner des Scans. 
        if gespeicherter_pfad is None:
            print("The marking was not saved, so no result list was written")
            return
        ordner = Path(gespeicherter_pfad).parent
        liste_pfad = schreibe_ergebnis_liste(self._messwerte_je_bereich(), ordner, ordner.name)
        if liste_pfad is None:
            print("Result list skipped, openpyxl is not installed")
        else:
            print(f"Result list of the marked areas written to {liste_pfad}")

    def farbenwahl(self, farbe: str):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Kein Scan geladen.")
            print("Saving the marked area needs a loaded scan")
            return
        if not self.zeichnungs_status["flaeche"]:
            self.hinweis_label.setText("Noch keine Fläche gezeichnet")
            print("No area drawn yet, nothing to save")
            return

        #Alle Bereiche in ein Mesh, das OBJ bleibt damit eine Datei
        gesamt = self.zeichnungs_status["flaeche"][0]
        for weiteres in self.zeichnungs_status["flaeche"][1:]:
            gesamt = gesamt.merge(weiteres)

        print(f"Saving {len(self.zeichnungs_status['flaeche'])} marked area(s) in color {farbe}")
        gespeichert = save_drawn_area(gesamt, Path(self.aktueller_ordner), farbe,
                                      self.zeichnungs_status["landmarken"])
        print(f"Marked scan saved in {gespeichert}")
        self._schreibe_markierungs_liste(gespeichert)
        #Das Pfad-Picking vom Zeichnen laeuft sonst weiter, und das
        #naechste Finger isolieren scheitert an "Picking is already enabled"
        self.plotter.disable_picking()
        self.lade_und_zeige(Path(self.aktueller_ordner))
        self.farbe_wahl_container.setVisible(False)
        self.haupt_buttons_container.setVisible(True)
        self._scan_benennen(Path(gespeichert).parent)

    def stift_einzeichnen_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Pen detection needs a loaded scan")
            return

        # Nur am isolierten Finger: dort liegt die gesamte Textur, die
        # ueberhaupt abgetastet wird, auf dem Finger selbst - Nachbar-
        # finger und Hintergrund koennen gar nicht hineingeraten.
        if not self._ist_isolierter_finger():
            self.hinweis_label.setText(
                "Diese Funktion funktioniert nur am isolierten Finger. Bitte erst 'Finger isolieren' "
                "(Punkt 4 der Anleitung).")
            print("Pen detection only works on an isolated finger, isolate it first")
            return

        self.setze_zeichnungs_status_zurueck()
        print("Looking for the black pen stroke, the viewer takes pictures from all sides and is locked while it does")

        #Suche im Hintergrund wie beim Finger isolieren, damit sich die Ladeanzeige dreht.
        #Die Aufnahmen schickt markiere_strich ueber self._hauptthread in den Hauptthread.
        self._im_hintergrund(
            lambda: markiere_strich(self.plotter, self.aktuelle_teile,
                                    diagnose_ordner=k.ANSICHT_DIAGNOSE_ORDNER,
                                    hauptthread=self._hauptthread),
            self._stift_fertig, k.STIFT_SUCHEN_HINWEIS)

    def _stift_fertig(self, ergebnis, fehler):
        #Kommt im Hauptthread, wenn die Suche durch ist, genau eins von beiden ist None
        if fehler is not None:
            #Fehler anzeigen statt ihn still verschwinden zu lassen
            self.hinweis_label.setText(f"Markierungssuche fehlgeschlagen: {fehler}")
            print(f"Pen detection failed: {fehler!r}")
            return
        #Ergebnis von markiere_strich auspacken
        flaechen, bericht = ergebnis

        print(f"{bericht.get('gesehen', 0)} of {bericht.get('faces', 0)} faces were visible in the views, "
              f"{bericht.get('strich', 0)} of them look like the pen stroke")
        if not flaechen:
            #Strich ist da, umschliesst aber keinen Bereich, das ist etwas anderes als gar kein Strich
            if bericht.get("strich", 0) > 0:
                self.hinweis_label.setText(
                    "Strich gefunden, er umschliesst aber keinen Bereich. Ist die Markierung geschlossen?")
                print("Pen stroke found, but it does not enclose an area")
            #Den Ordner nur nennen, wenn ueberhaupt Diagnosebilder geschrieben werden
            elif k.ANSICHT_DIAGNOSE_ORDNER is not None:
                self.hinweis_label.setText(
                    "Kein Strich gefunden. Die Ansichten liegen zum Nachsehen in "
                    f"{k.ANSICHT_DIAGNOSE_ORDNER}.")
                print(f"No stroke found, the recorded views are in {k.ANSICHT_DIAGNOSE_ORDNER} for checking")
            else:
                self.hinweis_label.setText("Kein Strich gefunden.")
                print("No stroke found")
            return

        self.zeichnungs_status["flaeche"] = flaechen
        self.zeichnungs_status["landmarken"] = {}
        self.zeichnungs_status["punkte_eingezeichnet"] = None
        self.zeichnungs_status["mess_flaeche"] = None

        #Jeden Bereich einzeln einfaerben, damit man sie auseinanderhalten
        #kann. Die Reihenfolge entspricht der Nummerierung in der Liste.
        for nummer, flaeche in enumerate(flaechen):
            farbe = k.BEREICH_FARBEN[nummer % len(k.BEREICH_FARBEN)]
            self.plotter.add_mesh(flaeche, color=farbe, opacity=0.5)
            print(f"   Area {nummer + 1} shown in {farbe}")
        self.plotter.render()

        messwerte = self._messwerte_je_bereich()
        print(f"{len(messwerte)} area(s) found, sorted by size, area 1 is the biggest")
        for m in messwerte:
            print(f"   Area {m['nummer']}: {m['flaeche_mm2']:.1f} mm² surface, {m['umfang_mm']:.1f} mm perimeter")
        teile_text = "  ".join(f"{m['nummer']}: {m['flaeche_mm2']:.0f} mm²" for m in messwerte)
        self.hinweis_label.setText(
            f"{len(messwerte)} Bereich(e) erkannt.  {teile_text}.  Jetzt die Farbe waehlen.")

        self.malen_wahl_container.setVisible(False)
        self.haupt_buttons_container.setVisible(False)
        self.farbe_wahl_container.setVisible(True)

    def bereich_vermessen_start(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring areas needs a loaded scan")
            return
        print("Measuring areas started, draw as many areas as needed and close every loop")
        self.setze_zeichnungs_status_zurueck()
        self.vermessungen.clear()
        self.zeige_basis_mesh_neu()
        self.vermessung_wahl_container.setVisible(False)
        self.vermessen_malen_container.setVisible(True)
        self._anteil_checkbox_vorbereiten()
        self.hinweis_label.setText(
            "Fläche einzeichnen und Schleife schließen. Beliebig viele nacheinander.")
        draw_main(str(self.aktueller_ordner), self.plotter, self.zeichnungs_status,
                  bei_flaeche_fertig=self.flaeche_fertig_gemalt)

    def _ist_isolierter_finger(self):
        """Ist der geladene Scan ein isolierter Finger? Nur dann gibt es die
        Zwischenfingerfalte bei Z = 0 als Bezug.

        Entscheidend ist der Ordner: Ein ganzer Hand-Scan reicht ebenfalls ueber
        Z = 0 hinweg, die Mesh-Ausdehnung allein wuerde ihn also durchwinken und
        als Bezugsflaeche die halbe Hand liefern."""
        if self.aktueller_ordner is None or self.aktuelles_hand_mesh is None:
            return False
        pfad = Path(self.aktueller_ordner)
        ordner = pfad.parent if pfad.is_file() else pfad
        if not vom_isolierten_finger(ordner):
            return False
        # Zusaetzlich: ausgerichtet, also Falte bei Z = 0 und Finger darueber
        bounds = self.aktuelles_hand_mesh.bounds
        return bounds[4] <= 0 <= bounds[5]

    def _anteil_checkbox_vorbereiten(self):
        moeglich = self._ist_isolierter_finger()
        if moeglich:
            print("Isolated and aligned finger, the share of the finger surface can be calculated")
        else:
            print("Not an isolated finger, the share of the finger surface stays switched off")
        self.checkbox_anteil.setEnabled(moeglich)
        self.checkbox_anteil.setChecked(moeglich)
        self.checkbox_anteil.setToolTip(
            k.ANTEIL_CHECKBOX_HILFE if moeglich else k.ANTEIL_CHECKBOX_GESPERRT)

    # ---------- Mehrfach-Vermessung ----------

    def flaeche_fertig_gemalt(self, flaeche):
        # Wird aus dem Picking-Callback aufgerufen, sobald eine Schleife
        # geschlossen wurde. Danach ist sofort die naechste Flaeche dran.
        # Die Zahlen von der feineren Flaeche, angezeigt und gespeichert wird
        # die normale (siehe draw_area_on_scan.mess_flaeche)
        mess = self.zeichnungs_status.get("mess_flaeche")
        if mess is None:
            mess = flaeche
        flaecheninhalt, umfang = berechne_flaeche_und_umfang(mess)
        nummer = len(self.vermessungen) + 1

        actor = self.plotter.add_mesh(
            flaeche, color="red", opacity=1, name=f"vermessung_{nummer}")

        zahl = baue_zahl_fuer_messung(
            flaeche, self.aktuelles_hand_mesh, nummer, flaecheninhalt)
        zahl_actor = self.plotter.add_mesh(
            zahl, color="white", name=f"vermessung_zahl_{nummer}")

        self.vermessungen.append({
            "flaeche": flaeche,
            "mess_flaeche": mess,
            "flaeche_mm2": flaecheninhalt,
            "umfang_mm": umfang,
            "actor": actor,
            "zahl_actor": zahl_actor,
            # Gerade eben in line_done gesetzt, gehoert zu genau dieser Flaeche
            "auswahl": self.zeichnungs_status["auswahl"],
            "auswahl_punkte": self.zeichnungs_status["auswahl_punkte"],
        })
        print(f"Area {nummer} closed: {flaecheninhalt:.1f} mm² surface, {umfang:.1f} mm perimeter")
        self.zeige_messergebnisse()

    def zeige_messergebnisse(self):
        if not self.vermessungen:
            self.hinweis_label.setText("Noch keine Fläche gezeichnet!")
            return

        zeilen = [f"{len(self.vermessungen)} Fläche(n) gemessen"]
        for nummer, messung in enumerate(self.vermessungen, start=1):
            zeilen.append(
                f"{nummer}: {messung['flaeche_mm2']:.1f} mm²  |  {messung['umfang_mm']:.1f} mm")
        self.hinweis_label.setText("\n".join(zeilen))

    def letzte_flaeche_zuruecknehmen(self):
        if not self.vermessungen:
            self.hinweis_label.setText("Es gibt nichts zurückzunehmen.")
            print("Nothing to take back, no area measured yet")
            return

        messung = self.vermessungen.pop()
        print(f"Area {len(self.vermessungen) + 1} taken back, {len(self.vermessungen)} left")
        for actor in (messung["actor"], messung["zahl_actor"]):
            if actor is not None:
                self.plotter.remove_actor(actor, reset_camera=False)
        self.plotter.render()
        self.zeige_messergebnisse()

    def vermessungen_speichern_klick(self):
        if not self.vermessungen:
            self.hinweis_label.setText("Noch keine Fläche gezeichnet!")
            print("No area measured yet, nothing to save")
            return

        self.plotter.disable_picking()
        scan_ordner = Path(self.aktueller_ordner)

        print(f"Saving {len(self.vermessungen)} measurement(s) for {scan_ordner.name}")
        try:
            obj_pfad = speichere_vermessung(
                self.aktuelle_teile, self.aktuelles_hand_mesh, self.vermessungen, scan_ordner)
        except Exception as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Saving the measured scan failed: {e}")
            return

        print(f"Measured scan saved in {obj_pfad.parent}")

        # Bezugsflaeche fuer den Prozentwert. Schlaegt das fehl, wird die Liste
        # trotzdem geschrieben - der OBJ-Export ist schon durch, ein Abbruch
        # wuerde nur die Messung kosten.
        finger_flaeche = None
        anteil_fehler = ""
        if self.checkbox_anteil.isChecked():
            try:
                finger_flaeche = flaeche_ab_fingerzwischenfalte(self.aktuelles_hand_mesh)
                # Nur der Teil einer Markierung, der ueber der Falte liegt, gehoert
                # zur Bezugsflaeche - sonst koennte der Anteil ueber 100 % steigen
                for messung in self.vermessungen:
                    messung["flaeche_anteil_mm2"] = flaeche_oberhalb_falte(
                        messung.get("mess_flaeche", messung["flaeche"]))
                print(f"Finger surface above the web between the fingers: {finger_flaeche:.1f} mm²")
            except Exception as e:
                finger_flaeche = None
                anteil_fehler = f"\nAnteil nicht berechenbar: {e}"
                print(f"The share of the finger surface could not be calculated, the list is written anyway: {e}")

        # Die Ergebnisliste liegt eine Ebene ueber dem Scan-Ordner, also
        # direkt in 'vermessene_scans', und heisst wie er. Den Ordner nicht
        # neu ausrechnen, der naechste freie Name waere schon ein anderer.
        ziel_ordner = obj_pfad.parent
        liste_pfad = schreibe_ergebnis_liste(self.vermessungen, ziel_ordner.parent, ziel_ordner.name,
                                             finger_flaeche_mm2=finger_flaeche)
        if liste_pfad is None:
            print("Result list skipped, openpyxl is not installed")
        else:
            print(f"Result list written to {liste_pfad}")

        if finger_flaeche:
            gezaehlt = sum(m["flaeche_anteil_mm2"] for m in self.vermessungen)
            gemalt = sum(m["flaeche_mm2"] for m in self.vermessungen)
            print(f"Marked {gezaehlt / finger_flaeche * 100:.1f} % of the finger surface above the web")
            anteil_text = f"\nMarkiert: {gezaehlt / finger_flaeche * 100:.1f} % der Fingerfläche ab Zwischenfingerfalte"
            if gemalt - gezaehlt > 0.5:
                anteil_text += f" ({gemalt - gezaehlt:.1f} mm² liegen darunter und zählen nicht mit)"
        else:
            anteil_text = anteil_fehler

        if liste_pfad is None:
            self.hinweis_label.setText(
                f"Gespeichert unter {obj_pfad.parent}{anteil_text}\n"
                "Excel-Liste übersprungen - openpyxl ist nicht installiert.")
        else:
            self.hinweis_label.setText(
                f"{len(self.vermessungen)} Messung(en) gespeichert{anteil_text}\n"
                f"Scan: {obj_pfad.parent}\n"
                f"Liste: {liste_pfad}")

        self.vermessen_malen_container.setVisible(False)
        self.lade_main_menu()
        self._scan_benennen(ziel_ordner)

    # ---------- Vermessen ----------

    def vermessen_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring needs a loaded scan")
            return
        print("Measuring menu opened")
        self.haupt_buttons_container.setVisible(False)
        self.vermessung_wahl_container.setVisible(True)

    # ---------- Strecken vermessen ----------
    # Wie die Flaechen: beliebig viele Strecken nacheinander, jede mit
    # beliebig vielen Punkten. Zwischen je zwei Punkten der kuerzeste Weg
    # ueber die Haut (geodaetisch), die Laenge ist die Summe. Gespeichert wird
    # ein eigener vermessener Scan mit den Strecken als Schlauch, dazu die
    # Excel-Liste.

    def strecken_vermessen_start(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring distances needs a loaded scan")
            return
        print("Measuring distances started, right click the points, then finish every distance with the button")
        self.zeige_basis_mesh_neu()
        self.strecken = []
        self._offene_strecke = self._neue_offene_strecke()
        self.vermessung_wahl_container.setVisible(False)
        self.strecken_container.setVisible(True)
        self._zeige_strecken()
        self._strecken_picking_starten()

    def _strecken_picking_starten(self):
        self.plotter.disable_picking()
        # picker="cell": das erste Dreieck unter der Maus, also die sichtbare
        # Seite. Der Standard (Punkt-Picker) nimmt den Netzpunkt naechst am
        # Strahl und erwischt so manchmal die Rueckseite des Fingers.
        self.plotter.enable_point_picking(callback=self._strecken_punkt_gesetzt, tolerance=0.01, picker="cell",
                                          use_picker=True, show_point=False, show_message=False)

    @staticmethod
    def _neue_offene_strecke():
        #ids: Handpunkte neben den Klicks (fuer Dijkstra), punkte: die
        #angeklickten Stellen selbst, abschnitte: [(punkte, laenge)] zwischen
        #je zwei Klicks, die Actors: was davon im Viewer steht
        return {"ids": [], "punkte": [], "abschnitte": [], "punkt_actors": [], "linien_actors": []}

    def _strecken_punkt_gesetzt(self, punkt, picker=None):
        hand = self.aktuelles_hand_mesh
        offen = self._offene_strecke
        if hand is None or offen is None:
            return
        # Gemessen wird ab der angeklickten Stelle auf dem Dreieck, nicht ab
        # dem naechsten Netzpunkt (siehe geodaetischer_abschnitt)
        punkt = np.asarray(punkt, dtype=float)
        punkt_id = int(hand.find_closest_point(punkt))
        # Zweimal auf dieselbe Stelle gibt keinen Abschnitt
        if offen["punkte"] and np.linalg.norm(punkt - offen["punkte"][-1]) < k.STRECKE_GLEICHER_PUNKT_MM:
            return
        if offen["ids"]:
            punkte, laenge = geodaetischer_abschnitt(hand, offen["ids"][-1], punkt_id,
                                                     offen["punkte"][-1], punkt)
            offen["abschnitte"].append((punkte, laenge))
            # Derselbe Schlauch wie im gespeicherten Scan. Eine Linie direkt
            # auf der Haut verschwindet stellenweise darin.
            offen["linien_actors"].append(self.plotter.add_mesh(
                baue_schlauch(punkte, hand), color=k.STRECKE_FARBE_OFFEN,
                pickable=False, reset_camera=False))
            print(f"Point {len(offen['ids']) + 1} set, this part is {laenge:.1f} mm along the surface")
        else:
            print(f"Distance {len(self.strecken) + 1} started")
        offen["ids"].append(punkt_id)
        offen["punkte"].append(punkt)
        # Die Kugeln und Linien sind nicht anklickbar, Rechtsklicks treffen nur die Hand
        offen["punkt_actors"].append(self.plotter.add_mesh(
            p_v.Sphere(radius=k.STRECKE_PUNKT_RADIUS, center=punkt),
            color=k.STRECKE_FARBE_OFFEN, pickable=False, reset_camera=False))
        self._zeige_strecken()

    def _zeige_strecken(self):
        # Kurz halten, das Hinweisfeld bricht nicht um
        offen = self._offene_strecke
        nummer = len(self.strecken) + 1
        if offen and offen["ids"]:
            laenge = sum(l for _, l in offen["abschnitte"])
            zeilen = [f"Strecke {nummer}: {len(offen['ids'])} Punkt(e), {laenge:.1f} mm"]
        else:
            zeilen = [f"Strecke {nummer}: Punkte mit Rechtsklick setzen, dann 'Strecke abschließen'."]
        if self.strecken:
            zeilen.append("  ".join(f"{i}: {s['laenge_mm']:.1f} mm" for i, s in enumerate(self.strecken, start=1)))
        self.hinweis_label.setText("\n".join(zeilen))

    def _actors_entfernen(self, actors):
        for actor in actors:
            if actor is not None:
                self.plotter.remove_actor(actor, reset_camera=False)
        self.plotter.render()

    def strecke_abschliessen_klick(self):
        offen = self._offene_strecke
        if offen is None:
            return
        if len(offen["ids"]) < 2:
            self.hinweis_label.setText("Eine Strecke braucht mindestens zwei Punkte.")
            print("A distance needs at least two points")
            return
        self._strecke_abschliessen()
        self._zeige_strecken()

    def _strecke_abschliessen(self):
        offen = self._offene_strecke
        # Die Abschnitte aneinanderhaengen, der Stosspunkt steht in beiden
        pfad = np.vstack([offen["abschnitte"][0][0]] + [p[1:] for p, _ in offen["abschnitte"][1:]])
        teil_laengen = [laenge for _, laenge in offen["abschnitte"]]
        nummer = len(self.strecken) + 1
        for actor in offen["punkt_actors"] + offen["linien_actors"]:
            if actor is not None:
                actor.prop.color = k.STRECKE_FARBE_FERTIG
        zahl_actor = self.plotter.add_mesh(
            baue_zahl_fuer_strecke(pfad, self.aktuelles_hand_mesh, nummer),
            color="white", pickable=False, reset_camera=False)
        self.strecken.append({
            "pfad": pfad,
            "laenge_mm": float(sum(teil_laengen)),
            "teil_laengen": teil_laengen,
            "punkte_anzahl": len(offen["ids"]),
            "actors": offen["punkt_actors"] + offen["linien_actors"] + [zahl_actor],
        })
        self._offene_strecke = self._neue_offene_strecke()
        self.plotter.render()
        print(f"Distance {nummer} finished: {sum(teil_laengen):.1f} mm over {len(offen['ids'])} points")

    def strecke_punkt_zuruecknehmen(self):
        offen = self._offene_strecke
        if not offen or not offen["ids"]:
            self.hinweis_label.setText("Die offene Strecke hat keinen Punkt zum Zurücknehmen.")
            print("The open distance has no point to take back")
            return
        offen["ids"].pop()
        offen["punkte"].pop()
        entfernen = [offen["punkt_actors"].pop()]
        if offen["abschnitte"]:
            offen["abschnitte"].pop()
            entfernen.append(offen["linien_actors"].pop())
        self._actors_entfernen(entfernen)
        print(f"Last point taken back, the open distance has {len(offen['ids'])} point(s) left")
        self._zeige_strecken()

    def letzte_strecke_zuruecknehmen(self):
        # Erst die offene Strecke, wenn sie schon Punkte hat, sonst die letzte fertige
        offen = self._offene_strecke
        if offen and offen["ids"]:
            self._actors_entfernen(offen["punkt_actors"] + offen["linien_actors"])
            self._offene_strecke = self._neue_offene_strecke()
            print("The open distance was discarded")
        elif self.strecken:
            strecke = self.strecken.pop()
            self._actors_entfernen(strecke["actors"])
            print(f"Distance {len(self.strecken) + 1} taken back, {len(self.strecken)} left")
        else:
            self.hinweis_label.setText("Es gibt nichts zurückzunehmen.")
            print("Nothing to take back, no distance measured yet")
            return
        self._zeige_strecken()

    def strecken_speichern_klick(self):
        # Eine offene Strecke mit mindestens zwei Punkten zaehlt mit
        offen = self._offene_strecke
        if offen and len(offen["ids"]) >= 2:
            self._strecke_abschliessen()
        if not self.strecken:
            self.hinweis_label.setText("Noch keine Strecke mit mindestens zwei Punkten gesetzt!")
            print("No distance measured yet, nothing to save")
            return

        self.plotter.disable_picking()
        scan_ordner = Path(self.aktueller_ordner)
        print(f"Saving {len(self.strecken)} distance(s) for {scan_ordner.name}")
        try:
            obj_pfad = speichere_strecken(
                self.aktuelle_teile, self.aktuelles_hand_mesh, self.strecken, scan_ordner)
        except Exception as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Saving the measured scan failed: {e}")
            self._strecken_picking_starten()
            return
        print(f"Measured scan saved in {obj_pfad.parent}")

        # Wie bei den Flaechen: die Liste liegt neben dem Scan-Ordner, direkt
        # in 'vermessene_scans', und heisst wie er
        ziel_ordner = obj_pfad.parent
        liste_pfad = schreibe_strecken_liste(self.strecken, ziel_ordner.parent, ziel_ordner.name)
        anzahl = len(self.strecken)
        gesamt = sum(s["laenge_mm"] for s in self.strecken)

        self.strecken_container.setVisible(False)
        self.lade_main_menu()
        if liste_pfad is None:
            print("Result list skipped, openpyxl is not installed")
            self.hinweis_label.setText(
                f"{anzahl} Strecke(n) gespeichert, zusammen {gesamt:.1f} mm\n"
                "Excel-Liste übersprungen - openpyxl ist nicht installiert.")
        else:
            print(f"Result list written to {liste_pfad}")
            self.hinweis_label.setText(
                f"{anzahl} Strecke(n) gespeichert, zusammen {gesamt:.1f} mm\n"
                f"Scan: {ziel_ordner}\nListe: {liste_pfad}")
        self._scan_benennen(ziel_ordner)

    def volumen_messen_klick(self):
        print("Volume menu opened")
        self._letzte_volumen = None
        self._volumen_regler = None
        self._volumen_nachlauf.stop()
        self.volumen_ergebnis_container.setVisible(False)
        self.volumen_container.setVisible(True)
        self.vermessung_wahl_container.setVisible(False)

    # Jede Volumen-Messung rechnet wie immer und merkt sich danach, was zu
    # sehen ist: das Volumen durchsichtig rot, die Schnittebene durchsichtig
    # gelb. Genau das speichert "Volumen speichern" als eigenen Scan.

    def _volumen_merken_und_zeigen(self, art, volumen, ebene_punkt=None, ebene_normale=None,
                                   farbe=None, punkte_anzahl=None, alles_rot=False):
        # alles_rot: die Ebene nur zeigen, gezaehlt wird alles (gesamtes Volumen)
        hand = self.aktuelles_hand_mesh
        self._letzte_volumen = {
            "art": art,
            "volumen_mm3": float(volumen),
            "ebene_punkt": None if ebene_punkt is None else np.asarray(ebene_punkt, dtype=float),
            "ebene_normale": None if ebene_normale is None else np.asarray(ebene_normale, dtype=float),
            "auswahl": volumen_auswahl(hand, None if alles_rot else ebene_punkt, ebene_normale),
            "auswahl_punkte": hand.points,
            "farbe": farbe,
            "punkte_anzahl": punkte_anzahl,
        }
        self._volumen_zeigen(self._letzte_volumen)

    def _volumen_zeigen(self, messung):
        # Erst das Grundbild neu, sonst lagen mehrere Messungen uebereinander
        self.plotter.clear()
        rest_teile, rot, ebene = volumen_darstellung(self.aktuelle_teile, self.aktuelles_hand_mesh, messung)
        rendere_teile(self.plotter, rest_teile)
        if rot is not None:
            self.plotter.add_mesh(rot, color=k.VOLUMEN_FARBE, opacity=k.VOLUMEN_DECKKRAFT,
                                  name="volumen_rot", reset_camera=False)
        if ebene is not None:
            self.plotter.add_mesh(ebene, color=k.EBENE_FARBE, opacity=k.EBENE_DECKKRAFT,
                                  name="schnitt_ebene", reset_camera=False)
        self.plotter.render()

    def _volumen_ergebnis_zeigen(self, mit_regler):
        # Das Untermenue nach jeder Volumen-Messung: Regler (nur bei gesamt und
        # Markierung) und "Volumen speichern", ganz unten wie immer "Zurueck"
        self.volumen_container.setVisible(False)
        self.volumen_regler.setVisible(mit_regler)
        self.volumen_ergebnis_container.setVisible(True)

    def _volumen_regler_starten(self, art, basis_punkt, normale, ganz_bei_null,
                                farbe=None, punkte_anzahl=None, gesamt_volumen=None):
        #Der Regler schiebt die Ebene von basis_punkt aus entlang der Normalen.
        #ganz_bei_null: bei 0 zaehlt das ganze Volumen (gesamt, bis zum offenen
        #Ende), darueber nur, was ueber der Ebene liegt.
        hand = self.aktuelles_hand_mesh
        normale = np.asarray(normale, dtype=float) / np.linalg.norm(normale)
        unten, oben = regler_bereich(hand, basis_punkt, normale)
        if ganz_bei_null:
            unten = 0.0
        self._volumen_regler = {
            "art": art, "basis": np.asarray(basis_punkt, dtype=float), "normale": normale,
            "ganz_bei_null": ganz_bei_null, "gesamt_volumen": gesamt_volumen,
            "farbe": farbe, "punkte_anzahl": punkte_anzahl,
            "beschriftung": "Ebene über dem offenen Ende" if ganz_bei_null else "Ebene gegenüber der Markierung",
        }
        self.slider_volumen_ebene.blockSignals(True)
        self.slider_volumen_ebene.setRange(int(np.floor(unten * 10)), int(np.ceil(oben * 10)))
        self.slider_volumen_ebene.setValue(0)
        self.slider_volumen_ebene.blockSignals(False)
        self._volumen_ergebnis_zeigen(mit_regler=True)
        self._volumen_bei_versatz(0.0, sofort=True)

    def _volumen_bei_versatz(self, versatz, sofort=False):
        #Vom Regler: Volumen, Hinweis und gelbe Ebene gleich neu, Rot und
        #Resthand erst, wenn der Regler kurz stillsteht (neu einfaerben dauert
        #bei einem Scan rund 0,15 s, das soll das Ziehen nicht bremsen)
        regler = getattr(self, "_volumen_regler", None)
        if regler is None or self.aktuelles_hand_mesh is None:
            return
        hand = self.aktuelles_hand_mesh
        punkt = regler["basis"] + regler["normale"] * versatz
        alles = regler["ganz_bei_null"] and versatz <= 0
        if alles:
            volumen = regler["gesamt_volumen"]
        else:
            try:
                volumen = volumen_ueber_ebene(hand, punkt, regler["normale"])
            except ValueError as e:
                # Z.B. ein Loch im Scan ueber der Ebene: lieber sagen als falsch rechnen
                self.hinweis_label.setText(f"Fehler: {e}")
                print(f"Volume above the plane could not be measured: {e}")
                return
        self._letzte_volumen = {
            "art": regler["art"],
            "volumen_mm3": float(volumen),
            "ebene_punkt": punkt,
            "ebene_normale": regler["normale"],
            "auswahl": volumen_auswahl(hand, None if alles else punkt, regler["normale"]),
            "auswahl_punkte": hand.points,
            "farbe": regler["farbe"],
            "punkte_anzahl": regler["punkte_anzahl"],
            "versatz_mm": float(versatz),
            "versatz_text": regler["beschriftung"],
        }
        vorzeichen = "+" if not regler["ganz_bei_null"] and versatz > 0 else ""
        # Geschuetztes Leerzeichen, die Leiste bricht sonst zwischen Zahl und Einheit um
        self.label_volumen_ebene.setText(f"{regler['beschriftung']}: {vorzeichen}{versatz:.1f}\u00a0mm")
        if regler["ganz_bei_null"]:
            text = (f"Volumen des gesamten Mesh: {volumen:.1f} mm³" if alles else
                    f"Volumen über der Ebene ({versatz:.1f} mm über dem offenen Ende): {volumen:.1f} mm³")
        else:
            text = (f"Volumen ab Markierung: {volumen:.1f} mm³ (Schnitthöhe Z={punkt[2]:.1f}, "
                    f"{regler['punkte_anzahl']} markierte Punkte gefunden)")
        self.hinweis_label.setText(text)

        if sofort:
            self._volumen_nachlauf.stop()
            self._volumen_zeigen(self._letzte_volumen)
            return
        # Die gelbe Ebene sofort an die neue Stelle, der Name ersetzt die alte
        self.plotter.add_mesh(schnitt_ebene_flaeche(hand, punkt, regler["normale"]), color=k.EBENE_FARBE,
                              opacity=k.EBENE_DECKKRAFT, name="schnitt_ebene", reset_camera=False)
        self._volumen_nachlauf.start()

    def _volumen_nachlauf_fertig(self):
        if getattr(self, "_letzte_volumen", None) is not None:
            self._volumen_zeigen(self._letzte_volumen)

    def volumen_ganzes_mesh_messen_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring the volume needs a loaded scan")
            return
        elif not vom_isolierten_finger(self.aktueller_ordner):
            self.hinweis_label.setText("Erst den Finger isolieren")
            print("Measuring the volume only works on an isolated finger, isolate it first")
            return
        
        hand = self.aktuelles_hand_mesh
        try:
            volumen = volumen_gesamtes_mesh(hand)
        except ValueError as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"The volume of the whole mesh could not be measured: {e}")
            return
        # Die Ebene startet am offenen Rand, wo der Finger abgetrennt wurde.
        # Ist er geschlossen, am tiefsten Punkt.
        rand = offener_rand_ebene(hand)
        if rand is None:
            punkte = np.asarray(hand.points)
            rand = (punkte[np.argmin(punkte[:, 2])], np.array([0.0, 0.0, 1.0]))
        print(f"Volume of the whole mesh: {volumen:.1f} mm³, the slider moves the plane up from the open end")
        self._volumen_regler_starten("Gesamtes Volumen", rand[0], rand[1], ganz_bei_null=True,
                                     gesamt_volumen=volumen)

    def volumen_alles_ueber_markierung(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring the volume needs a loaded scan")
            return
        farbe = self.markierung_farbwahl.farbe
        print(f"Looking for the color {farbe} to cut the finger at")
        try:
            volumen, schnitt_hoehe, anzahl_markiert = volumen_ab_markierung(
                self.aktuelles_hand_mesh, self.aktuelle_teile, hex_code=farbe)
        except ValueError as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Volume above the marking could not be measured: {e}")
            return

        print(f"Volume above the marking: {volumen:.1f} mm³, cut at Z={schnitt_hoehe:.1f} mm, "
              f"{anzahl_markiert} marked points found, the slider moves the plane")
        # Bei 0 ist das genau der Wert von volumen_ab_markierung (gleicher Schnitt)
        self._volumen_regler_starten("Volumen über der markierten Fläche", (0.0, 0.0, schnitt_hoehe),
                                     (0.0, 0.0, 1.0), ganz_bei_null=False, farbe=farbe,
                                     punkte_anzahl=anzahl_markiert)

    def volumen_ueber_ring(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring the volume needs a loaded scan")
            return
        farbe = self.markierung_farbwahl.farbe
        print(f"Looking for the color {farbe} of the rubber ring")
        try:
            volumen, schwerpunkt, normale, anzahl_markiert = volumen_ab_ring(
                self.aktuelles_hand_mesh, self.aktuelle_teile, hex_code=farbe
            )
        except ValueError as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Volume above the ring could not be measured: {e}")
            return

        self._volumen_regler = None
        self._volumen_merken_und_zeigen("Volumen ab Gummiring", volumen, schwerpunkt, normale,
                                        farbe, anzahl_markiert)
        self._volumen_ergebnis_zeigen(mit_regler=False)
        self.hinweis_label.setText(
            f"Volumen ab Ring: {volumen:.1f} mm³ ({anzahl_markiert} markierte Punkte gefunden)"
        )
        print(f"Volume above the ring: {volumen:.1f} mm³, {anzahl_markiert} points of the ring found")

    def volumen_ab_fingerzwischenfalte_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Measuring the volume needs a loaded scan")
            return
        if not vom_isolierten_finger(self.aktueller_ordner):
            self.hinweis_label.setText("Erst den Finger isolieren")
            print("This volume only works on an isolated finger, isolate it first")
            return

        try:
            volumen = volumen_ab_fingerzwischenfalte(self.aktuelles_hand_mesh)
        except ValueError as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Volume above the web between the fingers could not be measured: {e}")
            return

        # Die Falte liegt beim ausgerichteten Finger bei Z = 0
        self._volumen_regler = None
        self._volumen_merken_und_zeigen("Volumen ab der Zwischenfingerfalte", volumen,
                                        (0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        self._volumen_ergebnis_zeigen(mit_regler=False)
        self.hinweis_label.setText(
            f"Volumen ab der Höhe der Fingerzwischenfalte: {volumen:.1f} mm³")
        print(f"Volume above the web between the fingers: {volumen:.1f} mm³")

    def volumen_speichern_klick(self):
        messung = getattr(self, "_letzte_volumen", None)
        if messung is None:
            self.hinweis_label.setText("Erst ein Volumen messen, dann speichern.")
            print("No volume measured yet, nothing to save")
            return
        scan_ordner = Path(self.aktueller_ordner)
        print(f"Saving the volume measurement '{messung['art']}' for {scan_ordner.name}")
        try:
            obj_pfad = speichere_volumen(self.aktuelle_teile, self.aktuelles_hand_mesh, messung, scan_ordner)
        except Exception as e:
            self.hinweis_label.setText(f"Fehler: {e}")
            print(f"Saving the measured scan failed: {e}")
            return
        print(f"Measured scan saved in {obj_pfad.parent}")

        # Wie bei Flaechen und Strecken: die Liste liegt neben dem Scan-Ordner
        ziel_ordner = obj_pfad.parent
        liste_pfad = schreibe_volumen_liste(messung, ziel_ordner.parent, ziel_ordner.name)
        volumen = messung["volumen_mm3"]

        self.volumen_ergebnis_container.setVisible(False)
        self.lade_main_menu()
        if liste_pfad is None:
            print("Result list skipped, openpyxl is not installed")
            self.hinweis_label.setText(
                f"Volumen {volumen:.1f} mm³ gespeichert\n"
                "Excel-Liste übersprungen - openpyxl ist nicht installiert.")
        else:
            print(f"Result list written to {liste_pfad}")
            self.hinweis_label.setText(
                f"Volumen {volumen:.1f} mm³ gespeichert\nScan: {ziel_ordner}\nListe: {liste_pfad}")
        self._scan_benennen(ziel_ordner)

    # ---------- Pipette & Overlay Buttons ----------

    def pipette_aktivieren(self, ziel_widget: FarbAuswahlWidget):
        self._pipette_aktiv = True
        self._pipette_ziel_widget = ziel_widget
        self.plotter.interactor.setCursor(Qt.CrossCursor)
        self.plotter.interactor.installEventFilter(self)
        self.hinweis_label.setText("Pipette aktiv - auf den Scan klicken, um eine Farbe aufzunehmen.")
        print("Color picker active, click on the scan to take a color")

    def _farbe_am_klick(self, x: int, y: int) -> tuple:
        # Bevorzugt die Textur: dazu muss der Klick erst auf das Mesh
        # abgebildet werden. Klappt das nicht (daneben geklickt, keine
        # Teile geladen), bleibt der alte Weg ueber den Screenshot - der
        # liefert dann zwar die beleuchtete Farbe, aber immerhin etwas.
        if self.aktuelle_teile:
            punkt = self._punkt_unter_maus(x, y)
            if punkt is not None:
                hex_code = textur_farbe_an_punkt(self.aktuelle_teile, punkt)
                if hex_code is not None:
                    print("Color read straight from the scan texture")
                    return hex_code, "aus der Textur"

        print("The click did not hit the mesh, reading the color from the screenshot instead")
        bild_array = self.plotter.screenshot(return_img=True)
        hoehe, breite = bild_array.shape[:2]
        r, g, b = bild_array[min(max(y, 0), hoehe - 1), min(max(x, 0), breite - 1)][:3]
        return f"#{r:02X}{g:02X}{b:02X}", "vom Bildschirm, bitte genauer treffen"

    def _punkt_unter_maus(self, x: int, y: int):
        # VTK zaehlt die Bildzeilen von UNTEN, Qt von oben - ohne das
        # Umdrehen greift die Pipette gespiegelt daneben.
        _, fenster_hoehe = self.plotter.render_window.GetSize()
        picker = vtk.vtkCellPicker()
        picker.SetTolerance(0.005)
        picker.Pick(x, fenster_hoehe - 1 - y, 0, self.plotter.renderer)
        if picker.GetCellId() < 0:
            return None
        return np.array(picker.GetPickPosition())

    def eventFilter(self, obj, event):
        # Neue Fensterhoehe: die offene Leiste bleibt beim selben Anteil.
        # Nicht mitten in der Fahrt, die bringt sie ohnehin ans Ziel.
        if obj is self.hauptansicht and event.type() == QEvent.Resize:
            if not self._leiste_faehrt():
                self._leiste_hoehe_anwenden()
            return super().eventFilter(obj, event)

        # Der Filter haengt schon, bevor es den Viewer gibt, deshalb die
        # Knopfspalte ganz vorne abhandeln und nicht weiter unten nachfragen.
        # Neuer Inhalt links: Breite ohne Fahrt, eine laufende Fahrt bekommt
        # nur ihr neues Ziel.
        if obj is self.knopf_spalte:
            if event.type() == QEvent.LayoutRequest:
                self._seitenleiste_breite_anwenden()
            return super().eventFilter(obj, event)

        # Neue Hoehe der Leiste links, z.B. weil die Leiste unten auf- oder
        # zufaehrt: braucht es die Scrollleiste noch? Sonst bliebe die Leiste
        # um deren Breite zu breit. Nur bei neuer Hoehe, die Breite setzt
        # _seitenleiste_breite_anwenden ja selbst.
        if obj is getattr(self, "knopf_bereich", None):
            if event.type() == QEvent.Resize and event.size().height() != event.oldSize().height():
                self._seitenleiste_breite_anwenden()
            return super().eventFilter(obj, event)

        # Hauptmenue aus- oder eingeblendet: ins Untermenue faehrt die Leiste
        # links auf, zurueck wieder zu, wenn sie vorher schmal war. Nur
        # ausdrueckliches Ein- und Ausblenden, nicht der Patientenwechsel.
        # "Zurueck zum Hauptmenue" ganz unten gibt es genau dann, wenn das
        # Hauptmenue weg ist. Nur hier gesetzt, damit kein Untermenue ihn
        # vergisst.
        if obj is self.haupt_buttons_container:
            if event.type() in (QEvent.ShowToParent, QEvent.HideToParent):
                self.navigatecontainer.setVisible(self.haupt_buttons_container.isHidden())
                self._seitenleiste_breite_anwenden(animiert=True)
            return super().eventFilter(obj, event)

        if obj in (self.viewer_spalte, self.viewer_raster) and event.type() == QEvent.Resize:
            self._positioniere_overlay_buttons()                             
            return super().eventFilter(obj, event)   
    
        # 3D-Genesungsverlauf, Nagel ins Oval: nur Drehen um die Fingerachse
        # und Hoch/Runter, siehe _nagel_ereignis
        if getattr(self, "_nagel_ausrichtung_aktiv", False) and obj is self._nagel_plotter.interactor:
            return self._nagel_ereignis(event) or super().eventFilter(obj, event)

        if getattr(self, "_pipette_aktiv", False) and obj is self.plotter.interactor and event.type() == QEvent.MouseButtonPress:
            self._pipette_aktiv = False
            self.plotter.interactor.unsetCursor()
            self.plotter.interactor.removeEventFilter(self)

            position = event.position().toPoint()
            skala = self.plotter.interactor.devicePixelRatioF()
            x, y = int(position.x() * skala), int(position.y() * skala)

            hex_code, quelle = self._farbe_am_klick(x, y)
            self._pipette_ziel_widget.setze_farbe(hex_code)
            self.hinweis_label.setText(f"Farbe aufgenommen: {hex_code} ({quelle})")
            print(f"Color picked: {hex_code}")
            return True
        return super().eventFilter(obj, event)


    #--- Genesungsverlauf ---

    def genesungsverlauf_3d_klick(self):
        auswahl = self._heatmap_auswahl("3D-Heatmap / Genesungsverlauf")
        if auswahl is None:
            return
        digitus, struktur, markierte = auswahl

        # Je isoliertem Finger ein Eintrag mit allen seinen gewaehlten
        # Markierungen, dann muss der Nagel pro Finger nur einmal ausgerichtet
        # werden. Der Finger ist die Herkunft der Markierung.
        # Fuer die 2D-Heatmap am Ende dieselben Markierungen in der Reihenfolge
        # der Untersuchungen, mit Untersuchung und Name fuer die Legende.
        eintraege = {}
        self._genesungsverlauf_2d = []
        for scan in markierte:
            finger = isolierter_vorfahr(scan)
            obj = obj_datei(scan.pfad)
            if finger is None or obj is None:
                print(f"Skipping {scan.pfad.name}, it has no isolated finger or no .obj")
                continue
            eintrag = eintraege.setdefault(finger.pfad.resolve(),
                                           {"isolierter_pfad": finger.pfad, "markierungs_pfade": []})
            eintrag["markierungs_pfade"].append(obj)
            kopf = untersuchung_text(untersuchung_meta(struktur[scan.untersuchung])) or scan.untersuchung
            self._genesungsverlauf_2d.append((finger.pfad.resolve(), obj, f"{kopf} · {scan.name or scan.pfad.name}"))
        if not eintraege:
            self.hinweis_label.setText("Zu den gewählten Markierungen gibt es keinen isolierten Finger.")
            print("None of the chosen markings belongs to an isolated finger")
            return

        # Auf diesen Finger wird alles uebertragen: der geladene, wenn er zu
        # diesem Digitus gehoert, sonst der Finger der neuesten Untersuchung
        geladen = isolierter_vorfahr(scan_finden(struktur, self.aktueller_ordner))
        if geladen is not None and geladen.digitus == digitus:
            referenz = geladen.pfad
        else:
            referenz = list(eintraege.values())[-1]["isolierter_pfad"]
        referenz_eintrag = eintraege.pop(referenz.resolve(),
                                         {"isolierter_pfad": referenz, "markierungs_pfade": []})
        if self.aktueller_ordner is None or Path(self.aktueller_ordner).resolve() != referenz.resolve():
            self.aktueller_ordner = referenz
            self.lade_und_zeige(referenz)
            if self.aktueller_ordner is None:
                return

        self.genesungsverlauf_warteschlange = [referenz_eintrag] + list(eintraege.values())
        self.genesungsverlauf_digitus = digitus
        self.button_abbruch_overlay.setVisible(True)
        print(f"3D recovery progress of digitus {digitus} started, reference {referenz.name}, "
              f"{len(self.genesungsverlauf_warteschlange)} isolated finger(s) in the queue")

        self.genesungsverlauf_index = 0
        self.genesungsverlauf_gewinner = {}
        self.genesungsverlauf_aktuell_rotiert = None
        self._genesungsverlauf_referenz_ansicht = None
        self._genesungsverlauf_ausrichtungen = {}
        self._genesungsverlauf_treffer = {}
        self._genesungsverlauf_baum = None
        self._genesungsverlauf_naechsten_schritt_zeigen()

    def _genesungsverlauf_naechsten_schritt_zeigen(self):
        eintrag = self.genesungsverlauf_warteschlange[self.genesungsverlauf_index]
        ist_aktuell = eintrag["isolierter_pfad"].resolve() == Path(self.aktueller_ordner).resolve()

        if ist_aktuell:
            self._genesungsverlauf_mesh_fuer_klick = self.aktuelles_hand_mesh
            self.zeige_basis_mesh_neu()
        else:
            teile = load_teilmeshe_mit_textur(eintrag["isolierter_pfad"])
            self._genesungsverlauf_mesh_fuer_klick = p_v.merge([teil for teil, tex in teile])
            self.plotter.clear()
            self._rendere_teile(teile)
            self.plotter.reset_camera()

        print(f"Step {self.genesungsverlauf_index + 1} of {len(self.genesungsverlauf_warteschlange)}: "
              f"{eintrag['isolierter_pfad'].name} shown, turn it until the fingernail sits in the orange oval")
        self.hinweis_label.setText(
            f"Genesungsverlauf ({self.genesungsverlauf_index + 1}/{len(self.genesungsverlauf_warteschlange)}): "
            f"Finger mit gedrückter linker Maustaste drehen und hoch/runter schieben, bis der Nagel im "
            f"orangen Oval liegt. Dann 'Nächsten Finger markieren'."
        )
        self.button_naechster_finger_overlay.setVisible(True)
        self._positioniere_overlay_buttons()
        self._nagel_ausrichtung_starten(self._genesungsverlauf_mesh_fuer_klick)

    def _nagel_ausrichtung_starten(self, mesh):
        # Kein Picking und keine freie Kamera mehr. Der Eventfilter nimmt der
        # Maus alles ab ausser Drehen um die Fingerachse und Hoch/Runter,
        # Winkel und Hoehe der Kamera sind am Ende die Lage des Nagels.
        self._nagel_ausrichtung_beenden()
        plotter = self.plotter
        plotter.disable_picking()
        punkte = np.asarray(mesh.points)
        #Oval vor den ganzen Finger, sonst verdeckt es an dicken Stellen der Finger
        self._nagel_abstand = float(np.hypot(punkte[:, 0], punkte[:, 1]).max()) + 2.0
        self._nagel_hoehen_bereich = (float(punkte[:, 2].min()), float(punkte[:, 2].max()))
        # Beim Isolieren liegt die Falte auf +X, der Nagel also auf +Y oder -Y.
        # Von +Y aus sieht man so gleich den Nagel oder die Beere.
        self._nagel_winkel = np.pi / 2
        self._nagel_hoehe = self._nagel_hoehen_bereich[1] - k.GENESUNG_NAGEL_START_MM
        self._nagel_maus = None
        self._nagel_oval_actor = plotter.add_mesh(
            nagel_oval(self._nagel_abstand), color=k.GENESUNG_OVAL_FARBE, line_width=k.GENESUNG_OVAL_LINIE,
            render_lines_as_tubes=True, lighting=False, pickable=False, name="genesungsverlauf_oval")
        # Parallelprojektion mit fester Groesse: das Oval hat so immer dieselben mm
        plotter.camera.parallel_projection = True
        plotter.camera.parallel_scale = k.GENESUNG_ANSICHT_HOEHE_MM / 2
        # Den Viewer merken, nicht self.plotter, der wechselt mit dem aktiven Viewer
        self._nagel_plotter = plotter
        plotter.interactor.installEventFilter(self)
        plotter.interactor.setFocus()
        self._nagel_ausrichtung_aktiv = True
        self._nagel_ausrichtung_anwenden()

    def _nagel_ausrichtung_anwenden(self):
        unten, oben = self._nagel_hoehen_bereich
        self._nagel_hoehe = float(np.clip(self._nagel_hoehe, unten, oben))
        kamera, matrix = nagel_ansicht(self._nagel_winkel, self._nagel_hoehe, self._nagel_abstand)
        plotter = self._nagel_plotter
        plotter.camera_position = kamera
        self._nagel_oval_actor.user_matrix = matrix
        plotter.renderer.reset_camera_clipping_range()
        plotter.render()

    def _nagel_ereignis(self, event) -> bool:
        # True = verschluckt, VTK bekommt es nicht mehr. Sonst wuerde VTK die
        # Kamera frei drehen, zoomen oder mit "r" zuruecksetzen.
        typ = event.type()
        if typ == QEvent.MouseButtonPress:
            if event.button() == Qt.LeftButton:
                self._nagel_maus = event.position()
            return True
        if typ == QEvent.MouseMove:
            if self._nagel_maus is not None and event.buttons() & Qt.LeftButton:
                position = event.position()
                dx = position.x() - self._nagel_maus.x()
                dy = position.y() - self._nagel_maus.y()
                self._nagel_maus = position
                # Nach rechts ziehen dreht die Vorderseite nach rechts, also
                # kreist die Kamera andersrum. Hoch/Runter folgt der Maus genau.
                mm_je_pixel = k.GENESUNG_ANSICHT_HOEHE_MM / max(self._nagel_plotter.interactor.height(), 1)
                self._nagel_winkel -= np.radians(dx * k.GENESUNG_DREHEN_GRAD_JE_PIXEL)
                self._nagel_hoehe += dy * mm_je_pixel
                self._nagel_ausrichtung_anwenden()
            return True
        if typ == QEvent.MouseButtonRelease:
            if event.button() == Qt.LeftButton:
                self._nagel_maus = None
            return True
        if typ in (QEvent.Wheel, QEvent.MouseButtonDblClick):
            return True
        if typ == QEvent.KeyPress:
            # Pfeiltasten fuer die letzten Grad und Millimeter, wie mit der Maus
            schritte = {Qt.Key_Left: (k.GENESUNG_TASTE_GRAD, 0.0), Qt.Key_Right: (-k.GENESUNG_TASTE_GRAD, 0.0),
                        Qt.Key_Up: (0.0, -k.GENESUNG_TASTE_MM), Qt.Key_Down: (0.0, k.GENESUNG_TASTE_MM)}
            if event.key() in schritte:
                grad, mm = schritte[event.key()]
                self._nagel_winkel += np.radians(grad)
                self._nagel_hoehe += mm
                self._nagel_ausrichtung_anwenden()
                return True
            # Tab bleibt fuers Wechseln des Viewers
            return event.key() not in (Qt.Key_Tab, Qt.Key_Backtab)
        return False

    def _nagel_ausrichtung_beenden(self):
        if not self._nagel_ausrichtung_aktiv:
            return
        self._nagel_ausrichtung_aktiv = False
        self._nagel_maus = None
        plotter = self._nagel_plotter
        plotter.interactor.removeEventFilter(self)
        plotter.remove_actor("genesungsverlauf_oval", reset_camera=False, render=False)
        plotter.camera.parallel_projection = False
        self._nagel_plotter = None
        self._nagel_oval_actor = None

    def naechster_finger_markieren_klick(self):
        if not self.genesungsverlauf_warteschlange or not self._nagel_ausrichtung_aktiv:
            return
        winkel, hoehe = self._nagel_winkel, self._nagel_hoehe
        self._nagel_ausrichtung_beenden()
        self._genesungsverlauf_nagel_verarbeiten(winkel, hoehe)


    def _genesungsverlauf_nagel_verarbeiten(self, winkel, hoehe):
        eintrag = self.genesungsverlauf_warteschlange[self.genesungsverlauf_index]
        ist_aktuell = eintrag["isolierter_pfad"].resolve() == Path(self.aktueller_ordner).resolve()
        print(f"Aligning step {self.genesungsverlauf_index + 1}, this is the loaded scan: {ist_aktuell}, "
              f"reference already rotated: {self.genesungsverlauf_aktuell_rotiert is not None}, "
              f"nail at {np.degrees(winkel) % 360:.1f} deg and {hoehe:.1f} mm")
        R, versatz = ausrichtung_aus_ansicht(winkel, hoehe)
        # Gleich danach rechnet die 2D-Heatmap mit genau dieser Ausrichtung
        self._genesungsverlauf_ausrichtungen[eintrag["isolierter_pfad"].resolve()] = (R, versatz)

        if ist_aktuell:
            rotierte_punkte = (R @ self.aktuelles_hand_mesh.points.T).T
            rotierte_punkte[:, 2] += versatz
            self.genesungsverlauf_aktuell_rotiert = self.aktuelles_hand_mesh.copy()
            self.genesungsverlauf_aktuell_rotiert.points = rotierte_punkte
            # Einmal fuer alle Markierungen, statt je Punkt find_closest_point
            self._genesungsverlauf_baum = cKDTree(rotierte_punkte)
            # Das Ergebnis wird spaeter von hier aus gezeigt, mit Blick auf den Nagel
            self._genesungsverlauf_referenz_ansicht = (winkel, hoehe)

        for markierungs_pfad in eintrag["markierungs_pfade"]:
            try:
                punkte, dreiecke = lade_markierung_mesh(markierungs_pfad)
                farbe = lese_markierungsfarbe(markierungs_pfad)
            except ValueError as e:
                print(f"Skipping this marking, it could not be read: {e}")
                continue
            # Nicht nur die Ecken der Markierung, die ganze Flaeche dicht
            # abgetastet, sonst bleiben Punkte der Referenz darunter leer
            gedreht = (R @ punkte.T).T
            gedreht[:, 2] += versatz
            abgetastet = markierung_abtasten(gedreht, dreiecke)
            _, naechste = self._genesungsverlauf_baum.query(abgetastet)
            treffer = self._genesungsverlauf_treffer.setdefault(farbe, set())
            treffer.update(naechste.tolist())
            print(f"{len(punkte)} marked points ({len(abgetastet)} sampled) taken over from "
                  f"{markierungs_pfad.parent.name}, {len(treffer)} reference points in this color so far")

        self.genesungsverlauf_index += 1
        if self.genesungsverlauf_index < len(self.genesungsverlauf_warteschlange):
            self._genesungsverlauf_naechsten_schritt_zeigen()
        else:
            self._genesungsverlauf_abschliessen()


    def _genesungsverlauf_abschliessen(self):
        self.button_naechster_finger_overlay.setVisible(False)
        self.button_abbruch_overlay.setVisible(False)

        # Jede Farbe erst fuer sich lochfrei, dann gewinnt je Punkt der
        # hoehere Rang (siehe gewinner_aus_treffern)
        self.genesungsverlauf_gewinner = gewinner_aus_treffern(
            self.aktuelles_hand_mesh, self._genesungsverlauf_treffer)

        # Wie im gespeicherten Scan: die Dreiecke des Fingers selbst eingefaerbt,
        # nichts mehr darueber gelegt (siehe faerbe_genesungsverlauf_ein)
        rest_teile, stuecke = faerbe_genesungsverlauf_ein(
            self.aktuelle_teile, self.aktuelles_hand_mesh, self.genesungsverlauf_gewinner)
        print(f"{len(self.genesungsverlauf_gewinner)} vertices marked in {len(stuecke)} colors")
        self.plotter.clear()
        self._rendere_teile(rest_teile)
        for farbe, teile_der_farbe in stuecke.items():
            farbe_hex = f"#{farbe[0]:02X}{farbe[1]:02X}{farbe[2]:02X}"
            for stueck in teile_der_farbe:
                self.plotter.add_mesh(stueck, color=farbe_hex, smooth_shading=False)

        # Ergebnis mit Blick auf den Nagel des Referenzfingers, reset_camera
        # behaelt die Richtung und holt den ganzen Finger ins Bild
        if self._genesungsverlauf_referenz_ansicht is not None:
            winkel, hoehe = self._genesungsverlauf_referenz_ansicht
            self.plotter.camera_position = nagel_ansicht(winkel, hoehe, 0.0)[0]
        self.plotter.reset_camera()

        save_path = speichere_genesungsverlauf(
            self.aktuelles_hand_mesh, self.aktuelle_teile, self.genesungsverlauf_gewinner,
            str(self.aktueller_ordner), self.genesungsverlauf_digitus)
        print(f"3D recovery progress built and saved in {save_path.parent}")

        # Die 2D-Heatmap gleich mit, jede Markierung so am Nagel ausgerichtet
        # wie ihr Finger eben im 3D-Verlauf
        eintraege_2d = [(obj, beschriftung, self._genesungsverlauf_ausrichtungen[finger])
                        for finger, obj, beschriftung in self._genesungsverlauf_2d
                        if finger in self._genesungsverlauf_ausrichtungen]
        print(f"Building the 2D heatmap of digitus {self.genesungsverlauf_digitus} from "
              f"{len(eintraege_2d)} marked scan(s) with the alignment of the 3D view")
        bild = heatmap_main(self.patient_ordner, eintraege_2d, self.genesungsverlauf_digitus)
        if bild is not None:
            print(f"2D heatmap saved as {bild}")
            self.hinweis_label.setText(
                f"3D-Verlauf und 2D-Heatmap erstellt und gespeichert: {save_path.parent.name}, {bild.name}")
        else:
            self.hinweis_label.setText(f"3D-Verlauf erstellt und gespeichert: {save_path.parent.name}")
        # Damit 3D- und 2D-Knopf dieses Fingers sofort in der Zeitleiste stehen
        self._zeitleiste_aktualisieren()

    def genesungsverlauf_speichern_klick(self):
        if self.aktueller_ordner is None:
            self.hinweis_label.setText("Erst einen Scan laden!")
            print("Saving the recovery progress needs a loaded scan")
            return

        save_path = speichere_genesungsverlauf(self.aktuelles_hand_mesh, self.aktuelle_teile, str(self.aktueller_ordner))
        self.hinweis_label.setText(f"Genesungsverlauf gespeichert: {save_path.parent.name}")
        print(f"Recovery progress saved in {save_path.parent}")
        self.button_speichere_genesungsverlauf_overlay.setVisible(False)
