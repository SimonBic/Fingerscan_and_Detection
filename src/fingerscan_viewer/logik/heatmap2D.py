from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import konstanten as k
from logik.draw_area_on_scan import lese_markierungsfarbe
from logik.heatmap3D import farb_prioritaet, lade_markierung_mesh

# Dieselbe Schrift wie in der Oberflaeche, auch im gespeicherten Bild. Einmal
# beim Laden anmelden, jedes weitere addfont legte sie doppelt in die Liste.
# Fehlt ein Zeichen oder die ganze Schrift, springt DejaVu Serif ein.
for _pfad in (k.SCHRIFT_ORDNER / name for name in k.SCHRIFT_DATEIEN):
    if _pfad.is_file():
        font_manager.fontManager.addfont(str(_pfad))
PLOT_SCHRIFT = {"font.family": "serif", "font.serif": [k.SCHRIFT_FAMILIE, "DejaVu Serif"]}


def schnitt_winkel(winkel_alle: np.ndarray) -> float:
    #Der Schnitt der Abwicklung kommt in die Mitte der groessten freien
    #Luecke rund um den Finger, dann teilt er keine Flaeche. Frueher lag er
    #fest bei +X (90 Grad neben dem Nagel) und lief im Showcase mitten durch
    #Rot und Orange, Teile davon landeten ganz rechts am anderen Ende.
    #winkel_alle: Winkel (Bogenmass) aller Markierungspunkte aller Untersuchungen
    if len(winkel_alle) == 0:
        return 0.0
    w = np.sort(np.mod(winkel_alle, 2 * np.pi))
    luecken = np.diff(np.append(w, w[0] + 2 * np.pi))
    i = int(np.argmax(luecken))
    return float(np.mod(w[i] + luecken[i] / 2, 2 * np.pi))


def _winkel_radius(punkte: np.ndarray) -> tuple:
    return np.arctan2(punkte[:, 1], punkte[:, 0]), np.hypot(punkte[:, 0], punkte[:, 1])


def dreiecke_abwickeln(punkte: np.ndarray, dreiecke: np.ndarray, schnitt: float) -> np.ndarray:
    #Jede Ecke abgewickelt: Winkel ab dem Schnitt mal Radius, Hoehe bleibt.
    #Rueckgabe (m, 3, 2), also je Dreieck seine drei Ecken in 2D. Je Dreieck
    #und nicht je Punkt, damit ein Dreieck, das doch ueber dem Schnitt liegt
    #(geht nur, wenn eine Markierung ganz um den Finger herum geht), nicht
    #quer uebers ganze Bild gezogen wird. Es kommt dann zusammenhaengend an
    #die Seite mit dem groesseren Winkel.
    winkel, radius = _winkel_radius(punkte)
    winkel = np.mod(winkel - schnitt, 2 * np.pi)
    w = winkel[dreiecke]
    ueber_schnitt = (w.max(axis=1) - w.min(axis=1)) > np.pi
    w[ueber_schnitt] = np.where(w[ueber_schnitt] < np.pi, w[ueber_schnitt] + 2 * np.pi, w[ueber_schnitt])
    return np.stack([w * radius[dreiecke], punkte[dreiecke, 2]], axis=-1)


