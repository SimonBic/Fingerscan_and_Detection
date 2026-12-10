import shutil

import pyvista as p_v
from pathlib import Path
import trimesh
import numpy as np
import vtk
from PIL import Image 
import konstanten as k
from logik.patientenordner import freier_scan_ordner, name_vorschlag, scan_info_schreiben
from logik.scan_laden_speichern import load_teilmeshe_mit_textur as scan_teile_laden





def load_teilmeshe_mit_textur(obj_pfad: str):
    #obj_pfad ist die Liste der OBJs aus draw_main. Frueher stand hier ein
    #eigener zweiter Lader, jetzt derselbe wie ueberall, damit auch das
    #Einzeichnen den Speicher und den Zwischenspeicher nutzt. Wie bisher nur
    #die Teile mit Textur, Teile mit Vertex-Farben liess dieser Lader weg.
    teile = scan_teile_laden(Path(obj_pfad[0]).parent)
    return [(pv_mesh, tex) for pv_mesh, tex in teile
            if tex is not None and pv_mesh.active_texture_coordinates is not None]
 

def p_v_flaeche_zu_farbigem_obj(flaeche, farbe_rgb, landmarken, save_path):
    # VTK-Face-Format [3, i0,i1,i2, 3, i0,i1,i2, ...] -> (n,3) fuer trimesh
    faces = flaeche.faces.reshape(-1, 4)[:, 1:]
    tmesh = trimesh.Trimesh(vertices=flaeche.points, faces=faces, process=False)
    tmesh.remove_unreferenced_vertices() 

    farb_bild = Image.new("RGB", (64, 64), farbe_rgb)
 
    uv = np.full((len(tmesh.vertices), 2), 0.5)
 
    tmesh.visual = trimesh.visual.texture.TextureVisuals(uv=uv, image=farb_bild)

    geometrien = {"markierung": tmesh}
    geometrien.update(landmarken_als_kugeln(landmarken))   

    scene = trimesh.Scene(geometrien)                       
    scene.export(str(save_path))



def save_drawn_area(area, original_folder, farbenname, landmarken):
    #Jede Markierung bekommt einen eigenen Ordner neben den anderen, auch die
    #zweite vom selben Scan. Rueckgabe ist die gespeicherte .obj.
    if farbenname not in k.HEATMAPFARBEN:
        raise ValueError(f"Bitte korrekte Heatmapfarbe wählen: (rot, orange, gelb, grün)") 

    farbe = k.HEATMAPFARBEN[farbenname]
    original_folder = Path(original_folder)

    ziel_ordner = freier_scan_ordner(original_folder, "markiert")
    ziel_ordner.mkdir(parents=True)
    save_path = ziel_ordner / f"{ziel_ordner.name}.obj"
    try:
        p_v_flaeche_zu_farbigem_obj(area, farbe, landmarken, save_path)
        scan_info_schreiben(ziel_ordner, "markiert", original_folder, name_vorschlag(ziel_ordner, "markiert"))
    except Exception:
        #Ein halber Ordner wuerde als kaputter Scan in der Zeitleiste stehen
        shutil.rmtree(ziel_ordner, ignore_errors=True)
        raise

    print(f"Erfolgreich gespeichert unter dem Pfad: {save_path}")

    return save_path


def lese_markierungsfarbe(obj_pfad: Path) -> tuple:
    geladen = trimesh.load(str(obj_pfad), process=False, split_objects=True)
 
    if isinstance(geladen, trimesh.Scene):
        for name, geom in geladen.geometry.items():
            if name.startswith("landmark_"):
                continue
            bild = np.array(geom.visual.material.image.convert("RGB"))
            return tuple(int(c) for c in bild[0, 0])
        raise ValueError(f"Keine Flaechen-Geometrie (nur Landmarken?) in {obj_pfad} gefunden.")
 
    bild = np.array(geladen.visual.material.image.convert("RGB"))
    return tuple(int(c) for c in bild[0, 0])
 


