"""Speichert eine Vermessungs-Sitzung (mehrere eingezeichnete Flaechen)
als eigenen Scan-Ordner unter 'vermessene_scans' ab:

  <patient>/vermessene_scans/<scan_name>_vermessen/
      <scan_name>_vermessen.obj   Hand mit Textur, die vermessenen Flaechen
                                  darin rot eingefaerbt, + Zahlen
      <scan_name>_vermessen.mtl   (schreibt trimesh mit)
      material_*.png              (schreibt trimesh mit)
      scan.json                   Name und Herkunft
  <patient>/vermessene_scans/<scan_name>_vermessen.xlsx  Ergebnisliste

Gibt es schon eine Vermessung dieses Scans, heisst die naechste
<scan_name>_vermessen_2 usw.

Der Aufbau folgt speichere_isolierten_finger() aus scan_laden_speichern.py und
speichere_genesungsverlauf() aus heatmap3D.py: alle Geometrien landen in
EINER trimesh.Scene, ein einziges scene.export() schreibt OBJ + MTL +
Texturbilder in den Zielordner.
"""

import shutil
from datetime import date
from pathlib import Path

import numpy as np
import pyvista as p_v
import trimesh
import vtk
from PIL import Image
from scipy.spatial import cKDTree
import konstanten as k
from logik.patientenordner import freier_scan_ordner, name_vorschlag, scan_info_schreiben
from logik.messungen import schnitt_ebene_flaeche

def _flaches_material(tmesh: trimesh.Trimesh, farbe_rgb: tuple, deckkraft: float = 1.0) -> None:
    # Repo-weites Rezept fuer "einfarbig ohne Vertex-Farben": ein winziges
    # einfarbiges Bild und alle UVs auf 0.5. Ueberlebt den OBJ/MTL-Umweg.
    # Durchsichtig: dann ein RGBA-Bild, die Deckkraft steht im Alphakanal.
    # Den MTL-Eintrag "d" schreibt trimesh nicht, der Lader liest den Alpha
    # (siehe scan_laden_speichern._aus_obj_lesen).
    if deckkraft < 1.0:
        bild = Image.new("RGBA", (64, 64), tuple(farbe_rgb) + (int(round(deckkraft * 255)),))
    else:
        bild = Image.new("RGB", (64, 64), farbe_rgb)
    tmesh.visual = trimesh.visual.texture.TextureVisuals(
        uv=np.full((len(tmesh.vertices), 2), 0.5),
        image=bild,
    )


def _als_trimesh(mesh: p_v.PolyData) -> trimesh.Trimesh:
    dreiecke = mesh.triangulate()
    faces = dreiecke.faces.reshape(-1, 4)[:, 1:]
    return trimesh.Trimesh(vertices=dreiecke.points, faces=faces, process=False)


def aussen_normalen(flaeche: p_v.PolyData, hand_mesh: p_v.PolyData) -> np.ndarray:
    """Punktnormalen der Flaeche, garantiert nach AUSSEN zeigend.

    compute_normals(auto_orient_normals=True) reicht dafuer nicht: das
    Verfahren braucht eine geschlossene Oberflaeche, um 'aussen' ueberhaupt
    bestimmen zu koennen. Ein ausgeschnittenes Flaechenstueck ist offen,
    also zeigen die Normalen je nach Wicklung des Scans mal so und mal so -
    und die Nummer der Messung stuende IM Finger.

    Deshalb wird die Richtung hier explizit geprueft: die Flaeche ist ein
    zusammenhaengendes Stueck mit einheitlicher Wicklung, es genuegt also
    ein Vorzeichen fuer alle Punkte. Entschieden wird es daran, ob die
    mittlere Normale vom Mesh-Schwerpunkt weg zeigt (gleiches Mittel wie
    in messungen.schliesse_offenes_ende)."""

    mit_normalen = flaeche.compute_normals(point_normals=True, auto_orient_normals=True)
    normalen = np.asarray(mit_normalen.point_normals, dtype=float)

    nach_aussen = np.asarray(flaeche.points) - np.asarray(hand_mesh.points).mean(axis=0)
    if np.sum(normalen * nach_aussen) < 0:
        normalen = -normalen

    return normalen


def _ganze_dreiecke(mesh: p_v.PolyData, maske: np.ndarray) -> p_v.PolyData:
    # Behaelt ganze Dreiecke, statt sie zu zerschneiden, wie beim Finger
    # isolieren. Dabei entstehen keine neuen Punkte, Positionen und UVs
    # bleiben bitgenau.
    ausgewaehlt = mesh.extract_cells(maske).extract_surface(algorithm="dataset_surface")
    # extract_surface() verliert die Kennzeichnung als aktive Texturkoordinaten
    if "Texture Coordinates" in ausgewaehlt.point_data:
        ausgewaehlt.active_texture_coordinates = np.asarray(ausgewaehlt.point_data["Texture Coordinates"])
    return ausgewaehlt


