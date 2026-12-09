import os
import sys
import traceback

if sys.platform.startswith("linux"):
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    import PySide6
    qt_lib_pfad = os.path.join(os.path.dirname(PySide6.__file__), "Qt", "lib")
    os.environ["LD_LIBRARY_PATH"] = qt_lib_pfad + os.pathsep + os.environ.get("LD_LIBRARY_PATH", "")

# Vor allen weiteren Importen: ab hier landet jede Ausgabe zusaetzlich im
# Terminal-Fenster der Software. Spaeter gestartet fehlte genau das, was die
# Bibliotheken beim Laden ausgeben.
from ui_unterklassen.terminal.terminal_mitschnitt import starte_mitschnitt
starte_mitschnitt()

from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QPen
from PySide6.QtWidgets import QApplication, QSplashScreen, QMessageBox

import konstanten as k
from theme import QSS
from schriften import schriften_laden


def ladefenster_zeigen(app):
    # Sofort etwas zeigen. Bis VTK, pyvista und matplotlib geladen sind,
    # vergehen auf langsamen Rechnern einige Sekunden, beim allerersten Start
    # auf dem Mac noch mehr. Ohne das saehe es aus, als waere nichts passiert.
    breite, hoehe = k.LADEFENSTER_GROESSE
    skala = app.primaryScreen().devicePixelRatio() if app.primaryScreen() else 1.0
    bild = QPixmap(round(breite * skala), round(hoehe * skala))
    bild.setDevicePixelRatio(skala)
    bild.fill(QColor("#FFFFFF"))
    maler = QPainter(bild)
    maler.setRenderHint(QPainter.Antialiasing)
    maler.setRenderHint(QPainter.SmoothPixmapTransform)
    maler.setPen(QPen(QColor("#4A90D9"), 2))
    maler.drawRect(1, 1, breite - 2, hoehe - 2)
    logo = k.LADEFENSTER_LOGO
    maler.drawPixmap(QRect((breite - logo) // 2, 28, logo, logo), QPixmap(str(k.LOGO_PFAD)))
    schrift = QFont(k.SCHRIFT_FAMILIE)
    schrift.setPixelSize(22)
    schrift.setBold(True)
    maler.setFont(schrift)
    maler.setPen(QColor("#1F2937"))
    maler.drawText(QRect(0, logo + 44, breite, 30), Qt.AlignCenter, "Fingerscan Viewer")
    schrift.setPixelSize(15)
    schrift.setBold(False)
    maler.setFont(schrift)
    maler.setPen(QColor("#6B7280"))
    maler.drawText(QRect(0, logo + 78, breite, 24), Qt.AlignCenter, "wird geladen …")
    maler.end()
    fenster = QSplashScreen(bild)
    fenster.show()
    app.processEvents()
    return fenster


def startfehler_zeigen(details):
    # Statt sich stumm zu schliessen. Die ganze Meldung unter "Details".
    if sys.platform == "darwin":
        ort = "Sie steht auch in ~/Library/Logs/Fingerscan Viewer.log."
    else:
        ort = "Sie steht auch im Terminal-Fenster bzw. in der Konsole."
    letzte_zeile = details.strip().splitlines()[-1] if details.strip() else "unbekannter Fehler"
    box = QMessageBox(QMessageBox.Critical, "Fingerscan Viewer",
                      "Der Fingerscan Viewer konnte nicht starten.\n\n"
                      f"{letzte_zeile}\n\n"
                      f"Die vollständige Meldung steht unter \"Details\". {ort}")
    box.setDetailedText(details)
    box.exec()


def starten():
    app = QApplication(sys.argv)
    # Icon im Dock (macOS) bzw. in der Taskleiste, schon fuer das Ladefenster
    app.setWindowIcon(QIcon(str(k.LOGO_PFAD)))
    # Vor dem Stylesheet, das verlangt die Schrift schon beim Namen
    schriften_laden(app)
    app.setStyleSheet(QSS)
    ladefenster = ladefenster_zeigen(app)
    try:
        # Erst hier die schweren Pakete, das Ladefenster ist schon zu sehen
        from userinterface import HauptFenster
        fenster = HauptFenster()
    except Exception:
        details = traceback.format_exc()
        print(details, file=sys.stderr)
        ladefenster.close()
        startfehler_zeigen(details)
        sys.exit(1)
    fenster.show()
    ladefenster.finish(fenster)
    sys.exit(app.exec())


if __name__ == "__main__":
    starten()
