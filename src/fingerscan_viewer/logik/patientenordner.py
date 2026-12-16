#Alles, was die Ordner der Patienten liest und anlegt: Patienten und
#Untersuchungen sammeln, Angaben lesen und schreiben, Namen pruefen, Scans
#uebernehmen. Ohne Qt, damit Patientenauswahl, Zeitleiste und Tests
#dasselbe benutzen. Aufbau der Ordner siehe docs/Ordnerstruktur.pdf.

import json
import re
import shutil
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import konstanten as k


SCAN_ENDUNGEN = (".obj", ".mtl", *k.BILD_ENDUNGEN)


# ---------- Patienten ----------

def patienten_auflisten(root) -> list:
    #Alle Patientenordner im Root, nach Namen ohne Gross/klein sortiert.
    #Der Papierkorb liegt daneben und ist kein Patient. Ein Ordner ohne
    #einen der Typ-Ordner ist auch keiner, neue Patienten bekommen die
    #gleich beim Anlegen.
    if not root or not Path(root).is_dir():
        return []
    patienten = [p for p in Path(root).iterdir()
                 if p.is_dir() and p.name != k.PAPIERKORB_ORDNER
                 and any((p / typ).is_dir() for typ in k.TYP_ORDNER)]
    return sorted(patienten, key=lambda p: p.name.lower())


def patient_zusammenfassung(patient_ordner) -> dict:
    #Fuer die Kachel in der Patientenauswahl: wie viele Untersuchungen, und
    #die mit der hoechsten Nummer als Text. Ohne Angaben keine letzte.
    struktur = untersuchungen_sammeln(patient_ordner)
    metas = [untersuchung_meta(scans) for scans in struktur.values()]
    mit_text = [m for m in metas if untersuchung_text(m)]
    letzte = max(mit_text, key=lambda m: m["nummer"]) if mit_text else None
    return {"anzahl": len(struktur), "letzte": untersuchung_text(letzte) if letzte else None}


def patient_anlegen(root, name) -> Path:
    #Den Namen vorher mit ordner_name_pruefen pruefen. Die Typ-Ordner gleich
    #mit anlegen, daran erkennt patienten_auflisten einen Patienten, auch
    #solange er noch leer ist.
    patient_ordner = Path(root) / name
    patient_ordner.mkdir()
    for typ in k.TYP_ORDNER:
        (patient_ordner / typ).mkdir()
    return patient_ordner


def _verlauf_alter(verlauf) -> tuple:
    #Wann ein 3D-Verlauf erstellt wurde, zum Sortieren: der Zeitpunkt aus der
    #scan.json, bei Gleichstand die Aenderungszeit der OBJ. Frueher war es die
    #Zeit des Ordners. Die bleibt aber beim Ueberschreiben gleich (nur Dateien
    #darin werden neu geschrieben) und springt, sobald das Vorladen dort den
    #Zwischenspeicher ablegt. Im Showcase stand so der Verlauf von U4 als
    #neuester in der Zeitleiste, obwohl der von U3 danach neu erstellt wurde.
    obj = obj_datei(verlauf)
    try:
        obj_zeit = obj.stat().st_mtime_ns if obj is not None else 0
    except OSError:
        obj_zeit = 0
    return str(scan_info(verlauf).get("erstellt") or ""), obj_zeit


