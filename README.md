# Fingerscan_and_Detection

Tool zur automatisierten Auswertung von 3D-Handscans im Rahmen eines Forschungsprojekts am Universitätsklinikum Regensburg (UKR). Bei Patienten mit Nervenverletzungen an der Hand wird über mehrere Untersuchungen hinweg gescannt, wie sich der Bereich mit Gefühlsverlust und das Fingerkuppen-Volumen mit der Zeit verändern.

Läuft komplett lokal.

## Funktionen:

### Finger isolieren

Aus dem kompletten Handscan wird der verletzte Finger automatisch herausgeschnitten. Man klickt zwei Punkte an (Fingernagel des verletzten Fingers und dann des Nachbarfingers), der Rest läuft automatisch: Hand ausrichten, geodätischen Pfad zwischen beiden Fingern berechnen (Dijkstra), den tiefsten Punkt davon als Zwischenfingerfalte nehmen und per PCA die Fingerachse bestimmen. Geschnitten wird mit einer Ebene, deren Normale die Fingerachse ist, standardmäßig 1 mm über der Zwischenfingerfalte. Was unter der Ebene liegt, fällt weg, und von dem, was darüber liegt, bleibt nur der Teil, der über die Oberfläche mit dem angeklickten Finger verbunden ist. So fällt auch der Nachbarfinger weg.

Ragt eine Markierung unter die Falte, kann der Abstand auch unter 1 mm gestellt werden. Die trennende Ebene bleibt dann 1 mm über der Falte, darunter wird bis zum eingestellten Abstand nur behalten, was in einem Zylinder um die Fingerachse liegt (Radius = dickste Stelle des Fingers + 2 mm). So kommt der Nachbarfinger nicht über die Handfläche wieder mit.

Zwei Modi stehen zur Wahl:

- **Automatisch** - nutzt gespeicherte Parameter, falls für den Patienten schon mal manuell justiert wurde, sonst Standardwerte
- **Selbst justieren** - zwei Regler (Abstand der Ebene über der Falte, Achsen-Radius für die PCA) mit Live-Vorschau der Schnittebene

Einmal manuell festgelegte Parameter werden pro Patient gespeichert, damit alle Untersuchungen desselben Patienten konsistent geschnitten werden, ansonsten wären die späteren Vergleiche über die Zeit hinweg nicht sauber möglich.

Der isolierte Finger wird am Ende zusätzlich ausgerichtet: Fingerachse exakt auf der Z-Achse, trennende Schnittebene bei Z=0 (eine Verlängerung im Zylinder hängt darunter), Zwischenfingerfalte in Richtung der X-Achse. Sehr wichtig für spätere Funktionen wie das Volumenmessen oder den 3D Genesungsverlauf

### Bereich einzeichnen

Zwei Wege, eine markierte Fläche (z. B. den Bereich ohne Gefühl) auf dem Scan festzuhalten:

- **Manuell** – Freihand direkt auf dem 3D-Modell malen
- **Schwarzer Stift, helle Haut** – der Bereich wird vorher mit schwarzem Stift auf der Haut eingekreist, am isolierten Finger erkennt das Programm den Strich auf dem Scan und füllt den eingekreisten Bereich

### Vermessen

- **Strecken** - geodätischer Abstand entlang der Oberfläche, nicht Luftlinie, über beliebig viele Punkte; mehrere Strecken nacheinander, als eigener Scan (Strecken als roter Schlauch mit Nummer) und als Excel-Liste speicherbar
- **Fläche / Umfang** - der zuletzt eingezeichnete Bereich
- **Volumen**, in drei Varianten:
  - ganzer isolierter Finger
  - ab einer farbig markierten Fläche (z. B. ein Gummiring (kann auch aus einem Gummihandschuh gebastelt werden), der um den Finger gewickelt wird oder eine gemalte Markierung): dafür wird eine Ebene per PCA durch die Markierung gelegt, auch wenn der Ring nicht ganz gerade sitzt
  - ab der Zwischenfingerfalte, braucht gar keine zusätzliche Markierung, weil deren Höhe durch die Ausrichtung beim Isolieren ja schon feststeht

### Genesungsverlauf

Über mehrere Untersuchungen hinweg werden die Markierungen gesammelt, jede Untersuchung in ihrer eigenen Farbe (rot, orange, gelb, grün, blau), und:

- direkt auf den aktuellsten 3D-Scan projiziert, sodass man den Verlauf am Finger selbst sieht. Ausgerichtet wird jeder Finger am Nagel: Man dreht ihn um die Fingerachse und schiebt ihn hoch und runter, bis der Nagel in einem orangen Oval liegt. Jede alte Markierung wird dicht abgetastet (alle 0,3 mm ein Punkt, feiner als die Kanten der Scans), jeder Punkt markiert den nächstgelegenen Punkt des aktuellen Scans. Kleine Restlücken bis 5 mm² werden je Farbe zugefüllt, die Flächen sind also durchgehend. Eingefärbt werden direkt die Dreiecke des Scans, bei Überlappung gewinnt der höhere Farbrang
- im selben Durchgang mit genau dieser Ausrichtung als 2D-Verlauf abgewickelt und als PNG gespeichert – Bogenlänge um den Finger gegen Höhe über der Nagelmitte. Die Flächen sind gefüllt, der höhere Farbrang liegt oben, die Umrisse aller Flächen bleiben sichtbar. Der Schnitt der Abwicklung liegt automatisch in der größten freien Lücke rund um den Finger, die Nagelmitte ist gestrichelt eingezeichnet

Beides aus einem Knopf, nicht nur eins – die 2D-Variante ist vor allem für eine mögliche spätere ML-Auswertung gedacht.

## Installation & Verwendung für Linux (fedora bzw. Red Hat / ubuntu bzw. Debian bereits getestet) 

Voraussetzung: Python 3.14.

Installation: 

```bash
git clone https://github.com/SimonBic/Fingerscan_and_Detection
cd Fingerscan_and_Detection/src/installer
./install.sh
```
Vernwendung (Oder einfach das erstelle Icon anklicken)

```bash
.venv/bin/python src/fingerscan_viewer/main.py
```

Das Skript legt eine eigene virtuelle Umgebung an, installiert alle Pakete in exakt den getesteten Versionen aus `requirements.txt` und richtet ein Desktop-Icon ein. Läuft auf Fedora und Ubuntu.


Nach dem Start wird zuerst ein Patient ausgewählt, danach zeigt die Software nur noch ihn. Seine Untersuchungen stehen als Zeitleiste unten im Fenster, neue Untersuchungen kommen über "Neue Untersuchung" oder per Drag-and-Drop des Scan-Ordners auf den Viewer dazu.

## Installation und Verwendung Windows und MacOS

Getestet auf Windows 10, funktioniert, so lange man die Anleitung unten befolgt. 

Der Installer für macOS ist überarbeitet, aber noch nicht auf einem echten Mac getestet. Falls jemand die Installation auf macOS testen kann, wäre ich dankbar für eine kurze Rückmeldung in Form eines Pull Requests oder Issues, mit etwaigen Fehlermeldungen oder als Bestätigung einer erfolgreichen Installation.

Ich habe die requirements extra für Windows und MacOS angepasst, dass auch für diese OS's die packages verfügbar sind.


### Schritt 1: Programm herunterladen

