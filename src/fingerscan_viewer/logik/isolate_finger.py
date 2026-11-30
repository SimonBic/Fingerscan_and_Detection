import numpy as np
import pyvista as p_v
import trimesh
from pathlib import Path
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

import konstanten as k


# ---------- Laden, Anzeigen, Speichern ----------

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


def zeige(plotter, teile: list) -> None:
    plotter.clear()
    rendere_teile(plotter, teile)
    plotter.reset_camera()


def transformiere_teile(teile: list, transform_matrix) -> list:
    return [(teil.transform(transform_matrix, inplace=False), farben) for teil, farben in teile]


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


# ---------- Geometrie ----------

def kantengraph(punkte: np.ndarray, dreiecke: np.ndarray) -> csr_matrix:
    #Kantengeruest als gewichteter Graph, damit sich Abstaende entlang der
    #Oberflaeche messen lassen statt quer durch die Luft. Kanten ueber
    #MAX_KANTENLAENGE sind Scan-Artefakte, die wuerden sonst quer durch die Hand
    #oder von Finger zu Finger springen. Eine Richtung je Kante reicht, alle
    #Aufrufe rechnen mit directed=False.
    kanten = np.vstack([dreiecke[:, [0, 1]], dreiecke[:, [1, 2]], dreiecke[:, [2, 0]]])
    kanten = np.unique(np.sort(kanten, axis=1), axis=0)
    laengen = np.linalg.norm(punkte[kanten[:, 0]] - punkte[kanten[:, 1]], axis=1)
    brauchbar = laengen <= k.MAX_KANTENLAENGE
    kanten, laengen = kanten[brauchbar], laengen[brauchbar]
    return csr_matrix((laengen, (kanten[:, 0], kanten[:, 1])), shape=(len(punkte), len(punkte)))


def richte_hand_aus(hand: p_v.PolyData, finger: np.ndarray, nachbar: np.ndarray):
    #Danach zeigt x vom verletzten Finger zum Nachbarn und z vom Hand-Schwerpunkt
    #zur Mitte der beiden Kuppen, die Finger stehen also nach oben. Erst dann
    #ist der tiefste Punkt auf dem Weg zwischen den Kuppen die Zwischenfingerfalte.
    schwerpunkt = hand.points.mean(axis=0)
    x = (nachbar - finger) / np.linalg.norm(nachbar - finger)
    z = (finger + nachbar) / 2 - schwerpunkt
    z -= (z @ x) * x
    if np.linalg.norm(z) < 1e-8:
        raise ValueError("Die Hand lässt sich nicht ausrichten, bitte die Fingerspitzen neu wählen.")
    z /= np.linalg.norm(z)

    drehung = np.array([x, np.cross(z, x), z])
    transform = np.eye(4)
    transform[:3, :3] = drehung
    transform[:3, 3] = -drehung @ schwerpunkt
    return (hand.transform(transform, inplace=False),
            drehung @ (finger - schwerpunkt), drehung @ (nachbar - schwerpunkt), transform)


def tiefster_punkt(hand: p_v.PolyData, finger: np.ndarray, nachbar: np.ndarray) -> np.ndarray:
    #Kuerzester Weg ueber die Oberflaeche von Kuppe zu Kuppe, nach
    #richte_hand_aus ist sein tiefster Punkt die Zwischenfingerfalte
    pfad = hand.geodesic(hand.find_closest_point(finger), hand.find_closest_point(nachbar)).points
    return np.array(pfad[np.argmin(pfad[:, 2])])


