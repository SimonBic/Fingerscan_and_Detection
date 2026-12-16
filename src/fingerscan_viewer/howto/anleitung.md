Willkommen beim **Fingerscan-Viewer**. Hier finden Sie kurze Anleitungen zu allen Funktionen.

[Anleitung drucken](drucken:anleitung)

---

## 1. Einrichten

### Root-Ordner festlegen

Bitte legen Sie einen Root-Ordner fest, in welchem die Scans gespeichert werden sollen. Einfach ein leerer Ordner auf einer Festplatte, welche noch genügend Speicherplatz frei hat, am besten 10 GB oder mehr. Den Rest übernimmt die Software von selbst. Der Pfad zum Root-Ordner wird für spätere Verwendung gespeichert. Der Ordner kann auch auf einer externen Festplatte liegen und mit anderen PCs verwendet werden.

---

## 2. Patienten und Scans verwalten

### Patient auswählen

Nach "Software starten" erscheinen alle Patienten des Root-Ordners als Kacheln. Über das Suchfeld lässt sich die Liste nach dem Namen filtern, bleibt nur noch ein Patient übrig, öffnet ihn die Eingabetaste. Ein Klick auf eine Kachel öffnet den Patienten. Ab dann zeigt die Software nur noch diesen einen Patienten, andere Patienten sind nicht zu sehen.

Oben links stehen Name und der Knopf "Patient wechseln" mit dem Haus, der zurück zur Auswahl führt. Das geht nur im Hauptmenü, ein laufender Arbeitsschritt muss erst abgeschlossen oder mit "Zurück zum Hauptmenü" abgebrochen werden.

### Neuen Patienten anlegen

In der Patientenauswahl auf die letzte Kachel "Neuer Patient" klicken, Name / Kennnummer eintragen, fertig. Der neue Patient wird gleich geöffnet.

### Neue Untersuchung hinzufügen

Unten rechts in der Zeitleiste auf "Neue Untersuchung" klicken. Anschließend genau eine .obj-Datei, genau eine .mtl-Datei sowie die dazugehörigen Bilddateien gleichzeitig auswählen und öffnen. Dann dem Menü folgen. Die Software liefert zwecks Datenschutz keine Scans mit.

Schneller geht es per Drag-and-Drop: den Ordner des Scans (z. B. direkt aus dem Export des Scanners) auf den Viewer ziehen. Er wird dann als neue Untersuchung des geöffneten Patienten übernommen und gleich angezeigt.

### Angaben einer Untersuchung nachtragen

Bei fehlerhaften Angaben zu einer Untersuchung mit der rechten Maustaste auf ihre Überschrift in der Zeitleiste klicken und dem Menü folgen.

### Scans benennen

Nach jedem Speichern eines isolierten Fingers, einer Markierung oder einer Vermessung fragt die Software nach einem Namen, z. B. "Zeigefinger dorsal" oder "Narbe". Er steht danach in der Zeitleiste unter dem Typ. Beim isolierten Finger wird zusätzlich gefragt, welcher Finger es ist (D1 Daumen bis D5 Kleiner Finger). Alles, was später aus diesem Finger entsteht, übernimmt den Digitus. Wer "Abbrechen" klickt, behält den vorgeschlagenen Namen, der Scan ist trotzdem gespeichert.

Name und Digitus lassen sich jederzeit ändern: mit der rechten Maustaste auf das Piktogramm klicken und "Name / Digitus ändern" wählen. Das geht auch bei Scans, die vor dieser Funktion entstanden sind.

### Scan löschen

Mit der rechten Maustaste auf das Piktogramm des Scans klicken und dem Menü folgen. Der Scan kommt in den Papierkorb oder wird endgültig gelöscht. Alles, was aus diesem Scan entstanden ist, geht mit, der Dialog zählt es vorher auf. Beim Original ist das die ganze Untersuchung.

---

## 3. Scan laden und betrachten

Unten über die ganze Breite steht die Zeitleiste: alle Untersuchungen des Patienten nebeneinander, die älteste links, die neueste rechts. Unter jeder Untersuchung steht ein Baum: oben das Original, darunter mit Linien verbunden alles, was daraus entstanden ist. Ein isolierter Finger hängt am Original, seine Markierungen und Vermessungen hängen am isolierten Finger. Von jedem Typ kann es beliebig viele geben, z. B. zwei isolierte Finger mit verschiedenem Digitus. Unter jedem Piktogramm steht der Typ, beim Finger mit Digitus (z. B. "Isoliert · D2"), und darunter der Name.

