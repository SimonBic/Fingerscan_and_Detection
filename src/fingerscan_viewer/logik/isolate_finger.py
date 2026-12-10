import numpy as np
import pyvista as p_v
from pathlib import Path
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

import konstanten as k
from logik.scan_laden_speichern import load_teilmeshe_mit_textur, rendere_teile, speichere_isolierten_finger


def zeige(plotter, teile: list) -> None:
    plotter.clear()
    rendere_teile(plotter, teile)
    #plotter.reset_camera()


def transformiere_teile(teile: list, transform_matrix) -> list:
    return [(teil.transform(transform_matrix, inplace=False), farben) for teil, farben in teile]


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
    such_radius = pca_radius
    nahe = np.isfinite(dijkstra(graph, directed=False, indices=start, limit=such_radius))
    while nahe.sum() < k.MIN_PCA_PUNKTE and such_radius < pca_radius * k.RADIUS_MAX_FAKTOR:
        such_radius *= 1.5
        nahe = np.isfinite(dijkstra(graph, directed=False, indices=start, limit=such_radius))
    if nahe.sum() < k.MIN_PCA_PUNKTE:
        raise ValueError(
            f"Nur {nahe.sum()} Punkte im Umkreis von {such_radius:.0f} mm um den gewählten Punkt gefunden "
            f"(mindestens {k.MIN_PCA_PUNKTE} nötig). Der Punkt liegt vermutlich auf einem "
            f"Scan-Artefakt, bitte erneut auf die Fingerkuppe klicken.")
    if such_radius != pca_radius:
        print(f"Too few vertices within {pca_radius:.0f} mm of the picked point, radius widened to "
              f"{such_radius:.0f} mm ({nahe.sum()} points), please check the finger axis")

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
    #Soll der Finger tiefer runter (z.B. weil eine Markierung unter die Falte
    #ragt), trennt die Ebene trotzdem bei ISOLIEREN_ZYLINDER_OBEN, und darunter
    #kommt nur noch dazu, was im Zylinder um die Fingerachse liegt.
    trenn_abstand = max(schnitt_abstand, k.ISOLIEREN_ZYLINDER_OBEN)
    ebenen_punkt = zentrum + ((tiefster - zentrum) @ achse + trenn_abstand) * achse
    #Behalten wird die Seite mit dem angeklickten Punkt. Die Achse zeigt schon
    #zur Kuppe, liegt der Klick trotzdem unter der Ebene, steht die Ebene ueber
    #der Fingerspitze. Die Seite dann umzudrehen wuerde die Hand behalten.
    if (finger - ebenen_punkt) @ achse <= 0:
        raise ValueError("Die Schnittebene liegt über der angeklickten Fingerspitze, bitte den Abstand verkleinern.")

    tiefe = trenn_abstand - schnitt_abstand
    zylinder_radius = 0.0
    if tiefe > 0:
        zylinder_radius = dickste_stelle(hand, graph, start, ebenen_punkt, achse) + k.ISOLIEREN_ZYLINDER_ZUSCHLAG
    #punkt ist spaeter Z = 0, nur dort ist der Querschnitt ein geschlossener
    #Fingerring, an dem messungen.py schneiden und deckeln kann
    return {"punkt": ebenen_punkt, "normale": achse, "tiefe": tiefe, "radius": zylinder_radius,
            "pca_punkte": int(nahe.sum())}


def hoehe_und_abstand(punkte: np.ndarray, punkt: np.ndarray, normale: np.ndarray):
    #Hoehe ueber der Ebene entlang der Fingerachse und Abstand zur Achse.
    #punkt liegt auf der Achse, siehe berechne_schnitt.
    relativ = punkte - punkt
    hoehe = relativ @ normale
    return hoehe, np.linalg.norm(relativ - np.outer(hoehe, normale), axis=1)


def dickste_stelle(hand: p_v.PolyData, graph: csr_matrix, start: int, punkt: np.ndarray,
                   normale: np.ndarray) -> float:
    #Radius der dicksten Stelle des Fingers oberhalb der Trennebene, als
    #Abstand zur Fingerachse. Zusammenhang ueber den fertigen Kantengraph statt
    #ueber neu aufgebaute Dreiecke, das ist schnell genug fuer jeden Reglerschritt.
    #Die untersten ISOLIEREN_ZYLINDER_MESS_AB mm zaehlen nicht, dort laeuft die
    #Schwimmhaut schon Richtung Nachbar aus und wuerde den Radius aufblaehen.
    hoehe, abstand = hoehe_und_abstand(hand.points, punkt, normale)
    ueber = np.flatnonzero(hoehe > 0)
    stelle = np.searchsorted(ueber, start)
    if stelle == len(ueber) or ueber[stelle] != start:
        raise ValueError("Der angeklickte Punkt liegt nicht über der Schnittebene, bitte die Fingerspitzen neu wählen.")
    _, gruppe = connected_components(graph[ueber][:, ueber], directed=False)
    finger = ueber[gruppe == gruppe[stelle]]
    finger = finger[hoehe[finger] > k.ISOLIEREN_ZYLINDER_MESS_AB]
    if len(finger) == 0:
        raise ValueError("Über der Schnittebene ist zu wenig Finger, um seine Dicke zu messen.")
    return float(abstand[finger].max())


