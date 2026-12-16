import konstanten as k


QSS = """
QMainWindow, QWidget {
    background-color: #F5F7FA;
    color: #1F2937;
    font-size: 14px;
    font-family: "Latin Modern Roman", "CMU Serif", serif;
}

/* ---------- Leiste links ----------
   Weiss und buendig am Fensterrand, den blauen Strich mit dem Pfeil malt
   leisten_kante.py. Die Felder sind so breit wie die Leiste und liegen
   direkt untereinander, flach weiss mit einer blauen Linie dazwischen, beim
   Ueberfahren hellblau wie die Piktogramme der Zeitleiste. Die Linie oben
   malt das Feld selbst (seiten_leiste.py), und nur wenn kein Feld direkt
   darueber liegt, sonst laegen zwei Linien aufeinander. Die #id-Regeln
   schlagen QPushButton:hover und :disabled weiter unten, deshalb stehen
   hier alle Zustaende. */
QWidget#knopf_spalte {
    background-color: #FFFFFF;
}
/* Die Container der Untermenues, Schieberegler und Checkbox sonst grau wie
   QWidget oben. ".QWidget" trifft nur genau QWidget, nicht die Felder. */
QWidget#knopf_spalte .QWidget,
QWidget#knopf_spalte QSlider,
QWidget#knopf_spalte QCheckBox,
QWidget#seiten_farbwahl {
    background: transparent;
}
QPushButton#seiten_knopf {
    background: #FFFFFF;
    color: #1F2937;
    border-style: solid;
    border-color: #4A90D9;
    border-width: 0px 0px 2px 0px;
    border-radius: 0px;
    padding: 0px;
}
QPushButton#seiten_knopf:hover {
    background: #E3F0FC;
    color: #1F2937;
    border-color: #6AA8E8;
}
QPushButton#seiten_knopf:pressed {
    background: #C9E1F7;
    color: #1F2937;
    border-color: #3A73AD;
}
QPushButton#seiten_knopf:disabled {
    background: #EDEFF2;
    color: #A0A6AE;
    border-color: #C7CDD4;
}
/* 'Patient wechseln' ohne Linie oben und unten, siehe SeitenKnopf.ohne_linie */
QPushButton#seiten_knopf[ohne_linie="true"] {
    border-width: 0px;
}
/* Der Name des Patienten ist nur eine Anzeige: kein Rahmen, kein
   Hintergrund, auch nicht beim Ueberfahren */
QPushButton#patient_feld {
    background: transparent;
    color: #1F2937;
    border: none;
    border-radius: 0px;
    padding: 0px;
    font-weight: 600;
}
QPushButton#patient_feld:disabled {
    color: #A0A6AE;
}
/* Beschriftung der Schieberegler in den Untermenues. Ohne eigene Regel
   kaemen die 25px aus QLabel unten und die Leiste wuerde breiter. */
QLabel#seiten_text {
    font-size: 14px;
    background: transparent;
}

QPushButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                 stop:0 #FFFFFF, stop:1 #EDF2F8);
    color: #1F2937;
    border: 2px solid #4A90D9;
    border-radius: 10px;
    padding: 8px;
    font-weight: 500;
}

/* ---------- Verwaltungsleiste unten ----------
   Eigene weisse Leiste ueber die ganze Fensterbreite, ohne runde Ecken.
   Den blauen Strich darueber mit dem Pfeil-Knopf malt leisten_kante.py,
   der Knopf schaltet zwischen klein und offen. Die Untersuchungen trennt
   je ein grauer Strich mit Abstand zu beiden Seiten, darunter steht
   jeweils ein Baum aus Piktogrammen. Die Piktogramme haben dieselbe Farbe
   wie QPushButton, beim Hover nur ganz hell blau, damit das Icon
   erkennbar bleibt. */
QFrame#zeitleiste,
QScrollArea#zeitleiste_scroll,
QWidget#zeitleiste_inhalt,
QFrame#zeitleiste_patient {
    background: #FFFFFF;
    border: none;
}
QWidget#zeitleiste_baum {
    background: transparent;
}
QFrame#zeitleiste_trenner {
    background: #B8C2CE;
    border: none;
}
QFrame#zeitleiste_gruppe,
QFrame#zeitleiste_gruppe QLabel {
    background: transparent;
    border: none;
}
QLabel#zeitleiste_kopf {
    font-weight: 600;
    color: #1F2937;
}
QLabel#zeitleiste_leer {
    color: #6B7280;
}
QToolButton#leiste_pikto {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFFFF, stop:1 #EDF2F8);
    border: 2px solid #4A90D9;
    border-radius: 0px;
    padding: 2px 6px;
    color: #1F2937;
}
QToolButton#leiste_pikto:hover {
    background: #E3F0FC;
    border-color: #6AA8E8;
}
QToolButton#leiste_pikto:pressed {
    background: #C9E1F7;
    border-color: #3A73AD;
}
/* Der Scan, der im aktiven Viewer zu sehen ist */
QToolButton#leiste_pikto[geladen="true"] {
    background: #D6E9FB;
    border: 3px solid #1F5FA8;
}

QPushButton#overlay_button {
    border-radius: 0px;
}

/* D1 bis D5 beim Benennen eines isolierten Fingers und vor den Heatmaps.
   Der gewaehlte Finger bleibt blau gedrueckt. */
QPushButton#digitus_knopf {
    font-size: 13px;
    padding: 4px;
}
QPushButton#digitus_knopf:checked {
    background: #4A90D9;
    color: #FFFFFF;
    border-color: #1F5FA8;
}
QLabel#heatmap_hinweis {
    font-size: 13px;
    color: #6B7280;
}


/* Knoepfe im Loesch-Dialog: rot fuer die beiden Wege, die Daten entfernen,
   gruen fuer den Rueckzieher. Hover und Pressed muessen hier mitstehen -
   ein #id-Selektor schlaegt QPushButton:hover, sonst waere der Effekt weg.
   Verlauf und Radius kommen weiter vom allgemeinen QPushButton oben. */
QLabel#loesch_frage {
    font-size: 16px;
    font-weight: 600;
}
QLabel#loesch_erklaerung {
    font-size: 13px;
    color: #4B5563;
}

QPushButton#loeschen_knopf {
    border-color: #C0392B;
}
QPushButton#loeschen_knopf:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #E6A29B, stop:1 #D98880);
    color: #FFFFFF;
}
QPushButton#loeschen_knopf:pressed {
    background-color: #C0392B;
    color: #FFFFFF;
    border-color: #922B21;
}

QPushButton#abbrechen_knopf {
    border-color: #27AE60;
}
QPushButton#abbrechen_knopf:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #9BD7B2, stop:1 #7FC79C);
    color: #FFFFFF;
}
QPushButton#abbrechen_knopf:pressed {
    background-color: #27AE60;
    color: #FFFFFF;
    border-color: #1E8449;
}

QPushButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                 stop:0 #9CBFE2, stop:1 #7FA5C9);
    color: #FFFFFF;
}

QPushButton:pressed {
    background-color: #4A90D9;
    color: #FFFFFF;
    border-color: #3A73AD;
}

/* Rand um jeden Viewer. Immer da, aber durchsichtig, sonst springt das
   Raster jedes Mal, wenn ein anderer Viewer gewaehlt wird. */
QFrame#viewer_kachel {
    border: 3px solid transparent;
    border-radius: 8px;
}
QFrame#viewer_kachel[aktiv="true"] {
    border-color: #4A90D9;
}

/* Anleitung, Terminalausgabe und Einstellungen oben rechts */
QToolButton#kopf_knopf,
QToolButton#kopf_knopf_terminal {
    border: none;
    background: transparent;
    color: #555555;
    font-size: 28px;   /* fuer das Fragezeichen, das Zahnrad ist ein SVG (kopf_knopf.py) */
}
/* ">_" sind zwei Zeichen, in 28px passen sie nicht in die Knopfbreite */
QToolButton#kopf_knopf_terminal {
    font-size: 18px;
    font-weight: bold;
}
QToolButton#kopf_knopf:hover,
QToolButton#kopf_knopf_terminal:hover {
    color: #333333;
}


QTreeWidget {
    border: none;
    background: transparent;
    outline: 0;
}
QTreeWidget::item {
    height: 28px;
    padding-left: 4px;
}
QTreeWidget::item:hover {
    background: #EAF1F7;
}
QTreeWidget::item:selected {
    background: #D6E4F0;
    color: black;
}

QCheckBox#anteil_checkbox {
    font-size: 12px;
    color: #1F2937;
    spacing: 6px;
    padding: 8px 10px;
}
QCheckBox#anteil_checkbox:disabled {
    color: #A0A6AE;
}

QPushButton:disabled {
    background-color: #EDEFF2;
    color: #A0A6AE;
    border-color: #C7CDD4;
}

QLabel {
    color: #1F2937;
    font-size: 25px;
}

/* ---------- Title Screen ----------
   Alles, was auf dem Netz-Hintergrund liegt, muss durchsichtig sein -
   die allgemeine QWidget-Regel oben wuerde es sonst grau uebermalen. */
QStackedWidget#titel_stapel,
QWidget#titel_seite,
QWidget#titel_inhalt,
QWidget#titel_inhalt QLabel {
    background: transparent;
}
QLabel#titel_schrift {
    font-size: 40px;
    font-weight: 600;
    color: #1F2937;
}
QLabel#titel_root {
    font-size: 12px;
    color: #6B7280;
}
QPushButton#titel_knopf {
    font-size: 16px;
    padding: 0px;
}

QFrame#howto_karte {
    background: rgba(255, 255, 255, 0.88);
    border: 1px solid #D8DEE6;
    border-radius: 16px;
}
QFrame#howto_karte QLabel,
QTextBrowser#howto_inhalt {
    background: transparent;
    border: none;
}
QTextBrowser#howto_inhalt {
    font-size: 15px;
    color: #1F2937;
}
QLabel#howto_titel {
    font-size: 32px;
    font-weight: 600;
}

/* ---------- Patientenauswahl ----------
   Eine breite Spalte in der Mitte, von oben bis unten, ohne runde Ecken.
   Alles darin muss durchsichtig sein, sonst malt die QWidget-Regel oben
   es grau. */
QFrame#patienten_spalte {
    background: rgba(255, 255, 255, 0.92);
    border: none;
    border-left: 1px solid #D8DEE6;
    border-right: 1px solid #D8DEE6;
}
QFrame#patienten_spalte QLabel {
    background: transparent;
    border: none;
}
QScrollArea#patienten_bereich,
QScrollArea#patienten_bereich > QWidget,
QWidget#patienten_raster {
    background: transparent;
}
QLineEdit#patienten_suche {
    background: #FFFFFF;
    border: 1px solid #C7CDD4;
    border-radius: 8px;
    padding: 6px 10px;
    font-size: 16px;
}
QLineEdit#patienten_suche:focus {
    border-color: #4A90D9;
}
QLabel#patienten_hinweis {
    font-size: 15px;
    color: #6B7280;
}
QToolButton#patient_kachel {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #FFFFFF, stop:1 #EDF2F8);
    border: 2px solid #4A90D9;
    border-radius: 12px;
    padding: 10px;
    color: #1F2937;
}
QToolButton#patient_kachel:hover {
    background: #E3F0FC;
    border-color: #6AA8E8;
}
QToolButton#patient_kachel:pressed {
    background: #C9E1F7;
    border-color: #3A73AD;
}

/* Die Logansicht liegt in derselben Karte wie die Anleitung, soll aber als
   Textfeld erkennbar sein - deshalb hier ein eigener Rahmen und Hintergrund */
QPlainTextEdit#terminal_inhalt {
    background: #FFFFFF;
    border: 1px solid #D8DEE6;
    border-radius: 8px;
    padding: 8px;
    color: #1F2937;
    selection-background-color: #4A90D9;
    selection-color: #FFFFFF;
}

 QScrollBar:vertical {
    background: transparent;
    width: 14px;
    margin: 0px;
}
QScrollBar::handle:vertical {
    background: #4A90D9;
    border-radius: 2px;
    min-height: 20px;
    margin: 0px 4.5px 0px 4.5px;
}
QScrollBar::handle:vertical:hover {
    background: #3A73AD;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
 
QScrollBar:horizontal {
    background: transparent;
    height: 14px;
    margin: 0px;
}
QScrollBar::handle:horizontal {
    background: #4A90D9;
    border-radius: 2px;
    min-width: 20px;
    margin: 4.5px 0px 4.5px 0px;
}
QScrollBar::handle:horizontal:hover {
    background: #3A73AD;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0px;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}
"""