def berechne_schnitt(hand: p_v.PolyData, finger: np.ndarray, tiefster: np.ndarray, graph: csr_matrix,
                     pca_radius: float, schnitt_abstand: float):
    #Fingerachse per PCA ueber alle Punkte, die ENTLANG DER OBERFLAECHE
    #hoechstens pca_radius vom Klick weg sind, warum siehe k.PCA_RADIUS.
    #Sitzt der Klick auf einem Scan-Artefakt (duenner Auswuchs, der in einer
    #geschlossenen Blase endet), sind das zu wenige Punkte. Dann lieber den
    #Radius aufziehen als eine entartete PCA rechnen.
    start = hand.find_closest_point(finger)
    radius = pca_radius
    nahe = np.isfinite(dijkstra(graph, directed=False, indices=start, limit=radius))
    while nahe.sum() < k.MIN_PCA_PUNKTE and radius < pca_radius * k.RADIUS_MAX_FAKTOR:
        radius *= 1.5
        nahe = np.isfinite(dijkstra(graph, directed=False, indices=start, limit=radius))
    if nahe.sum() < k.MIN_PCA_PUNKTE:
        raise ValueError(
            f"Nur {nahe.sum()} Punkte im Umkreis von {radius:.0f} mm um den gewählten Punkt gefunden "
            f"(mindestens {k.MIN_PCA_PUNKTE} nötig). Der Punkt liegt vermutlich auf einem "
            f"Scan-Artefakt, bitte erneut auf die Fingerkuppe klicken.")
    if radius != pca_radius:
        print(f"Too few vertices within {pca_radius:.0f} mm of the picked point, radius widened to "
              f"{radius:.0f} mm ({nahe.sum()} points), please check the finger axis")

    punkte = hand.points[nahe]
    zentrum = punkte.mean(axis=0)
    #eigh sortiert aufsteigend, die letzte Spalte ist die Richtung mit der GROESSTEN Streuung
    achse = np.linalg.eigh(np.cov(punkte.T))[1][:, -1]
    #Finger zeigen anatomisch immer vom Hand-Schwerpunkt weg, egal wie die Pose ist
    if achse @ (finger - hand.points.mean(axis=0)) < 0:
        achse = -achse

    #Achsenpunkt auf Hoehe der Zwischenfingerfalte, von dort schnitt_abstand
    #Richtung Fingerspitze. Erst oberhalb der Falte sind die Finger getrennt,
    #darunter haengt der Nachbar ueber die Handflaeche noch dran.
    ebenen_punkt = zentrum + ((tiefster - zentrum) @ achse + schnitt_abstand) * achse
    #Behalten wird die Seite mit dem angeklickten Punkt, dorthin zeigt die Normale
    normale = achse if (finger - ebenen_punkt) @ achse > 0 else -achse
    return ebenen_punkt, normale, int(nahe.sum())


