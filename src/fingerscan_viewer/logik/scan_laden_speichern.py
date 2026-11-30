#Scans laden, anzeigen und isolierte Finger samt Schnittwerten speichern.
#Kam frueher aus isolate_finger.py, wird aber auch von der Oberflaeche und
#den Debug-Skripten gebraucht, die mit dem Isolieren nichts zu tun haben.

import numpy as np
import pyvista as p_v
import trimesh
from pathlib import Path
from PIL import Image

import konstanten as k


# ---------- Laden und Anzeigen ----------

def hole_textur_bild(material) -> Image.Image:
    # Manche Materialien haben kein Bild, nur eine Grundfarbe. Dann eben ein
    # einfarbiges Bild, damit das Teil trotzdem wie ein texturiertes laeuft.
    if material.image is not None:
        return material.image.convert("RGB")
    farbe = getattr(material, "diffuse", None)
    if farbe is None:
        farbe = getattr(material, "main_color", [200, 200, 200, 255])
    return Image.new("RGB", (8, 8), tuple(int(c) for c in farbe[:3]))


def load_teilmeshe_mit_textur(obj_pfad) -> list:
    # obj_pfad ist der Ordner. Je Teilmesh kommt (pv_mesh, tex) zurueck, tex
    # ist None, wenn das Teil Vertex-Farben statt einer Textur hat.
    obj_dateien = list(Path(obj_pfad).glob("*.obj"))
    if not obj_dateien:
        print(f"Keine OBJ-Datei gefunden in: {obj_pfad}")
        return []
    if len(obj_dateien) > 1:
        print(f"Mehrere OBJ-Dateien gefunden, nehme die erste: {obj_dateien}")

    geladen = trimesh.load(str(obj_dateien[0]), process=False)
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
                tex = p_v.Texture(np.array(hole_textur_bild(material)))
            except Exception as e:
                print("Fehler beim Laden der Textur:", repr(e))
                continue
        else:
            print("Teilmesh ohne Vertex-Farben und ohne UV/Textur gefunden, wird uebersprungen.")
            continue

        ergebnis.append((pv_mesh.compute_normals(point_normals=True, auto_orient_normals=True), tex))

    print(f"Erfolgreich geladen: {obj_dateien[0].name}, {len(ergebnis)} Teile, "
          f"{sum(teil.n_points for teil, _ in ergebnis)} Vertices gesamt.")
    return ergebnis


def rendere_teile(plotter, teile: list) -> None:
    # EINE Stelle fuer die Darstellung - die Oberflaeche und die
    # Screenshots der Markierungserkennung muessen exakt gleich aussehen,
    # sonst gilt der dort eingemessene Schwellwert nicht mehr.
    for pv_mesh, tex in teile:
        #Eindeutiger Name je Mesh, daran erkennt die Stifterkennung die Fingermeshes
        name = f"{k.SCAN_TEIL_NAME}_{pv_mesh.memory_address}"
        if tex is not None:
            plotter.add_mesh(pv_mesh, texture=tex, smooth_shading=False, name=name)
        elif "RGB" in pv_mesh.point_data:
            plotter.add_mesh(pv_mesh, scalars="RGB", rgb=True, smooth_shading=True, name=name)
        else:
            plotter.add_mesh(pv_mesh, name=name)


# ---------- Speichern ----------

def speichere_isolierten_finger(scan_ordner_pfad: str, texture_teile_isoliert: list,
                                ersetzen_erlaubt=None) -> Path | None:
    # Je Scan gibt es hoechstens einen isolierten Finger. Liegt schon einer da,
    # entscheidet ersetzen_erlaubt(ziel_ordner): True = der Aufrufer hat den
    # alten weggeraeumt, neu speichern. False = alten behalten, dann wird hier
    # nichts geschrieben und None zurueckgegeben.
    scan_ordner = Path(scan_ordner_pfad)
    isolierte_scans_ordner = scan_ordner.parent.parent / "isolierte_scans"
    isolierte_scans_ordner.mkdir(exist_ok=True)

    ziel_name = scan_ordner.name + "_isoliert"
    ziel_ordner = isolierte_scans_ordner / ziel_name
    if ziel_ordner.exists() and ersetzen_erlaubt is not None and not ersetzen_erlaubt(ziel_ordner):
        print(f"Isolated finger {ziel_name} already exists and is kept, the new one is not saved")
        return None
    ziel_ordner.mkdir(exist_ok=True)
    save_path = ziel_ordner / f"{ziel_name}.obj"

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

    trimesh.Scene(geometrien).export(str(save_path))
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