def faerbe_messungen_ein(teile: list, messungen: list) -> tuple:
    #Teilt die Dreiecke jedes Scan-Teils in "gehoert zu Messung j" und "Rest",
    #statt wie frueher eine abgehobene rote Kopie der Flaeche ueber die Hand
    #zu legen. Die Stuecke der Messungen werden spaeter rot. Rueckgabe:
    #  rest_teile        [(PolyData, textur)] die Hand ohne die Flaechen
    #  innen_je_messung  je Messung eine Liste der Stuecke aus allen Teilen
    #
    #Nur GANZE Dreiecke, nicht an der Linie zerschnitten. Ein Schnitt legt
    #deckungsgleiche Punkte zusammen, an den UV-Naehten der PNG-Scans geht
    #dabei eine UV verloren und es gibt Regenbogenstreifen, siehe
    #docs/Schwierigkeiten_Finger_isolieren.pdf. Die Messwerte rechnen davon
    #unberuehrt exakt an der Linie (flaeche_aus_auswahl), nur das Bild im
    #gespeicherten Scan folgt den Dreieckskanten.
    #
    #Ein Dreieck gehoert zu Messung j, wenn das Selection-Feld (Nulldurchgang
    #= Linie, negativ = innen) in seiner Mitte negativ ist, also wenn mehr als
    #die Haelfte innen liegt. Das Feld ist linear, der Wert in der Mitte ist
    #der Mittelwert der drei Ecken. Ueberlappen sich zwei Flaechen, bekommt
    #die fruehere das Dreieck, nichts doppelt.

    # Das Feld gehoert zu den Punkten der Hand beim Zeichnen. Die Teile haben
    # eigene Punkte (an UV-Naehten doppelt), deshalb je Teilpunkt den
    # gleichen Handpunkt suchen. Ein Baum je Punkte-Array, normal nur einer.
    baeume = {}
    for messung in messungen:
        punkte = messung["auswahl_punkte"]
        if id(punkte) not in baeume:
            baeume[id(punkte)] = cKDTree(np.asarray(punkte))

    rest_teile = []
    innen_je_messung = [[] for _ in messungen]
    for pv_mesh, tex in teile:
        # Aus dem Lader kommen schon Dreiecke, triangulate macht keine neuen Punkte
        teil = pv_mesh if pv_mesh.is_all_triangles else pv_mesh.triangulate()
        dreiecke = teil.faces.reshape(-1, 4)[:, 1:]
        frei = np.ones(teil.n_cells, dtype=bool)

        for j, messung in enumerate(messungen):
            abstand, index = baeume[id(messung["auswahl_punkte"])].query(
                np.asarray(teil.points), distance_upper_bound=k.AUSWAHL_TREFFER_MM)
            werte = np.ones(teil.n_points)
            # Ohne Gegenstueck (z.B. Teil nur mit Vertex-Farben, darauf kann
            # nicht gezeichnet werden): aussen
            getroffen = np.isfinite(abstand)
            werte[getroffen] = np.asarray(messung["auswahl"])[index[getroffen]]

            innen = frei & (werte[dreiecke].mean(axis=1) < 0)
            if innen.any():
                innen_je_messung[j].append(_ganze_dreiecke(teil, innen))
                frei &= ~innen

        if frei.any():
            rest_teile.append((_ganze_dreiecke(teil, frei), tex))

    return rest_teile, innen_je_messung


# Der Strahlen-Baum der zuletzt benutzten Hand. Aufbauen dauert bei einem
# grossen Scan einen Moment, die Nummern einer Sitzung haben dieselbe Hand.
_strahl_baum = {"schluessel": None, "baum": None}


def _baum_fuer(hand_mesh: p_v.PolyData):
    schluessel = (id(hand_mesh), hand_mesh.n_points, hand_mesh.n_cells)
    if _strahl_baum["schluessel"] != schluessel:
        baum = vtk.vtkOBBTree()
        baum.SetDataSet(hand_mesh)
        baum.BuildLocator()
        _strahl_baum.update(schluessel=schluessel, baum=baum)
    return _strahl_baum["baum"]


def _normale_nach_aussen(hand_mesh: p_v.PolyData, position: np.ndarray, normale: np.ndarray) -> np.ndarray:
    #Prueft an der Stelle der Nummer, ob die Normale wirklich nach aussen
    #zeigt, und dreht sie sonst um. aussen_normalen entscheidet nur am
    #Schwerpunkt der ganzen Hand. Liegt die Flaeche auf einer Seite, die zur
    #Mitte der Hand schaut (Handflaechenseite eines Fingers, Innenseite einer
    #Rundung), zeigt aussen dort zum Schwerpunkt hin und die Nummer landete
    #im Finger.
    #
    #Gezaehlt wird, wie oft ein Strahl die Haut kreuzt. Startet er knapp
    #ausserhalb, sind es gerade viele (0, oder 2 durch einen Nachbarfinger),
    #startet er innen, ungerade viele. Je Seite mehrere Strahlen in einem
    #Kegel, die Mehrheit entscheidet. Einzelne Strahlen, die durch die
    #Oeffnung eines isolierten Fingers entkommen, kippen das nicht. Bei
    #Gleichstand bleibt es beim Schwerpunkt.
    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)
    hilfe = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    quer1 = np.cross(n, hilfe)
    quer1 /= np.linalg.norm(quer1)
    quer2 = np.cross(n, quer1)

    baum = _baum_fuer(hand_mesh)
    laenge = 2.0 * np.linalg.norm(np.ptp(np.asarray(hand_mesh.points), axis=0))
    kegel = np.radians(k.ZAHL_STRAHL_KEGEL_GRAD)
    winkel = np.linspace(0, 2 * np.pi, k.ZAHL_STRAHLEN_IM_KEGEL, endpoint=False)

    def aussen_stimmen(richtung):
        start = np.asarray(position, dtype=float) + richtung * k.ZAHL_STRAHL_START_MM
        strahlen = [richtung] + [np.cos(kegel) * richtung
                                 + np.sin(kegel) * (np.cos(w) * quer1 + np.sin(w) * quer2) for w in winkel]
        stimmen = 0
        for strahl in strahlen:
            treffer = vtk.vtkPoints()
            baum.IntersectWithLine(start, start + strahl * laenge, treffer, None)
            stimmen += treffer.GetNumberOfPoints() % 2 == 0
        return stimmen

    if aussen_stimmen(-n) > aussen_stimmen(n):
        return -n
    return n