def schneide_finger(hand: p_v.PolyData, teile: list, ebenen_punkt: np.ndarray, normale: np.ndarray,
                    finger: np.ndarray) -> list:
    #Ganze Dreiecke behalten statt an der Ebene zu clippen. Beim echten
    #Schneiden erzeugt VTK neue Punkte auf der Schnittkante und verschmilzt
    #dabei deckungsgleiche Punkte. An einer UV-Naht liegen aber absichtlich
    #zwei Punkte auf derselben Position, je einer pro Inselseite mit eigener UV.
    #Verschmolzen ueberlebt nur eine davon, die Dreiecke der anderen Seite
    #tasten dann quer durch den Atlas ab. Das sind die gezackten
    #Regenbogen-Streifen, am echten Scan 1555 von 13450 Dreiecken.
    #
    #Ein Dreieck bleibt schon, wenn EINE Ecke auf der Fingerseite liegt. So
    #ragt der Rand knapp unter die Ebene, und nach der finalen Ausrichtung
    #findet messungen.py bei Z = 0 noch Mesh zum Schneiden und Deckeln.
    oben = (hand.points - ebenen_punkt) @ normale > 0
    dreiecke = hand.faces.reshape(-1, 4)[:, 1:]
    dreiecke = dreiecke[oben[dreiecke].any(axis=1)]

    #Was dann noch einen Pfad zum angeklickten Punkt hat, gehoert zum Finger.
    #Der Nachbarfinger ist oberhalb der Falte abgetrennt und faellt hier raus.
    #Gerechnet wird auf dem gemergten Mesh, dort sind die Naht-Punkte schon
    #zu einem verschmolzen. In den Teilmeshes waere der Finger an jeder UV-Naht zu Ende.
    _, gruppe = connected_components(kantengraph(hand.points, dreiecke), directed=False)
    im_finger = gruppe == gruppe[hand.find_closest_point(finger)]

    #Die Teilmeshes haben die gleiche Transformation hinter sich, jeder ihrer
    #Punkte liegt also exakt auf einem Punkt von hand
    baum = cKDTree(hand.points)
    ergebnis = []
    for teil, tex in teile:
        teil_dreiecke = baum.query(teil.points)[1][teil.faces.reshape(-1, 4)[:, 1:]]
        behalten = im_finger[teil_dreiecke].all(axis=1) & oben[teil_dreiecke].any(axis=1)
        if not behalten.any():
            continue
        geschnitten = teil.extract_cells(behalten).extract_surface()
        # extract_surface() verliert die Kennzeichnung als aktive Texturkoordinaten
        if "Texture Coordinates" in geschnitten.point_data:
            geschnitten.active_texture_coordinates = np.asarray(geschnitten.point_data["Texture Coordinates"])
        ergebnis.append((geschnitten, tex))

    if not ergebnis:
        raise ValueError("Nach dem Schnitt ist vom Finger nichts übrig, bitte die Fingerspitzen neu wählen.")
    return ergebnis


def finale_ausrichtung(ebenen_punkt: np.ndarray, normale: np.ndarray, tiefster: np.ndarray) -> np.ndarray:
    #Fingerachse auf Z, Ursprung auf der Schnittebene, Zwischenfingerfalte
    #Richtung +X. Darauf bauen Volumen, Flaechenanteil ab Z = 0 und der 3D
    #Genesungsverlauf auf.
    zur_falte = tiefster - ebenen_punkt
    x = zur_falte - (zur_falte @ normale) * normale
    x /= np.linalg.norm(x)
    drehung = np.array([x, np.cross(normale, x), normale])
    transform = np.eye(4)
    transform[:3, :3] = drehung
    transform[:3, 3] = -drehung @ ebenen_punkt
    return transform


###!!! Der Spass ist ein Generator, also mit "for _ in isolate_finger(...): pass" aufrufen!!!

