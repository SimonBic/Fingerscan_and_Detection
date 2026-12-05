#Die mitgelieferte Schrift (Latin Modern Roman aus src/fonts) fuer Qt und
#matplotlib anmelden. Ohne das nimmt jeder Rechner, was er gerade hat, auf
#Windows und macOS meist Times New Roman.

from PySide6.QtGui import QFontDatabase

import konstanten as k


def schrift_pfade():
    #Die Schriftdateien, die es auch wirklich gibt
    return [k.SCHRIFT_ORDNER / name for name in k.SCHRIFT_DATEIEN
            if (k.SCHRIFT_ORDNER / name).is_file()]


def schriften_laden(app):
    #Nach dem Erzeugen der QApplication aufrufen, vor dem Stylesheet. Fehlt
    #eine Datei, greift der Rueckfall aus theme.py (CMU Serif oder irgendeine
    #Serifenschrift), die Software laeuft trotzdem.
    geladen = 0
    for pfad in schrift_pfade():
        if QFontDatabase.addApplicationFont(str(pfad)) >= 0:
            geladen += 1
        else:
            print(f"Font file {pfad.name} could not be loaded")
    if geladen:
        # Auch fuer alles, was das Stylesheet nicht erreicht
        schrift = app.font()
        schrift.setFamily(k.SCHRIFT_FAMILIE)
        app.setFont(schrift)
    print(f"{geladen} of {len(k.SCHRIFT_DATEIEN)} font files of {k.SCHRIFT_FAMILIE} loaded from {k.SCHRIFT_ORDNER}")