def platzierung_der_zahl(flaeche: p_v.PolyData, hand_mesh: p_v.PolyData) -> tuple:
    """Findet Position, Normale und 'oben'-Richtung fuer die Nummer einer
    Messung. Rueckgabe: (position, normale, hoch)."""

    # Der Schwerpunkt einer gekruemmten Flaeche liegt IM Finger drin, also
    # zurueck auf die Oberflaeche ziehen.
    schwerpunkt = np.asarray(flaeche.points).mean(axis=0)
    index = flaeche.find_closest_point(schwerpunkt)
    position = np.asarray(flaeche.points[index])

    normalen = aussen_normalen(flaeche, hand_mesh)
    normale = normalen[index]
    if np.linalg.norm(normale) < 1e-9:
        # Laufen in dem Punkt viele Dreiecke zusammen, kann die Normale dort
        # leer sein. Dann das Mittel der naechsten Punkte drumherum.
        naechste = np.argsort(np.linalg.norm(np.asarray(flaeche.points) - position, axis=1))[:12]
        normale = normalen[naechste].sum(axis=0)

    # Der Schwerpunkt der ganzen Hand entscheidet nur grob, an der Stelle der
    # Nummer wird noch einmal nachgeprueft
    normale = _normale_nach_aussen(hand_mesh, position, normale)

    # Isolierte Finger liegen entlang Z, das ist die natuerliche Leserichtung.
    hoch = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(hoch, normale / np.linalg.norm(normale))) > 0.95:
        hoch = np.array([1.0, 0.0, 0.0])

    return position, normale, hoch


def ziffer_hoehe(flaeche_mm2: float) -> float:
    # Die Zahl soll kleine Tattoos nicht zudecken und bei grossen nicht
    # verschwinden - daher an die Kantenlaenge der Flaeche gekoppelt.
    return float(np.clip(np.sqrt(max(flaeche_mm2, 0.0)) / 2.5, 1.5, 6.0))


def passende_ziffer_hoehe(hand_mesh: p_v.PolyData, position: np.ndarray,
                          normale: np.ndarray, wunsch_hoehe: float,
                          versatz: float = k.ZAHL_VERSATZ) -> float:
    """Verkleinert die Ziffer, wenn sie sonst in der Oberflaeche versinken
    wuerde.

    Die Ziffer ist eine STARRE flache Platte. In einer engen konkaven
    Stelle (Hautfalte) steigt die Oberflaeche rundherum an, und die Ecken
    der Platte verschwinden darin - mehr Versatz hilft dort nicht, weil
    die Platte dann nur weiter gegen die ansteigenden Waende drueckt.
    Was hilft, ist eine kleinere Ziffer.

    Geprueft wird direkt: steigt die Hand im Umkreis der Ziffer ueber
    deren Ebene? Gemessen entlang der (verlaesslich nach aussen zeigenden)
    Normalen, daher unabhaengig von der Wicklung des Scans."""

    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)

    relativ = np.asarray(hand_mesh.points) - np.asarray(position, dtype=float)
    anstieg = relativ @ n                                   # Hoehe ueber der Ebene
    in_ebene = np.linalg.norm(relativ - np.outer(anstieg, n), axis=1)
    abstand = np.linalg.norm(relativ, axis=1)

    hoehe = wunsch_hoehe
    for _ in range(6):
        # halbe Diagonale der Ziffer: Breite liegt bei rund 1.2 x Hoehe
        umkreis = hoehe * k.ZIFFER_UMKREIS_FAKTOR

        # Nur die UMLIEGENDE Oberflaeche zaehlt. Die Begrenzung auf den
        # raeumlichen Abstand ist wichtig: sonst schlagen auch Punkte an,
        # die senkrecht weit weg sind (die gegenueberliegende Seite des
        # Fingers), in der Projektion aber nah liegen.
        nachbarn = (in_ebene <= umkreis) & (abstand <= umkreis + versatz)

        if not np.any(nachbarn) or anstieg[nachbarn].max() < versatz - k.ZIFFER_LUFT:
            break

        hoehe *= 0.75

    # Unter die Mindesthoehe nicht schrumpfen - eine Ziffer, die keiner mehr
    # lesen kann, nuetzt nichts, auch wenn sie dann frei steht.
    return max(hoehe, k.ZIFFER_MIN_HOEHE)


