import numpy as np
import pyvista as p_v
import vtk
from scipy.spatial import cKDTree

import konstanten as k
from logik.farberkennung import finde_markierungs_punkte 

def umfang_der_schnittkante(flaeche: p_v.PolyData, epsilon: float = 1e-3) -> float:
    """Umfang der ausgeschnittenen Flaeche - gemessen an ihrem tatsaechlichen
    Rand, nicht an der gemalten Polylinie. Dadurch passen Flaeche und Umfang
    zusammen und eine zittrige Maus verlaengert den Umfang nicht mehr.

    Loecher im Scan INNERHALB der Markierung sind ebenfalls offene Raender,
    duerfen aber nicht mitzaehlen. Sie werden ueber das "Selection"-Feld
    aussortiert: die Kanten, die beim Schneiden entstanden sind, liegen auf
    dem Nulldurchgang (Selection ~ 0), Loch-Raender liegen strikt im
    Negativen."""

    rand = flaeche.extract_feature_edges(
        boundary_edges=True, feature_edges=False, non_manifold_edges=False, manifold_edges=False
    )

    if rand.n_cells == 0:
        return 0.0

    kanten = rand.lines.reshape(-1, 3)
    laengen = np.linalg.norm(rand.points[kanten[:, 1]] - rand.points[kanten[:, 2]], axis=1)

    if "Selection" not in rand.point_data:
        return float(laengen.sum())

    abstand_zur_linie = np.abs(np.asarray(rand["Selection"]))
    schnittkanten = (
        (abstand_zur_linie[kanten[:, 1]] < epsilon) & (abstand_zur_linie[kanten[:, 2]] < epsilon)
    )

    if not np.any(schnittkanten):
        return float(laengen.sum())

    return float(laengen[schnittkanten].sum())


def berechne_flaeche_und_umfang(flaeche: p_v.PolyData, punkte: np.ndarray | None = None) -> tuple[float, float]:
    flaecheninhalt = flaeche.area

    umfang = umfang_der_schnittkante(flaeche)

    if umfang == 0.0 and punkte is not None:
        # Notfall-Fallback fuer Flaechen ohne offenen Rand: Laenge der gemalten Linie
        geschlossen = np.vstack([punkte, punkte[0]])
        umfang = float(np.linalg.norm(np.diff(geschlossen, axis=0), axis=1).sum())

    return flaecheninhalt, umfang

# Normalen und Zellen-Locator der zuletzt benutzten Hand, beim Spannen jedes
# Abschnitts gebraucht
_netz_cache = {"schluessel": None, "normalen": None, "locator": None, "dreiecke": None}


def _netz_daten(hand_mesh: p_v.PolyData) -> tuple:
    schluessel = (id(hand_mesh), hand_mesh.n_points, hand_mesh.n_cells)
    if _netz_cache["schluessel"] != schluessel:
        # Das Vorzeichen der Normalen ist hier egal, die Projektion auf die
        # Tangentialebene ist fuer n und -n dieselbe
        normalen = hand_mesh.compute_normals(point_normals=True, cell_normals=False,
                                             auto_orient_normals=False, split_vertices=False).point_normals
        locator = vtk.vtkStaticCellLocator()
        locator.SetDataSet(hand_mesh)
        locator.BuildLocator()
        dreiecke = hand_mesh.faces.reshape(-1, 4)[:, 1:] if hand_mesh.is_all_triangles else None
        _netz_cache.update(schluessel=schluessel, normalen=np.asarray(normalen, dtype=float),
                           locator=locator, dreiecke=dreiecke)
    return _netz_cache["normalen"], _netz_cache["locator"], _netz_cache["dreiecke"]


def _gleichmaessig(punkte: np.ndarray, abstand: float) -> np.ndarray:
    # Neu abtasten mit gleichem Abstand entlang der Linie, Endpunkte bleiben
    bis_hier = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(punkte, axis=0), axis=1))]
    anzahl = max(int(np.ceil(bis_hier[-1] / abstand)), 1)
    t = np.linspace(0.0, bis_hier[-1], anzahl + 1)
    return np.column_stack([np.interp(t, bis_hier, punkte[:, j]) for j in range(3)])


