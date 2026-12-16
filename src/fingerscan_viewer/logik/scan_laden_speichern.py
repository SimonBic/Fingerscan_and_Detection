#Scans laden, anzeigen und isolierte Finger samt Schnittwerten speichern.
#Kam frueher aus isolate_finger.py, wird aber auch von der Oberflaeche und
#den Debug-Skripten gebraucht, die mit dem Isolieren nichts zu tun haben.
#Damit das Laden schneller geht, fragt es zuerst den Speicher im RAM, dann
#den Zwischenspeicher auf der Platte und erst danach die OBJ, siehe
#scan_speicher.py.

import shutil
import threading
import time

import numpy as np
import pyvista as p_v
import trimesh
from pathlib import Path
from PIL import Image

import konstanten as k
from logik.patientenordner import freier_scan_ordner, name_vorschlag, scan_info_schreiben
from logik.scan_speicher import (
    AnzeigeTextur,
    SPEICHER,
    _quellen_stand,
    anzeige_textur_aus_datei,
    kopien,
    ladesperre,
    zwischenspeicher_lesen,
    zwischenspeicher_schreiben,
    zwischenspeicher_vorhanden)


# ---------- Laden und Anzeigen ----------

def _ersatz_farbe(material) -> tuple:
    farbe = getattr(material, "diffuse", None)
    if farbe is None:
        farbe = getattr(material, "main_color", [200, 200, 200, 255])
    return tuple(int(c) for c in farbe[:3])


def hole_textur_bild(material) -> Image.Image:
    # Manche Materialien haben kein Bild, nur eine Grundfarbe. Dann eben ein
    # einfarbiges Bild, damit das Teil trotzdem wie ein texturiertes laeuft.
    if material.image is not None:
        return material.image.convert("RGB")
    return Image.new("RGB", (8, 8), _ersatz_farbe(material))


def _deckkraft_aus_material(material):
    #Durchsichtige Teile (Volumen und Schnittebene eines vermessenen Scans)
    #haben ein kleines einfarbiges Materialbild mit Alphakanal, so schreibt
    #es vermessung_speichern._flaches_material. Den MTL-Eintrag "d" kennt
    #trimesh nicht. Nur kleine Bilder (unsere eigenen), die Texturen echter
    #Scans werden nie durchsichtig, auch wenn sie einen Alphakanal haben.
    bild = getattr(material, "image", None)
    if bild is None or max(bild.size) > k.DECKKRAFT_BILD_MAX:
        return None
    if bild.mode not in ("RGBA", "LA") and not (bild.mode == "P" and "transparency" in bild.info):
        return None
    alpha = np.asarray(bild.convert("RGBA"))[..., 3]
    deckkraft = float(alpha.mean()) / 255.0
    return deckkraft if deckkraft < 0.99 else None


def _textur_aus_material(material, scan_ordner) -> AnzeigeTextur:
    # Wie frueher p_v.Texture(np.array(hole_textur_bild(material))), nur
    # darf die Textur fuer die Anzeige kleiner sein. trimesh merkt sich die
    # Bilddatei, aus der holt to_array() spaeter die volle Aufloesung.
    if material.image is None:
        farbe = _ersatz_farbe(material)
        return AnzeigeTextur(np.array(hole_textur_bild(material)),
                             herkunft={"art": "farbe", "rgb": list(farbe)})
    datei = material.image.info.get("file_path")
    if datei and Path(datei).is_file():
        datei = Path(datei)
        try:
            relativ = datei.resolve().relative_to(Path(scan_ordner).resolve()).as_posix()
        except ValueError:
            relativ = str(datei)
        herkunft = {"art": "datei", "pfad": relativ}
        if max(material.image.size) > k.ANZEIGE_TEXTUR_MAX:
            return anzeige_textur_aus_datei(datei, herkunft)
        return AnzeigeTextur(np.array(hole_textur_bild(material)), herkunft=herkunft)
    # Woher das Bild kam, ist unbekannt: dann in voller Aufloesung wie
    # frueher, und dieser Scan bekommt keinen Zwischenspeicher
    return AnzeigeTextur(np.array(hole_textur_bild(material)))


