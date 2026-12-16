from pathlib import Path


# ---------- Pfade ----------

ICON_ORDNER = Path(__file__).parent / "icons"
LOGO_PFAD = ICON_ORDNER / "logo.png"

# Tutorials fuer die How-To-Seite: Markdown, Bilder liegen im selben Ordner
HOWTO_ORDNER = Path(__file__).parent / "howto"
HOWTO_DATEI = HOWTO_ORDNER / "anleitung.md"

# Latin Modern Roman liegt im Repo und wird beim Start geladen. So sieht die
# Software auf jedem Rechner gleich aus, auch wo die Schrift nicht installiert
# ist. Lizenz: GUST Font License, liegt im selben Ordner.
SCHRIFT_ORDNER = Path(__file__).parent.parent / "fonts"
SCHRIFT_DATEIEN = ["lmroman10-regular.otf", "lmroman10-bold.otf",
                   "lmroman10-italic.otf", "lmroman10-bolditalic.otf"]
SCHRIFT_FAMILIE = "Latin Modern Roman"


# ---------- Anleitung drucken ----------

# Eigenes URL-Schema fuer den Druck-Link in anleitung.md. Damit laesst er
# sich von echten Web-Links unterscheiden, die ins Browserfenster gehoeren.
# Schreibweise in der .md:  [Anleitung drucken](drucken:anleitung)
DRUCK_SCHEMA = "drucken"

DRUCK_FENSTER_TITEL = "Anleitung drucken"
DRUCK_DOKUMENTNAME = "Fingerscan-Viewer - Anleitung"

# Muss explizit gesetzt werden, sonst erbt der Text die System-Palette.
# Bei einem dunklen Desktop-Theme kaeme die Anleitung sonst weiss auf
# weiss aus dem Drucker.
DRUCK_TEXTFARBE = "#000000"

# Die Anleitung als eigenes Fenster, aufrufbar ueber das Fragezeichen oben
# rechts in der laufenden Software
ANLEITUNG_FENSTER_TITEL = "Anleitung"
ANLEITUNG_FENSTER_GROESSE = (1000, 800)

# Fragezeichen-Knopf oben rechts neben dem Zahnrad. Bewusst klein, er soll
# auffindbar sein, ohne den Hauptknoepfen die Aufmerksamkeit zu nehmen.
HILFE_KNOPF_TEXT = "?"
HILFE_KNOPF_HILFE = "Anleitung öffnen"


# ---------- Terminalausgabe ----------

# Alles, was die Software nach stdout und stderr schreibt, wird mitgeschnitten
# und ist ueber den ">_"-Knopf oben rechts nachzulesen. Ringpuffer, weil bei
# einem langen Arbeitstag mit vielen Scans sonst beliebig viele Zeilen
# zusammenkommen. 20000 Zeilen sind grob 2 MB, das faellt neben einem Scan
# von 1,2 GB nicht auf.
TERMINAL_MAX_ZEILEN = 20000

TERMINAL_FENSTER_TITEL = "Terminalausgabe"
TERMINAL_FENSTER_GROESSE = (1000, 800)

# Solange die Seite offen ist, wird sie nachgezogen - so kann man beim
# Isolieren oder Vermessen zuschauen, ohne sie neu oeffnen zu muessen
TERMINAL_AKTUALISIERUNG_MS = 500

# Nichtproportional, damit Zahlenkolonnen und Tabellen untereinander stehen
TERMINAL_SCHRIFT = "monospace"
TERMINAL_SCHRIFTGROESSE = 12

# Die Anzeige laeuft im dunklen Theme - weisse Schrift auf dunklem Grund
# waere auf Papier unlesbar bzw. eine Tonerverschwendung. Fuer den Druck
# wird das Dokument deshalb neu aufgebaut und schwarz auf weiss gesetzt.
DRUCK_STYLESHEET = """
    body  { color: #000000; font-size: 10pt; }
    h1,h2 { color: #000000; }
    a     { color: #000000; }
    table { border-collapse: collapse; }
    td,th { border: 1px solid #888888; padding: 3px 6px; }
"""


# ---------- Gespeicherte Einstellungen (QSettings) ----------

EINSTELLUNGEN_FIRMA = "UKR"
EINSTELLUNGEN_APP = "Fingerscan-Viewer"
ROOT_ORDNER_SCHLUESSEL = "root_ordner"
VIEWER_ANZAHL_SCHLUESSEL = "viewer_anzahl"
FORTGESCHRITTEN_SCHLUESSEL = "fortgeschrittener_modus"
# Knopfgroessen in Prozent, je Gruppe ein Wert
KNOPF_GROESSEN_SCHLUESSEL = {
    "links": "knopf_groesse_links",
    "nav": "knopf_groesse_nav",
    "pikto": "knopf_groesse_pikto",
}
KNOPF_GROESSEN_GEKOPPELT_SCHLUESSEL = "knopf_groessen_gekoppelt"   # Schloss im Dialog zu?


# ---------- Mehrere Viewer ----------

VIEWER_ANZAHL_NORMAL_MAX = 9    # ohne Fortgeschrittenen Modus
VIEWER_ANZAHL_MAX = 99          # nur im Fortgeschrittenen Modus
VIEWER_RAND = 4             # Platz um das VTK-Fenster, darin sitzt der blaue Rand


# ---------- Title Screen ----------

GOLDENER_SCHNITT = 0.382    # Logo-Mitte sitzt bei 38,2 % der Hoehe
TITEL_LOGO_GROESSE = 180
# Kleines Fenster gleich beim Start, solange die grossen Pakete laden (main.py)
LADEFENSTER_GROESSE = (360, 260)
LADEFENSTER_LOGO = 110
TITEL_KNOPF_BREITE = 360    # breit und flach
TITEL_KNOPF_HOEHE = 44