Ein Klick auf ein Piktogramm lädt den Scan in den Viewer, das Piktogramm des gerade gezeigten Scans ist dunkler umrandet. Ganz rechts unter "Patient" mit dem Namen stehen 3D- und 2D-Heatmap des Patienten je Digitus sowie "Neue Untersuchung". Dieser Teil steht fest rechts oben und scrollt nicht mit, wenn die Untersuchungen gescrollt werden.

Die Leiste hat zwei Größen. Klein zeigt sie nur die Überschriften und die oberste Reihe Piktogramme. Ein Klick auf den Pfeil "^" in der Mitte des blauen Strichs fährt sie hoch, dann nimmt sie gut ein Drittel des Fensters ein und zeigt den Baum darunter. Ein zweiter Klick macht sie wieder klein. Passt der Baum auch offen nicht ganz hinein, können die Untersuchungen in beide Richtungen gescrollt werden. Die zuletzt gewählte Größe bleibt nach einem Neustart erhalten.

Die Leiste links mit den Funktionen hat ebenfalls zwei Größen. Offen steht in jedem Feld links der Name und rechts das Icon. Ein Klick auf den Pfeil "‹" in der Mitte des blauen Strichs macht sie schmal, dann sind nur noch die Icons zu sehen und der Viewer bekommt mehr Platz. Fährt man mit der Maus über ein Icon, erscheint der Name. Der Pfeil "›" klappt die Leiste wieder auf. In den Untermenüs, z. B. beim Isolieren oder Vermessen, gibt es keine Icons, dort klappt die Leiste von selbst auf und der Pfeil ist grau. Ganz unten in der Leiste steht dann immer "Zurück zum Hauptmenü" mit dem Zurück-Pfeil, damit lässt sich jeder Arbeitsschritt abbrechen. Zurück im Hauptmenü wird sie wieder schmal, wenn sie vorher schmal war. Auch diese Einstellung bleibt nach einem Neustart erhalten.

Bedeutung der Piktogramme (erscheinen erst, wenn der jeweilige Scan vorhanden ist):

- Hand -> originaler Scan

- Finger -> isolierter Finger

- Stift -> eingezeichnete Fläche in der Farbe der gewählten Untersuchung

- Lineal -> jeweiliger Scan mit bemessenen Flächen

- 3D- und 2D-Heatmap -> erscheinen ganz rechts in der Zeitleiste, zeigen den Genesungsverlauf am Finger (3D) und abgewickelt (2D)

Ich empfehle das Arbeiten mit einer Maus. Mit einem Trackpad ist die Verwendung freilich auch möglich, aber mit einer Maus wird ein besseres Erlebnis geboten. Im Viewer in der Mitte des Bildschirm kann durch Halten der linken Maustaste der Scan beliebig gedreht werden. Mit dem Mausrad kann gezoomt werden. Durch Halten der mittleren Maustaste (das Mausrad) kann der Scan hin und her geschoben werden. Durch gleichzeitiges Halten der Steuerungstaste (STRG) und der linken Maustaste kann der Scan gedreht werden, mit der Blickrichtung als Achse.

### Mehrere Viewer

Über das Einstellungs-Rädchen oben rechts kann die Anzahl der Viewer eingestellt werden, von 1 bis 9. Der Platz in der Mitte wird dann gleichmäßig auf die Viewer aufgeteilt, die Einstellung bleibt auch nach einem Neustart erhalten. Ab zwei Viewern ist der aktive Viewer blau umrandet. In ihm passiert alles, was über die Knöpfe links gestartet wird, und dort hinein wird auch ein Scan aus der Zeitleiste geladen. So lassen sich z. B. die erste und die letzte Untersuchung nebeneinander zeigen.

- Tab kurz drücken: der nächste Viewer wird aktiv.
- Tab gedrückt halten und in einen Viewer rechtsklicken: genau dieser Viewer wird aktiv. Rechtsklick ohne Tab setzt wie gewohnt Punkte.
- Einen Scan des geöffneten Patienten per Drag-and-Drop direkt auf einen Viewer ziehen: der Scan wird in diesem Viewer geöffnet.

Gewechselt werden kann nur im Hauptmenü. Läuft gerade ein Arbeitsschritt (z. B. Finger isolieren), diesen erst abschließen oder "Zurück zum Hauptmenü" klicken. Dasselbe gilt für das Ändern der Anzahl.

Es können bis zu 99 Viewer gleichzeitig gezeigt werden. Ich wollte eigentlich das Limit zwecks Leistung auf 9 setzen, aber ich entschied mich für 99, um dem User möglichst viel Freiheit zu geben. Bitte beachten sie die Gefahr, dass Sie ihren PC bei zu vielen Scans, die gleichzeitig offen sind, massiv überlasten können. Mit Vorsicht genießen. Mehr als 9 Viewer können nur angezeigt werden, wenn man in den Einstellungen den "Forgeschrittenen Modus" aktiviert. 