def zahl_auf_oberflaeche(
    text: str,
    position: np.ndarray,
    normale: np.ndarray,
    hoch: np.ndarray,
    hoehe_mm: float,
    versatz: float = k.ZAHL_VERSATZ,
) -> p_v.PolyData:
    """Baut eine 3D-Ziffer, die aufrecht und plan auf der Oberflaeche steht.

    pv.Text3D liegt flach in der xy-Ebene. Mit einer Orthonormalbasis
    (x = rechts, y = hoch, z = normale) als 4x4-Matrix wird sie an die
    richtige Stelle gedreht und geschoben."""

    n = np.asarray(normale, dtype=float)
    n = n / np.linalg.norm(n)

    hoch = np.asarray(hoch, dtype=float)
    hoch = hoch - np.dot(hoch, n) * n        # in die Tangentialebene projizieren
    hoch = hoch / np.linalg.norm(hoch)

    rechts = np.cross(hoch, n)

    matrix = np.eye(4)
    matrix[:3, 0] = rechts
    matrix[:3, 1] = hoch
    matrix[:3, 2] = n
    matrix[:3, 3] = np.asarray(position, dtype=float) + n * versatz

    ziffer = p_v.Text3D(text, depth=k.ZIFFER_TIEFE, height=hoehe_mm)
    return ziffer.transform(matrix, inplace=False)


def baue_zahl_fuer_messung(flaeche: p_v.PolyData, hand_mesh: p_v.PolyData,
                           nummer: int, flaeche_mm2: float) -> p_v.PolyData:
    """Bequemlichkeits-Wrapper: Platzierung bestimmen und Ziffer bauen."""
    position, normale, hoch = platzierung_der_zahl(flaeche, hand_mesh)

    hoehe = passende_ziffer_hoehe(
        hand_mesh, position, normale, ziffer_hoehe(flaeche_mm2))

    return zahl_auf_oberflaeche(str(nummer), position, normale, hoch, hoehe)


def vermessungs_ordner(scan_ordner: Path) -> tuple:
    """Zielordner und Basisname fuer eine neue Vermessung. Jedes Mal ein
    freier Name, also nach dem Speichern nicht noch einmal aufrufen, sondern
    den Ordner der gespeicherten .obj nehmen."""
    ziel_ordner = freier_scan_ordner(scan_ordner, "vermessen")
    return ziel_ordner, ziel_ordner.name


def speichere_vermessung(aktuelle_teile: list, hand_mesh: p_v.PolyData,
                         messungen: list, scan_ordner: Path) -> Path:
    """Schreibt den Scan samt vermessener Flaechen und Nummern als OBJ.

    'messungen' ist die Liste aus der UI, je Eintrag mindestens
    {"flaeche": PolyData, "flaeche_mm2": float, "auswahl": Selection-Feld,
    "auswahl_punkte": Punkte der Hand dazu}. Die Flaechen werden nicht mehr
    ueber die Hand gelegt, sondern die Dreiecke der Hand selbst werden rot,
    ganze Dreiecke entlang der Linie (faerbe_messungen_ein)."""

    if not messungen:
        raise ValueError("Keine Messungen zum Speichern vorhanden.")
    if any(messung.get("auswahl") is None for messung in messungen):
        raise ValueError("Zu einer Messung fehlt die Auswahl auf der Hand, bitte neu einzeichnen.")

    ziel_ordner, ziel_name = vermessungs_ordner(scan_ordner)
    save_path = ziel_ordner / f"{ziel_name}.obj"

    geometrien = {}
    rest_teile, innen_je_messung = faerbe_messungen_ein(aktuelle_teile, messungen)

    # 1) Die vermessenen Flaechen: die eingefaerbten Stuecke der Hand selbst,
    #    plus ihre Nummer
    for nummer, (messung, stuecke) in enumerate(zip(messungen, innen_je_messung), start=1):
        if stuecke:
            rote_flaeche = _als_trimesh(p_v.merge(stuecke) if len(stuecke) > 1 else stuecke[0])
            rote_flaeche.remove_unreferenced_vertices()
            _flaches_material(rote_flaeche, k.MESSUNG_FARBE)
            geometrien[f"vermessung_{nummer}"] = rote_flaeche
        else:
            # Ganz in einer frueheren Flaeche, dann ist sie dort schon rot
            print(f"Area {nummer} lies completely inside an earlier one and is already colored there")

        ziffer = _als_trimesh(
            baue_zahl_fuer_messung(messung["flaeche"], hand_mesh, nummer, messung["flaeche_mm2"]))
        _flaches_material(ziffer, k.ZAHL_FARBE)
        geometrien[f"vermessung_zahl_{nummer}"] = ziffer

    # 2) Die Hand ohne die Flaechen - mit ihrer echten Textur bzw. Vertex-Farben
    geometrien.update(_hand_geometrien(rest_teile))

    _szene_speichern(geometrien, ziel_ordner, save_path, scan_ordner, "flaechen")
    print(f"Vermessung ({len(messungen)} Flaechen) gespeichert unter: {save_path}")
    return save_path