# Hintergrund-Netz: feste Verbindungen, die ganz langsam wabern
# Kosten steigen mit der Zahl der Kanten (~ Punkte x Nachbarn). Python schafft
# bei 1000 Punkten / 10 Nachbarn nur ~20 Bilder pro Sekunde - dann ruckelt es
# und die Knoepfe reagieren traege.
NETZ_PUNKTE = 500
NETZ_NACHBARN = 4           # jeder Punkt wird mit so vielen naechsten Nachbarn verbunden
NETZ_AMPLITUDE_PX = 20      # wie weit ein Punkt maximal aus seiner Ruhelage wandert
NETZ_PERIODE_MIN_S = 25     # eine Hin-und-her-Bewegung dauert 25-45 s
NETZ_PERIODE_MAX_S = 45
NETZ_FPS = 20               # reicht: bei ~3 px/s sind das 0,15 px pro Bild, mehr sieht man nicht
NETZ_FARBE = "#4A90D9"
NETZ_HINTERGRUND = "#F5F7FA"


# ---------- Knoepfe ----------

ZAHNRAD_BREITE = 36     # Zahnrad, Fragezeichen und >_ rechts neben dem Hinweistext
ZAHNRAD_ICON = 21       # das SVG, so gross wie frueher das Zeichen bei 28px unter Linux

# Einstellbare Knopfgroessen. Alle Groessen und Schriften unten gelten fuer
# 100 % und werden mit dem eingestellten Wert der Gruppe multipliziert.
KNOPF_GROESSE_MIN = 50
KNOPF_GROESSE_MAX = 200
KNOPF_GROESSE_FORTGESCHRITTEN_MIN = 1       # nur im Fortgeschrittenen Modus
KNOPF_GROESSE_FORTGESCHRITTEN_MAX = 1000
KNOPF_GRUPPEN = [
    ("links", "Knöpfe links"),
    ("nav", "Patientenauswahl und Untersuchungen"),
    ("pikto", "Piktogramme"),
]
SEITEN_KNOPF_SCHRIFT = 14   # Knoepfe links
ANTEIL_SCHRIFT = 12         # Checkbox "Anteil an der Fingerflaeche" links
# Knopfspalte links darf hoechstens so viel der Fensterbreite nehmen, der
# Rest wird gescrollt. So bleibt der Viewer sichtbar.
SEITENSPALTE_MAX_ANTEIL = 0.3


# ---------- Leiste links ----------
# Felder direkt untereinander, links der Name, rechts das Icon. Schmal ist
# jedes Feld so breit wie hoch, dann bleibt nur das Icon. Alles waechst mit
# "Knöpfe links".

SEITEN_FELD_BREITE = 180
SEITEN_FELD_HOEHE = 60
SEITEN_ICON = 30            # Icon mittig im Quadrat rechts im Feld
SEITEN_TEXT_RAND = 10       # links vom Text, halb so viel zwischen Text und Icon
SEITEN_RAHMEN = 2           # Randstaerke der Felder, wie border in theme.py
SEITEN_RAND = 10            # Abstand oben und unten in der Leiste, seitlich gehen die Felder bis zum Rand
SEITEN_GRUPPEN_ABSTAND = 12 # vor der Farbwahl in den Untermenues
SEITEN_PATIENT_ABSTAND = 120  # zwischen 'Patient wechseln' und den Funktionen, wird es eng, schrumpft er bis auf ein Zehntel
SEITENLEISTE_OFFEN_SCHLUESSEL = "seitenleiste_offen"


# ---------- Patient oben links ----------

PATIENT_NAME_SCHRIFT = 16       # Name im obersten Feld der Leiste links


# ---------- Patientenauswahl ----------

KACHEL_BREITE = 200     # alles waechst mit der Gruppe "nav"
KACHEL_HOEHE = 150
KACHEL_ICON = 56
KACHEL_SCHRIFT = 13
KACHEL_POLSTER = 12     # Innenabstand samt Rand, fuer das Kuerzen langer Namen
KACHEL_ABSTAND = 12


# ---------- Zeitleiste unter dem Viewer ----------

LEISTE_KOPF_SCHRIFT = 12    # Ueberschrift je Untersuchung, waechst mit "nav"
LEISTE_PIKTO_BREITE = 84    # Piktogramme mit Typ und Name darunter, wachsen mit "pikto"
LEISTE_PIKTO_HOEHE = 72
LEISTE_PIKTO_ICON = 28
LEISTE_SCHRIFT = 11         # Typ und Name unter dem Piktogramm
LEISTE_NAME_BREITE_MAX = 130  # laengere Namen werden in der Mitte gekuerzt
LEISTE_POLSTER = 6          # Innenabstand einer Untersuchung
LEISTE_ABSTAND = 6          # zwischen den Piktogrammen und ueber der Leiste
LEISTE_EBENEN_ABSTAND = 18  # senkrecht zwischen einem Scan und dem, was daraus entstand
LEISTE_LINIE = 2            # Strichstaerke der Verbindungen im Baum
LEISTE_LINIEN_FARBE = "#B8C2CE"  # wie der Strich zwischen den Untersuchungen
LEISTE_GRUPPEN_ABSTAND = 16 # Luft links und rechts vom Strich zwischen zwei Untersuchungen
LEISTE_TRENNER_BREITE = 2   # der Strich selbst
LEISTE_RAND = 10            # Innenabstand der ganzen Leiste links und rechts
VERWALTUNG_STRICH = 2       # blauer Strich zwischen Viewer und Leiste
LEISTE_KANTE_HOEHE = 18     # Streifen ueber der Leiste mit dem Pfeil-Knopf, der blaue Strich liegt unten
LEISTE_PFEIL_BREITE = 48    # blaue Lasche mit dem Pfeil in der Mitte des Strichs
LEISTE_OFFEN_ANTEIL = 0.38  # so viel der Fensterhoehe nimmt die offene Leiste ein
LEISTE_ANIMATION_MS = 250   # so lange faehrt die Leiste zwischen klein und offen
VIEWER_MIN_HOEHE = 220      # so viel bleibt dem Viewer mindestens, auch bei offener Leiste
LEISTE_OFFEN_SCHLUESSEL = "leiste_offen"