def randlinien(dreiecke: np.ndarray, ecken_2d: np.ndarray) -> np.ndarray:
    #Die Kanten, die nur zu einem Dreieck gehoeren, also der Umriss der
    #Flaeche (aussen und um echte Loecher). Mit den 2D-Ecken genau des
    #Dreiecks, damit der Umriss zur gezeichneten Flaeche passt.
    #Rueckgabe (r, 2, 2) fuer LineCollection
    paare = [(0, 1), (1, 2), (2, 0)]
    kanten = np.concatenate([np.sort(dreiecke[:, list(paar)], axis=1) for paar in paare])
    _, umkehr, anzahl = np.unique(kanten, axis=0, return_inverse=True, return_counts=True)
    einzeln = anzahl[umkehr.ravel()] == 1
    m = len(dreiecke)
    dreieck = np.tile(np.arange(m), 3)[einzeln]
    von = np.repeat([a for a, _ in paare], m)[einzeln]
    bis = np.repeat([b for _, b in paare], m)[einzeln]
    return np.stack([ecken_2d[dreieck, von], ecken_2d[dreieck, bis]], axis=1)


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

    # Erst alle Markierungen laden und wie im 3D-Verlauf drehen und schieben,
    # der Schnitt haengt an allen zusammen
    flaechen = []
    for obj_pfad, beschriftung, (R, versatz) in eintraege:
        try:
            punkte, dreiecke = lade_markierung_mesh(obj_pfad)
            farbe_rgb = lese_markierungsfarbe(obj_pfad)
        except ValueError as e:
            print(f"Ueberspringe {obj_pfad.name}: {e}")
            continue
        if not len(dreiecke):
            print(f"Ueberspringe {obj_pfad.name}: keine Dreiecke, nur Punkte")
            continue
        ausgerichtet = (R @ np.asarray(punkte, dtype=float).T).T
        ausgerichtet[:, 2] += versatz
        flaechen.append((ausgerichtet, dreiecke, tuple(c / 255 for c in farbe_rgb), farbe_rgb, beschriftung))

    if flaechen:
        winkel, radius = _winkel_radius(np.vstack([f[0] for f in flaechen]))
        # Punkte ganz nah an der Fingerachse (an der Spitze) haben einen
        # beliebigen Winkel, die sollen die Luecke nicht zumachen
        weit_genug = radius >= 0.5 * np.median(radius)
        schnitt = schnitt_winkel(winkel[weit_genug] if weit_genug.any() else winkel)
        mittlerer_radius = float(np.median(radius))
    else:
        schnitt, mittlerer_radius = 0.0, 0.0

    # Ueberlappen sich Flaechen, liegt wie im 3D-Verlauf der hoehere Rang
    # oben (farb_prioritaet). Die Umrisse aller Flaechen kommen danach ueber
    # alles, so sieht man eine verdeckte Flaeche trotzdem in voller Groesse.
    # Die Kante in derselben Farbe macht die hellen Naehte zwischen den
    # Dreiecken zu.
    legende = []
    for ausgerichtet, dreiecke, farbe, farbe_rgb, beschriftung in flaechen:
        rang = farb_prioritaet(farbe_rgb)
        ecken_2d = dreiecke_abwickeln(ausgerichtet, dreiecke, schnitt)
        ax.add_collection(PolyCollection(ecken_2d, facecolors=farbe, edgecolors=farbe,
                                         linewidths=0.3, zorder=2 + 0.01 * rang))
        ax.add_collection(LineCollection(randlinien(dreiecke, ecken_2d), colors=[farbe],
                                         linewidths=1.5, zorder=4 + 0.01 * rang))
        legende.append(Patch(facecolor=farbe, edgecolor=farbe, label=beschriftung))

    # Der Schnitt wandert jetzt, deshalb die Nagelmitte (+Y nach dem
    # Ausrichten) als Linie zur Orientierung. Ungefaehr, weil die Abwicklung
    # mit dem Radius jedes Punkts rechnet und hier der mittlere genommen wird.
    if flaechen:
        nagel_x = np.mod(np.pi / 2 - schnitt, 2 * np.pi) * mittlerer_radius
        ax.axvline(nagel_x, color="0.3", linestyle="--", linewidth=1.2, zorder=6)
        legende.append(Line2D([], [], color="0.3", linestyle="--", label="Nagelmitte"))

    ax.autoscale_view()
    ax.set_xlabel("Bogenlaenge um den Finger (mm)")
    ax.set_ylabel("Hoehe ueber der Nagelmitte (mm)")
    ax.set_title(f"Genesungsverlauf D{digitus} - abgewickelte Markierungen")
    # Legende unter die Grafik, jetzt wo die Flaechen gefuellt sind, hat
    # sie sonst schnell eine davon verdeckt
    if legende:
        ax.legend(handles=legende, loc="upper center", bbox_to_anchor=(0.5, -0.1), frameon=False)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.3)

    heatmap_ordner = patienten_ordner / "heatmap"
    heatmap_ordner.mkdir(exist_ok=True)
    save_path = heatmap_ordner / f"Genesungsverlauf_D{digitus}.png"
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    print(f"Plot gespeichert unter: {save_path}")
    # Kein plt.show(): das oeffnet ein blockierendes matplotlib-Fenster
    # neben Qt. Angezeigt wird das gespeicherte Bild von der UI selbst.
    plt.close(fig)
    return save_path