from pathlib import Path
import numpy as np
import trimesh
import pyvista as p_v
from scipy.spatial import cKDTree
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

import konstanten as k
from logik.patientenordner import scan_info_schreiben
from logik.vermessung_speichern import _als_trimesh, _flaches_material, _ganze_dreiecke, _hand_geometrien



def farb_prioritaet(farbe_rgb: tuple) -> int:
    return k.FARB_PRIORITAET.get(farbe_rgb, -1)


#Frueher wurde die Nagelmitte angeklickt und die Richtung per PCA aus der
#Umgebung geschaetzt. Das kam an echten Fingern manchmal umgedreht raus
#(falsche Seite), und 2 mm daneben geklickt drehte schon um ~16 Grad. Jetzt
#dreht der Nutzer den Finger selbst, bis der Nagel im Oval liegt. Die Kamera
#kreist dabei waagerecht um die Fingerachse (z), Winkel und Hoehe der Kamera
#sind dann direkt Richtung und Hoehe der Nagelmitte.

def nagel_oval(abstand: float) -> p_v.PolyData:
    #Ellipse fuer die Kamera bei Winkel 0, also Blick entlang -x. Breite
    #entlang y (im Bild waagerecht), Hoehe entlang z. Liegt bei x = abstand,
    #also vor dem Finger, gedreht wird sie spaeter ueber user_matrix.
    t = np.linspace(0, 2 * np.pi, 97)[:-1]
    punkte = np.column_stack([
        np.full_like(t, abstand),
        k.GENESUNG_OVAL_BREITE_MM / 2 * np.cos(t),
        k.GENESUNG_OVAL_HOEHE_MM / 2 * np.sin(t)])
    return p_v.lines_from_points(np.vstack([punkte, punkte[:1]]))


def _drehung_z(winkel: float) -> np.ndarray:
    c, s = np.cos(winkel), np.sin(winkel)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def nagel_ansicht(winkel: float, hoehe: float, abstand: float) -> tuple:
    #Kamera (Position, Brennpunkt, oben) und user_matrix des Ovals fuer
    #Winkel (Bogenmass) und Hoehe. Die Kamera bleibt immer waagerecht und
    #schaut auf die Fingerachse, das Oval faehrt mit und steht so im Bild
    #fest. Weg genug, dass nichts vom Finger hinter der Kamera liegt.
    richtung = np.array([np.cos(winkel), np.sin(winkel), 0.0])
    brennpunkt = np.array([0.0, 0.0, hoehe])
    kamera = (tuple(brennpunkt + (abstand + 100.0) * richtung), tuple(brennpunkt), (0.0, 0.0, 1.0))
    matrix = np.eye(4)
    matrix[:3, :3] = _drehung_z(winkel)
    matrix[2, 3] = hoehe
    return kamera, matrix


def ausrichtung_aus_ansicht(winkel: float, hoehe: float) -> tuple:
    #Liegt der Nagel im Oval, zeigt er zur Kamera, also in Richtung Winkel,
    #und seine Mitte liegt auf der Hoehe. Gedreht wird er auf +Y, die
    #Nagelmitte kommt auf z = 0. So passen alle Finger aufeinander.
    R = rotationsmatrix_um_z_fuer_nagel_ausrichtung(np.array([np.cos(winkel), np.sin(winkel), 0.0]))
    return R, -hoehe


def rotationsmatrix_um_z_fuer_nagel_ausrichtung(normale: np.ndarray) -> np.ndarray:
    # Rotationsmatrix um die Z-Achse, die die (XY-Projektion der)
    # Nagel-Normale exakt auf die positive Y-Achse dreht

    winkel_aktuell = np.arctan2(normale[1], normale[0])
    winkel_korrektur = np.pi / 2 - winkel_aktuell
    c, s = np.cos(winkel_korrektur), np.sin(winkel_korrektur)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def lade_markierung(obj_pfad: Path) -> np.ndarray:
    geladen = trimesh.load(str(obj_pfad), process=False, split_objects=True)

    if isinstance(geladen, trimesh.Scene):
        alle_punkte = [
            geom.vertices for name, geom in geladen.geometry.items()
            if not name.startswith("landmark_")
        ]
        if not alle_punkte:
            raise ValueError(f"{obj_pfad} enthaelt keine Flaechen-Geometrie.")
        return np.vstack(alle_punkte)

    return geladen.vertices