def knopf_groessen_qss(prozent):
    # Schriftgroessen passend zu den eingestellten Knopfgroessen. Kommt hinter
    # QSS, bei gleichem Selektor gewinnt die spaetere Regel.
    def px(basis, gruppe):
        return max(6, round(basis * prozent[gruppe] / 100))
    return f"""
QPushButton#seiten_knopf {{ font-size: {px(k.SEITEN_KNOPF_SCHRIFT, "links")}px; }}
QCheckBox#anteil_checkbox {{ font-size: {px(k.ANTEIL_SCHRIFT, "links")}px; }}
QPushButton#patient_feld {{ font-size: {px(k.PATIENT_NAME_SCHRIFT, "links")}px; }}
QLabel#seiten_text {{ font-size: {px(k.SEITEN_KNOPF_SCHRIFT, "links")}px; }}
QToolButton#patient_kachel {{ font-size: {px(k.KACHEL_SCHRIFT, "nav")}px; }}
QLabel#zeitleiste_kopf {{ font-size: {px(k.LEISTE_KOPF_SCHRIFT, "nav")}px; }}
QLabel#zeitleiste_leer {{ font-size: {px(k.LEISTE_KOPF_SCHRIFT, "nav")}px; }}
QToolButton#leiste_pikto {{ font-size: {px(k.LEISTE_SCHRIFT, "pikto")}px; }}
"""