def load_teilmeshe_mit_textur(obj_pfad) -> list:
    # obj_pfad ist der Ordner. Je Teilmesh kommt (pv_mesh, tex) zurueck, tex
    # ist None, wenn das Teil Vertex-Farben statt einer Textur hat. Die
    # Meshes gehoeren dem Aufrufer allein, er darf sie veraendern.
    obj_dateien = list(Path(obj_pfad).glob("*.obj"))
    if not obj_dateien:
        print(f"Keine OBJ-Datei gefunden in: {obj_pfad}")
        return []
    if len(obj_dateien) > 1:
        print(f"Mehrere OBJ-Dateien gefunden, nehme die erste: {obj_dateien}")

    start = time.perf_counter()
    # Solange hier geladen wird, faengt das Vorladen keinen neuen Scan an
    _vordergrund_beginnt()
    try:
        roh, woher = _roh_laden(obj_dateien[0])
    finally:
        _vordergrund_endet()
    ergebnis = kopien(roh)
    print(f"Erfolgreich geladen: {obj_dateien[0].name}, {len(ergebnis)} Teile, "
          f"{sum(teil.n_points for teil, _ in ergebnis)} Vertices gesamt "
          f"({woher}, {time.perf_counter() - start:.2f} s).")
    return ergebnis


# Laedt gerade jemand im Vordergrund (Viewer, Isolieren), wartet das
# Vorladen vor dem naechsten Scan, damit es dem nicht die Rechenzeit nimmt
_vordergrund_schloss = threading.Lock()
_vordergrund_anzahl = 0
_vordergrund_frei = threading.Event()
_vordergrund_frei.set()


def _vordergrund_beginnt():
    global _vordergrund_anzahl
    with _vordergrund_schloss:
        _vordergrund_anzahl += 1
        _vordergrund_frei.clear()


def _vordergrund_endet():
    global _vordergrund_anzahl
    with _vordergrund_schloss:
        _vordergrund_anzahl -= 1
        if _vordergrund_anzahl == 0:
            _vordergrund_frei.set()


def _obj_im_ordner(ordner):
    # Dieselbe Wahl wie in load_teilmeshe_mit_textur, sonst laedt das
    # Vorladen bei zwei OBJs im Ordner die falsche
    obj_dateien = list(Path(ordner).glob("*.obj"))
    return obj_dateien[0] if obj_dateien else None


def _roh_laden(obj, vorladen=False):
    # (roh, woher): die Vorlage aus dem Speicher, sonst aus dem
    # Zwischenspeicher, sonst aus der OBJ. Die Vorlage nie selbst
    # herausgeben, nur kopien(roh). Haelt das Schloss dieses Scans, laedt
    # das Vorladen ihn gerade, wird hier gewartet statt doppelt gelesen.
    with ladesperre(obj):
        roh = SPEICHER.holen(obj)
        if roh is not None:
            return roh, "aus dem Speicher"
        # Stand der Dateien VOR dem Lesen merken. Wird die OBJ waehrenddessen
        # ueberschrieben, passt der Stempel nicht mehr und beim naechsten Mal
        # wird neu gelesen, statt den alten Inhalt weiter zu zeigen.
        stand = SPEICHER._stand(obj)
        quellen = _quellen_stand(Path(obj))
        roh = zwischenspeicher_lesen(obj)
        woher = "aus dem Zwischenspeicher"
        if roh is None:
            roh = _aus_obj_lesen(obj)
            woher = "aus der OBJ"
            if vorladen:
                zwischenspeicher_schreiben(obj, roh, quellen)
            else:
                # Komprimieren dauert ein, zwei Sekunden, das soll das
                # Anzeigen nicht aufhalten
                threading.Thread(target=zwischenspeicher_schreiben, args=(obj, roh, quellen),
                                 daemon=True, name="Zwischenspeicher schreiben").start()
        SPEICHER.ablegen(obj, roh, verdraengen=not vorladen, stand=stand)
        return roh, woher


