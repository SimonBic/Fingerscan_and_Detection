import shutil

import pyvista as p_v
from pathlib import Path
import trimesh
import numpy as np
import vtk
from PIL import Image
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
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

    mit_skalaren = p_v.wrap(selector.GetOutput())
    werte = np.asarray(mit_skalaren["Selection"], dtype=float).copy()
    netz = mit_skalaren if mit_skalaren.is_all_triangles else mit_skalaren.triangulate()
    dreiecke = netz.faces.reshape(-1, 4)[:, 1:]

    # Teile des Scans, die mit der Linie gar nicht zusammenhaengen, sind
    # aussen. vtkSelectPolyData gibt ihnen das Vorzeichen von innen, dann
    # zaehlten sie zur Flaeche dazu. Am Original U6 sind das 4 lose Stuecke
    # mit zusammen 220 mm2, an einem Test mit zweitem Zylinder daneben kam
    # das Zehnfache heraus.
    n = netz.n_points
    kanten = np.vstack([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]]])
    _, stueck = connected_components(
        coo_matrix((np.ones(len(kanten)), (kanten[:, 0], kanten[:, 1])), shape=(n, n)), directed=False)
    start = int(np.argmin(np.linalg.norm(np.asarray(netz.points) - circle_points[0], axis=1)))
    an_der_linie = stueck == stueck[start]
    werte[~an_der_linie] = np.abs(werte[~an_der_linie])

    # Innen soll der kleinere Teil sein. vtkSelectPolyData schaetzt das nur
    # grob ueber die Zahl der Dreiecke, sind beide Teile etwa gleich gross,
    # liegt es daneben. An einem Testzylinder (Flaeche ueber den halben
    # Umfang) war innen der Rest mit 1493 mm2 statt der umrandeten 1377 mm2,
    # an einem isolierten Finger ginge das bei einer sehr grossen Flaeche
    # genauso. Deshalb hier nach dem Flaecheninhalt entscheiden und sonst das
    # Vorzeichen umdrehen, verglichen nur auf dem Stueck an der Linie.
    groesse = np.asarray(netz.compute_cell_sizes(length=False, area=True, volume=False)["Area"])
    dabei = an_der_linie[dreiecke[:, 0]]
    innen = werte[dreiecke].mean(axis=1) < 0
    if groesse[innen & dabei].sum() > groesse[~innen & dabei].sum():
        werte[an_der_linie] = -werte[an_der_linie]

    mit_skalaren["Selection"] = werte
    return mit_skalaren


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


def mess_flaeche(mit_skalaren, circle_points):
    #Die Flaeche fuer die Messwerte (Flaecheninhalt, Umfang, Anteil), genauer
    #als die von flaeche_aus_auswahl. Die schneidet am Nulldurchgang linear
    #durch jedes Dreieck, bei Dreiecken um 1 mm schneidet das Ecken und
    #Kruemmung der Linie ab. Dazu fuehrt VTK die Schleife entlang der
    #Dreieckskanten, und wo die von der Linie abweicht (bis 0,8 mm bei weit
    #auseinander gesetzten Punkten), bekommen einzelne Punkte das falsche
    #Vorzeichen. An Testformen mit bekannter Flaeche (Ebene, Zylinder, Kugel,
    #unregelmaessiges Netz wie ein Scan) waren das -1,8 bis +1,3 % bei der
    #Flaeche und -3,2 bis +3,5 % beim Umfang.
    #
    #Deshalb wird noch einmal geschnitten, auf einem Stueck Haut um die Linie,
    #zweimal verfeinert (jedes Dreieck in 16), mit der Linie alle 0,25 mm
    #abgetastet und auf die Haut gelegt. An denselben Formen -0,2 bis 0 % und
    #-1,1 bis 0 %. Die ganze Hand so zu verfeinern dauert bei einem Handscan
    #ueber 3 s.
    #
    #Angezeigt und gespeichert wird weiter die Flaeche von flaeche_aus_auswahl,
    #an deren Punkten haengt z.B. die Hoehe fuers Volumen ab Markierung.
    #'mit_skalaren' ist die Hand mit dem Selection-Feld (selection_skalare).
    #None, wenn nichts herauskommt, dann zaehlt die normale Flaeche.
    netz = mit_skalaren if mit_skalaren.is_all_triangles else mit_skalaren.triangulate()
    grob = np.asarray(netz["Selection"], dtype=float)
    dreiecke = netz.faces.reshape(-1, 4)
    nah = (grob[dreiecke[:, 1:]] < k.FLAECHE_MESS_RAND_MM).any(axis=1)
    if not nah.any():
        return None

    # Innen und ein Rand drumherum. Das Feld ist der Abstand im Raum, ein
    # Nachbarfinger knapp neben der Linie kaeme als eigene Insel mit, die
    # faellt ueber den Zusammenhang mit der Linie weg.
    stueck = p_v.PolyData(np.asarray(netz.points), dreiecke[nah].ravel())
    stueck.point_data["grob"] = grob
    stueck = stueck.clean(point_merging=False)
    stueck = stueck.connectivity("closest", closest_point=np.asarray(circle_points[0], dtype=float))

    # Die Linie zwischen den Klicks fein abtasten und auf die Haut legen
    schleife = np.vstack([circle_points, circle_points[:1]])
    teile = []
    for a, b in zip(schleife[:-1], schleife[1:]):
        anzahl = max(int(np.ceil(np.linalg.norm(b - a) / k.FLAECHE_MESS_LINIE_MM)), 1)
        teile.append(a + np.linspace(0.0, 1.0, anzahl, endpoint=False)[:, None] * (b - a))
    dicht = np.vstack(teile)
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(stueck)
    locator.BuildLocator()
    naechster = [0.0, 0.0, 0.0]
    zelle, teil, abstand2 = vtk.reference(0), vtk.reference(0), vtk.reference(0.0)
    for i in range(len(dicht)):
        locator.FindClosestPoint(dicht[i], naechster, zelle, teil, abstand2)
        dicht[i] = naechster
    dicht = dicht[np.r_[True, np.linalg.norm(np.diff(dicht, axis=0), axis=1) > 1e-9]]

    fein = stueck.subdivide(k.FLAECHE_MESS_VERFEINERN, subfilter="linear")
    mit_fein = selection_skalare(fein, dicht)
    # vtkSelectPolyData nimmt den kleineren Teil als innen. Auf dem Stueck
    # kann das der Rand draussen sein (grosse Flaeche, schmaler Rand), dann
    # umdrehen. Welche Seite innen ist, sagt das Feld der ganzen Hand an den
    # Punkten, die weit genug von der Linie weg sind.
    fein_wert = np.asarray(mit_fein["Selection"], dtype=float)
    grob_fein = np.asarray(fein["grob"], dtype=float)
    weit = np.abs(grob_fein) > k.FLAECHE_MESS_SEITE_MM
    if weit.any() and np.mean(np.sign(fein_wert[weit]) == np.sign(grob_fein[weit])) < 0.5:
        mit_fein["Selection"] = -fein_wert
    return flaeche_aus_auswahl(mit_fein)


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
            #Nur fuer die Messwerte, genauer an der Linie (siehe mess_flaeche)
            try:
                status["mess_flaeche"] = mess_flaeche(mit_skalaren, scan.points)
            except Exception as e:
                print(f"The finer area for the measured values failed, the normal one counts: {e}")
                status["mess_flaeche"] = None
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