---

## 4. Finger isolieren

Auf Finger isolieren klicken, dann entweder automatische Einstellungen verwenden oder selbst justieren. Dann die Fingerspitze des verletzten, zu isolierenden Fingers rechtsklicken, dann die benachbarte Fingerspitze. Welche Fingerspitze als zweiter Klick?

(Für nicht medizinische Personen: digitus 1 = Daumen, digitus 2 = Zeigefinger usw.)

- digitus 1 ist verletzt -> digitus 2 als zweiten Klick

- digitus 2 ist verletzt -> digitus 3 als zweiten Klick

- digitus 3 ist verletzt -> digitus 4 als zweiten Klick

- digitus 4 ist verletzt -> digitus 5 als zweiten Klick

- digitus 5 ist verletzt -> digitus 4 als zweiten Klick

Auf "Fertig markiert" klicken. Falls selbst justieren geklickt wurde, erscheint eine Schnittebene quer über dem Finger. Alles, was über der Ebene liegt und mit dem verletzten Finger verbunden ist, bleibt beim Isolieren übrig. Links gibt es zwei Regler:

- Abstand über der Falte: wie weit über der Zwischenfingerfalte geschnitten wird (Standard 1 mm). Hängt der Nachbarfinger auf der anderen Seite nach dem Schnitt noch dran, weil dort die Falte höher liegt, den Abstand vergrößern. Ragt eine Markierung unter die Falte, den Abstand unter 1 mm stellen. Dann erscheint ein orangener Zylinder um den Finger: Die Ebene trennt weiterhin 1 mm über der Falte, darunter bleibt bis zum eingestellten Abstand nur übrig, was im Zylinder liegt.

- Achsen-Radius: wie weit ab der Fingerkuppe Punkte für die Fingerachse gesammelt werden. Steht die Ebene schief, hier nachjustieren.

Das Ergebnis mit "Bestätigen" übernehmen. Die dazugehörigen Parameter werden gespeichert und bei dem nächsten Isolieren desselben Patienten als Werte für automatisches Isolieren verwendet. Dann kurz warten, je nach Prozessorleistung dauert das Isolieren einen Moment (~10 s). Danach fragt die Software nach einem Namen und danach, welcher Finger es ist (D1 bis D5). Der Digitus ist wichtig für die Heatmaps, ohne ihn taucht der Finger dort nicht auf. Der isolierte Finger hängt jetzt in der Zeitleiste unter dem Original und kann mit Klick auf sein Piktogramm geladen werden.

Aus demselben Original lassen sich beliebig viele Finger isolieren, jeder bekommt einen eigenen Ordner. Ein bereits isolierter Finger wird dabei nicht ersetzt.

---

## 5. Bereiche einzeichnen, wie z. B. ein Taubheitsareal

Auf "Bereich einzeichnen" und dann auf "Manuell einzeichnen" klicken, dann mit Rechtsklick Punkte setzen und den Bereich einzeichnen. Die Fläche schließt sich automatisch, wenn der Startpunkt ein zweites Mal angeklickt wird (bzw. < 1 mm in der Nähe). Dann auf "Fertig manuell gezeichnet" klicken, die passende Farbe wählen und der Markierung einen Namen geben. Das eingezeichnete Areal ist jetzt unter dem Stift-Piktogramm verfügbar, es hängt in der Zeitleiste unter dem Scan, auf dem es eingezeichnet wurde. Es kann für die Heatmap (3D und 2D) als Genesungsverlaufsanzeige verwendet werden.

---

## 6. Vermessen

Unter "Scan vermessen" können Strecken, Umfänge, Flächeninhalte sowie Volumina berechnet bzw. gemessen werden.

- "Flächen vermessen": Wie beim Einzeichnen von Bereichen mit Rechtsklick die gewünschten Bereiche umranden, beliebig viele. Dann auf "Messungen speichern" klicken, der Vermessung einen Namen geben und die Bereiche werden nach Umfang und Flächeninhalt gemessen und in einer .xlsx-Datei exportiert, welche im Fingerscan-Viewer sowie mit einem Tabellenprogramm Ihrer Wahl (z. B. Excel, LibreOffice Calc) betrachtet werden kann. Außerdem wird ein eigener vermessener Scan gespeichert, in dem die Bereiche direkt auf der Hautoberfläche rot eingefärbt sind. Eingefärbt werden dort ganze Dreiecke, ein Dreieck, durch das die gezeichnete Linie läuft, wird rot, wenn seine Mitte innen liegt. Der rote Rand folgt deshalb den Dreieckskanten. Die Messwerte rechnen dagegen exakt an der Linie, angeschnittene Dreiecke zählen dort anteilig. Zusätzlich wird berechnet, welchen Anteil die markierten Flächen einzeln sowie gesamt an der Gesamtfläche des Fingers ab Höhe der Zwischenfingerfalte haben. Diese Daten werden ab jetzt zusätzlich in der .xlsx-Datei gespeichert. 