def _aus_obj_lesen(obj) -> list:
    # Das eigentliche Lesen, genau wie es immer war. Nur die Textur kommt
    # aus _textur_aus_material.
    geladen = trimesh.load(str(obj), process=False)
    teile = list(geladen.geometry.values()) if isinstance(geladen, trimesh.Scene) else [geladen]

    ergebnis = []
    for tmesh in teile:
        faces_vtk = np.hstack([np.full((len(tmesh.faces), 1), 3), tmesh.faces]).astype(np.int64)
        pv_mesh = p_v.PolyData(tmesh.vertices, faces_vtk)
        farben = getattr(tmesh.visual, "vertex_colors", None)
        uv = getattr(tmesh.visual, "uv", None)
        material = getattr(tmesh.visual, "material", None)

        if farben is not None and len(farben) == len(tmesh.vertices):
            pv_mesh.point_data["RGB"] = np.asarray(farben)[:, :3]
            tex = None
        elif uv is not None and material is not None:
            pv_mesh.active_texture_coordinates = np.asarray(uv)
            try:
                tex = _textur_aus_material(material, obj.parent)
            except Exception as e:
                print("Fehler beim Laden der Textur:", repr(e))
                continue
            deckkraft = _deckkraft_aus_material(material)
            if deckkraft is not None:
                # Nicht aktiv setzen, sonst wuerde das Teil danach eingefaerbt
                # statt mit seiner Textur gezeigt. Der Zwischenspeicher nimmt
                # Zellen-Arrays mit, die Deckkraft bleibt also auch dort.
                pv_mesh.cell_data.set_array(np.full(pv_mesh.n_cells, deckkraft, dtype=np.float32), "deckkraft")
        else:
            print("Teilmesh ohne Vertex-Farben und ohne UV/Textur gefunden, wird uebersprungen.")
            continue

        ergebnis.append((pv_mesh.compute_normals(point_normals=True, auto_orient_normals=True), tex))
    return ergebnis


class Vorlader:
    # Laedt beim Oeffnen eines Patienten seine Scans im Hintergrund in den
    # Speicher und legt fehlende Zwischenspeicher an. Danach ist ein Klick
    # in der Zeitleiste sofort da. Passt nicht mehr in den Speicher, wird
    # nur noch der Zwischenspeicher angelegt.

    def __init__(self):
        self._stopp = None

    def starten(self, scan_ordner):
        self.stoppen()
        stopp = threading.Event()
        self._stopp = stopp
        threading.Thread(target=self._laufen, args=(list(scan_ordner), stopp),
                         daemon=True, name="Scans vorladen").start()

    def stoppen(self):
        # Nicht warten: der laufende Scan wird noch fertig gelesen, danach
        # hoert der Faden von selbst auf
        if self._stopp is not None:
            self._stopp.set()
            self._stopp = None

    @staticmethod
    def _laufen(scan_ordner, stopp):
        start = time.perf_counter()
        geladen = 0
        for ordner in scan_ordner:
            # Laedt der Viewer gerade, erst danach weiter
            _vordergrund_frei.wait()
            if stopp.is_set():
                print("Preloading stopped, the patient was closed")
                return
            obj = _obj_im_ordner(ordner)
            if obj is None:
                continue
            try:
                if SPEICHER.enthaelt(obj):
                    # Schon im Speicher, z.B. gerade im Viewer geoeffnet.
                    # Fehlt nur noch der Zwischenspeicher, aus der Vorlage schreiben.
                    if not zwischenspeicher_vorhanden(obj):
                        quellen = _quellen_stand(Path(obj))
                        roh = SPEICHER.holen(obj)
                        if roh is not None:
                            zwischenspeicher_schreiben(obj, roh, quellen)
                    continue
                if not SPEICHER.platz_fuer_mehr():
                    # Speicher voll: wenigstens den Zwischenspeicher anlegen
                    if not zwischenspeicher_vorhanden(obj):
                        with ladesperre(obj):
                            quellen = _quellen_stand(Path(obj))
                            zwischenspeicher_schreiben(obj, _aus_obj_lesen(obj), quellen)
                    continue
                _roh_laden(obj, vorladen=True)
                # Nur zaehlen, was wirklich im Speicher liegt, ohne Platz
                # bleibt es beim Zwischenspeicher
                geladen += SPEICHER.enthaelt(obj)
            except Exception as e:
                # Ein kaputter Scan soll die anderen nicht aufhalten
                print(f"Preloading {Path(ordner).name} failed, it loads normally when clicked: {e!r}")
            time.sleep(k.VORLADEN_PAUSE_S)
        print(f"Preloading done: {geladen} of {len(scan_ordner)} scan(s) in memory after "
              f"{time.perf_counter() - start:.1f} s, {SPEICHER.belegt_mb():.0f} MB used")


