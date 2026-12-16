from pathlib import Path
import numpy as np
import trimesh
import matplotlib.pyplot as plt
from matplotlib import font_manager

import konstanten as k
from logik.draw_area_on_scan import lese_markierungsfarbe

# Dieselbe Schrift wie in der Oberflaeche, auch im gespeicherten Bild. Einmal
# beim Laden anmelden, jedes weitere addfont legte sie doppelt in die Liste.
# Fehlt ein Zeichen oder die ganze Schrift, springt DejaVu Serif ein.
for _pfad in (k.SCHRIFT_ORDNER / name for name in k.SCHRIFT_DATEIEN):
    if _pfad.is_file():
        font_manager.fontManager.addfont(str(_pfad))
PLOT_SCHRIFT = {"font.family": "serif", "font.serif": [k.SCHRIFT_FAMILIE, "DejaVu Serif"]}


def punkt_abwickeln(punkt: np.ndarray) -> tuple:
    x, y, z = punkt
    winkel = np.arctan2(y, x) % (2 * np.pi)
    radius = np.hypot(x, y)
    bogenlaenge = winkel * radius
    hoehe = z
    return bogenlaenge, hoehe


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


def flaeche_abwickeln(punkte_3d: np.ndarray) -> np.ndarray:
    return np.array([punkt_abwickeln(p) for p in punkte_3d])


def heatmap_main(patienten_ordner, eintraege, digitus):
    # Erzeugt den 2D-'Genesungsverlauf' - eine abgewickelte Ansicht der
    # gewaehlten Markierungen eines Fingers uebereinander, jede in ihrer
    # eigenen, aus der Datei zurueckgelesenen Untersuchungs-Farbe.
    # eintraege: [(obj_pfad, beschriftung, (R, versatz))], beschriftung kommt
    # in die Legende. R und versatz sind die Ausrichtung am Nagel aus dem
    # 3D-Verlauf (ausrichtung_aus_ansicht): Nagel auf +Y, Nagelmitte auf z = 0.
    # Frueher wurde roh im Koordinatensystem vom Isolieren abgewickelt, das
    # haengt aber am Nachbarfinger, der beim Isolieren gewaehlt wurde.
    # Gespeichert je Digitus, sonst ueberschreibt ein Finger den anderen.
    patienten_ordner = Path(patienten_ordner)
    if not eintraege:
        print("Keine markierten Scans fuer diesen Finger gewaehlt.")
        return None

    with plt.rc_context(PLOT_SCHRIFT):
        return _heatmap_zeichnen(patienten_ordner, eintraege, digitus)


def _heatmap_zeichnen(patienten_ordner, eintraege, digitus):
    fig, ax = plt.subplots(figsize=(8, 10))

    for obj_pfad, beschriftung, (R, versatz) in eintraege:
        try:
            flaeche_punkte = lade_markierung(obj_pfad)
            farbe_rgb = lese_markierungsfarbe(obj_pfad)
        except ValueError as e:
            print(f"Ueberspringe {obj_pfad.name}: {e}")
            continue

        # Wie im 3D-Verlauf drehen und schieben. Der Schnitt der Abwicklung
        # (Winkel 0, +X) liegt damit seitlich, 90 Grad neben der Nagelmitte.
        ausgerichtet = (R @ np.asarray(flaeche_punkte, dtype=float).T).T
        ausgerichtet[:, 2] += versatz
        farbe_matplotlib = tuple(c / 255 for c in farbe_rgb)
        koordinaten_2d = flaeche_abwickeln(ausgerichtet)
        ax.scatter(koordinaten_2d[:, 0], koordinaten_2d[:, 1],
                   color=farbe_matplotlib, label=beschriftung, s=8, alpha=0.7)

    ax.set_xlabel("Bogenlaenge um den Finger (mm)")
    ax.set_ylabel("Hoehe ueber der Nagelmitte (mm)")
    ax.set_title(f"Genesungsverlauf D{digitus} - abgewickelte Markierungen")
    ax.legend()
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)

    heatmap_ordner = patienten_ordner / "heatmap"
    heatmap_ordner.mkdir(exist_ok=True)
    save_path = heatmap_ordner / f"Genesungsverlauf_D{digitus}.png"
    plt.savefig(save_path, dpi=150)
    print(f"Plot gespeichert unter: {save_path}")
    # Kein plt.show(): das oeffnet ein blockierendes matplotlib-Fenster
    # neben Qt. Angezeigt wird das gespeicherte Bild von der UI selbst.
    plt.close(fig)
    return save_path