def spanne_pfad(hand_mesh: p_v.PolyData, punkte: np.ndarray, punkt_ids: np.ndarray) -> np.ndarray:
    #Zieht den Dijkstra-Pfad straff wie einen Faden ueber die Haut. Dijkstra
    #laeuft nur entlang der Dreieckskanten und zickzackt deshalb auf einem
    #unregelmaessigen Scan-Netz (an einer Testkugel 4,8 % zu lang und bis
    #0,5 mm neben der Ideallinie). Gespannt liegt er auf der kuerzesten Linie.
    #
    #Grob nach fein: jeder innere Punkt rueckt halb zur Mitte seiner Nachbarn
    #und wird wieder auf die Haut gelegt (Tangentialebene des naechsten
    #Netzpunkts). Die Endpunkte, also die angeklickten Punkte, bleiben fest.
    #Gelegt wird nur auf die Dreiecke um den Dijkstra-Pfad (ein paar Ringe
    #ueber die Kanten des Netzes), sonst koennte der Faden auf einen
    #Nachbarfinger springen, der zufaellig nah liegt. Zum Schluss jeder Punkt
    #genau auf das Netz.
    normalen, locator, dreiecke = _netz_daten(hand_mesh)
    if len(punkte) < 3 or dreiecke is None:
        return np.asarray(punkte, dtype=float)

    drin = np.zeros(hand_mesh.n_points, dtype=bool)
    drin[np.asarray(punkt_ids)] = True
    for _ in range(k.STRECKE_SPANNEN_RINGE):
        drin[dreiecke[drin[dreiecke].any(axis=1)].ravel()] = True
    lokal = np.flatnonzero(drin)
    lokal_punkte = np.asarray(hand_mesh.points)[lokal]
    lokal_normalen = normalen[lokal]
    baum = cKDTree(lokal_punkte)

    pfad = np.asarray(punkte, dtype=float)
    laenge = np.linalg.norm(np.diff(pfad, axis=0), axis=1).sum()
    for abstand in k.STRECKE_SPANNEN_ABSTAENDE:
        # Kurze Abschnitte gleich beim feineren Abstand anfangen
        if abstand > laenge / 2 and abstand != k.STRECKE_SPANNEN_ABSTAENDE[-1]:
            continue
        pfad = _gleichmaessig(pfad, abstand)
        if len(pfad) < 3:
            continue
        for _ in range(k.STRECKE_SPANNEN_SCHRITTE):
            innen = pfad[1:-1] + 0.5 * ((pfad[:-2] + pfad[2:]) / 2 - pfad[1:-1])
            _, naechste = baum.query(innen)
            n = lokal_normalen[naechste]
            hoehe = np.sum((innen - lokal_punkte[naechste]) * n, axis=1, keepdims=True)
            pfad[1:-1] = innen - hoehe * n

    # Genau auf das Netz legen
    naechster = [0.0, 0.0, 0.0]
    zelle, teil, abstand2 = vtk.reference(0), vtk.reference(0), vtk.reference(0.0)
    for i in range(1, len(pfad) - 1):
        locator.FindClosestPoint(pfad[i], naechster, zelle, teil, abstand2)
        pfad[i] = naechster
    return pfad


def geodaetischer_abschnitt(hand_mesh: p_v.PolyData, von_id: int, bis_id: int) -> tuple:
    #Ein Stueck einer Strecke: der kuerzeste Weg ueber die Oberflaeche (nicht
    #Luftlinie) zwischen zwei Punkten der Hand. Dijkstra liefert den Weg
    #entlang der Kanten, spanne_pfad zieht ihn straff. Rueckgabe: (punkte vom
    #Start zum Ziel, Laenge in mm).
    pfad = hand_mesh.geodesic(von_id, bis_id, keep_order=True)
    punkte = spanne_pfad(hand_mesh, np.asarray(pfad.points), np.asarray(pfad["vtkOriginalPointIds"]))
    laenge = float(np.linalg.norm(np.diff(punkte, axis=0), axis=1).sum())
    return punkte, laenge


def _offene_kanten(mesh: p_v.PolyData) -> int:
    return mesh.extract_feature_edges(boundary_edges=True, feature_edges=False,
                                      manifold_edges=False, non_manifold_edges=False).n_cells