def _hand_geometrien(teile: list) -> dict:
    # Die Scan-Teile als trimesh, mit ihrer echten Textur bzw. Vertex-Farben
    geometrien = {}
    for i, (pv_mesh, tex) in enumerate(teile):
        dreiecks_mesh = pv_mesh.triangulate()
        faces = dreiecks_mesh.faces.reshape(-1, 4)[:, 1:]

        if tex is not None:
            tmesh = trimesh.Trimesh(
                vertices=dreiecks_mesh.points, faces=faces, process=False)
            tmesh.visual = trimesh.visual.texture.TextureVisuals(
                uv=np.asarray(dreiecks_mesh.active_texture_coordinates),
                image=Image.fromarray(tex.to_array()),
            )

        elif "RGB" in dreiecks_mesh.point_data:
            tmesh = trimesh.Trimesh(
                vertices=dreiecks_mesh.points, faces=faces,
                vertex_colors=np.asarray(dreiecks_mesh.point_data["RGB"]), process=False)

        else:
            print(f"Warnung: Scan-Teil {i} hat weder Textur noch Vertex-Farben, wird uebersprungen.")
            continue

        geometrien[f"scan_teil_{i}"] = tmesh
    return geometrien


def _szene_speichern(geometrien: dict, ziel_ordner: Path, save_path: Path, scan_ordner: Path,
                     messart: str) -> None:
    # messart ("flaechen" / "strecken") steht in der scan.json, danach
    # waehlt die Zeitleiste das Piktogramm
    # Erst jetzt anlegen, vorher kann beim Bauen noch etwas schiefgehen
    ziel_ordner.mkdir(parents=True)
    try:
        trimesh.Scene(geometrien).export(str(save_path))
        scan_info_schreiben(ziel_ordner, "vermessen", scan_ordner, name_vorschlag(ziel_ordner, "vermessen"),
                            messart=messart)
    except Exception:
        # Ein halber Ordner wuerde als kaputter Scan in der Zeitleiste stehen
        shutil.rmtree(ziel_ordner, ignore_errors=True)
        raise


# ---------- Strecken ----------

# Normalen und Suchbaum der zuletzt benutzten Hand, wie beim Strahlen-Baum
_hand_daten_cache = {"schluessel": None, "normalen": None, "baum": None}


def _hand_daten(hand_mesh: p_v.PolyData) -> tuple:
    #Punktnormalen der ganzen Hand mit einheitlicher Wicklung, dazu ein
    #Suchbaum ueber ihre Punkte. Ob die Normalen nach aussen oder innen
    #zeigen, ist damit noch offen, das prueft _aussen_vorzeichen je Strecke.
    schluessel = (id(hand_mesh), hand_mesh.n_points, hand_mesh.n_cells)
    if _hand_daten_cache["schluessel"] != schluessel:
        mit = hand_mesh.compute_normals(point_normals=True, cell_normals=False, consistent_normals=True,
                                        auto_orient_normals=False, split_vertices=False)
        _hand_daten_cache.update(schluessel=schluessel, normalen=np.asarray(mit.point_normals, dtype=float),
                                 baum=cKDTree(np.asarray(hand_mesh.points)))
    return _hand_daten_cache["normalen"], _hand_daten_cache["baum"]


def _normale_an(hand_mesh: p_v.PolyData, punkt: np.ndarray) -> np.ndarray:
    # Normale am naechsten Handpunkt. Laufen dort viele Dreiecke zusammen und
    # ist sie leer, das Mittel der Nachbarn.
    normalen, baum = _hand_daten(hand_mesh)
    _, naechste = baum.query(np.asarray(punkt, dtype=float), k=12)
    normale = normalen[naechste[0]]
    if np.linalg.norm(normale) < 1e-9:
        normale = normalen[naechste].sum(axis=0)
    return normale


def _strecken_normalen(pfad: np.ndarray, hand_mesh: p_v.PolyData) -> np.ndarray:
    #Nach aussen zeigende Normale an jedem Punkt des Pfads. Die Wicklung ist
    #ueber die ganze Hand einheitlich, also reicht eine Pruefung an der Mitte
    #des Pfads fuer alle Punkte.
    normalen, baum = _hand_daten(hand_mesh)
    _, ids = baum.query(np.asarray(pfad, dtype=float))
    entlang = normalen[ids]
    mitte = len(pfad) // 2
    roh = _normale_an(hand_mesh, pfad[mitte])
    geprueft = _normale_nach_aussen(hand_mesh, pfad[mitte], roh)
    return entlang if np.dot(geprueft, roh) > 0 else -entlang


def baue_schlauch(pfad: np.ndarray, hand_mesh: p_v.PolyData) -> p_v.PolyData:
    #Duenner Schlauch entlang des Pfads. Die Mittellinie wird um den Radius
    #nach aussen gehoben, dann liegt der Schlauch auf der Haut auf, statt zur
    #Haelfte darin zu stecken.
    pfad = np.asarray(pfad, dtype=float)
    normalen = _strecken_normalen(pfad, hand_mesh)
    laenge = np.linalg.norm(normalen, axis=1, keepdims=True)
    normalen = np.divide(normalen, laenge, out=np.zeros_like(normalen), where=laenge > 1e-9)
    punkte = pfad + normalen * k.STRECKE_SCHLAUCH_VERSATZ
    # Doppelte Punkte hintereinander mag der Schlauch-Filter nicht
    behalten = np.r_[True, np.linalg.norm(np.diff(punkte, axis=0), axis=1) > 1e-6]
    punkte = punkte[behalten]
    linie = p_v.PolyData(punkte)
    linie.lines = np.r_[len(punkte), np.arange(len(punkte))]
    return linie.tube(radius=k.STRECKE_SCHLAUCH_RADIUS, n_sides=10, capping=True)