def lade_markierung_mesh(obj_pfad: Path) -> tuple:
    #Wie lade_markierung, aber mit den Dreiecken, die Punkte allein reichen
    #nicht fuer eine lueckenlose Flaeche. Alle Geometrien ausser den
    #Landmarken kommen in ein Netz, die Dreiecke werden dafuer verschoben.
    #Rueckgabe: punkte (n, 3) und dreiecke (m, 3), m kann 0 sein.
    geladen = trimesh.load(str(obj_pfad), process=False, split_objects=True)
    if isinstance(geladen, trimesh.Scene):
        geometrien = [geom for name, geom in geladen.geometry.items() if not name.startswith("landmark_")]
    else:
        geometrien = [geladen]
    if not geometrien:
        raise ValueError(f"{obj_pfad} enthaelt keine Flaechen-Geometrie.")

    alle_punkte, alle_dreiecke, versatz = [], [], 0
    for geom in geometrien:
        punkte = np.asarray(geom.vertices, dtype=float)
        dreiecke = getattr(geom, "faces", None)
        alle_punkte.append(punkte)
        if dreiecke is not None and len(dreiecke):
            alle_dreiecke.append(np.asarray(dreiecke, dtype=np.int64) + versatz)
        versatz += len(punkte)
    dreiecke = np.vstack(alle_dreiecke) if alle_dreiecke else np.empty((0, 3), dtype=np.int64)
    return np.vstack(alle_punkte), dreiecke


def markierung_abtasten(punkte: np.ndarray, dreiecke: np.ndarray) -> np.ndarray:
    #Die Dreiecke so lange teilen, bis keine Kante mehr laenger ist als
    #GENESUNG_ABTASTEN_MM, und alle Punkte zurueckgeben. So bekommt jeder
    #Punkt der Referenz unter der Flaeche einen Treffer, nicht nur die, die
    #zufaellig nah an einer Ecke der Markierung liegen.
    if not len(dreiecke):
        return np.asarray(punkte, dtype=float)
    feine_punkte, _ = trimesh.remesh.subdivide_to_size(
        np.asarray(punkte, dtype=float), np.asarray(dreiecke), max_edge=k.GENESUNG_ABTASTEN_MM, max_iter=20)
    return feine_punkte


def _dreiecke_von(mesh: p_v.PolyData) -> np.ndarray:
    teil = mesh if mesh.is_all_triangles else mesh.triangulate()
    return teil.faces.reshape(-1, 4)[:, 1:]


def loecher_fuellen(mesh: p_v.PolyData, treffer: set) -> set:
    #treffer sind Punkt-Indizes von mesh, die eine Farbe haben. Gezeichnet
    #wird ein Dreieck, sobald eine Ecke getroffen ist (faerbe_genesungsverlauf_ein),
    #ein Loch sieht man also nur, wo alle drei Ecken leer sind. Genau diese
    #Dreiecke werden ueber gemeinsame Kanten zu Gruppen zusammengefasst.
    #Erst war das hier ueber die Punkte gerechnet, dann hing im Showcase ein
    #Loch ueber eine Kette einzelner leerer Punkte am "Aussen" und blieb
    #offen, obwohl die Kette selbst gar nicht zu sehen ist.
    #Eine Gruppe wird zugefuellt, wenn sie
    #  - an ein farbiges Dreieck grenzt (also von der Farbe umschlossen ist,
    #    ein loses Splitterstueck ohne Farbe bleibt so wie es ist),
    #  - keinen Randpunkt des Netzes hat (sonst ist es das "Aussen", das bis
    #    zum offenen Ende vom Finger geht),
    #  - hoechstens GENESUNG_LOCH_MAX_MM2 gross ist.
    #Rueckgabe: treffer plus alle Ecken der zugefuellten Dreiecke.
    dreiecke = _dreiecke_von(mesh)
    n, m = mesh.n_points, len(dreiecke)
    getroffen = np.zeros(n, dtype=bool)
    if treffer:
        getroffen[np.fromiter(treffer, dtype=np.int64)] = True
    frei = ~getroffen[dreiecke].any(axis=1)

    # Je Kante die Dreiecke daran, nebeneinander nach Kante sortiert
    kanten = np.sort(np.vstack([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]]), axis=1)
    _, kante, anzahl = np.unique(kanten, axis=0, return_inverse=True, return_counts=True)
    kante = kante.ravel()
    am_rand = np.zeros(n, dtype=bool)
    am_rand[kanten[anzahl[kante] == 1].ravel()] = True
    ordnung = np.argsort(kante, kind="stable")
    dreieck = np.tile(np.arange(m), 3)[ordnung]
    gleich = kante[ordnung][1:] == kante[ordnung][:-1]
    a, b = dreieck[:-1][gleich], dreieck[1:][gleich]

    beide_frei = frei[a] & frei[b]
    graph = csr_matrix((np.ones(int(beide_frei.sum())), (a[beide_frei], b[beide_frei])), shape=(m, m))
    _, gruppe = connected_components(graph, directed=False)

    # Eine Gruppe grenzt an die Farbe, wenn sie eine Kante mit einem
    # farbigen Dreieck teilt
    gemischt = frei[a] != frei[b]
    freie_seite = np.where(frei[a[gemischt]], a[gemischt], b[gemischt])
    an_farbe = np.zeros(m, dtype=bool)
    an_farbe[gruppe[freie_seite]] = True

    punkte = np.asarray(mesh.points)
    e0, e1, e2 = punkte[dreiecke[:, 0]], punkte[dreiecke[:, 1]], punkte[dreiecke[:, 2]]
    dreieck_flaeche = 0.5 * np.linalg.norm(np.cross(e1 - e0, e2 - e0), axis=1)
    gruppe_flaeche = np.bincount(gruppe[frei], weights=dreieck_flaeche[frei], minlength=m)
    gruppe_am_rand = np.bincount(gruppe[frei], weights=am_rand[dreiecke[frei]].any(axis=1), minlength=m) > 0
    fuellen = an_farbe & ~gruppe_am_rand & (gruppe_flaeche <= k.GENESUNG_LOCH_MAX_MM2)

    zugefuellt = np.unique(dreiecke[frei & fuellen[gruppe]])
    return set(treffer) | set(zugefuellt.tolist())