# ---------- Hinweisbereich ueber dem Viewer ----------

# Hoehe des Hinweis-Labels ueber dem 3D-Viewer: mindestens eine Zeile,
# hoechstens HINWEIS_MAX_ZEILEN - darueber hinaus wird gescrollt.
HINWEIS_MAX_ZEILEN = 3
HINWEIS_RAND = 8


# ---------- Ordnerstruktur, Scans und Untersuchungen ----------

# Typ -> (Ordner im Patienten, Endung am Ordnernamen). Ein bearbeiteter Scan
# heisst wie der Scan, aus dem er entstand, plus Endung, z.B. aus
# 'U2_6W_postOP' wird 'U2_6W_postOP_isoliert'. Gibt es den schon, kommt
# _2, _3, ... dazu.
SCAN_TYPEN = {
    "original":  ("originale_scans", ""),
    "isoliert":  ("isolierte_scans", "_isoliert"),
    "markiert":  ("markierte_scans", "_marked"),
    "vermessen": ("vermessene_scans", "_vermessen"),
}
TYP_ORDNER = [ordner for ordner, _ in SCAN_TYPEN.values()]
SCAN_TYP_NAME = {"original": "Original", "isoliert": "Isoliert", "markiert": "Markiert", "vermessen": "Vermessen"}
BILD_ENDUNGEN = (".png", ".jpg", ".jpeg")

ICON_ZU_TYP = {
    "original": "hand.svg",
    "isoliert": "finger.svg",
    "markiert": "stift.svg",
    "vermessen": "vermessen.svg",
}
# Vermessene Scans: Strecken bekommen das Massband, Flaechen das Viereck mit
# Anfassern. Ohne bekannte Messart bleibt das Lineal von oben.
ICON_ZU_MESSART = {"strecken": "Strecke.svg", "flaechen": "flache.svg", "volumen": "volumen.svg"}

# Name, Herkunft und Digitus eines bearbeiteten Scans. Liegt in dessen Ordner,
# alte Scans ohne die Datei werden ueber ihren Ordnernamen eingeordnet.
SCAN_DATEI = "scan.json"

# Digitus 1 bis 5, angegeben beim Isolieren. Alles, was aus dem isolierten
# Finger entsteht, erbt ihn.
DIGITUS_NAMEN = {1: "Daumen", 2: "Zeigefinger", 3: "Mittelfinger", 4: "Ringfinger", 5: "Kleiner Finger"}
DIGITUS_KNOPF_BREITE = 104
SCAN_NAME_DIALOG_BREITE = 600
DIGITUS_KNOPF_HOEHE = 56
SCAN_NAME_MAX = 60             # Zeichen, laenger wird der Name in der Leiste ohnehin gekuerzt
HEATMAP_DIALOG_BREITE = 560
HEATMAP_DIALOG_HOEHE = 480

# Angaben zu einer Untersuchung (Nummer, Zeit nach OP) liegen als kleine
# JSON-Datei im Original-Scan-Ordner - so wandern sie mit, wenn der Ordner
# verschoben wird.
UNTERSUCHUNG_DATEI = "untersuchung.json"

ZEIT_EINHEITEN = {             # gespeichert  -> (Einzahl, Mehrzahl, Kuerzel fuer Ordnernamen)
    "Tage":   ("Tag",   "Tage",   "T"),
    "Wochen": ("Woche", "Wochen", "W"),
    "Monate": ("Monat", "Monate", "M"),
    "Jahre":  ("Jahr",  "Jahre",  "J"),
}

# gespeichert -> (Anzeige im Dialog, Anzeige auf dem Knopf, Endung im Ordnernamen).
# Im Ordnernamen ohne Umlaut, damit er auch auf Netzlaufwerken/in ZIPs heil bleibt.
OP_BEZUG = {
    "postOP": ("nach OP", "postOP", "postOP"),
    "praeOP": ("vor OP",  "präOP",  "praeOP"),
}


# ---------- Scans schneller laden ----------

# Nach dem ersten Oeffnen liegt die fertig aufbereitete Geometrie eines Scans
# zusaetzlich als komprimierte Rohdaten in seinem Ordner. Eine OBJ ist reiner
# Text, an einem grossen Scan dauert das Lesen ~4 s, die Rohdaten ~0,3 s.
# Aendert sich OBJ oder MTL, wird die Datei neu angelegt. Wird am Laden
# etwas geaendert, die Version hochzaehlen, dann gelten alle alten nicht mehr.
ZWISCHENSPEICHER_DATEI = ".fingerscan_zwischenspeicher.npz"
ZWISCHENSPEICHER_VERSION = 1

# Die Texturen der Scanner haben 8192 x 8192 Pixel. Der Viewer bekommt
# hoechstens diese Kantenlaenge, das spart beim Laden und auf der
# Grafikkarte drei Viertel. Speichern, Farberkennung, Pipette und
# Stift-Erkennung nehmen weiter die volle Aufloesung aus der Bilddatei.
ANZEIGE_TEXTUR_MAX = 4096