def zusammenhang(hand: p_v.PolyData, dreiecke: np.ndarray, start: int) -> np.ndarray:
    #Alle Vertices, die ueber diese Dreiecke mit start verbunden sind
    _, gruppe = connected_components(kantengraph(hand.points, dreiecke), directed=False)
    return gruppe == gruppe[start]


def schneide_finger(hand: p_v.PolyData, teile: list, schnitt: dict, finger: np.ndarray) -> list:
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
    hoehe, abstand = hoehe_und_abstand(hand.points, schnitt["punkt"], schnitt["normale"])
    oben = hoehe > 0
    #Verlaengerung unter die Trennebene, nur im Zylinder um die Fingerachse.
    #Ohne Verlaengerung ist tiefe 0 und das Band leer.
    band = (hoehe <= 0) & (hoehe > -schnitt["tiefe"]) & (abstand <= schnitt["radius"])
    start = hand.find_closest_point(finger)
    dreiecke = hand.faces.reshape(-1, 4)[:, 1:]
    ueber = oben[dreiecke].any(axis=1)

    #Was dann noch einen Pfad zum angeklickten Punkt hat, gehoert zum Finger.
    #Der Nachbarfinger ist oberhalb der Falte abgetrennt und faellt hier raus.
    #Gerechnet wird auf dem gemergten Mesh, dort sind die Naht-Punkte schon
    #zu einem verschmolzen. In den Teilmeshes waere der Finger an jeder UV-Naht zu Ende.
    kern = zusammenhang(hand, dreiecke[ueber], start)
    #Das Band darf nur von UNTEN an den Finger andocken. Liefe der Zusammenhang
    #auch ueber den Rest oberhalb der Ebene, kaeme ueber ein Stueck Nachbar im
    #Zylinder der ganze Nachbarfinger wieder mit.
    im_band = band[dreiecke].all(axis=1)
    im_finger = zusammenhang(hand, dreiecke[(ueber & kern[dreiecke].all(axis=1)) | im_band], start)

    #Die Teilmeshes haben die gleiche Transformation hinter sich, jeder ihrer
    #Punkte liegt also exakt auf einem Punkt von hand
    baum = cKDTree(hand.points)
    ergebnis = []
    for teil, tex in teile:
        teil_dreiecke = baum.query(teil.points)[1][teil.faces.reshape(-1, 4)[:, 1:]]
        behalten = im_finger[teil_dreiecke].all(axis=1) & (oben[teil_dreiecke].any(axis=1)
                                                            | band[teil_dreiecke].all(axis=1))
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
    if np.linalg.norm(x) < 1e-6:
        raise ValueError("Die Zwischenfingerfalte liegt auf der Fingerachse, die Ausrichtung ist nicht bestimmbar.")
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
                   bei_punkt_abgelehnt=None):
    # Ablauf, jeweils mit yield zurueck an die Oberflaeche:
    # 1. Scan laden, Picking an, yield letzten_punkt_entfernen. Jetzt wird die
    #    Kuppe des verletzten Fingers und dann die des Nachbarn angeklickt.
    # 2. Nur mit zeige_zwischenschritte: Falte rechnen, yield kontext. Damit
    #    zeigt die Oberflaeche die Ebene ueber berechne_schnitt(**kontext, ...)
    #    und schickt per send() schnitt_abstand und pca_radius zurueck.
    # 3. Schneiden, ausrichten, speichern. Rueckgabe ist der neue Ordner, jeder
    #    isolierte Finger bekommt einen eigenen (siehe speichere_isolierten_finger).
    # bei_punkt_gesetzt(anzahl) kommt nach jedem Klick auf eine Fingerspitze,
    # bei_punkt_abgelehnt(abstand), wenn der zweite Punkt zu nah am ersten lag.
    path = Path(path)
    teile = load_teilmeshe_mit_textur(path)
    if not teile:
        raise ValueError(f"In '{path.name}' liegt kein Scan mit Textur oder Vertex-Farben.")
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
    #picker="cell": das erste Dreieck unter der Maus, also die sichtbare Seite.
    #Der Standard (Punkt-Picker) nimmt den Netzpunkt naechst am Strahl und
    #erwischt so manchmal die Rueckseite des Fingers.
    plotter.enable_point_picking(callback=punkt_gesetzt, picker="cell", use_picker=True, show_point=False)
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

    schnitt = berechne_schnitt(hand, finger, tiefster, graph, pca_radius, schnitt_abstand)
    finger_teile = schneide_finger(hand, teile, schnitt, finger)
    finger_teile = transformiere_teile(
        finger_teile, finale_ausrichtung(schnitt["punkt"], schnitt["normale"], tiefster))
    zeige(plotter, finger_teile)

    return speichere_isolierten_finger(path, finger_teile)