def platzierung_an_strecke(pfad: np.ndarray, hand_mesh: p_v.PolyData) -> tuple:
    #Position, Normale und 'oben'-Richtung fuer die Nummer einer Strecke.
    #In der Mitte des Pfads (nach Laenge), aber zur Seite geschoben, damit
    #sie die Linie nicht verdeckt, und wieder auf die Haut gezogen.
    pfad = np.asarray(pfad, dtype=float)
    bis_hier = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(pfad, axis=0), axis=1))]
    i = int(np.clip(np.searchsorted(bis_hier, bis_hier[-1] / 2), 0, len(pfad) - 1))
    mitte = pfad[i]
    richtung = pfad[min(i + 1, len(pfad) - 1)] - pfad[max(i - 1, 0)]

    normale = _normale_nach_aussen(hand_mesh, mitte, _normale_an(hand_mesh, mitte))
    normale = normale / np.linalg.norm(normale)
    seite = np.cross(normale, richtung)
    position = mitte
    if np.linalg.norm(seite) > 1e-9:
        seite /= np.linalg.norm(seite)
        ziel = mitte + seite * (k.STRECKE_ZIFFER_HOEHE * 0.8 + 2 * k.STRECKE_SCHLAUCH_RADIUS)
        neben = np.asarray(hand_mesh.points[hand_mesh.find_closest_point(ziel)])
        # Springt der naechste Punkt woanders hin (z.B. auf den Nachbarfinger),
        # bleibt die Nummer lieber auf dem Pfad
        if np.linalg.norm(neben - ziel) < k.STRECKE_ZIFFER_HOEHE:
            position = neben
            normale = _normale_nach_aussen(hand_mesh, position, _normale_an(hand_mesh, position))
            normale = normale / np.linalg.norm(normale)

    # Isolierte Finger liegen entlang Z, das ist die natuerliche Leserichtung
    hoch = np.array([0.0, 0.0, 1.0])
    if abs(np.dot(hoch, normale)) > 0.95:
        hoch = np.array([1.0, 0.0, 0.0])
    return position, normale, hoch


def baue_zahl_fuer_strecke(pfad: np.ndarray, hand_mesh: p_v.PolyData, nummer: int) -> p_v.PolyData:
    position, normale, hoch = platzierung_an_strecke(pfad, hand_mesh)
    hoehe = passende_ziffer_hoehe(hand_mesh, position, normale, k.STRECKE_ZIFFER_HOEHE)
    return zahl_auf_oberflaeche(str(nummer), position, normale, hoch, hoehe)


def speichere_strecken(aktuelle_teile: list, hand_mesh: p_v.PolyData,
                       strecken: list, scan_ordner: Path) -> Path:
    #Schreibt den Scan mit den Strecken als roten Schlaeuchen und ihren
    #Nummern als OBJ, in einen eigenen Ordner unter vermessene_scans wie die
    #Flaechen. Die Hand selbst bleibt unveraendert. 'strecken' ist die Liste
    #aus der UI, je Eintrag mindestens {"pfad": Punkte entlang der Haut}.
    if not strecken:
        raise ValueError("Keine Strecken zum Speichern vorhanden.")

    ziel_ordner, ziel_name = vermessungs_ordner(scan_ordner)
    save_path = ziel_ordner / f"{ziel_name}.obj"

    geometrien = {}
    for nummer, strecke in enumerate(strecken, start=1):
        schlauch = _als_trimesh(baue_schlauch(strecke["pfad"], hand_mesh))
        _flaches_material(schlauch, k.MESSUNG_FARBE)
        geometrien[f"strecke_{nummer}"] = schlauch

        ziffer = _als_trimesh(baue_zahl_fuer_strecke(strecke["pfad"], hand_mesh, nummer))
        _flaches_material(ziffer, k.ZAHL_FARBE)
        geometrien[f"strecke_zahl_{nummer}"] = ziffer

    geometrien.update(_hand_geometrien(aktuelle_teile))
    _szene_speichern(geometrien, ziel_ordner, save_path, scan_ordner, "strecken")
    print(f"Vermessung ({len(strecken)} Strecken) gespeichert unter: {save_path}")
    return save_path


# ---------- Volumen ----------

def volumen_darstellung(teile: list, hand_mesh: p_v.PolyData, messung: dict) -> tuple:
    #Was beim Volumen zu sehen ist, im Viewer und im gespeicherten Scan
    #gleich: (rest_teile, rot, ebene).
    #  rot   die Dreiecke der Hand, die als Volumen zaehlen (ganze Dreiecke,
    #        wie bei den Flaechen), wird durchsichtig rot
    #  ebene das gelbe Quadrat in der Schnittebene, None ohne Ebene
    #  rest  die uebrige Hand mit ihrer Textur
    #'messung' braucht "auswahl" und "auswahl_punkte" (messungen.volumen_auswahl),
    #dazu "ebene_punkt" und "ebene_normale" (beide None ohne Ebene).
    rest_teile, innen = faerbe_messungen_ein(teile, [messung])
    stuecke = innen[0]
    rot = (p_v.merge(stuecke) if len(stuecke) > 1 else stuecke[0]) if stuecke else None
    ebene = None
    if messung.get("ebene_punkt") is not None:
        ebene = schnitt_ebene_flaeche(hand_mesh, messung["ebene_punkt"], messung["ebene_normale"])
    return rest_teile, rot, ebene