Auf [github.com/SimonBic/Fingerscan_and_Detection](https://github.com/SimonBic/Fingerscan_and_Detection) oben rechts auf den grünen Button **"Code"** klicken, dann **"Download ZIP"**. Die heruntergeladene Datei irgendwo entpacken (z. B. Rechtsklick → "Alle extrahieren" unter Windows, Doppelklick unter macOS).

### Schritt 2: Python installieren (falls noch nicht vorhanden)

Das Programm braucht **Python 3.14**. Falls unsicher, ob das schon installiert ist: einfach Schritt 3 versuchen, falls Python fehlt, meldet sich das Programm mit einer klaren Fehlermeldung.

Python-Download kostenlos unter [python.org/downloads](https://www.python.org/downloads/). **Wichtig unter Windows:** beim Installieren unten den Haken bei **"Add python.exe to PATH"** setzen, sonst funktioniert der nächste Schritt nicht. Unter macOS einfach den Installer von python.org durchklicken und danach ein eventuell schon offenes Terminal schließen und neu öffnen.

### Schritt 3: Installation starten

#### Unter Windows

1. Im entpackten Ordner in eine leere Fläche **Umschalt-Taste gedrückt halten und gleichzeitig rechtsklicken**
2. **"PowerShell-Fenster hier öffnen"** auswählen (ein schwarzes/blaues Textfenster öffnet sich)
3. Folgendes eintippen und Enter drücken: "python src\installer\install.py"
4. Warten, bis am Ende "Installation abgeschlossen" steht. Zuerst werden alle Pakete heruntergeladen, danach wird der erste Start vorbereitet, das kann ein paar Minuten dauern.

Danach liegt ein **Symbol "Fingerscan Viewer"** auf dem Desktop und im Startmenü, einfach doppelklicken zum Starten.

#### Unter macOS

1. **Terminal** öffnen: `Cmd + Leertaste` drücken, "Terminal" eintippen, Enter
2. Im Terminal-Fenster `cd ` eintippen (**mit** Leerzeichen danach, **ohne** Enter), dann den entpackten Ordner **per Maus ins Terminal-Fenster ziehen**, der Pfad wird automatisch eingefügt. Jetzt Enter drücken. Fragt macOS, ob das Terminal auf den Ordner zugreifen darf, mit "Erlauben" bestätigen
3. Folgendes eintippen und Enter drücken: `python3.14 src/installer/install.py` (wirklich `python3.14`, das `python3` von macOS ist eine ältere Version)
4. Warten, bis am Ende "Installation abgeschlossen" steht. Zuerst werden alle Pakete heruntergeladen, danach wird der erste Start vorbereitet, das kann ein paar Minuten dauern

Danach liegt ein **Symbol "Fingerscan Viewer"** auf dem Schreibtisch, einfach doppelklicken zum Starten. Über Spotlight (`Cmd + Leertaste`, "Fingerscan") ist es ebenfalls zu finden.

Gut zu wissen:

- Der Installer kopiert das Programm nach `~/Library/Application Support/Fingerscan Viewer` und legt die App in den Ordner "Programme" im Benutzerordner. Der heruntergeladene Ordner wird danach nicht mehr gebraucht und kann gelöscht werden. Hintergrund: Downloads, Schreibtisch und Dokumente sind unter macOS geschützt, aus diesen Ordnern heraus startete das Programm nicht zuverlässig.
- Liegen die Patientendaten in einem geschützten Ordner oder auf einem Netzlaufwerk, fragt macOS beim ersten Zugriff, ob der Fingerscan Viewer darauf zugreifen darf. Mit "Erlauben" bestätigen.
- Startet das Programm nicht, steht der Grund in `~/Library/Logs/Fingerscan Viewer.log`. Diese Datei bitte mitschicken.
- Update: neue Version herunterladen und den Installer noch einmal starten. Einstellungen und Patientendaten bleiben erhalten.


## Ordnerstruktur

Ausführlichere Doku dazu liegt in `docs/`. Kurzfassung: pro Patient ein Ordner mit `originale_scans/`, `isolierte_scans/`, `markierte_scans/`, `heatmap/` und `pat_parameter/`.

In jedem Scan-Ordner legt die Software beim ersten Öffnen die versteckte Datei `.fingerscan_zwischenspeicher.npz` an, damit der Scan danach schneller lädt. Sie lässt sich jederzeit löschen und wird bei Bedarf neu angelegt.

## Verwendete Pakete

- [PySide6](https://doc.qt.io/qtforpython/) für die Oberfläche
- [PyVista](https://docs.pyvista.org/) und [VTK](https://vtk.org/) zur 3D-Verarbeitung und -Darstellung
- [trimesh](https://trimesh.org/) zum Laden von OBJ/MTL
- [scipy](https://scipy.org/), [numpy](https://numpy.org/) für die Geometrie und Numerik
- [matplotlib](https://matplotlib.org/) für den 2D-Genesungsverlauf
- Schrift [Latin Modern Roman](http://www.gust.org.pl/projects/e-foundry/latin-modern/), liegt in `src/fonts/` und wird beim Start geladen, muss also nicht installiert sein. Lizenz: GUST Font License (`src/fonts/GUST-FONT-LICENSE.TXT`)

Genaue Versionen in `requirements.txt`, bewusst fest gepinnt statt mit Mindestversionen, um Versionskonflikte zwischen verschiedenen Rechnern zu vermeiden.

## Stand

Aktiv in Entwicklung. Die automatische Flächenerkennung funktioniert schon gut, hakt aber bei manchen Scans noch (z. B. bei starken Lichtreflexen auf dem Markierungsstift). 