def gewinner_aus_treffern(mesh: p_v.PolyData, treffer_je_farbe: dict) -> dict:
    #Erst jede Farbe fuer sich lochfrei machen, dann je Punkt die Farbe mit
    #dem hoechsten Rang (farb_prioritaet). Andersrum, also erst der Rang und
    #dann fuellen, blieben in einer hoeheren Farbe Sprenkel der niedrigeren.
    #Rueckgabe: {punkt_index: farbe} wie genesungsverlauf_gewinner
    gewinner = {}
    for farbe in sorted(treffer_je_farbe, key=farb_prioritaet):
        for index in loecher_fuellen(mesh, treffer_je_farbe[farbe]):
            gewinner[int(index)] = farbe
    return gewinner


def baue_farbgruppen_aus_gewinner(aktueller_scan_mesh: p_v.PolyData, gewinner_pro_vertex: dict) -> list:
    punkte_pro_farbe = {}
    for vertex_index, farbe_rgb in gewinner_pro_vertex.items():
        punkte_pro_farbe.setdefault(farbe_rgb, []).append(aktueller_scan_mesh.points[vertex_index])
 
    return [(np.array(punkte), farbe) for farbe, punkte in punkte_pro_farbe.items()]


def faerbe_genesungsverlauf_ein(teile: list, hand_mesh: p_v.PolyData, gewinner_pro_vertex: dict) -> tuple:
    #Wie faerbe_messungen_ein bei der Vermessung: keine abgehobene Kopie der
    #Flaechen mehr ueber dem Finger, die Dreiecke des Scans selbst werden
    #eingefaerbt. Frueher wurde jede Farbe 0,3 mm entlang ihrer Normalen
    #angehoben. Deren Richtung hat VTK (auto_orient_normals) an einer offenen,
    #um die Spitze gewoelbten Flaeche aber falsch geraten, im Showcase lag die
    #rote Flaeche so zu 77 % 0,3 mm IM Finger und war nicht zu sehen.
    #Jetzt liegt nichts mehr ueber oder unter der Haut, es kann also auch
    #nichts mehr verschwinden oder flackern.
    #
    #Ein Dreieck bekommt eine Farbe, sobald eine seiner Ecken sie hat, so
    #gross wie bisher mit extract_faces_of_hand. Haben die Ecken verschiedene
    #Farben, gewinnt der hoehere Rang, wie bei den Punkten (farb_prioritaet).
    #Nur ganze Dreiecke, wegen der UV-Naehte (siehe faerbe_messungen_ein).
    #
    #gewinner_pro_vertex zaehlt die Punkte von hand_mesh. Die Teile haben
    #eigene Punkte (an UV-Naehten doppelt), deshalb je Teilpunkt den
    #gleichen Handpunkt suchen.
    #Rueckgabe: rest_teile [(PolyData, textur)] ohne die Flaechen und
    #{farbe: [Stuecke aus allen Teilen]}
    rang_je_punkt = np.full(hand_mesh.n_points, -1)
    farbe_je_rang = {}
    for index, farbe in gewinner_pro_vertex.items():
        rang_je_punkt[index] = farb_prioritaet(farbe)
        farbe_je_rang[farb_prioritaet(farbe)] = farbe
    baum = cKDTree(np.asarray(hand_mesh.points))

    rest_teile, stuecke = [], {}
    for pv_mesh, tex in teile:
        teil = pv_mesh if pv_mesh.is_all_triangles else pv_mesh.triangulate()
        dreiecke = teil.faces.reshape(-1, 4)[:, 1:]
        abstand, index = baum.query(np.asarray(teil.points), distance_upper_bound=k.AUSWAHL_TREFFER_MM)
        rang = np.full(teil.n_points, -1)
        getroffen = np.isfinite(abstand)
        rang[getroffen] = rang_je_punkt[index[getroffen]]
        rang_dreieck = rang[dreiecke].max(axis=1)

        for r in np.unique(rang_dreieck[rang_dreieck >= 0]):
            stuecke.setdefault(farbe_je_rang[int(r)], []).append(_ganze_dreiecke(teil, rang_dreieck == r))
        frei = rang_dreieck < 0
        if frei.any():
            rest_teile.append((_ganze_dreiecke(teil, frei), tex))
    return rest_teile, stuecke