def schneide_und_deckle(mesh: p_v.PolyData, normal: np.ndarray, origin: np.ndarray) -> p_v.PolyData:
    #Schneidet und deckelt, da sonst .volume eine falsche Ebene bei der Volumenberechnug von einem nicht wasserdichten
    #Objekt berechnet
    #
    #vtkClipClosedSurface baut den Deckel nur, wenn die Dreiecke nach aussen
    #zeigen. Zeigen sie nach innen, fehlt er stumm, das Ergebnis ist offen und
    #.volume rechnet Unsinn: an einem Test-Ellipsoid bei 30 mm ueber z = 0
    #2821 statt 1446 mm3, nur genau bei z = 0 stimmt es zufaellig. Deshalb:
    #fehlt etwas, noch einmal mit umgedrehten Dreiecken, und das Ergebnis mit
    #weniger offenen Kanten nehmen (ein echter Scan kann woanders Loecher haben).
    ergebnis = _schneide_und_deckle_einmal(mesh, normal, origin)
    offen = _offene_kanten(ergebnis)
    if offen:
        umgedreht = mesh.copy(deep=True)
        umgedreht.flip_faces(inplace=True)
        zweiter = _schneide_und_deckle_einmal(umgedreht, normal, origin)
        if _offene_kanten(zweiter) < offen:
            ergebnis = zweiter
    return ergebnis


def _schneide_und_deckle_einmal(mesh: p_v.PolyData, normal, origin) -> p_v.PolyData:
    ebene = vtk.vtkPlane()
    ebene.SetNormal(*normal)
    ebene.SetOrigin(*origin)
 
    ebenen_sammlung = vtk.vtkPlaneCollection()
    ebenen_sammlung.AddItem(ebene)
 
    clipper = vtk.vtkClipClosedSurface()
    clipper.SetInputData(mesh)
    clipper.SetClippingPlanes(ebenen_sammlung)
    clipper.SetGenerateFaces(True)
    clipper.Update()
 
    return p_v.wrap(clipper.GetOutput())

def volumen_ab_markierung(hand_mesh: p_v.PolyData, teile: list, hex_code: str, toleranz: float = 40.0):
    markierte_punkte = finde_markierungs_punkte(teile, hex_code, toleranz)
    if len(markierte_punkte) == 0:
        raise ValueError(f"Keine Markierung mit Farbe {hex_code} gefunden.")
 
    schnitt_hoehe = markierte_punkte[:, 2].mean()
    geschnitten = schneide_und_deckle(hand_mesh, normal=(0, 0, 1), origin=(0, 0, schnitt_hoehe))
 
    return geschnitten.volume, schnitt_hoehe, len(markierte_punkte)