def heatmaps_je_digitus(patient_ordner) -> dict:
    #{digitus: {"3d": ordner, "2d": bild}} fuer die Zeitleiste. Heatmaps von
    #frueher, als es noch keinen Digitus gab, stehen unter None. Vom 3D-Verlauf
    #je Digitus nur der neueste.
    patient_ordner = Path(patient_ordner)
    ergebnis = {}

    verlauf_ordner = patient_ordner / "genesungsverlauf"
    if verlauf_ordner.is_dir():
        verlaeufe = [v for v in verlauf_ordner.iterdir() if v.is_dir() and list(v.glob("*.obj"))]
        for verlauf in sorted(verlaeufe, key=_verlauf_alter):
            ergebnis.setdefault(scan_info(verlauf).get("digitus"), {})["3d"] = verlauf

    heatmap_ordner = patient_ordner / "heatmap"
    if heatmap_ordner.is_dir():
        for bild in heatmap_ordner.glob("Genesungsverlauf*.png"):
            rest = bild.stem[len("Genesungsverlauf"):]
            if rest == "":
                digitus = None
            elif rest.startswith("_D") and rest[2:].isdigit():
                digitus = int(rest[2:])
            else:
                continue
            ergebnis.setdefault(digitus, {})["2d"] = bild

    #None zuerst, dann D1 bis D5
    return dict(sorted(ergebnis.items(), key=lambda e: -1 if e[0] is None else e[0]))


def patient_signatur(patient_ordner):
    #Alles, was die Zeitleiste von einem Patienten anzeigt. Aendert sich
    #das, muss sie neu gebaut werden.
    patient_ordner = Path(patient_ordner)
    struktur = untersuchungen_sammeln(patient_ordner) if patient_ordner.is_dir() else {}
    return (
        tuple((basis,
               tuple((str(s.pfad), s.typ, s.name, s.digitus, str(s.herkunft)) for s in scans),
               tuple(sorted(untersuchung_meta(scans).items())))
              for basis, scans in struktur.items()),
        tuple((d, tuple(sorted((art, str(pfad)) for art, pfad in arten.items())))
              for d, arten in heatmaps_je_digitus(patient_ordner).items()),
    )


# ---------- Scans und Untersuchungen ----------

@dataclass(eq=False)
class Scan:
    #Ein Scan-Ordner mit allem, was die Zeitleiste ueber ihn wissen muss.
    #herkunft ist der Ordner, aus dem er entstand, beim Original None.
    #digitus ist beim isolierten Finger der eigene, bei allem darunter der
    #geerbte. eltern und kinder setzt untersuchungen_sammeln.
    pfad: Path
    typ: str
    name: str
    untersuchung: str
    herkunft: object = None
    digitus: int | None = None
    erstellt: str = ""
    #Nur bei vermessenen Scans: "strecken" oder "flaechen", sonst leer
    messart: str = ""
    eltern: object = field(default=None, repr=False)
    kinder: list = field(default_factory=list, repr=False)


_ENDUNG = re.compile(r"^(?P<herkunft>.+)_(?P<endung>isoliert|marked|vermessen)(?:_(?P<nummer>\d+))?$")
_TYP_AUS_ENDUNG = {endung[1:]: typ for typ, (_, endung) in k.SCAN_TYPEN.items() if endung}


def scan_analysieren(scan_name):
    #(untersuchung, typ, herkunft_name) aus dem Ordnernamen. Die Endungen
    #haengen in einer Kette hinten dran, z.B. 'U1_isoliert_2_marked' ist eine
    #Markierung von 'U1_isoliert_2', das ist der zweite isolierte Finger von U1.
    treffer = _ENDUNG.match(scan_name)
    if treffer is None:
        return scan_name, "original", None
    herkunft = treffer["herkunft"]
    untersuchung, _, _ = scan_analysieren(herkunft)
    return untersuchung, _TYP_AUS_ENDUNG[treffer["endung"]], herkunft