# Geladene Scans bleiben im Arbeitsspeicher, beim Oeffnen eines Patienten
# werden seine Scans im Hintergrund vorgeladen. Hoechstens so viel, ein
# grosser Hand-Scan braucht etwa 150 MB.
SCAN_SPEICHER_MAX_MB = 1500
# Pause zwischen zwei vorgeladenen Scans, damit die Oberflaeche dabei
# fluessig bleibt
VORLADEN_PAUSE_S = 0.2


# ---------- Markierungen und Heatmap ----------

HEATMAPFARBEN = {
    "rot" : (220, 20, 20),
    "orange" : (255, 140, 0),
    "gelb" : (240, 220, 0),
    "grün" : (30, 180, 30),
    "blau" : (20, 20, 200)
}

LANDMARK_NAMEN = {
    "1" : "linke_rille",
    "2" : "fingerspitze",
    "3" : "rechte_rille"
}
LANDMARK_FARBE = (30, 30, 220) #blau
LANDMARK_RADIUS = 2

FARB_REIHENFOLGE = ["rot", "orange", "gelb", "grün", "blau"]
FARB_PRIORITAET = {HEATMAPFARBEN[name]: index for index, name in enumerate(FARB_REIHENFOLGE)}

# 3D-Genesungsverlauf: Statt den Nagel anzuklicken, dreht man jeden Finger
# so, dass der Nagel im orangen Oval liegt. Die Kamera kreist dabei nur um
# die Fingerachse und faehrt hoch und runter, sonst geht nichts.
GENESUNG_OVAL_BREITE_MM = 10.0       # so breit sieht ein Nagel von vorne ungefaehr aus
GENESUNG_OVAL_HOEHE_MM = 13.0        # Laenge entlang des Fingers
GENESUNG_OVAL_FARBE = "#FF8C00"      # das Orange der Heatmap
GENESUNG_OVAL_LINIE = 5              # Strichstaerke in Pixeln
GENESUNG_ANSICHT_HOEHE_MM = 60.0     # so viel Finger ist senkrecht im Bild, fest, damit das Oval immer gleich gross ist
GENESUNG_NAGEL_START_MM = 8.0        # zu Beginn liegt das Oval so weit unter der Fingerspitze
GENESUNG_DREHEN_GRAD_JE_PIXEL = 0.5  # Maus waagerecht ziehen dreht um so viel je Pixel
GENESUNG_TASTE_GRAD = 1.0            # Pfeiltaste links/rechts
GENESUNG_TASTE_MM = 0.5              # Pfeiltaste hoch/runter

# Uebertragen auf den Referenzfinger: Frueher kam nur jeder Eckpunkt einer
# Markierung auf den naechsten Punkt der Referenz. Beide Netze haben Kanten
# um 0,8 mm und liegen etwas versetzt, da blieben rund 30 % der Punkte unter
# der Flaeche leer (Loecher, Rot im Showcase in 10 Stuecken). Jetzt wird die
# ganze Flaeche dicht abgetastet, feiner als die Kanten der Scans.
GENESUNG_ABTASTEN_MM = 0.3           # alle so viel mm ein Punkt auf der Markierung
# Was danach noch leer und ganz von einer Farbe umschlossen ist, wird
# zugefuellt. Echte, gezeichnete Loecher sind deutlich groesser und bleiben.
GENESUNG_LOCH_MAX_MM2 = 5.0          # mm^2


# ---------- Vermessung speichern ----------

# Farbe der vermessenen Flaechen im gespeicherten Scan
MESSUNG_FARBE = (220, 20, 20)      # rot
ZAHL_FARBE = (255, 255, 255)       # weiss

# Die Flaechen werden nicht mehr abgehoben ueber die Hand gelegt, die
# Dreiecke der Hand selbst werden eingefaerbt (ganze Dreiecke, wegen der
# UV-Naehte). Beim Speichern bekommt jeder Punkt eines Scan-Teils den
# Auswahl-Wert des Handpunkts an derselben Stelle. Weiter weg als das gilt
# als "kein Gegenstueck", der Punkt bleibt dann aussen.
AUSWAHL_TREFFER_MM = 1e-3          # mm

# Flaecheninhalt und Umfang einer gezeichneten Flaeche werden auf einem
# feineren Stueck Haut um die Linie gerechnet (draw_area_on_scan.mess_flaeche):
# so weit ueber die Linie hinaus, so oft verfeinert (jedes Mal jedes Dreieck
# in 4), die Linie in diesem Abstand abgetastet
FLAECHE_MESS_RAND_MM = 3.0
FLAECHE_MESS_VERFEINERN = 2
FLAECHE_MESS_LINIE_MM = 0.25
# Punkte so weit von der Linie zeigen, welche Seite innen ist
FLAECHE_MESS_SEITE_MM = 1.0

# So weit steht die Nummer einer Messung ueber der Haut. Frueher an den
# Abstand der abgehobenen Flaeche gekoppelt (1 mm + 0,3 mm), der Wert ist
# geblieben, damit die Nummern stehen wie bisher.
ZAHL_VERSATZ = 1.3                 # mm
ZIFFER_TIEFE = 0.4                 # mm Extrusion

# Ob die Nummer wirklich aussen steht, wird mit Strahlen geprueft (siehe
# _normale_nach_aussen): je Seite ein Strahl entlang der Normalen und so
# viele im Kegel drumherum. Gestartet wird knapp neben der Haut.
ZAHL_STRAHLEN_IM_KEGEL = 8
ZAHL_STRAHL_KEGEL_GRAD = 35.0
ZAHL_STRAHL_START_MM = 0.1