def baue_pca_ebene(punkte: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    schwerpunkt = punkte.mean(axis=0)
    zentriert = punkte - schwerpunkt
    _, _, vt = np.linalg.svd(zentriert, full_matrices=False)
    normale = vt[2]
    if normale[2] < 0:
        normale = -normale
    return schwerpunkt, normale
 
 
def volumen_ab_ring(hand_mesh: p_v.PolyData, teile: list, hex_code: str, toleranz: float = 40.0):
    markierte_punkte = finde_markierungs_punkte(teile, hex_code, toleranz)
    if len(markierte_punkte) < 3:
        raise ValueError(f"Keine ausreichende Ring-Markierung mit Farbe {hex_code} gefunden.")
 
    schwerpunkt, normale = baue_pca_ebene(markierte_punkte)
    geschnitten = schneide_und_deckle(hand_mesh, normal=normale, origin=schwerpunkt)
 
    return geschnitten.volume, schwerpunkt, normale, len(markierte_punkte)

def volumen_ab_fingerzwischenfalte(hand_mesh: p_v.PolyData) -> float:
    bounds = hand_mesh.bounds
    if bounds[4] > 0 or bounds[5] < 0:
        raise ValueError(
            "Das Mesh scheint bei Z = 0 nicht die Zwischenfingerfalte zu haben"
            "ist das ein isolierter, final ausgerichteter Finger?"
        )
 
    geschnitten = schneide_und_deckle(hand_mesh, normal=(0, 0, 1), origin=(0, 0, 0))
    return geschnitten.volume


def flaeche_oberhalb_falte(mesh: p_v.PolyData) -> float:
    #Flaecheninhalt des Teils oberhalb von Z = 0. Fuer den ganzen Finger ist
    #das die Bezugsgroesse, fuer eine markierte Flaeche der Teil, der zu
    #dieser Bezugsgroesse gehoert.
    return float(mesh.clip(normal=(0, 0, 1), origin=(0, 0, 0), invert=False).area)


def flaeche_ab_fingerzwischenfalte(hand_mesh: p_v.PolyData) -> float:
    #Oberflaeche des Fingers oberhalb der Zwischenfingerfalte (Z = 0), die
    #Bezugsgroesse, um eine markierte Flaeche in Prozent anzugeben.
    bounds = hand_mesh.bounds
    if bounds[4] > 0 or bounds[5] < 0:
        raise ValueError(
            "Das Mesh scheint bei Z = 0 nicht die Zwischenfingerfalte zu haben"
            "ist das ein isolierter, final ausgerichteter Finger?"
        )

    return flaeche_oberhalb_falte(hand_mesh)


def _offener_rand(mesh: p_v.PolyData):
    # Die Punkte am offenen Rand, None wenn das Mesh geschlossen ist
    rand = mesh.extract_feature_edges(
        boundary_edges=True, feature_edges=False, non_manifold_edges=False, manifold_edges=False
    )
    if rand.n_points == 0:
        return None
    return np.unique(rand.points, axis=0)


def offener_rand_ebene(mesh: p_v.PolyData):
    #Die Ebene durch den offenen Rand (PCA, wie beim Deckel in
    #schliesse_offenes_ende), z.B. dort, wo der Finger abgetrennt wurde.
    #(punkt, normale) oder None, wenn das Mesh geschlossen ist. Die Normale
    #zeigt in den Finger hinein, dahin schiebt der Regler die Ebene.
    rand_punkte = _offener_rand(mesh)
    if rand_punkte is None:
        return None
    punkt, normale = baue_pca_ebene(rand_punkte)
    if np.dot(np.asarray(mesh.points, dtype=float).mean(axis=0) - punkt, normale) < 0:
        normale = -normale
    return punkt, normale


def volumen_ueber_ebene(hand_mesh: p_v.PolyData, punkt, normale) -> float:
    #Volumen auf der Seite der Ebene, in die die Normale zeigt, gedeckelt
    return float(schneide_und_deckle(hand_mesh, normal=normale, origin=punkt).volume)


def regler_bereich(hand_mesh: p_v.PolyData, punkt, normale) -> tuple:
    #Wie weit sich die Ebene von 'punkt' aus entlang der Normalen schieben
    #laesst, ohne aus der Hand zu fallen: (kleinster, groesster) Versatz in
    #mm, an beiden Enden etwas Luft
    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)
    abstand = (np.asarray(hand_mesh.points, dtype=float) - np.asarray(punkt, dtype=float)) @ n
    return float(abstand.min() + k.VOLUMEN_REGLER_LUFT_MM), float(abstand.max() - k.VOLUMEN_REGLER_LUFT_MM)


def schnitt_ebene_flaeche(hand_mesh: p_v.PolyData, punkt: np.ndarray, normale: np.ndarray) -> p_v.PolyData:
    #Die gelbe Ebene fuer die Anzeige: ein Quadrat in der Schnittebene, mittig
    #unter der Hand und 1,5 mal so gross wie die Hand in dieser Ebene. Bei
    #einer waagrechten Ebene genau die Groesse, die es vorher schon gab.
    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)
    hilfe = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, hilfe)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    relativ = np.asarray(hand_mesh.points, dtype=float) - np.asarray(punkt, dtype=float)
    a, b = relativ @ u, relativ @ v
    mitte = np.asarray(punkt, dtype=float) + u * (a.min() + a.max()) / 2 + v * (b.min() + b.max()) / 2
    # Aus den vier Ecken gebaut, nicht mit p_v.Plane: das dreht die Achsen des
    # Quadrats selbst, die Seitenlaengen passten bei schraeger Ebene nicht mehr
    halb_u, halb_v = u * 0.75 * np.ptp(a), v * 0.75 * np.ptp(b)
    ecken = np.array([mitte - halb_u - halb_v, mitte + halb_u - halb_v,
                      mitte + halb_u + halb_v, mitte - halb_u + halb_v])
    return p_v.PolyData(ecken, np.array([3, 0, 1, 2, 3, 0, 2, 3]))