def landmarken_picking_einrichten(plotter: p_v.Plotter, pfad_zeichnen_neu_starten):
    # Registriert die Tasten 1/2/3 fuer Landmarken-Picking auf dem
    # uebergebenen Plotter. 'pfad_zeichnen_neu_starten' ist eine
    # Funktion ohne Argumente, die enable_path_picking() erneut
    # aufruft (um nach dem Landmark-Setzen wiederr ins normale
    # Zeichnen zurueckzuschalten).
 
    # Gibt ein dict {name: 3d_punkt oder None} zurueck, das waehrend
    # der Sitzung befuellt wird.

    landmarken = {name: None for name in k.LANDMARK_NAMEN.values()} #Erstmal das leere dict aufstzen
 
    def landmark_setzen(name):
        def callback(point, picker):
            landmarken[name] = np.array(point)
            print(f"Landmark '{name}' gesetzt: {point.round(1)}")
 
            # nur EIN Klick fuer diesen Landmark - danach Picking
            # wieder deaktivieren und zurueck zum normalen Zeichnen
            plotter.disable_picking()
            pfad_zeichnen_neu_starten()
 
        return callback
 
    def taste_gedrueckt(name):
        def taste_callback():
            print(f"Landmark-Modus: naechster Linksklick setzt '{name}'")
            plotter.disable_picking()  # Pfad-Zeichnen kurz pausieren
            # picker="cell": das erste Dreieck unter der Maus, also die
            # sichtbare Seite. Der Standard (Punkt-Picker) nimmt den Netzpunkt
            # naechst am Strahl und erwischt so manchmal die Rueckseite.
            plotter.enable_point_picking(
                callback=landmark_setzen(name),
                left_clicking=True,
                picker="cell",
                use_picker=True,
                show_message=False,
                show_point=True,
                point_size=12,
                color="blue",
            )
        return taste_callback
 
    for taste, name in k.LANDMARK_NAMEN.items():
        plotter.add_key_event(taste, taste_gedrueckt(name))
 
    return landmarken


def landmarken_als_kugeln(landmarken: dict) -> dict:
    """Baut fuer jeden gesetzten Landmark eine kleine, einheitlich
    gefaerbte Kugel-Geometrie (trimesh), fuer den gemeinsamen Export
    mit der Markierungs-Flaeche."""
    bild = Image.new("RGB", (8, 8), k.LANDMARK_FARBE)
 
    kugeln = {}
    for name, position in landmarken.items():
        if position is None:
            continue
        kugel = trimesh.creation.icosphere(radius=k.LANDMARK_RADIUS, subdivisions=1)
        kugel.apply_translation(position)
        kugel.visual = trimesh.visual.texture.TextureVisuals(
            uv=np.full((len(kugel.vertices), 2), 0.5), image=bild
        )
        kugeln[f"landmark_{name}"] = kugel
 
    return kugeln


def selection_skalare(hand_mesh, circle_points):
    # Liefert das Mesh mit dem "Selection"-Array von vtkSelectPolyData:
    # ein VORZEICHENBEHAFTETER Abstand jedes Punktes zur eingezeichneten
    # Schleife (negativ = innerhalb). Der Nulldurchgang dieses Feldes ist
    # exakt die gemalte Linie - genau daran wird spaeter geschnitten.

    circle = np.vstack([
        circle_points,
        circle_points[0]
    ])

    vtk_points = vtk.vtkPoints()

    for point in circle:
        vtk_points.InsertNextPoint(point)

    selector = vtk.vtkSelectPolyData()

    selector.SetInputData(hand_mesh)
    selector.SetLoop(vtk_points)
    selector.SetEdgeSearchModeToDijkstra()
    selector.GenerateSelectionScalarsOn()
    selector.Update()

    return p_v.wrap(selector.GetOutput())


def get_hand_region(hand_mesh, circle_points):

    return selection_skalare(hand_mesh, circle_points)["Selection"] < 0


def schneide_flaeche_aus_loop(hand_mesh, circle_points):
    """Schneidet die eingezeichnete Flaeche EXAKT an der gemalten Linie aus.

    Anders als get_hand_region() + extract_faces_of_hand() werden Rand-
    dreiecke nicht ganz mitgenommen oder ganz verworfen, sondern von
    vtkClipPolyData am Nulldurchgang des Selection-Feldes zerschnitten.
    Es zaehlt also nur der Teil eines Dreiecks, der wirklich innerhalb
    der Markierung liegt.

    Gibt None zurueck, wenn die Schleife nicht sauber auf dem Mesh lag
    und nichts ausgewaehlt werden konnte."""

    return flaeche_aus_auswahl(selection_skalare(hand_mesh, circle_points))


def flaeche_aus_auswahl(mit_skalaren):
    #Zweite Haelfte von schneide_flaeche_aus_loop, wenn das Selection-Feld
    #schon da ist. Das Vermessen braucht das Feld beim Speichern noch einmal,
    #um die Hand selbst an derselben Linie einzufaerben.

    # invert=True -> alles UNTER dem Wert 0 behalten, also das Innere
    flaeche = mit_skalaren.clip_scalar(scalars="Selection", value=0.0, invert=True)

    if flaeche.n_cells == 0:
        return None

    # wirft die unreferenzierten Punkte des restlichen Meshes weg,
    # das "Selection"-Array bleibt dabei erhalten (wird fuer den
    # Umfang in messungen.umfang_der_schnittkante() gebraucht)
    return flaeche.clean()