# Strecken: im gespeicherten Scan ein duenner roter Schlauch entlang des
# Pfads. Um den Radius angehoben liegt er auf der Haut auf, statt zur Haelfte
# darin zu stecken. Die Nummer steht neben der Linie.
# Volumen: was als Volumen zaehlt, durchsichtig rot, die Schnittebene
# durchsichtig gelb darin. Eigenes Rot, nicht das der Flaechen.
VOLUMEN_FARBE = (225, 35, 45)
VOLUMEN_DECKKRAFT = 0.45
EBENE_FARBE = (255, 215, 0)
EBENE_DECKKRAFT = 0.35
# Regler im Untermenue von "Gesamtes Volumen" und "ueber der markierten
# Flaeche": Ebene und Wert ziehen sofort mit, Rot und Resthand erst so lange
# nachdem der Regler stillsteht (neu einfaerben dauert bei einem Scan rund
# 0,15 s). An beiden Enden so viel Luft, damit die Ebene in der Hand bleibt.
VOLUMEN_REGLER_NACHLAUF_MS = 150
VOLUMEN_REGLER_LUFT_MM = 0.5
# Loecher im Scan bis zu diesem Umfang werden fuers Volumen mit einem flachen
# Faecher geschlossen (30 mm sind knapp 10 mm Durchmesser). Auf einem Finger
# mit 9 mm Radius fehlt unter so einem Faecher grob 0,06 ml. Groessere
# Loecher geben einen Fehler statt eines geschaetzten Werts.
VOLUMEN_LOCH_MAX_UMFANG_MM = 30.0
# Nur so kleine Materialbilder koennen durchsichtig sein (unsere einfarbigen, 64 px)
DECKKRAFT_BILD_MAX = 64

STRECKE_SCHLAUCH_RADIUS = 0.4      # mm
STRECKE_SCHLAUCH_VERSATZ = 0.4     # mm
STRECKE_ZIFFER_HOEHE = 3.0         # mm
# Im Viewer beim Messen: offene Strecke orange, abgeschlossen rot wie die Flaechen
STRECKE_FARBE_OFFEN = "#F28C28"
STRECKE_FARBE_FERTIG = "red"
STRECKE_PUNKT_RADIUS = 0.6         # mm, Kugel je gesetztem Punkt
# Liegt ein Klick so nah am vorigen, ist es derselbe Punkt (Doppelklick)
STRECKE_GLEICHER_PUNKT_MM = 0.01

# Der Pfad zwischen zwei Punkten wird wie ein Faden ueber die Haut gespannt
# (siehe messungen.spanne_pfad), grob nach fein mit diesen Punktabstaenden,
# je so viele Schritte. Gelegt wird nur auf die Dreiecke um den Dijkstra-Pfad,
# so viele Ringe ueber die Kanten des Netzes (etwa 2 mm bei einem Scan).
# Die groben Stufen ziehen lange Abschnitte straff, die feinen glaetten
STRECKE_SPANNEN_ABSTAENDE = (4.0, 2.0, 1.0, 0.5, 0.25)   # mm
STRECKE_SPANNEN_SCHRITTE = 150
STRECKE_SPANNEN_RINGE = 4

# Fuer die Pruefung, ob die starre Ziffer in einer Hautfalte versinkt
ZIFFER_UMKREIS_FAKTOR = 0.8        # halbe Diagonale, bezogen auf die Hoehe
ZIFFER_LUFT = 0.1                  # mm Sicherheitsabstand
ZIFFER_MIN_HOEHE = 1.0             # mm, kleiner wird die Ziffer nie

# Checkbox beim Flaechen-Vermessen: Anteil der markierten Flaeche an der
# Fingeroberflaeche ab der Zwischenfingerfalte
ANTEIL_CHECKBOX_TEXT = "Anteil an der\nFingerfläche berechnen"
ANTEIL_CHECKBOX_HILFE = ("Berechnet beim Speichern, wie viel Prozent der Fingerfläche "
                         "ab der Zwischenfingerfalte markiert wurde, und schreibt es in "
                         "die Excel-Liste.")
ANTEIL_CHECKBOX_GESPERRT = ("Nur bei einem isolierten Finger möglich. Bei einem ganzen "
                            "Hand-Scan gibt es leider keine Zwischenfingerfalte als Bezug.")


# ---------- Finger isolieren: PCA-Nachbarschaft ----------

