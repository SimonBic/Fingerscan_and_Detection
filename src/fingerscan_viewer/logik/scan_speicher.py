#Damit Scans schneller laden, in drei Teilen:
#1. Anzeige-Textur: der Viewer bekommt hoechstens ANZEIGE_TEXTUR_MAX Pixel,
#   to_array() liefert aber weiter die volle Aufloesung aus der Bilddatei.
#2. Zwischenspeicher auf der Platte: die fertig aufbereiteten Meshes eines
#   Scans als komprimierte Rohdaten in seinem Ordner. Bitgenau dieselben
#   Meshes wie aus der OBJ, nur ohne den Text Zahl fuer Zahl zu lesen.
#3. Speicher im RAM: geladene Scans bleiben dort, wer einen haben will,
#   bekommt immer eine eigene Kopie der Meshes. pyvista veraendert ein Mesh
#   beim Anzeigen, die Vorlage im Speicher muss unberuehrt bleiben.
#Ohne Qt. Das eigentliche Laden aus der OBJ und das Vorladen stehen in
#scan_laden_speichern.py.

import io
import json
import os
import threading
from collections import OrderedDict
from pathlib import Path

import numpy as np
import pyvista as p_v
from PIL import Image

import konstanten as k


# ---------- Anzeige-Textur ----------

class AnzeigeTextur(p_v.Texture):
    #Eine pyvista-Textur, die auch kleiner sein darf als das Bild dahinter.
    #bild_pfad: die Bilddatei in voller Aufloesung, nur gesetzt, wenn die
    #Textur verkleinert wurde. Dann holt to_array() das volle Bild von dort,
    #sonst ist alles wie bei einer normalen Textur.
    #herkunft: wie sich die Textur beim Laden aus dem Zwischenspeicher wieder
    #bauen laesst, {"art": "datei", "pfad": ...} oder {"art": "farbe", "rgb": ...}.
    #None, wenn das nicht geht, dann bekommt der Scan keinen Zwischenspeicher.

    def __init__(self, uinput=None, bild_pfad=None, herkunft=None, **kwargs):
        super().__init__(uinput, **kwargs)
        self.bild_pfad = bild_pfad
        self.herkunft = herkunft

    @property
    def verkleinert(self):
        return self.bild_pfad is not None

    def to_array(self):
        # Speichern, Farberkennung und Pipette rufen das auf und bekommen so
        # weiter die volle Aufloesung
        if self.bild_pfad is None:
            return super().to_array()
        return volles_bild(self.bild_pfad)

    def volle_textur(self):
        # Fuer die Stift-Erkennung, die ist auf Aufnahmen in voller
        # Aufloesung eingemessen
        return p_v.Texture(self.to_array()) if self.verkleinert else self

    def kopie(self):
        # Eigenes Texturobjekt auf dieselben Pixel, ohne sie zu kopieren.
        # VTK haelt eine Textur je Fenster auf der Grafikkarte, zwei Viewer
        # mit demselben Objekt wuerden sie sich gegenseitig verdraengen.
        neu = AnzeigeTextur(bild_pfad=self.bild_pfad, herkunft=self.herkunft)
        neu._from_image_data(self.GetInput())
        return neu