def scan_info(ordner) -> dict:
    #Inhalt der scan.json, leer wenn es keine gibt oder sie kaputt ist
    datei = Path(ordner) / k.SCAN_DATEI
    if not datei.is_file():
        return {}
    try:
        info = json.loads(datei.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return info if isinstance(info, dict) else {}


def scan_info_schreiben(ordner, typ, herkunft, name, digitus=None, erstellt=None, messart=None):
    #herkunft wird relativ zum Patienten gespeichert, dann passt es auch
    #noch, wenn der ganze Root-Ordner woanders hin wandert
    ordner = Path(ordner)
    patient = ordner.parent.parent
    info = {"typ": typ, "name": name}
    if herkunft is not None:
        try:
            info["herkunft"] = Path(herkunft).resolve().relative_to(patient.resolve()).as_posix()
        except ValueError:
            info["herkunft"] = Path(herkunft).name
    if digitus is not None:
        info["digitus"] = int(digitus)
    if messart:
        info["messart"] = messart
    info["erstellt"] = erstellt or time.strftime("%Y-%m-%d %H:%M:%S")
    (ordner / k.SCAN_DATEI).write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Scan data {info} written in {ordner.name}")


def messart_von(ordner, info=None) -> str:
    #Strecken, Flaechen oder Volumen bei einem vermessenen Scan, fuer das Piktogramm.
    #Steht seit dem Strecken-Vermessen in der scan.json. Aeltere Scans ohne
    #den Eintrag: das erste Objekt in der OBJ verraet es, dafuer reicht der
    #Anfang der Datei (trimesh schreibt "o strecke_1" bzw. "o vermessung_1"
    #gleich nach mtllib).
    info = scan_info(ordner) if info is None else info
    if info.get("messart") in ("strecken", "flaechen", "volumen"):
        return info["messart"]
    obj = obj_datei(ordner)
    if obj is None:
        return ""
    try:
        with open(obj, "r", encoding="utf-8", errors="replace") as datei:
            anfang = datei.read(4096)
    except OSError:
        return ""
    if "\no strecke_" in anfang:
        return "strecken"
    if "\no vermessung_" in anfang:
        return "flaechen"
    if "\no volumen_" in anfang:
        return "volumen"
    return ""


def scan_info_aendern(ordner, name, digitus=None):
    #Name und Digitus aendern, der Rest bleibt wie er war. Alte Scans ohne
    #scan.json bekommen dabei eine, Typ und Herkunft kommen dann aus dem
    #Ordnernamen. Den Digitus hat nur der isolierte Finger selbst.
    ordner = Path(ordner)
    patient = ordner.parent.parent
    info = scan_info(ordner)
    _, typ, herkunft_name = scan_analysieren(ordner.name)
    typ = info.get("typ") or typ
    herkunft = None
    if info.get("herkunft"):
        herkunft = patient / info["herkunft"]
    elif herkunft_name is not None:
        herkunft = next((patient / typ_ordner / herkunft_name for typ_ordner in k.TYP_ORDNER
                         if (patient / typ_ordner / herkunft_name).is_dir()), None)
    scan_info_schreiben(ordner, typ, herkunft, name,
                        digitus if typ == "isoliert" else None, info.get("erstellt"),
                        (messart_von(ordner, info) or None) if typ == "vermessen" else None)


def freier_scan_ordner(quelle, typ) -> Path:
    #Wohin ein neuer Scan vom Typ 'typ' kommt, der aus 'quelle' entstanden
    #ist. Der Ordner wird hier noch nicht angelegt, damit bei einem Fehler
    #nichts Leeres liegen bleibt. Eine gleichnamige .xlsx zaehlt auch als
    #vergeben, die Ergebnisliste einer Vermessung liegt neben ihrem Ordner.
    quelle = Path(quelle)
    typ_ordner, endung = k.SCAN_TYPEN[typ]
    eltern = quelle.parent.parent / typ_ordner
    vorhanden = {p.name.lower() for p in eltern.iterdir()} if eltern.is_dir() else set()
    stamm = quelle.name + endung
    kandidat, nummer = stamm, 2
    while kandidat.lower() in vorhanden or f"{kandidat}.xlsx".lower() in vorhanden:
        kandidat = f"{stamm}_{nummer}"
        nummer += 1
    return eltern / kandidat


def name_vorschlag(ordner, typ):
    #'Isoliert 2', wenn es in dieser Untersuchung schon einen isolierten
    #Finger gibt. Der neue Ordner muss schon angelegt sein, er zaehlt mit.
    ordner = Path(ordner)
    untersuchung = scan_analysieren(ordner.name)[0]
    anzahl = 0
    for anderer in ordner.parent.iterdir():
        if anderer.is_dir():
            seine_untersuchung, sein_typ, _ = scan_analysieren(anderer.name)
            anzahl += seine_untersuchung == untersuchung and sein_typ == typ
    return f"{k.SCAN_TYP_NAME[typ]} {max(anzahl, 1)}"


def scan_typ(ordner):
    #'original', 'isoliert', 'markiert' oder 'vermessen'
    return scan_info(ordner).get("typ") or scan_analysieren(Path(ordner).name)[1]


def vom_isolierten_finger(ordner):
    #Ist der Scan ein isolierter Finger oder daraus entstanden? Dann ist er
    #ausgerichtet, die Zwischenfingerfalte liegt bei Z = 0. Ueber den Namen,
    #der enthaelt die ganze Kette, auch bei neuen Scans.
    name = Path(ordner).name
    while True:
        _, typ, herkunft = scan_analysieren(name)
        if typ == "isoliert":
            return True
        if herkunft is None:
            return False
        name = herkunft


def untersuchungen_sammeln(patient_ordner) -> dict:
    #{untersuchung: [Scan]}, sortiert nach eingetragener Nummer. Untersuchungen
    #ohne Angabe ans Ende, untereinander alphabetisch. Jeder Scan kennt danach
    #seine eltern und kinder, siehe scan_baum.
    patient_ordner = Path(patient_ordner)
    alle = []
    for typ_ordner in k.TYP_ORDNER:
        typ_pfad = patient_ordner / typ_ordner
        if not typ_pfad.is_dir():
            continue
        for ordner in sorted(s for s in typ_pfad.iterdir() if s.is_dir()):
            untersuchung, typ, herkunft_name = scan_analysieren(ordner.name)
            info = scan_info(ordner)
            herkunft = herkunft_name
            if info.get("herkunft"):
                herkunft = patient_ordner / info["herkunft"]
            digitus = info.get("digitus")
            scan_typ_hier = info.get("typ") if info.get("typ") in k.SCAN_TYPEN else typ
            alle.append(Scan(
                pfad=ordner,
                typ=scan_typ_hier,
                name=str(info.get("name", "")),
                untersuchung=untersuchung,
                herkunft=herkunft,
                digitus=digitus if digitus in k.DIGITUS_NAMEN else None,
                erstellt=str(info.get("erstellt", "")),
                messart=messart_von(ordner, info) if scan_typ_hier == "vermessen" else ""))

    _verknuepfen(alle)
    untersuchungen = defaultdict(list)
    for scan in alle:
        untersuchungen[scan.untersuchung].append(scan)

    def reihenfolge(eintrag):
        nummer = untersuchung_meta(eintrag[1]).get("nummer")
        return (nummer is None, nummer or 0, eintrag[0])
    return dict(sorted(untersuchungen.items(), key=reihenfolge))


def _verknuepfen(alle):
    #Kinder an ihre Herkunft haengen und den Digitus nach unten vererben.
    #Alte Scans kennen ihre Herkunft nur als Ordnernamen. Fehlt die Herkunft
    #auf der Platte, haengt der Scan direkt am Original seiner Untersuchung.
    nach_pfad = {scan.pfad.resolve(): scan for scan in alle}
    nach_name = {}
    for scan in alle:
        nach_name.setdefault(scan.pfad.name, scan)
    originale = {scan.untersuchung: scan for scan in alle if scan.typ == "original"}

    for scan in alle:
        eltern = None
        if isinstance(scan.herkunft, Path):
            eltern = nach_pfad.get(scan.herkunft.resolve())
        elif isinstance(scan.herkunft, str):
            eltern = nach_name.get(scan.herkunft)
        if eltern is None and scan.typ != "original":
            eltern = originale.get(scan.untersuchung)
        #Ein Kreis ueber kaputte Angaben wuerde den Baum endlos machen
        vorfahr = eltern
        while vorfahr is not None:
            if vorfahr is scan:
                eltern = None
                break
            vorfahr = vorfahr.eltern
        scan.eltern = eltern
        scan.herkunft = eltern.pfad if eltern is not None else None
        if eltern is not None:
            eltern.kinder.append(scan)

    for scan in alle:
        scan.kinder.sort(key=lambda s: (s.erstellt, s.pfad.name))

    def vererben(scan, digitus):
        if scan.typ != "isoliert":
            scan.digitus = digitus
        for kind in scan.kinder:
            vererben(kind, scan.digitus)
    for wurzel in scan_baum(alle):
        vererben(wurzel, None)


def scan_baum(scans) -> list:
    #Die Wurzeln, normalerweise nur das Original. Alles andere haengt an ihren
    #kinder. Ein Scan, dessen Original fehlt, ist selbst eine Wurzel.
    return [scan for scan in scans if scan.eltern is None]


def nachkommen(scan) -> list:
    #Alles, was aus diesem Scan entstanden ist, auch ueber mehrere Ebenen
    ergebnis = []
    for kind in scan.kinder:
        ergebnis.append(kind)
        ergebnis.extend(nachkommen(kind))
    return ergebnis


def isolierter_vorfahr(scan):
    #Der isolierte Finger, aus dem dieser Scan entstanden ist, oder er selbst
    while scan is not None and scan.typ != "isoliert":
        scan = scan.eltern
    return scan


def scan_finden(struktur, ordner):
    #Den Scan zu einem Ordner aus untersuchungen_sammeln heraussuchen
    if ordner is None:
        return None
    gesucht = Path(ordner).resolve()
    for scans in struktur.values():
        for scan in scans:
            if scan.pfad.resolve() == gesucht:
                return scan
    return None


def markierte_scans(struktur, digitus) -> dict:
    #{untersuchung: [markierte Scans dieses Fingers]}, in der Reihenfolge der
    #Untersuchungen. Nur was von einem isolierten Finger kommt, an der ganzen
    #Hand gibt es keinen Digitus.
    ergebnis = {}
    for untersuchung, scans in struktur.items():
        passend = [s for s in scans if s.typ == "markiert" and s.digitus == digitus]
        if passend:
            ergebnis[untersuchung] = passend
    return ergebnis


def obj_datei(ordner):
    #Die .obj eines Scan-Ordners, None wenn es keine gibt
    return next(iter(sorted(Path(ordner).glob("*.obj"))), None)


def meta_ordner(scans):
    #Wo die Angaben einer Untersuchung liegen: im Original-Scan, und falls
    #es keinen gibt, im ersten vorhandenen Scan dieser Untersuchung
    if not scans:
        return None
    originale = [s for s in scans if s.typ == "original"]
    return (originale or scans)[0].pfad


def untersuchung_meta(scans) -> dict:
    kandidaten = [meta_ordner(scans), *(s.pfad for s in scans)] if scans else []
    for ordner in kandidaten:
        datei = ordner / k.UNTERSUCHUNG_DATEI
        if datei.is_file():
            try:
                return json.loads(datei.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return {}
    return {}


# ---------- Angaben zur Untersuchung ----------

def meta_schreiben(ordner, meta):
    (Path(ordner) / k.UNTERSUCHUNG_DATEI).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Meta data {meta} written in {ordner}")


def op_bezug(meta):
    # Angaben ohne 'bezug' stammen aus der Zeit, als es nur post-OP gab
    bezug = (meta or {}).get("bezug", "postOP")
    return bezug if bezug in k.OP_BEZUG else "postOP"


def zeit_text(meta):
    #'6 Wochen', '1 Monat', oder None, wenn keine Angabe
    if not meta or "wert" not in meta or meta.get("einheit") not in k.ZEIT_EINHEITEN:
        return None
    einzahl, mehrzahl, _ = k.ZEIT_EINHEITEN[meta["einheit"]]
    return f"{meta['wert']} {einzahl if meta['wert'] == 1 else mehrzahl}"


def untersuchung_text(meta):
    #'U2 · postOP · 2 Wochen' fuer Zeitleiste und Patientenauswahl, None
    #wenn Nummer oder Zeitpunkt fehlen
    zeit = zeit_text(meta)
    nummer = (meta or {}).get("nummer")
    if not (nummer and zeit):
        return None
    return f"U{nummer} · {k.OP_BEZUG[op_bezug(meta)][1]} · {zeit}"


def nummer_pruefen(patient_ordner, nummer, ausser_basis=None):
    #Fehlertext, wenn die Nummer bei diesem Patienten schon vergeben ist
    for basis, scans in untersuchungen_sammeln(patient_ordner).items():
        if basis != ausser_basis and untersuchung_meta(scans).get("nummer") == nummer:
            return f"Untersuchung {nummer} gibt es bei {Path(patient_ordner).name} schon (Ordner '{basis}')."
    return None


def naechste_nummer(patient_ordner):
    nummern = [untersuchung_meta(scans).get("nummer") or 0
               for scans in untersuchungen_sammeln(patient_ordner).values()]
    return max(nummern, default=0) + 1


# ---------- Namen pruefen ----------

def ordner_name_pruefen(eltern, name):
    #Taugt 'name' als neuer Ordner in 'eltern'? Fehlermeldung als Text,
    #oder None falls ja
    if not name:
        return "Bitte einen Namen eingeben."
    if name in (".", ".."):
        return f"'{name}' ist als Name nicht erlaubt."
    if any(z in name for z in '/\\:*?"<>|'):
        return 'Der Name darf keines dieser Zeichen enthalten:  / \\ : * ? " < > |'
    # Gross/klein ignorieren, auf Windows waeren 'Pat1' und 'pat1'
    # derselbe Ordner
    eltern = Path(eltern)
    vorhanden = {p.name.lower() for p in eltern.iterdir()} if eltern.is_dir() else set()
    if name.lower() in vorhanden:
        return f"'{name}' gibt es hier bereits."
    return None


def scan_name_pruefen(name):
    # Diese Endungen liest scan_analysieren als Scan-Typ, ein Original
    # mit so einem Namen wuerde falsch einsortiert. Auch mit Nummer dahinter,
    # z.B. '_isoliert_2'.
    treffer = _ENDUNG.match(name)
    if treffer is not None or name.endswith("_genesungsverlauf"):
        endung = f"_{treffer['endung']}" if treffer is not None else "_genesungsverlauf"
        print("all filenames created by users cannot end with _isoliert, _marked, _vermessen or _genesungsverlauf")
        return f"Der Name darf nicht auf '{endung}' enden, auch nicht mit Nummer dahinter, das ist für bearbeitete Scans reserviert."
    return None


# ---------- Neue Scans ----------

def scan_dateien_sammeln(pfade) -> list:
    #Was beim Drag-and-Drop ankommt: ein Ordner oder einzelne Dateien. Nur
    #was zu einem Scan gehoert, Unterordner werden nicht durchsucht.
    dateien = []
    for pfad in map(Path, pfade):
        kandidaten = sorted(pfad.iterdir()) if pfad.is_dir() else [pfad]
        dateien += [d for d in kandidaten if d.is_file() and d.suffix.lower() in SCAN_ENDUNGEN]
    return dateien


def scan_dateien_pruefen(dateien) -> list:
    #Liste mit Fehlertexten, leer wenn der Scan so uebernommen werden kann
    dateien = [Path(d) for d in dateien]
    objs = [d for d in dateien if d.suffix.lower() == ".obj"]
    mtls = [d for d in dateien if d.suffix.lower() == ".mtl"]
    bilder = [d for d in dateien if d.suffix.lower() in k.BILD_ENDUNGEN]
    fehler = []

    if not objs:
        fehler.append("Es fehlt die .obj-Datei (das 3D-Modell).")
        print("no .obj file found")
    elif len(objs) > 1:
        fehler.append(f"Mehrere .obj-Dateien ausgewählt ({', '.join(d.name for d in objs)}), bitte nur eine.")
        print("too many .obj file, maximum 1")
    if not mtls:
        fehler.append("Es fehlt die .mtl-Datei (die Materialbeschreibung).")
        print("no .mtl file found")
    elif len(mtls) > 1:
        fehler.append(f"Mehrere .mtl-Dateien ausgewählt ({', '.join(d.name for d in mtls)}), bitte nur eine.")
        print("too many .mtl files, maximum 1")
    if not bilder:
        fehler.append("Es fehlt mindestens ein Texturbild (.png oder .jpg).")
        print("no texture found, please add at least 1")

    # Passen die Dateien auch zusammen? Die .obj nennt ihre .mtl, die .mtl
    # nennt ihre Bilder. Fehlt eins davon, laedt der Scan ohne Textur.
    if len(objs) == 1 and len(mtls) == 1:
        erwartet = verweise(objs[0], "mtllib")
        if erwartet and mtls[0].name not in erwartet:
            fehler.append(f"Die .obj erwartet '{', '.join(erwartet)}', ausgewählt ist aber '{mtls[0].name}'.")
    if len(mtls) == 1 and bilder:
        vorhanden = {b.name for b in bilder}
        fehlend = [b for b in verweise(mtls[0], "map_Kd") if b not in vorhanden]
        if fehlend:
            fehler.append(f"Die .mtl braucht noch diese Bilder: {', '.join(fehlend)}")

    return fehler


def verweise(datei, schluessel):
    #Dateinamen hinter 'schluessel' (mtllib / map_Kd), ohne Doppelte.
    #Optionen wie '-s 1 1 1' vor dem Namen werden uebersprungen, der Name
    #steht immer am Ende der Zeile.
    namen = []
    try:
        with open(datei, encoding="utf-8", errors="replace") as f:
            for zeile in f:
                teile = zeile.split()
                if len(teile) >= 2 and teile[0] == schluessel:
                    name = Path(teile[-1].replace("\\", "/")).name
                    if name not in namen:
                        namen.append(name)
    except OSError:
        pass
    return namen


def scan_importieren(patient_ordner, dateien, ordnername, meta) -> Path:
    #Kopiert die Dateien als neuen Original-Scan und schreibt die Angaben
    #dazu. Name und Dateien vorher pruefen. Geht etwas schief, kommt der
    #OSError zum Aufrufer.
    ziel = Path(patient_ordner) / "originale_scans" / ordnername
    #Ausserhalb vom try: gibt es den Ordner schon, darf er auf keinen Fall
    #unten beim Aufraeumen geloescht werden
    ziel.mkdir(parents=True)
    try:
        for d in dateien:
            shutil.copy2(d, ziel / Path(d).name)
        meta_schreiben(ziel, meta)
    except OSError:
        #Halb kopierten Ordner nicht liegen lassen, der wuerde sonst als
        #kaputte Untersuchung in der Zeitleiste auftauchen
        shutil.rmtree(ziel, ignore_errors=True)
        raise
    return ziel


# ---------- Papierkorb ----------

def papierkorb_ziel(root, scan_ordner, zeitstempel=None) -> Path:
    #Unter dem Zeitstempel bleibt der Pfad ab dem Root-Ordner erhalten,
    #also Patient/Typ/Scan. So sieht man im Dateimanager sofort, was das
    #war, und kann es von Hand zurueckschieben. Was zusammen geloescht
    #wird, bekommt denselben zeitstempel und liegt damit beieinander.
    root = Path(root)
    scan_ordner = Path(scan_ordner)
    try:
        darunter = scan_ordner.resolve().relative_to(root.resolve())
    except ValueError:
        #Scan liegt ausserhalb des Root-Ordners, dann nur sein Name
        darunter = Path(scan_ordner.name)

    ziel = root / k.PAPIERKORB_ORDNER / (zeitstempel or time.strftime("%Y-%m-%d_%H-%M-%S")) / darunter
    #Zweimal derselbe Scan in derselben Sekunde ist unwahrscheinlich,
    #aber ohne die Schleife wuerde der zweite IN den ersten geschoben
    nummer = 2
    while ziel.exists():
        ziel = ziel.with_name(f"{ziel.name}_{nummer}")
        nummer += 1
    return ziel