# Die Fingerachse entsteht aus einer PCA ueber die Punkte rund um die
# angeklickte Fingerkuppe. Frueher waren das die k naechsten Punkte im
# euklidischen Sinn, die Iddee griff regelmaessig auf den Nachbarfinger ueber,
# der in einem TEst nur etwa 26 mm Luftlinie entfernt ist. Gemessen an einem echten Scan
# stammten bei k=3000 rund 29 % der Punkte vom falschen Finger, und die
# Achse lag 64 Grad daneben.
#
# Jetzt wird geodätisch gemessen, also entlang der Oberflaeche. Von einer
# Fingerkuppe zur anderen sind das 135 mm, weil der Weg einmal runter zur
# Zwischenfingerfalte und wieder hoch muss. Damit ist der Nachbarfinger
# ausser Reichweite, ohne dass man irgendetwas segmentieren muesste.
#
# 40 mm ist an echten Scans eingemessen:
#   20 mm -> Achse entartet (nur die Kuppe, Eigenwerte fast gleich, 66 Grad Fehler)
#   30 mm -> 16 Grad Fehler
#   40 mm -> 7.6 Grad Fehler, Eigenwert-Verhaeltnis 3.5   <- hier
#   50 mm -> 1.4 Grad Fehler
#   60 mm -> driftet wieder, weil der Knoechel dazukommt
# Nach oben ist bis ~100 mm Luft, bevor ueberhaupt der erste Punkt des
# Nachbarfingers erreicht wird.
PCA_RADIUS = 40.0                  # mm, entlang der Oberflaeche
# Kugeln an den angeklickten Fingerspitzen beim Finger isolieren. Radius als
# Anteil der Scan-Diagonale, so passt die Groesse bei Hand und Einzelfinger.
ISOLIEREN_KUGEL_ANTEIL = 0.01
ISOLIEREN_KUGEL_FARBEN = ["red", "blue"]   # 1. verletzter Finger, 2. Nachbarfinger
ISOLIEREN_KUGEL_UEBERZAEHLIG = "gray"      # weitere Klicks zaehlen nicht
# Die beiden Fingerspitzen muessen weiter auseinander liegen, sonst ist die
# Richtung zwischen ihnen nicht bestimmbar (Doppelklick auf dieselbe Stelle)
ISOLIEREN_MIN_ABSTAND_MM = 5.0
# Schnittwerte, wenn fuer den Patienten noch nichts gespeichert ist. Gilt
# fuer die Automatik und als Startstellung der Regler bei "Selbst justieren".
ISOLIEREN_STANDARD_WERTE = {
    # mm ueber der Zwischenfingerfalte entlang der Fingerachse. Erst oberhalb
    # der Falte haengt der Nachbarfinger nicht mehr am verletzten dran.
    "schnitt_abstand": 1.0,
    "pca_radius": PCA_RADIUS,
}
# Liegt der Abstand darunter (z.B. weil eine Markierung unter die Falte
# ragt), trennt die Ebene trotzdem hier, in mm ueber der Falte. Darunter kommt
# bis zum eingestellten Abstand nur dazu, was in einem Zylinder um die
# Fingerachse liegt. Direkt auf der Falte waere zu knapp, das ist der
# Sattelpunkt, an dem sich beide Finger beruehren.
ISOLIEREN_ZYLINDER_OBEN = 1.0
# Zylinderradius = dickste Stelle des Fingers + dieser Zuschlag in mm
ISOLIEREN_ZYLINDER_ZUSCHLAG = 2.0
# Beim Messen der dicksten Stelle zaehlen die untersten mm ueber der
# Trennebene nicht, dort laeuft die Schwimmhaut Richtung Nachbar aus
ISOLIEREN_ZYLINDER_MESS_AB = 5.0
# Grenzen des Abstand-Reglers in mm
ISOLIEREN_ABSTAND_MIN = -25
ISOLIEREN_ABSTAND_MAX = 25
# Vorschau der Schnittebene bei "Selbst justieren", Kantenlaenge als Anteil
# der Scan-Diagonale wie bei den Kugeln
ISOLIEREN_EBENE_ANTEIL = 0.3
# Hinweis beim Anklicken der Fingerspitzen, je nachdem wie viele schon gesetzt sind
ISOLIEREN_HINWEISE = {
    0: "Bitte die Fingerspitze des verletzten Fingers rechtsklicken.",
    1: "Bitte jetzt die Fingerspitze des benachbarten Fingers rechtsklicken.",
    2: "Beide Fingerspitzen markiert. Bitte auf 'Fertig markiert' klicken.",
}
ISOLIEREN_HINWEIS_ZU_VIELE = ("Es zählen nur die ersten zwei Markierungen.\nDie grauen bitte mit "
                              "'Letzte Markierung zurücknehmen' entfernen, dann auf 'Fertig markiert' klicken.")
ISOLIEREN_HINWEIS_ENTFERNT = "Markierung entfernt. "   # kommt vor den Hinweis
ISOLIEREN_ZU_NAH_HINWEIS = ("Der zweite Punkt lag nur {abstand:.1f} mm neben dem ersten (mindestens "
                            "{minimum:.0f} mm) und wurde nicht gesetzt.\n"
                            "Bitte jetzt die Fingerspitze des benachbarten Fingers rechtsklicken.")
ISOLIEREN_LADEN_HINWEIS = "Scan wird für das Isolieren vorbereitet, bitte warten ..."
ISOLIEREN_ACHSE_HINWEIS = "Fingerachse wird berechnet, bitte warten ..."
ISOLIEREN_EBENE_HINWEIS = ("Schnittebene einstellen: alles über der Ebene, das mit dem verletzten Finger "
                           "verbunden ist, bleibt übrig.")
ISOLIEREN_RECHNEN_HINWEIS = "Finger wird ausgeschnitten und gespeichert, bitte warten ..."
ISOLIEREN_FERTIG_HINWEIS = "Finger isoliert und gespeichert: {name}"

# Ladeanzeige ueber dem Viewer, solange im Hintergrund gerechnet wird
LADEKREIS_FARBE = "#4A90D9"
LADEKREIS_GRAD_PRO_BILD = 6       # bei 16 ms je Bild eine Umdrehung pro Sekunde
LADE_HINTERGRUND = "#F5F7FA"      # wie der Viewer-Hintergrund
LADE_VIEWER_DECKKRAFT = 0.5       # Viewer-Standbild hinter dem Kreis

# Scan-Artefakte: einzelne Dreiecke ueberbruecken bis zu 65 mm und wuerden
# den kuerzesten Weg quer durch die Hand springen lassen. 5 mm trennt die
# sauber ab, ohne die Hand zu zerreissen (groesste zusammenhaengende
# Komponente bleibt bei 74973 von 74992 Punkten).
MAX_KANTENLAENGE = 5.0             # mm