def extract_faces_of_hand(hand_mesh, mask):

    faces = hand_mesh.faces.reshape(-1,4)

    neue_faces = []

    for face in faces:

        ids = face[1:]

        # Mindestens eine Ecke im vom Polygon in der Selection, wird dazu gepackt.
        if np.any(mask[ids]):
            neue_faces.append(ids)

    # Leere Maske: np.hstack wuerde an der Form (0,) scheitern, noch bevor
    # der n_points-Check der Aufrufer ueberhaupt greift.
    if not neue_faces:
        return p_v.PolyData()

    faces_array = np.array(neue_faces)

    vtk_faces = np.hstack([
        np.full((len(faces_array),1),3),
        faces_array
    ])

    return p_v.PolyData(
        hand_mesh.points,
        vtk_faces
    )

def draw_circle_on_scan(mesh, plotter: p_v.Plotter, path: Path, status, bei_flaeche_fertig=None):
    """'bei_flaeche_fertig' ist optional. Ohne sie verhaelt sich alles wie
    bisher: eine Flaeche wird gezeichnet und in 'status' abgelegt.

    Wird eine Funktion uebergeben, uebernimmt der Aufrufer das Anzeigen und
    Verbuchen der Flaeche, und das Zeichnen wird danach sofort fuer die
    NAECHSTE Flaeche neu scharf gemacht (Mehrfach-Vermessung)."""

    my_p_v_plotter = plotter

    hand_mesh = p_v.merge([teil for teil, textur in mesh])


    def line_done(scan):
        print(f"Fertig gemalt, du hast gesamt {scan.n_points} Punkte.")

        punkte = scan.points

        if len(punkte) < 3:
            return

        abstand = np.linalg.norm(punkte[0] - punkte[-1])

        if abstand < 1:
            geschlossene_punkte = np.vstack([punkte, punkte[0]])
            status["punkte_eingezeichnet"] = geschlossene_punkte

            mit_skalaren = selection_skalare(hand_mesh, scan.points)
            flaeche = flaeche_aus_auswahl(mit_skalaren)

            if flaeche is None:
                print("Die Schleife konnte nicht auf den Scan projiziert werden.")
                return

            #Das Feld fuer die ganze Hand merken, nicht nur die Flaeche. Beim
            #Speichern der Vermessung wird die Hand an genau dieser Linie
            #eingefaerbt. vtkSelectPolyData haelt Punktzahl und Reihenfolge,
            #ein Wert je Punkt von hand_mesh. Die Punkte sind fuer alle
            #Flaechen einer Sitzung dasselbe Array, keine Kopie.
            status["auswahl"] = np.asarray(mit_skalaren["Selection"])
            status["auswahl_punkte"] = hand_mesh.points

            #Liste, weil der Stift-Weg mehrere Bereiche liefern kann.
            #Von Hand gemalt ist es immer genau einer.
            status["flaeche"] = [flaeche]
            print("Kreis geschlossen!")

            if bei_flaeche_fertig is None:
                my_p_v_plotter.add_mesh(flaeche, color="red", opacity=1)
                return

            bei_flaeche_fertig(flaeche)

            # Wichtig: enable_path_picking sammelt die gepickten Punkte in
            # einer Closure-Liste, die ueber die gesamte Lebensdauer EINES
            # Aufrufs weiterlaeuft. Ohne Neustart wuerde die naechste Flaeche
            # an diese hier angehaengt. disable + enable legt eine frische
            # Liste an - dasselbe macht der Landmark-Callback oben schon.
            path_picking_starten()
            return

    
    def path_picking_starten():
        my_p_v_plotter.disable_picking()
        my_p_v_plotter.enable_path_picking(
            callback=line_done,
            color="blue",
            line_width=5,
            show_path=True)

    for teil, textur in mesh:
        my_p_v_plotter.add_mesh(teil, texture=textur, smooth_shading=True)

    status["landmarken"] = landmarken_picking_einrichten(my_p_v_plotter, path_picking_starten)

    path_picking_starten()
    
    

def draw_main(path_to_directory: str, plotter: p_v.Plotter, status, bei_flaeche_fertig=None):
    path_to_directory = Path(path_to_directory)
    obj_files = list(path_to_directory.glob("*.obj"))

    texture_teile = load_teilmeshe_mit_textur(obj_files)

    draw_circle_on_scan(texture_teile, plotter, path_to_directory, status, bei_flaeche_fertig)

    # if drawn_flaeche is not None:
    #     speichern_frage = input("Markierung speichern? (y / n)")
    #     farben_frage = input("Welche Fabre soll für die Heatmap gewählt werden? (rot / orange / gelb / grün)")
    #     if speichern_frage == "y":
            
    #path_marked_area = save_drawn_area(drawn_flaeche, path_to_directory, "grün", landmarken)
    #return drawn_flaeche, landmarken
        # heatmap_frage = input("zu 2D transformieren? (y / n)")
        # if heatmap_frage == "y":
    #     heatmap2D_to_3D(drawn_flaeche, landmarken, path_marked_area)