def speichere_volumen(aktuelle_teile: list, hand_mesh: p_v.PolyData, messung: dict,
                      scan_ordner: Path) -> Path:
    #Eine Volumen-Messung als eigener vermessener Scan: das gemessene Volumen
    #durchsichtig rot, die Schnittebene durchsichtig gelb, der Rest der Hand
    #mit Textur. Das Rot kommt als erstes Objekt in die OBJ, daran erkennt
    #patientenordner.messart_von den Scan auch ohne Eintrag in der scan.json.
    rest_teile, rot, ebene = volumen_darstellung(aktuelle_teile, hand_mesh, messung)
    if rot is None:
        raise ValueError("Auf der gemessenen Seite der Ebene liegt nichts vom Scan.")

    ziel_ordner, ziel_name = vermessungs_ordner(scan_ordner)
    save_path = ziel_ordner / f"{ziel_name}.obj"

    geometrien = {}
    volumen = _als_trimesh(rot)
    volumen.remove_unreferenced_vertices()
    _flaches_material(volumen, k.VOLUMEN_FARBE, k.VOLUMEN_DECKKRAFT)
    geometrien["volumen_1"] = volumen
    if ebene is not None:
        flaeche = _als_trimesh(ebene)
        _flaches_material(flaeche, k.EBENE_FARBE, k.EBENE_DECKKRAFT)
        geometrien["volumen_ebene_1"] = flaeche
    geometrien.update(_hand_geometrien(rest_teile))

    _szene_speichern(geometrien, ziel_ordner, save_path, scan_ordner, "volumen")
    print(f"Vermessung (Volumen {messung['volumen_mm3']:.1f} mm3) gespeichert unter: {save_path}")
    return save_path


def schreibe_volumen_liste(messung: dict, ziel_ordner: Path, ziel_name: str):
    #Wie die anderen Listen, eine Zeile je Angabe: Art der Messung, Volumen
    #in mm3 und ml, die Schnittebene und bei Markierung oder Ring die Farbe
    #und wie viele Punkte davon gefunden wurden. Liegt direkt in
    #'vermessene_scans' neben dem Scan-Ordner. None, wenn openpyxl fehlt.
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print("openpyxl ist nicht installiert - Excel-Liste wird uebersprungen.")
        return None

    pfad = Path(ziel_ordner) / f"{ziel_name}.xlsx"
    mappe = Workbook()
    blatt = mappe.active
    blatt.title = "Volumen"

    zeilen = [
        ("Scan", ziel_name),
        ("Datum", date.today().isoformat()),
        None,
        ("Messung", messung["art"]),
        ("Volumen [mm3]", round(messung["volumen_mm3"], 1)),
        ("Volumen [ml]", round(messung["volumen_mm3"] / 1000.0, 3)),
    ]
    if messung.get("ebene_punkt") is not None:
        punkt = np.asarray(messung["ebene_punkt"], dtype=float)
        normale = np.asarray(messung["ebene_normale"], dtype=float)
        zeilen.append(("Schnittebene Punkt [mm]", " / ".join(f"{w:.1f}" for w in punkt)))
        zeilen.append(("Schnittebene Normale", " / ".join(f"{w:.3f}" for w in normale)))
    if messung.get("versatz_mm") is not None:
        # Mit dem Regler verschoben: gegenueber dem offenen Ende bzw. der Markierung
        zeilen.append((f"{messung.get('versatz_text', 'Ebene verschoben')} [mm]", round(messung["versatz_mm"], 1)))
    if messung.get("farbe"):
        zeilen.append(("Markierungsfarbe", messung["farbe"]))
    if messung.get("punkte_anzahl") is not None:
        zeilen.append(("Gefundene Punkte", int(messung["punkte_anzahl"])))

    for nummer, zeile in enumerate(zeilen, start=1):
        if zeile is None:
            continue
        blatt.cell(row=nummer, column=1, value=zeile[0]).font = Font(bold=True)
        blatt.cell(row=nummer, column=2, value=zeile[1])
    blatt.column_dimensions["A"].width = 26
    blatt.column_dimensions["B"].width = 36

    mappe.save(str(pfad))
    print(f"Ergebnisliste gespeichert unter: {pfad}")
    return pfad


def _anteil_flaeche(messung: dict) -> float:
    """Der Teil einer Messung, der zur Bezugsflaeche gehoert, also oberhalb der
    Zwischenfingerfalte liegt. Fehlt die Angabe, zaehlt die ganze Flaeche."""
    return messung.get("flaeche_anteil_mm2", messung["flaeche_mm2"])