# Sitzt der geklickte Punkt auf einem duennen Auswuchs, der in einer
# geschlossenen Blase endet (~1 % der Vertices), liefert der Radius nur
# eine Handvoll Punkte. Dann wird der Radius schrittweise aufgezogen.
MIN_PCA_PUNKTE = 300
RADIUS_MAX_FAKTOR = 4              # bis zum Vierfachen von PCA_RADIUS

# Grenzen des Reglers im Zwischenschritt
PCA_RADIUS_MIN = 15.0              # mm
PCA_RADIUS_MAX = 80.0              # mm


# ---------- Automatische Markierungserkennung ----------

# Die Stiftlinie wird in der Textur gesucht, das Ergebnis aber pro VERTEX
# gebraucht. Beides passt nicht zusammen: an einem echten Scan gemessen ist
# die Linie ~25 Texel breit, benachbarte Vertices liegen aber median 14
# Texel auseinander. Wer pro Vertex genau EIN Texel liest, trifft die Linie
# nur zufaellig - gemessen 1018 von 98600 Vertices, waehrend eine Abtastung
# der Umgebung 2463 findet. Genau das war die Ursache fuer "zu wenig
# erkannt".
#
# Statt die ganze Textur aufzuweiten (8192^2 = 67 Mio. Texel, als RGB rund
# 400 MB) wird pro Vertex ein kleines Raster gelesen und der kleinste
# Farbabstand darin genommen: 25 Nachschlaege pro Vertex statt 67 Mio.
RASTER_GROESSE = 5                 # 5x5 Texel pro Vertex

# Wie weit das Raster gespreizt wird, als Anteil des gemessenen medianen
# Vertexabstands in Texeln. 0.5 heisst: bis zur Mitte zum Nachbarvertex -
# zusammen decken die Vertices die Flaeche damit lueckenlos ab, ohne dass
# sich benachbarte Raster nennenswert ueberlappen.
RASTER_SPREIZUNG = 0.5

# Ein fester Toleranzwert traegt nicht ueber verschiedene Scans: mit der
# korrekten Texturfarbe und Toleranz 100 gelten 8,3 % der Textur als
# Markierung (vor allem beschattete Haut), mit 60 nur 1,4 %. Die Schwelle
# wird deshalb pro Scan bestimmt: typischer Hautabstand minus drei robuste
# Standardabweichungen. Der Faktor 3 ist an echten Scans eingemessen - er
# liefert dort eine Schwelle von ~68 und trifft 3,4 % der Vertices, also
# genau den Bereich, in dem die Stiftlinie endet.
SCHWELLE_MAD_FAKTOR = 3.0

# Die Schwelle muss zu einer plausiblen Markierungsgroesse fuehren -
# sonst greift FALLBACK_TOLERANZ.
MIN_MARKIERUNGS_ANTEIL = 0.0005    # 0,05 % der Vertices
MAX_MARKIERUNGS_ANTEIL = 0.05      # 5 % - darueber ist es keine Markierung mehr


# Greift die Luecken-Suche nicht (z. B. weil die Verteilung keinen klaren
# Sprung hat), wird auf diesen Wert zurueckgefallen.
FALLBACK_TOLERANZ = 60.0

# Die Pipette nimmt nicht stur das getroffene Texel: die Stiftlinie ist
# nur ~25 Texel breit bei ~14 Texel Vertexabstand, ein Vertex trifft den
# Linienkern also selten mittig. Stattdessen wird in dieser Umgebung die
# reinste Auspraegung dessen gesucht, worauf geklickt wurde.
PIPETTE_RADIUS_TEXEL = 10

# Anteil der extremsten Texel, aus denen die Farbe gemittelt wird.
PIPETTE_AUFFAELLIG_PROZENT = 10

# Hebt sich das geklickte Texel weniger als das vom Untergrund ab, war der
# Klick auf gleichmaessiger Flaeche - dann gibt es keine Markierung zu
# treffen und der Untergrund wird zurueckgegeben.
PIPETTE_MIN_ABHEBUNG = 5.0


# ---------- Schwarzer Stift auf heller Haut ----------

# Werte aus GIMP 3.2.4, an echten Scans erprobt: leicht entsaettigen,
# Helligkeit und Kontrast anheben, dann harter Schwellwert. Danach ist nur
# noch die Markierung dunkel.
#
# Die Umsetzung benutzt GIMPs eigene Formeln, deshalb entsprechen diese
# Zahlen genau den Reglern im Dialog:
#   Farben > Saettigung           Skala 0,7
#   Farben > Helligkeit/Kontrast  +9 % / +48 %
#   Farben > Schwellwert          110
STIFT_SAETTIGUNG = 0.7
STIFT_HELLIGKEIT = 0.09
STIFT_KONTRAST = 0.48

# Beschriftung des Knopfes: benennt die Bildbedingungen, nicht Menschen.
# Fuer andere Hautfarben ist ein eigenes Verfahren vorgesehen.
STIFT_KNOPF_TEXT = "Schwarzer Stift,\nhelle Haut"
#Hinweis waehrend die Ladeanzeige bei der Stiftsuche laeuft
STIFT_SUCHEN_HINWEIS = "Markierung wird gesucht ..."
STIFT_KNOPF_HILFE = ("Erkennt eine schwarze Stiftmarkierung auf heller Haut und füllt "
                     "den eingekreisten Bereich. Nur am isolierten Finger. AKTUELL NOCH UNFINISEHED.")