def volumen_auswahl(hand_mesh: p_v.PolyData, punkt, normale) -> np.ndarray:
    #Fuer die rote Anzeige: ein Wert je Handpunkt, negativ auf der Seite, die
    #als Volumen zaehlt. schneide_und_deckle (vtkClipClosedSurface) behaelt
    #die Seite, in die die Normale zeigt. Ohne Ebene (gesamtes Volumen)
    #zaehlt alles.
    if punkt is None:
        return -np.ones(hand_mesh.n_points)
    return -((np.asarray(hand_mesh.points, dtype=float) - np.asarray(punkt, dtype=float))
             @ np.asarray(normale, dtype=float))


def schliesse_offenes_ende(mesh: p_v.PolyData) -> p_v.PolyData:
    """Findet den (einzigen) offenen Rand eines Meshes - z.B. dort,
    wo der Finger von der Hand abgetrennt wurde - legt eine Ebene
    hindurch (PCA) und verschliesst ihn mit einem faecherfoermigen
    Deckel. Ist das Mesh bereits geschlossen, wird es unveraendert
    zurueckgegeben.
 
    Anders als schneide_und_deckle() wird hier NICHTS Neues
    abgeschnitten - nur ein BEREITS bestehendes Loch verschlossen."""
    #Erkennt alle punkte am Rand des Schnittes
    #und legt eine Ebene mit PCA rein
    rand_punkte = _offener_rand(mesh)
    if rand_punkte is None:
        return mesh

    schwerpunkt, normale = baue_pca_ebene(rand_punkte)
 
    referenz = rand_punkte[0] - schwerpunkt
    referenz = referenz - np.dot(referenz, normale) * normale
    referenz = referenz / np.linalg.norm(referenz)
    quer = np.cross(normale, referenz)
 
    relativ = rand_punkte - schwerpunkt
    winkel = np.arctan2(relativ @ quer, relativ @ referenz)
    geordnete_punkte = rand_punkte[np.argsort(winkel)]
 
    # Ausrichtungs-Pruefung: Deckel-Normale soll vom Mesh-Schwerpunkt
    # weg zeigen (nach aussen), sonst wuerde die Volumen-Formel durch
    # die falsch orientierten Deckel-Dreiecke verfaelscht
    mesh_schwerpunkt = mesh.points.mean(axis=0)
    nach_aussen_erwartet = schwerpunkt - mesh_schwerpunkt
    test_normale = np.cross(geordnete_punkte[1] - geordnete_punkte[0], geordnete_punkte[2] - geordnete_punkte[0])
    if np.dot(test_normale, nach_aussen_erwartet) < 0:
        geordnete_punkte = geordnete_punkte[::-1]
 
    deckel_punkte = np.vstack([geordnete_punkte, schwerpunkt])
    n = len(geordnete_punkte)
    deckel_faces = []
    for i in range(n):
        deckel_faces += [3, i, (i + 1) % n, n]
    deckel = p_v.PolyData(deckel_punkte, np.array(deckel_faces))
 
    return mesh.merge(deckel).triangulate()
 
 
def volumen_gesamtes_mesh(hand_mesh: p_v.PolyData) -> float:
    geschlossen = schliesse_offenes_ende(hand_mesh)
    # Der Faecher-Deckel kann andersherum laufen als die Dreiecke des Scans,
    # dann stimmt .volume nicht (Test: offenes Ende 9,5 mm ueber z = 0, 5812
    # statt 5235 mm3). Erst die Wicklung vereinheitlichen.
    einheitlich = geschlossen.compute_normals(consistent_normals=True, auto_orient_normals=True,
                                             split_vertices=False, point_normals=False, cell_normals=True)
    return float(einheitlich.volume)