def rendere_teile(plotter, teile: list) -> None:
    # EINE Stelle fuer die Darstellung - die Oberflaeche und die
    # Screenshots der Markierungserkennung muessen exakt gleich aussehen,
    # sonst gilt der dort eingemessene Schwellwert nicht mehr.
    for pv_mesh, tex in teile:
        #Eindeutiger Name je Mesh, daran erkennt die Stifterkennung die Fingermeshes
        name = f"{k.SCAN_TEIL_NAME}_{pv_mesh.memory_address}"
        if tex is not None and "deckkraft" in pv_mesh.cell_data:
            # Volumen und Schnittebene eines vermessenen Scans, durchsichtig
            plotter.add_mesh(pv_mesh, texture=tex, smooth_shading=False, name=name,
                             opacity=float(pv_mesh.cell_data["deckkraft"][0]))
        elif tex is not None:
            plotter.add_mesh(pv_mesh, texture=tex, smooth_shading=False, name=name)
        elif "RGB" in pv_mesh.point_data:
            plotter.add_mesh(pv_mesh, scalars="RGB", rgb=True, smooth_shading=True, name=name)
        else:
            plotter.add_mesh(pv_mesh, name=name)


# ---------- Speichern ----------

def speichere_isolierten_finger(scan_ordner_pfad: str, texture_teile_isoliert: list) -> Path:
    # Jeder isolierte Finger bekommt einen eigenen Ordner, auch wenn es aus
    # diesem Scan schon einen gibt (z.B. ein anderer Digitus). Name und
    # Herkunft stehen in der scan.json, den Namen gibt danach der Nutzer.
    scan_ordner = Path(scan_ordner_pfad)

    geometrien = {}
    for i, (pv_mesh, tex) in enumerate(texture_teile_isoliert):
        dreiecks_mesh = pv_mesh.triangulate()
        faces = dreiecks_mesh.faces.reshape(-1, 4)[:, 1:]

        if tex is not None:
            # Texturiertes Teil (JPG/PNG): echte Textur exportieren, damit die
            # volle Bildaufloesung erhalten bleibt (statt nur ein Farbwert pro Vertex).
            uv = np.asarray(dreiecks_mesh.active_texture_coordinates)
            tmesh = trimesh.Trimesh(vertices=dreiecks_mesh.points, faces=faces, process=False)
            tmesh.visual = trimesh.visual.texture.TextureVisuals(uv=uv, image=Image.fromarray(tex.to_array()))
        elif "RGB" in dreiecks_mesh.point_data:
            tmesh = trimesh.Trimesh(vertices=dreiecks_mesh.points, faces=faces,
                                    vertex_colors=np.asarray(dreiecks_mesh.point_data["RGB"]), process=False)
        else:
            print(f"Warnung: Teil {i} hat weder Textur noch Vertex-Farben, wird uebersprungen.")
            continue

        geometrien[f"teil_{i}"] = tmesh

    if not geometrien:
        raise ValueError("Keine gueltigen texturierten Teile zum Speichern gefunden.")

    # Erst anlegen, wenn es etwas zu speichern gibt
    ziel_ordner = freier_scan_ordner(scan_ordner, "isoliert")
    ziel_ordner.mkdir(parents=True)
    try:
        save_path = ziel_ordner / f"{ziel_ordner.name}.obj"
        trimesh.Scene(geometrien).export(str(save_path))
        scan_info_schreiben(ziel_ordner, "isoliert", scan_ordner, name_vorschlag(ziel_ordner, "isoliert"))
    except Exception:
        # Ein halber Ordner wuerde als kaputter Scan in der Zeitleiste stehen
        shutil.rmtree(ziel_ordner, ignore_errors=True)
        raise
    print(f"Isolierter Finger ({len(geometrien)} Materialien) gespeichert unter: {save_path}")
    return ziel_ordner


def isolate_finger_parameter_datei_pfad(scan_ordner: Path) -> Path:
    #Pfad zur Parameterdatei, siehe Ordnerstruktur.pdf
    return Path(scan_ordner).parent.parent / "pat_parameter" / "isolate_finger_parameter.txt"


def lade_isolate_finger_parameter(scan_ordner: Path) -> dict:
    #Aeltere Dateien haben noch die Werte vom Schnittellipsoid (radius_faktor,
    #unterschreitung, ...). Die passen zu nichts mehr und werden ignoriert,
    #was fehlt, kommt in isolate_finger vom Standard.
    pfad = isolate_finger_parameter_datei_pfad(scan_ordner)
    if not pfad.exists():
        return {}

    werte = {}
    for zeile in pfad.read_text().splitlines():
        name, _, wert = zeile.partition("=")
        if name.strip() in k.ISOLIEREN_STANDARD_WERTE:
            werte[name.strip()] = float(wert)
    return werte


def speichere_isolate_finger_parameter(scan_ordner: Path, **werte) -> Path:
    pfad = isolate_finger_parameter_datei_pfad(scan_ordner)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text("".join(f"{name}={wert}\n" for name, wert in werte.items()))
    return pfad