# Das Mesh wird vor dem Schneiden unterteilt, sonst ist es zu grob fuer
# die Linie: die Vertices liegen rund 23 Texel auseinander, die Linie ist
# rund 25 Texel breit. Zwei Stufen bringen den Punktabstand auf knapp
# 6 Texel - fein genug, um die Linie durchgehend zu erfassen, und immer
# noch schnell (gemessen 0,1 s fuer einen Finger).
STIFT_UNTERTEILUNGEN = 2

#Namensanfang der Fingermeshes im Viewer, damit die Stifterkennung sie von
#Text, Kugeln und alten Markierungen unterscheiden kann
SCAN_TEIL_NAME = "scan_teil"

# Wie nah ein Punkt am urspruenglichen Fingerrand liegen muss, um als
# "am Rand" zu gelten
RAND_ABSTAND_TOLERANZ = 0.01       # mm


# ---------- Markierung ueber gerenderte Ansichten ----------

# Der Finger wird von mehreren Seiten gerendert und auf jedes Bild die
# Filterkette angewandt. Gemessen an einem Viewer-Screenshot liegen Haut
# (Median 232 nach der Kette) und Strich (Median 135) weit auseinander,
# und es wird KEINE Haut faelschlich markiert - 0,0 % bei Schwellen von
# 110 bis 140. Auf der rohen Textur liefen dagegen Schatten mit hinein.
ANSICHTEN_RUNDUM = 10           # Kameras rings um die Fingerachse
ANSICHTEN_SCHRAEG = 5              # je Ring von schraeg oben und unten
ANSICHT_SCHRAEG_GRAD = 35.0        # wie weit die schraegen Ringe gekippt sind

# In GIMP an einem Viewer-Screenshot eingemessen. Gilt nur fuer
# gerenderte Bilder - auf der rohen Textur bedeutet dieselbe Zahl etwas
# ganz anderes, dort liegen Haut und Strich viel weiter auseinander.
STIFT_SCHWELLE_ANSICHT = 120.0

# An der Umrisskante wird ein Face streifend getroffen: wenige Pixel
# decken viele Faces, und die Zuordnung wird unzuverlaessig. Solche Faces
# werden verworfen - eine andere Ansicht sieht sie ohnehin frontal.
MIN_BLICKWINKEL_COS = 0.35         # entspricht rund 70 Grad zur Normalen


# Diagnosebilder der Ansichten. Liegt ausserhalb des Repositorys -
# Patientendaten gehoeren dort niemals hin.
ANSICHT_DIAGNOSE_ORDNER = None
# zum debuggen für mich: (Path.home() / "Arbeit" / "UKR" / "Diagnose_Ausgaben_Fingerscan_Viewer" / "Ausgabe_GIMP_Kette")

# Unterbrechungen im Strich: blasse Stellen oder kleine Loecher im Mesh
# zerlegen die Linie. An einem echten Finger gemessen waren es drei
# grosse Stuecke mit Luecken von 1,15 mm und 1,57 mm.
# 3,5 mm deckt die beobachteten Luecken ab (1,15 / 1,57 / 1,90 mm) und
# laesst den Schatten in der Zwischenfingerfalte draussen, der 8,65 mm
# entfernt liegt und NICHT zur Markierung gehoert.
MAX_LUECKE_MM = 1.0

# Grosszuegig: gebrueckt wird immer vom Hauptstrich aus, und die
# Laengengrenze verhindert Ausreisser. An einem echten Finger waren 27
# Bruecken noetig, die meisten davon unter 1 mm.
MAX_LUECKEN = 80


# Breite, in der eine gezogene Bruecke gezeichnet wird - ungefaehr die
# Dicke des Stiftstrichs, damit die Bruecke nicht als Haarriss auffaellt.
STRICH_DICKE_MM = 0.8

# Kleinere Stuecke ziehen keine Bruecken nach sich: einzelne Fehlpixel
# sollen den Strich nicht quer ueber den Finger verlaengern.
MIN_STUECK_PIXEL = 30

# Kleinere Gebiete sind keine eingezeichnete Flaeche, sondern Taschen
# zwischen zwei dicht beieinander liegenden Strichteilen. Ausserdem muss
# eine Markierung mindestens so viele Haut-Faces enthalten, sonst ist sie
# nur ein loser Strichkruemel
MIN_FLAECHE_FACES = 200

# Vorschau mehrerer eingekreister Bereiche: jeder bekommt eine eigene
# Farbe, damit sie auseinanderzuhalten sind. Reihenfolge wie die
# Nummerierung, Bereich 1 ist der groesste.
BEREICH_FARBEN = ["red", "blue", "green", "magenta", "orange", "cyan"]


# ---------- Papierkorb ----------

# Geloeschte Scans landen hier statt im Papierkorb des Systems. Der
# Root-Ordner darf auf einer externen Platte liegen, und ein Verschieben
# ueber Dateisystemgrenzen waere ein Kopieren, das bei 50 MB je Scan dauert.
# Ausserdem bleiben die Patientendaten so im Datenbereich und landen nicht
# auf dem Schreibtisch, wo sie jemand uebersieht.
# Darunter je Loeschvorgang ein Ordner mit Zeitstempel, und darin der Pfad
# ab dem Root-Ordner, damit man einen Scan von Hand zurueckschieben kann.
PAPIERKORB_ORDNER = "_geloeschte_scans"

# Eigener Loesch-Dialog: QMessageBox ordnet die Knoepfe nach dem
# Plattform-Stil an, dort liessen sich die zwei Loesch-Knoepfe nicht vom
# Abbrechen absetzen.
LOESCH_FENSTER_TITEL = "Scan löschen"
LOESCH_FENSTER_BREITE = 520
LOESCH_FENSTER_HOEHE = 400
LOESCH_KNOPF_HOEHE = 42