def schreibe_ergebnis_liste(messungen: list, ziel_ordner: Path, ziel_name: str,
                            finger_flaeche_mm2: float | None = None):
    """Schreibt die Messergebnisse als Excel-Liste in 'ziel_ordner'.

    Aufgerufen wird das mit 'vermessene_scans' selbst, nicht mit dem
    Scan-Unterordner - die Listen aller Scans eines Patienten liegen also
    nebeneinander, eine Ebene ueber den Scans.

    Gibt den Pfad zurueck - oder None, wenn openpyxl fehlt. Dann ist der
    OBJ-Export trotzdem schon geschrieben und die App laeuft weiter.

    'finger_flaeche_mm2' ist die Oberflaeche des Fingers ab der
    Zwischenfingerfalte (siehe messungen.flaeche_ab_fingerzwischenfalte).
    Wird sie uebergeben, kommt je Messung der Anteil in Prozent dazu."""

    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print("openpyxl ist nicht installiert - Excel-Liste wird uebersprungen.")
        return None

    pfad = Path(ziel_ordner) / f"{ziel_name}.xlsx"

    mappe = Workbook()
    blatt = mappe.active
    blatt.title = "Vermessung"

    blatt["A1"] = "Scan"
    blatt["B1"] = ziel_name
    blatt["A2"] = "Datum"
    blatt["B2"] = date.today().isoformat()

    # Mit Bezugsflaeche kommt die Spalte "Anteil [%]" dazu
    mit_anteil = bool(finger_flaeche_mm2)
    spalten = ["Nr", "Flaeche [mm2]", "Umfang [mm]"] + (["Anteil [%]"] if mit_anteil else [])

    kopf_zeile = 4
    for spalte, titel in enumerate(spalten, start=1):
        zelle = blatt.cell(row=kopf_zeile, column=spalte, value=titel)
        zelle.font = Font(bold=True)

    for i, messung in enumerate(messungen, start=1):
        zeile = kopf_zeile + i
        blatt.cell(row=zeile, column=1, value=i)
        blatt.cell(row=zeile, column=2, value=round(messung["flaeche_mm2"], 1))
        blatt.cell(row=zeile, column=3, value=round(messung["umfang_mm"], 1))
        if mit_anteil:
            blatt.cell(row=zeile, column=4,
                       value=round(_anteil_flaeche(messung) / finger_flaeche_mm2 * 100, 1))

    flaeche_gesamt = sum(m["flaeche_mm2"] for m in messungen)
    summen_zeile = kopf_zeile + len(messungen) + 1
    blatt.cell(row=summen_zeile, column=1, value="Summe").font = Font(bold=True)
    blatt.cell(row=summen_zeile, column=2, value=round(flaeche_gesamt, 1)).font = Font(bold=True)
    blatt.cell(row=summen_zeile, column=3,
               value=round(sum(m["umfang_mm"] for m in messungen), 1)).font = Font(bold=True)
    if mit_anteil:
        anteil_gesamt = sum(_anteil_flaeche(m) for m in messungen)
        blatt.cell(row=summen_zeile, column=4,
                   value=round(anteil_gesamt / finger_flaeche_mm2 * 100, 1)).font = Font(bold=True)
        # Bezugsgroesse darunter, damit nachvollziehbar ist, worauf sich die Prozente beziehen
        bezug_zeile = summen_zeile + 2
        blatt.cell(row=bezug_zeile, column=1,
                   value="Fingerflaeche ab Zwischenfingerfalte [mm2]").font = Font(bold=True)
        blatt.cell(row=bezug_zeile, column=2, value=round(finger_flaeche_mm2, 1))

    for spalte, breite in zip("ABCD", (42 if mit_anteil else 16, 16, 16, 16)):
        blatt.column_dimensions[spalte].width = breite

    mappe.save(str(pfad))
    print(f"Ergebnisliste gespeichert unter: {pfad}")
    return pfad


def schreibe_strecken_liste(strecken: list, ziel_ordner: Path, ziel_name: str):
    #Wie schreibe_ergebnis_liste, nur fuer Strecken: je Strecke Laenge,
    #Anzahl der gesetzten Punkte und die Teilstrecken zwischen ihnen. Liegt
    #ebenso direkt in 'vermessene_scans' neben dem Scan-Ordner. Gibt den Pfad
    #zurueck, oder None, wenn openpyxl fehlt.
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font
    except ImportError:
        print("openpyxl ist nicht installiert - Excel-Liste wird uebersprungen.")
        return None

    pfad = Path(ziel_ordner) / f"{ziel_name}.xlsx"

    mappe = Workbook()
    blatt = mappe.active
    blatt.title = "Strecken"

    blatt["A1"] = "Scan"
    blatt["B1"] = ziel_name
    blatt["A2"] = "Datum"
    blatt["B2"] = date.today().isoformat()

    kopf_zeile = 4
    for spalte, titel in enumerate(["Nr", "Laenge [mm]", "Punkte", "Teilstrecken [mm]"], start=1):
        blatt.cell(row=kopf_zeile, column=spalte, value=titel).font = Font(bold=True)

    for i, strecke in enumerate(strecken, start=1):
        zeile = kopf_zeile + i
        blatt.cell(row=zeile, column=1, value=i)
        blatt.cell(row=zeile, column=2, value=round(strecke["laenge_mm"], 1))
        blatt.cell(row=zeile, column=3, value=strecke["punkte_anzahl"])
        blatt.cell(row=zeile, column=4, value=" + ".join(f"{t:.1f}" for t in strecke["teil_laengen"]))

    summen_zeile = kopf_zeile + len(strecken) + 1
    blatt.cell(row=summen_zeile, column=1, value="Summe").font = Font(bold=True)
    blatt.cell(row=summen_zeile, column=2,
               value=round(sum(s["laenge_mm"] for s in strecken), 1)).font = Font(bold=True)

    for spalte, breite in zip("ABCD", (16, 16, 10, 32)):
        blatt.column_dimensions[spalte].width = breite

    mappe.save(str(pfad))
    print(f"Ergebnisliste gespeichert unter: {pfad}")
    return pfad