- "Strecken vermessen": Hier wird der geodätische Pfad auf dem Scan vermessen, also die tatsächliche Strecke entlang der Haut und nicht einfach die Luftlinie. Mit Rechtsklick beliebig viele Punkte setzen, zwischen je zwei Punkten wird der kürzeste Weg über die Oberfläche gesucht, die Länge der Strecke ist die Summe. Oben steht laufend, wie lang die Strecke gerade ist. Mit "Strecke abschließen" ist sie fertig und bekommt ihre Nummer, der nächste Rechtsklick beginnt die nächste Strecke. "Letzten Punkt zurücknehmen" nimmt den zuletzt gesetzten Punkt weg, "Letzte Strecke zurücknehmen" verwirft die gerade angefangene oder, wenn keine angefangen ist, die zuletzt abgeschlossene Strecke. Mit "Messung(en) speichern" wird, wie bei den Flächen, ein eigener vermessener Scan gespeichert, auf dem die Strecken als dünner roter Schlauch mit ihrer Nummer eingezeichnet sind. Eine angefangene Strecke mit mindestens zwei Punkten wird dabei automatisch abgeschlossen. Dazu kommt eine .xlsx-Liste mit der Länge jeder Strecke, der Anzahl ihrer Punkte und den Teilstrecken zwischen den Punkten.

- "Volumen vermessen": Hier sind verschiedene Optionen verfügbar, um ein Volumen eines isolierten Fingers zu messen. "Gesamtes Volumen berechnen" ist selbsterklärend. "Volumen ab markierter Fläche berechnen": Hier kann beispielsweise mit der Pipette ein pinker Punkt auf dem Finger markiert werden, ab dem alles darüber zum Volumen dazuzählt. "Volumen ab Gummiring berechnen": Hier kann man wieder mit der Pipette beispielsweise die Farbe eines um den Finger gewickelten Gummirings auswählen. Dann wird dadurch eine Ebene gespannt, worüber das Volumen des Fingers bestimmt wird. "Volumen ab Höhe der Zwischenfingerfalte" berechnet das Volumen ab Höhe der Zwischenfingerfalte. Jede Messung öffnet ein eigenes Untermenü. Bei "Gesamtes Volumen" und "Volumen über der markierten Fläche" gibt es dort einen Schieberegler, der die Schnittebene live verschiebt: bei "Gesamtes Volumen" vom offenen Ende nach oben (0 mm = ganzes Volumen), bei der Markierung nach oben oder unten (0 mm = Höhe der Markierung). Volumen, Ebene und rote Fläche laufen mit. Kleine Löcher im Scan (bis 30 mm Umfang) werden fürs Volumen automatisch geschlossen, bei einem größeren Loch kommt eine Fehlermeldung statt eines falschen Werts. Nach jeder Messung ist im Viewer zu sehen, was gemessen wurde: alles, was zum Volumen zählt, durchsichtig rot, die Schnittebene durchsichtig gelb (bei "Gesamtes Volumen" die Ebene am offenen Ende des Fingers). Mit "Volumen speichern" im Untermenü wird der aktuelle Stand als eigener vermessener Scan gespeichert, genau so dargestellt, dazu eine .xlsx-Liste mit Art der Messung, Volumen in mm³ und ml und der Schnittebene.

---

## 7. 3D-Heatmap / Genesungsverlauf

Erstellt aus den eingezeichneten Flächen den Genesungsverlauf eines Fingers, in einem Durchgang als 3D-Heatmap am Finger und als abgewickelte 2D-Heatmap. Zuerst wird gefragt, für welchen Finger (D1 bis D5). Wählbar sind nur Finger, an deren isoliertem Scan schon markiert wurde. Darunter stehen je Untersuchung die Markierungen dieses Fingers, alle angehakt. Was nicht eingehen soll, abhaken. Eine Markierung darf auch aus mehreren getrennten Bereichen bestehen.