def speichere_genesungsverlauf(aktueller_scan_mesh: p_v.PolyData, aktuelle_teile: list,
                               gewinner_pro_vertex: dict, path: str, digitus=None) -> Path:
    #path ist der isolierte Finger, auf den alle Markierungen uebertragen
    #wurden. Mit Digitus je Finger ein eigener Ordner, der neueste davon
    #steht in der Zeitleiste.
    scan_ordner = Path(path)
    patienten_ordner = scan_ordner.parent.parent
    rest_teile, stuecke = faerbe_genesungsverlauf_ein(aktuelle_teile, aktueller_scan_mesh, gewinner_pro_vertex)

    # Pro Farbe die eingefaerbten Dreiecke des Scans, einfarbig
    geometrien = {}
    for i, (farbe, teile_der_farbe) in enumerate(stuecke.items()):
        flaeche = _als_trimesh(p_v.merge(teile_der_farbe) if len(teile_der_farbe) > 1 else teile_der_farbe[0])
        flaeche.remove_unreferenced_vertices()
        _flaches_material(flaeche, farbe)
        geometrien[f"genesungsverlauf_{i}"] = flaeche

    # Der Rest des Scans mit seiner echten Textur
    geometrien.update(_hand_geometrien(rest_teile))
    scene = trimesh.Scene(geometrien)

    finger = f"_D{digitus}" if digitus is not None else ""
    save_name = f"{scan_ordner.name}{finger}_genesungsverlauf"
    ziel_ordner = patienten_ordner / "genesungsverlauf" / save_name
    ziel_ordner.mkdir(parents=True, exist_ok=True)
    # Gibt es den Verlauf schon (gleiche Referenz, gleicher Finger), erst
    # seine Dateien weg. Sonst bleiben z.B. Bilder einer Farbe liegen, die es
    # jetzt nicht mehr gibt, und der alte Zwischenspeicher gleich mit.
    alte = [*ziel_ordner.glob("*.obj"), *ziel_ordner.glob("*.mtl"), *ziel_ordner.glob("material_*.png"),
            ziel_ordner / k.ZWISCHENSPEICHER_DATEI]
    for alt in alte:
        alt.unlink(missing_ok=True)
    save_path = ziel_ordner / f"{save_name}.obj"
    scene.export(str(save_path))
    scan_info_schreiben(ziel_ordner, "genesungsverlauf", scan_ordner,
                        f"3D-Verlauf D{digitus}" if digitus is not None else "3D-Verlauf", digitus)
 
    print(f"Genesungsverlauf gespeichert unter: {save_path}")
    return save_path
 
 