def anzeige_textur_aus_datei(pfad, herkunft):
    #Textur aus einer Bilddatei, groesser als ANZEIGE_TEXTUR_MAX wird
    #verkleinert. Ein JPG laesst sich dabei gleich in halber oder viertel
    #Groesse entpacken, das geht schneller als ganz entpacken und verkleinern.
    groesst = k.ANZEIGE_TEXTUR_MAX
    with Image.open(pfad) as bild:
        if max(bild.size) <= groesst:
            return AnzeigeTextur(np.array(bild.convert("RGB")), herkunft=herkunft)
        bild.draft("RGB", (groesst, groesst))
        klein = bild.convert("RGB")
    if max(klein.size) > groesst:
        # PNG (z.B. ein isolierter Finger) kann nicht kleiner entpackt werden.
        # Bei einem glatten Vielfachen wie 8192 -> 4096 ist reduce zehnmal
        # schneller als thumbnail und mittelt dabei je 2 x 2 Pixel.
        if max(klein.size) % groesst == 0:
            klein = klein.reduce(max(klein.size) // groesst)
        else:
            klein.thumbnail((groesst, groesst), Image.Resampling.BILINEAR)
    return AnzeigeTextur(np.array(klein), bild_pfad=Path(pfad), herkunft=herkunft)


# Das zuletzt gebrauchte Bild in voller Aufloesung. Die Pipette fragt bei
# jedem Klick, das Bild jedes Mal neu zu entpacken waere spuerbar.
_volles_schloss = threading.Lock()
_volles_zuletzt = None          # (schluessel, array)


def volles_bild(pfad):
    #Das Bild in voller Aufloesung als RGB-Array, genau wie es die Textur
    #frueher in sich hatte. Immer eine eigene Kopie, falls jemand es aendert.
    global _volles_zuletzt
    stand = os.stat(pfad)
    schluessel = (str(pfad), stand.st_size, stand.st_mtime_ns)
    with _volles_schloss:
        if _volles_zuletzt is not None and _volles_zuletzt[0] == schluessel:
            return _volles_zuletzt[1].copy()
    with Image.open(pfad) as bild:
        array = np.array(bild.convert("RGB"))
    with _volles_schloss:
        _volles_zuletzt = (schluessel, array)
    return array.copy()


def volles_bild_vergessen():
    global _volles_zuletzt
    with _volles_schloss:
        _volles_zuletzt = None


# ---------- Zwischenspeicher auf der Platte ----------

# Welche aktiven Arrays ein Mesh hat. Nach dem Lesen muessen sie wieder genau
# so gesetzt sein, sonst sieht das Mesh im Viewer anders aus.
_PUNKT_AKTIV = ("scalars", "vectors", "normals", "texture_coordinates")
_ZELLE_AKTIV = ("scalars", "vectors", "normals")


def _quellen_stand(obj):
    #Woran sich erkennen laesst, ob sich der Scan seit dem Zwischenspeichern
    #geaendert hat: Groesse und Aenderungszeit von OBJ und MTL
    dateien = [obj] + sorted(obj.parent.glob("*.mtl"))
    stand = []
    for datei in dateien:
        info = datei.stat()
        stand.append([datei.name, info.st_size, info.st_mtime_ns])
    return stand


def _mesh_zerlegen(mesh, praefix):
    #(arrays, beschreibung) zum Speichern, None wenn das Mesh etwas hat, das
    #hier nicht mitkaeme. Dann bekommt der Scan lieber keinen Zwischenspeicher.
    if mesh.n_verts or mesh.n_lines or mesh.n_strips or len(mesh.field_data.keys()):
        return None
    flaechen = mesh.faces
    if flaechen.size and flaechen.max() < np.iinfo(np.int32).max:
        flaechen = flaechen.astype(np.int32)
    arrays = {f"{praefix}punkte": mesh.points, f"{praefix}flaechen": flaechen}
    beschreibung = {"punkt": [], "zelle": [], "punkt_aktiv": {}, "zelle_aktiv": {}}
    for nummer, name in enumerate(mesh.point_data.keys()):
        arrays[f"{praefix}p{nummer}"] = mesh.point_data[name]
        beschreibung["punkt"].append(name)
    for nummer, name in enumerate(mesh.cell_data.keys()):
        arrays[f"{praefix}z{nummer}"] = mesh.cell_data[name]
        beschreibung["zelle"].append(name)
    for art in _PUNKT_AKTIV:
        beschreibung["punkt_aktiv"][art] = getattr(mesh.point_data, f"active_{art}_name")
    for art in _ZELLE_AKTIV:
        beschreibung["zelle_aktiv"][art] = getattr(mesh.cell_data, f"active_{art}_name")
    return arrays, beschreibung


def _mesh_bauen(daten, praefix, beschreibung):
    mesh = p_v.PolyData(daten[f"{praefix}punkte"], daten[f"{praefix}flaechen"])
    for nummer, name in enumerate(beschreibung["punkt"]):
        mesh.point_data[name] = daten[f"{praefix}p{nummer}"]
    for nummer, name in enumerate(beschreibung["zelle"]):
        mesh.cell_data[name] = daten[f"{praefix}z{nummer}"]
    # Erst alle Arrays, dann die aktiven setzen. Das Hinzufuegen kann selbst
    # ein Array aktiv machen, am Ende soll es genau wie vorher sein.
    for attribute, aktive in ((mesh.point_data, beschreibung["punkt_aktiv"]),
                              (mesh.cell_data, beschreibung["zelle_aktiv"])):
        for art, name in aktive.items():
            if getattr(attribute, f"active_{art}_name") != name:
                setattr(attribute, f"active_{art}_name", name)
    return mesh


def zwischenspeicher_schreiben(obj, roh, quellen=None):
    #roh: [(mesh, textur)] wie aus der OBJ gelesen, unveraendert. Gibt True
    #zurueck, wenn geschrieben wurde. Schlaegt etwas fehl, bleibt es beim
    #langsamen Laden, kaputt geht dabei nichts.
    #quellen: _quellen_stand(obj) von VOR dem Lesen. Erst danach genommen,
    #bekam ein alter Inhalt den Stempel einer gerade neu geschriebenen OBJ
    #(z.B. ein 3D-Verlauf, der ueberschrieben wird, waehrend das Vorladen ihn
    #liest) und blieb so fuer immer im Zwischenspeicher.
    obj = Path(obj)
    quellen = _quellen_stand(obj) if quellen is None else quellen
    ziel = obj.parent / k.ZWISCHENSPEICHER_DATEI
    arrays = {}
    teile = []
    for nummer, (mesh, textur) in enumerate(roh):
        zerlegt = _mesh_zerlegen(mesh, f"t{nummer}_")
        if zerlegt is None:
            print(f"Scan {obj.parent.name} gets no fast-load file, a mesh part has unusual cells")
            return False
        if textur is None:
            textur_info = {"art": "keine"}
        elif getattr(textur, "herkunft", None) is not None:
            textur_info = textur.herkunft
        else:
            print(f"Scan {obj.parent.name} gets no fast-load file, a texture could not be traced to its file")
            return False
        arrays.update(zerlegt[0])
        teile.append({"mesh": zerlegt[1], "textur": textur_info})

    # Erst unter einem eigenen Namen schreiben, dann in einem Schritt
    # umbenennen. So liest niemand eine halb geschriebene Datei. Geschrieben
    # wird neben dem Scan-Ordner, nicht darin: unter Windows laesst sich ein
    # Ordner mit einer offenen Datei nicht verschieben, 'Scan loeschen'
    # schluege genau in diesem Moment fehl.
    zwischen = obj.parent.parent / f".{obj.parent.name}{ziel.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    try:
        info = {"version": k.ZWISCHENSPEICHER_VERSION, "quellen": quellen, "teile": teile}
        arrays["__info__"] = np.array(json.dumps(info))
        with open(zwischen, "wb") as datei:
            np.savez_compressed(datei, **arrays)
        os.replace(zwischen, ziel)
    except OSError as e:
        print(f"Fast-load file for {obj.parent.name} could not be written, loading stays slow there: {e}")
        try:
            zwischen.unlink()
        except OSError:
            pass
        return False
    print(f"Fast-load file written for {obj.parent.name}")
    return True


def _datei_lesen(datei):
    #In einem Zug einlesen und gleich wieder schliessen, dann ist die Datei
    #nicht offen, falls der Scan in diesem Moment verschoben wird
    return np.load(io.BytesIO(Path(datei).read_bytes()), allow_pickle=False)


def zwischenspeicher_vorhanden(obj):
    #Nur ob es eine passende Datei gibt, ohne die Meshes zu bauen
    datei = Path(obj).parent / k.ZWISCHENSPEICHER_DATEI
    if not datei.is_file():
        return False
    try:
        with _datei_lesen(datei) as daten:
            info = json.loads(str(daten["__info__"]))
        return info.get("version") == k.ZWISCHENSPEICHER_VERSION and info.get("quellen") == _quellen_stand(Path(obj))
    except Exception:
        return False


def zwischenspeicher_lesen(obj):
    #[(mesh, textur)] wie beim Lesen aus der OBJ, oder None, wenn es keine
    #passende Datei gibt. Dann wird ganz normal aus der OBJ gelesen.
    obj = Path(obj)
    datei = obj.parent / k.ZWISCHENSPEICHER_DATEI
    if not datei.is_file():
        return None
    try:
        with _datei_lesen(datei) as daten:
            info = json.loads(str(daten["__info__"]))
            if info.get("version") != k.ZWISCHENSPEICHER_VERSION:
                print(f"Fast-load file of {obj.parent.name} is from an older version, reading the OBJ")
                return None
            if info.get("quellen") != _quellen_stand(obj):
                print(f"Scan {obj.parent.name} changed since its fast-load file was written, reading the OBJ")
                return None
            roh = []
            for nummer, teil in enumerate(info["teile"]):
                mesh = _mesh_bauen(daten, f"t{nummer}_", teil["mesh"])
                roh.append((mesh, _textur_bauen(obj.parent, teil["textur"])))
        return roh
    except Exception as e:
        # Kaputte oder fremde Datei: lieber langsam laden als gar nicht
        print(f"Fast-load file of {obj.parent.name} could not be read, reading the OBJ: {e!r}")
        return None


def _textur_bauen(scan_ordner, textur_info):
    art = textur_info.get("art")
    if art == "keine":
        return None
    if art == "farbe":
        rgb = tuple(int(c) for c in textur_info["rgb"])
        return AnzeigeTextur(np.array(Image.new("RGB", (8, 8), rgb)), herkunft=textur_info)
    if art == "datei":
        pfad = Path(scan_ordner) / textur_info["pfad"]
        return anzeige_textur_aus_datei(pfad, textur_info)
    raise ValueError(f"unknown texture kind {art!r}")


# ---------- Speicher im RAM ----------

def _belegt_bytes(roh):
    gesamt = 0
    for mesh, textur in roh:
        gesamt += mesh.actual_memory_size * 1024
        if textur is not None:
            gesamt += textur.GetInput().GetActualMemorySize() * 1024
    return gesamt


def kopien(roh):
    #Was ein Aufrufer bekommt: eigene Meshes, eigene Texturobjekte auf
    #dieselben Pixel. Die Vorlage im Speicher bleibt unberuehrt.
    return [(mesh.copy(deep=True), textur.kopie() if textur is not None else None)
            for mesh, textur in roh]


class ScanSpeicher:
    #Geladene Scans, die zuletzt gebrauchten bleiben. Ist er voll, fliegt der
    #am laengsten nicht gebrauchte raus. Ein Scan gilt nur, solange seine
    #OBJ dieselbe Groesse und Aenderungszeit hat.

    def __init__(self, max_bytes):
        self.max_bytes = max_bytes
        self._schloss = threading.Lock()
        self._eintraege = OrderedDict()     # pfad -> (stand, roh, bytes)
        self._belegt = 0

    @staticmethod
    def _stand(obj):
        info = Path(obj).stat()
        return info.st_size, info.st_mtime_ns

    def holen(self, obj):
        #Die Vorlage, nicht kopiert. Aufrufer geben nur kopien(...) weiter.
        schluessel = str(Path(obj).resolve())
        try:
            stand = self._stand(obj)
        except OSError:
            stand = None
        with self._schloss:
            eintrag = self._eintraege.get(schluessel)
            if eintrag is None:
                return None
            if eintrag[0] != stand:
                self._entfernen(schluessel)
                return None
            self._eintraege.move_to_end(schluessel)
            return eintrag[1]

    def enthaelt(self, obj):
        return self.holen(obj) is not None

    def ablegen(self, obj, roh, verdraengen=True, stand=None):
        #verdraengen=False beim Vorladen: nur wenn noch Platz ist, sonst
        #wuerde das Vorladen die Scans hinauswerfen, die gerade gebraucht werden
        #stand: _stand(obj) von VOR dem Lesen, aus demselben Grund wie bei
        #zwischenspeicher_schreiben
        schluessel = str(Path(obj).resolve())
        if stand is None:
            try:
                stand = self._stand(obj)
            except OSError:
                return False
        groesse = _belegt_bytes(roh)
        with self._schloss:
            if groesse > self.max_bytes:
                return False
            self._entfernen(schluessel)
            if not verdraengen and self._belegt + groesse > self.max_bytes:
                return False
            while self._eintraege and self._belegt + groesse > self.max_bytes:
                self._entfernen(next(iter(self._eintraege)))
            self._eintraege[schluessel] = (stand, roh, groesse)
            self._belegt += groesse
            return True

    def platz_fuer_mehr(self):
        with self._schloss:
            return self._belegt < self.max_bytes

    def veraltete_entfernen(self):
        #Scans, die geloescht oder geaendert wurden, geben ihren Platz frei
        with self._schloss:
            schluessel_liste = list(self._eintraege)
        for schluessel in schluessel_liste:
            self.holen(schluessel)

    def leeren(self):
        with self._schloss:
            self._eintraege.clear()
            self._belegt = 0

    def belegt_mb(self):
        with self._schloss:
            return self._belegt / 1024 / 1024

    def _entfernen(self, schluessel):
        # Nur mit gehaltenem Schloss aufrufen
        eintrag = self._eintraege.pop(schluessel, None)
        if eintrag is not None:
            self._belegt -= eintrag[2]


SPEICHER = ScanSpeicher(k.SCAN_SPEICHER_MAX_MB * 1024 * 1024)


# Je Scan ein Schloss: laedt das Vorladen gerade genau diesen Scan, wartet
# der Viewer darauf, statt ihn ein zweites Mal zu lesen
_sperren_schloss = threading.Lock()
_sperren = {}


def ladesperre(obj):
    schluessel = str(Path(obj).resolve())
    with _sperren_schloss:
        return _sperren.setdefault(schluessel, threading.Lock())