Übertragen wird alles auf den geöffneten isolierten Finger, wenn er zum gewählten Digitus gehört, sonst auf den Finger der neuesten gewählten Untersuchung. Zum Ausrichten erscheint bei jedem Finger ein oranges Oval. Den Finger mit gedrückter linker Maustaste drehen (nach links/rechts ziehen) und hoch/runter schieben, bis der Fingernagel genau im Oval liegt. Mit den Pfeiltasten geht es feiner. Andere Bewegungen wie Kippen oder Zoomen sind dabei gesperrt. Dann auf "Nächsten Finger markieren" klicken. So liegen die Markierungen aller Untersuchungen gleich zum Nagel, in der Richtung und in der Höhe.

Danach erscheint der 3D-Verlauf im Viewer: die Flächen sind direkt auf dem Finger eingefärbt, jede Untersuchung in ihrer Farbe, durchgehend und ohne Löcher. Kleine Lücken, die beim Übertragen zwischen zwei Scans entstehen, werden zugefüllt (bis 5 mm²). Ein größeres Loch, das wirklich so eingezeichnet wurde, bleibt offen. Wo sich Flächen überlappen, liegt die Farbe mit dem höheren Rang oben (rot, orange, gelb, grün, blau, von unten nach oben).

Gleichzeitig entsteht mit derselben Ausrichtung die 2D-Heatmap als .png-Datei: Bogenlänge um den Finger gegen Höhe über der Nagelmitte. Die Flächen sind gefüllt, überlappen sie sich, liegt wie in 3D der höhere Rang oben. Die Umrisse aller Flächen werden darüber gezeichnet, so sieht man auch eine verdeckte Fläche in voller Größe. Der Schnitt der Abwicklung kommt automatisch an die Stelle rund um den Finger, an der keine Fläche liegt, dann wird keine Fläche auseinandergerissen. Zur Orientierung ist die Nagelmitte als gestrichelte Linie eingezeichnet. Beide erscheinen je Finger ganz rechts in der Zeitleiste.

---

## 8. Empfohlene Leistung

Diese Software lädt, verarbeitet und berechnet Handscans. Erfahrungsgemäß haben diese, je nach Kamera mit welcher der Scan erstellt wurde, bis zu 100.000 Vertices und noch mehr Faces. Trotz vieler Optimierungsmaßnahmen wird dafür eine gewisse Leistung benötigt um eine ansprechende User-Experience zu bieten. Ich empfehle folgende Mindest- und Empfehlungsvorrausetzungen:

| | Minimum | Empfohlen |
|---|---|---|
| Arbeitsspeicher | 8 GB | **16 GB** |
| Grafik | 1 GB Grafikspeicher | dedizierte Karte mit 4 GB |
| Prozessor | 2 Kerne, 2,5 GHz | 4 Kerne, > 3,5 GHz |
| Festplatte | 10 GB frei | SSD mit 50 GB frei |
| Betriebssystem | Windows 10, macOS 12| Linux |


**Arbeitsspeicher.** Ein einzelner Scan belegt beim Laden rund 1,2 GB. Die Scanner liefern eine PNG-Datei mit 8192 × 8192 Pixeln. Dazu kommt das Programm selbst mit der 3D-Anzeige. 


**Grafik.** Eine eigene Grafikkarte ist nicht nötig, die in den Prozessor eingebaute Grafik reicht. Sie muss aber Texturen mit 8192 Pixeln Kantenlänge verarbeiten können, das können alle Grafikchips ab etwa 2012. Bei älteren Geräten bleibt die Hand grau oder das Programm startet die 3D-Ansicht gar nicht.

**Prozessor.** Die Berechnungen laufen überwiegend auf einem einzigen Kern. Viele Kerne bringen deshalb wenig, eine hohe Taktrate dagegen viel. Das Laden eines Scans dauert auf einem aktuellen Gerät rund 2 Sekunden.

**Festplatte.** Ein Scan belegt etwa 50 MB, davon 35 MB die Textur. Ein Patient mit sechs Untersuchungen kommt also auf rund 300 MB. Eine SSD ist angenehmer als eine HDD, da aus einer SSD Daten deutlich schneller geladen werden kann.

Diese Daten beruhen auf meiner persönlichen Einschätzung, da ich nicht verschiedene Geräte zum Testen zur Verfügung habe.

---

## 9. Bugreport, Empfehlungen, Wünsche, Verbesserungen

Ich bin jederzeit offen und dankbar für Verbesserungen, Bugreports, Wünsche usw. Diese können per Email oder per einem sog. Pullrequest auf dem [GitHub Repository](https://github.com/SimonBic/Fingerscan_and_Detection/pulls) geäußert werden.
