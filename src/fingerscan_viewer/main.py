import os
import sys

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

from PySide6.QtWidgets import QApplication

from theme import QSS
from schriften import schriften_laden
from userinterface import HauptFenster
 
if __name__ == "__main__":
    app = QApplication(sys.argv)
    # Vor dem Stylesheet, das verlangt die Schrift schon beim Namen
    schriften_laden(app)
    app.setStyleSheet(QSS)
    fenster = HauptFenster()
    fenster.show()
    sys.exit(app.exec())