def isolate_finger(path: str,
                   plotter,
                   schnitt_abstand=k.ISOLIEREN_STANDARD_WERTE["schnitt_abstand"],
                   pca_radius=k.ISOLIEREN_STANDARD_WERTE["pca_radius"],
                   zeige_zwischenschritte=True,
                   bei_punkt_gesetzt=None,
                   bei_punkt_abgelehnt=None,
                   ersetzen_erlaubt=None):
    # Ablauf, jeweils mit yield zurueck an die Oberflaeche:
    # 1. Scan laden, Picking an, yield letzten_punkt_entfernen. Jetzt wird die
    #    Kuppe des verletzten Fingers und dann die des Nachbarn angeklickt.
    # 2. Nur mit zeige_zwischenschritte: Falte rechnen, yield kontext. Damit
    #    zeigt die Oberflaeche die Ebene ueber berechne_schnitt(**kontext, ...)
    #    und schickt per send() schnitt_abstand und pca_radius zurueck.
    # 3. Schneiden, ausrichten, speichern. Rueckgabe ist der Zielordner, None
    #    wenn der alte Finger bleibt (siehe speichere_isolierten_finger).
    # bei_punkt_gesetzt(anzahl) kommt nach jedem Klick auf eine Fingerspitze,
    # bei_punkt_abgelehnt(abstand), wenn der zweite Punkt zu nah am ersten lag.
    path = Path(path)
    teile = load_teilmeshe_mit_textur(path)
    #merge legt deckungsgleiche Punkte zusammen, also auch die an den UV-Naehten
    hand = p_v.merge([teil for teil, _ in teile])
    zeige(plotter, teile)

    punkte = []
    kugel_radius = hand.length * k.ISOLIEREN_KUGEL_ANTEIL

    def punkt_gesetzt(punkt, _picker):
        # Zweiter Punkt (fast) auf dem ersten: die Richtung zwischen den
        # Fingerspitzen waere nicht bestimmbar, also gar nicht erst setzen
        punkt = np.array(punkt)
        if len(punkte) == 1:
            abstand = float(np.linalg.norm(punkt - punkte[0]))
            if abstand <= k.ISOLIEREN_MIN_ABSTAND_MM:
                print(f"Second point only {abstand:.1f} mm away from the first, not set")
                if bei_punkt_abgelehnt is not None:
                    bei_punkt_abgelehnt(abstand)
                return
        punkte.append(punkt)
        # Kugel statt flachem Punkt, der war je nach Blickwinkel kaum zu
        # sehen. Ab dem dritten Klick grau, es zaehlen nur die ersten zwei.
        farben = k.ISOLIEREN_KUGEL_FARBEN
        farbe = farben[len(punkte) - 1] if len(punkte) <= len(farben) else k.ISOLIEREN_KUGEL_UEBERZAEHLIG
        # pickable=False: sonst trifft der naechste Klick die Kugel statt den Finger
        plotter.add_mesh(p_v.Sphere(radius=kugel_radius, center=punkt), color=farbe, smooth_shading=True,
                         pickable=False, name=f"isolieren_kugel_{len(punkte)}", opacity=0.5)
        print(f"Point {len(punkte)} picked at {punkt}")
        if bei_punkt_gesetzt is not None:
            bei_punkt_gesetzt(len(punkte))

    def letzten_punkt_entfernen():
        # Fuer "Letzte Markierung zuruecknehmen". Gibt zurueck, wie viele
        # Punkte noch da sind, None wenn keiner mehr da war.
        if not punkte:
            return None
        plotter.remove_actor(f"isolieren_kugel_{len(punkte)}", reset_camera=False, render=True)
        punkte.pop()
        print(f"Point taken back, {len(punkte)} left")
        return len(punkte)

    #War vorher noch ein Picking aktiv (z.B. vom Zeichnen), wirft pyvista sonst einen PyVistaPickingError
    plotter.disable_picking()
    plotter.enable_point_picking(callback=punkt_gesetzt, use_picker=True, show_point=False)
    yield letzten_punkt_entfernen
    plotter.disable_picking()
    if len(punkte) < 2:
        raise ValueError("Nicht genug Punkte gewählt, bitte erst beide Fingerspitzen anklicken.")

    hand, finger, nachbar, transform = richte_hand_aus(hand, punkte[0], punkte[1])
    teile = transformiere_teile(teile, transform)
    tiefster = tiefster_punkt(hand, finger, nachbar)
    graph = kantengraph(hand.points, hand.faces.reshape(-1, 4)[:, 1:])

    if zeige_zwischenschritte:
        zeige(plotter, teile)
        werte = (yield {"hand": hand, "finger": finger, "tiefster": tiefster, "graph": graph}) or {}
        schnitt_abstand = werte.get("schnitt_abstand", schnitt_abstand)
        pca_radius = werte.get("pca_radius", pca_radius)

    ebenen_punkt, normale, _ = berechne_schnitt(hand, finger, tiefster, graph, pca_radius, schnitt_abstand)
    finger_teile = schneide_finger(hand, teile, ebenen_punkt, normale, finger)
    finger_teile = transformiere_teile(finger_teile, finale_ausrichtung(ebenen_punkt, normale, tiefster))
    zeige(plotter, finger_teile)

    return speichere_isolierten_finger(path, finger_teile, ersetzen_erlaubt)
