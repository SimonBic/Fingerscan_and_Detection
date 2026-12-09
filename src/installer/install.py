
# Plattformuebergreifender Installer (Windows/macOS) - legt eine .venv
# an, installiert die exakt gepinnten Pakete aus requirements.txt, laedt
# sie einmal vor, damit der erste Start nicht ewig dauert, und richtet ein
# echtes Programm-Icon ein (Desktop-Verknuepfung unter Windows, App unter
# macOS).

# Unter macOS laeuft die Software nicht aus dem heruntergeladenen Ordner,
# sondern aus einer Kopie in ~/Library/Application Support/Fingerscan Viewer.
# Downloads, Schreibtisch und Dokumente sind dort geschuetzte Ordner, ein
# selbst gebautes Programm darf sie nur mit eigener Erlaubnis lesen und
# startete sonst gar nicht. Die App liegt in ~/Programme, auf dem
# Schreibtisch nur ein Verweis darauf. Der heruntergeladene Ordner kann
# danach geloescht werden, fuer ein Update eine neue Version herunterladen
# und den Installer noch einmal starten.

# Fuer Linux weiterhin install.sh nutzen (kuemmert sich zusaetzlich um
# die System-Bibliothek xcb-util-cursor/libxcb-cursor0 und ein
# .desktop-Icon).

# Aufruf:
#     Windows: python src\installer\install.py
#     macOS:   python3.14 src/installer/install.py

import os
import platform
import plistlib
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SYSTEM = platform.system()

INSTALLER_ORDNER = Path(__file__).resolve().parent
REPO_ORDNER = INSTALLER_ORDNER.parent.parent
REQUIREMENTS_PFAD = REPO_ORDNER / "requirements.txt"
LOGO_PNG_PFAD = INSTALLER_ORDNER / "logo.png"

# Was die Software zur Laufzeit braucht, relativ zu src/. Die Schriften
# liegen neben dem Programmordner, siehe SCHRIFT_ORDNER in konstanten.py.
LAUFZEIT_ORDNER = ("fingerscan_viewer", "fonts")

# macOS: fester Ort ausserhalb der geschuetzten Ordner
MAC_PROGRAMM_ORDNER = Path.home() / "Library" / "Application Support" / "Fingerscan Viewer"
MAC_APP_PFAD = Path.home() / "Applications" / "Fingerscan Viewer.app"
MAC_SCHREIBTISCH_VERWEIS = Path.home() / "Desktop" / "Fingerscan Viewer.app"
MAC_LOG_PFAD = Path.home() / "Library" / "Logs" / "Fingerscan Viewer.log"
MAC_BUNDLE_ID = "de.ukr.fingerscanviewer"

# Wo das Programm laeuft: unter macOS die Kopie, sonst direkt hier
PROGRAMM_ORDNER = MAC_PROGRAMM_ORDNER if SYSTEM == "Darwin" else REPO_ORDNER
APP_ORDNER = PROGRAMM_ORDNER / "src" / "fingerscan_viewer"
VENV_PFAD = PROGRAMM_ORDNER / ".venv"
VENV_PYTHON = VENV_PFAD / ("Scripts" if SYSTEM == "Windows" else "bin") / (
    "python.exe" if SYSTEM == "Windows" else "python"
)

# Einmal laden, was die Software beim Start braucht. Beim allerersten Laden
# prueft macOS jede neue Bibliothek, matplotlib baut seinen Schriften-Cache.
# Das dauert, und so passiert es hier im Terminal statt beim ersten Doppelklick.
VORLADEN = ("import PySide6.QtWidgets, vtk, pyvista, pyvistaqt, scipy.spatial, "
            "trimesh, matplotlib.pyplot, openpyxl")


def fehler(text: str) -> None:
    print(f"\nFEHLER: {text}")
    sys.exit(1)


def python_314_befehl() -> list:
    # Laeuft der Installer schon mit Python 3.14 (und nicht aus einer .venv),
    # genau diese nehmen
    if sys.version_info[:2] == (3, 14) and sys.prefix == sys.base_prefix:
        return [sys.executable]

    if SYSTEM == "Windows":
        try:
            ergebnis = subprocess.run(["py", "-3.14", "--version"], capture_output=True, text=True)
            if ergebnis.returncode == 0 and "3.14" in ergebnis.stdout:
                return ["py", "-3.14"]
        except FileNotFoundError:
            pass
        fehler(
            "Python 3.14 wurde nicht gefunden. Bitte von https://www.python.org/downloads/ "
            "installieren (Haken bei 'Add python.exe to PATH' nicht vergessen)."
        )

    for kandidat in ("python3.14", "python3.14.exe"):
        if shutil.which(kandidat):
            return [kandidat]
    # Im Terminal fehlt der Pfad manchmal, dann direkt an den ueblichen Orten
    # schauen: Installer von python.org, Homebrew auf Apple Silicon und Intel
    for kandidat in ("/Library/Frameworks/Python.framework/Versions/3.14/bin/python3.14",
                     "/opt/homebrew/bin/python3.14", "/usr/local/bin/python3.14"):
        if Path(kandidat).exists():
            return [kandidat]

    fehler(
        "Python 3.14 wurde nicht gefunden. "
        + ("Bitte den macOS-Installer von https://www.python.org/downloads/ ausfuehren "
           "und danach dieses Fenster schliessen und ein neues Terminal oeffnen."
           if SYSTEM == "Darwin" else "")
    )


def venv_sicherstellen() -> None:
    python_befehl = python_314_befehl()

    if VENV_PFAD.exists():
        try:
            ergebnis = subprocess.run([str(VENV_PYTHON), "--version"], capture_output=True, text=True)
            if "3.14" in ergebnis.stdout:
                print(f"Bestehende virtuelle Umgebung passt bereits ({ergebnis.stdout.strip()}).")
                return
        except (FileNotFoundError, PermissionError):
            pass
        print("Bestehende virtuelle Umgebung passt nicht, wird neu angelegt...")
        shutil.rmtree(VENV_PFAD)

    print(f"Erstelle virtuelle Umgebung unter {VENV_PFAD} ...")
    VENV_PFAD.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([*python_befehl, "-m", "venv", str(VENV_PFAD)], check=True)


def abhaengigkeiten_installieren() -> None:
    print("Installiere/prüfe Abhängigkeiten (exakte Versionen aus requirements.txt)...")
    subprocess.run([str(VENV_PYTHON), "-m", "pip", "install", "--upgrade", "pip", "--quiet"], check=True)
    subprocess.run([str(VENV_PYTHON), "-m", "pip", "install", "-r", str(REQUIREMENTS_PFAD)], check=True)
    print("Abhängigkeiten erfolgreich installiert.")


def ersten_start_vorbereiten() -> None:
    print("\nErster Start wird vorbereitet, das kann ein paar Minuten dauern ...")
    # Ohne Fenster, nur der Schriften-Cache und das Laden der Bibliotheken zaehlen
    umgebung = dict(os.environ, MPLBACKEND="Agg")
    ergebnis = subprocess.run([str(VENV_PYTHON), "-c", VORLADEN], env=umgebung)
    if ergebnis.returncode != 0:
        fehler("Die installierten Pakete lassen sich nicht laden, die Meldung steht direkt darüber.")
    # Die Software selbst gleich mit uebersetzen, nicht schlimm, wenn es nicht klappt
    subprocess.run([str(VENV_PYTHON), "-m", "compileall", "-q", str(APP_ORDNER)], env=umgebung)
    print("Erster Start vorbereitet.")


# ---------- Windows ----------

def windows_icon_einrichten() -> None:
    ico_pfad = INSTALLER_ORDNER / "logo.ico"

    # Laeuft ueber die VENV-Python (dort ist Pillow schon installiert),
    # NICHT ueber die System-Python, die install.py selbst ausfuehrt
    konvertier_skript = (
        f'from PIL import Image; '
        f'Image.open(r"{LOGO_PNG_PFAD}").save(r"{ico_pfad}", '
        f'sizes=[(16,16),(32,32),(48,48),(128,128),(256,256)])'
    )
    subprocess.run([str(VENV_PYTHON), "-c", konvertier_skript], check=True)
    print(f"Icon erzeugt: {ico_pfad}")

    main_py_pfad = APP_ORDNER / "main.py"

    ps_skript = f'''
        $WshShell = New-Object -comObject WScript.Shell

        $ZielPfade = @(
            "$env:USERPROFILE\\Desktop\\Fingerscan Viewer.lnk",
            "$env:APPDATA\\Microsoft\\Windows\\Start Menu\\Programs\\Fingerscan Viewer.lnk"
        )

        foreach ($Pfad in $ZielPfade) {{
            $Shortcut = $WshShell.CreateShortcut($Pfad)
            $Shortcut.TargetPath = "{VENV_PYTHON}"
            $Shortcut.Arguments = '"{main_py_pfad}"'
            $Shortcut.WorkingDirectory = "{APP_ORDNER}"
            $Shortcut.IconLocation = "{ico_pfad}"
            $Shortcut.Save()
            Write-Host "Verknuepfung angelegt: $Pfad"
        }}
        '''

    ps_datei = INSTALLER_ORDNER / "_verknuepfung_erstellen.ps1"
    ps_datei.write_text(ps_skript)

    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps_datei)],
        check=True,
    )
    ps_datei.unlink()


# ---------- macOS ----------

def _still(befehl) -> bool:
    # Hilfsbefehle von macOS, die nicht zwingend klappen muessen. Gibt zurueck,
    # ob es geklappt hat.
    try:
        return subprocess.run(befehl, capture_output=True).returncode == 0
    except (FileNotFoundError, PermissionError):
        return False


def mac_alte_starts_beenden() -> None:
    # Haengt noch ein Start von vorher (z.B. vom alten Installer, der das Dock
    # glauben liess, die App sei schon offen), wuerde ein Doppelklick nur
    # diesen nach vorne holen, statt die neue App zu starten
    beendet = _still(["pkill", "-f", "fingerscan_viewer/main.py"])
    beendet = _still(["pkill", "-f", "Fingerscan Viewer.app/Contents/MacOS/launcher"]) or beendet
    if beendet:
        print("Laufende Fingerscan Viewer wurden beendet.")


def mac_programm_kopieren() -> None:
    ziel = MAC_PROGRAMM_ORDNER / "src"
    if REPO_ORDNER.resolve() == MAC_PROGRAMM_ORDNER.resolve():
        # Liegt schon dort, z.B. per git geholt. Nicht ueber sich selbst kopieren.
        return
    print(f"Kopiere das Programm nach {MAC_PROGRAMM_ORDNER} ...")
    MAC_PROGRAMM_ORDNER.mkdir(parents=True, exist_ok=True)
    # Nur unser eigener src-Ordner wird ersetzt, die .venv daneben bleibt
    if ziel.exists():
        shutil.rmtree(ziel)
    for name in LAUFZEIT_ORDNER:
        shutil.copytree(REPO_ORDNER / "src" / name, ziel / name,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
    # Kopien aus einem Download tragen sonst ggf. die Quarantaene-Markierung weiter
    _still(["xattr", "-dr", "com.apple.quarantine", str(MAC_PROGRAMM_ORDNER)])


def mac_startskript() -> str:
    # exec: Python ersetzt das Skript. Sonst liefe ein unsichtbares bash als
    # "die App", das Dock-Symbol verschwaende sofort und ein zweiter Klick
    # holte nur dieses bash nach vorne statt die Software zu starten.
    # Alle Ausgaben landen in der Logdatei, beim Start aus dem Finder gingen
    # sie sonst verloren.
    programm = shlex.quote(str(MAC_PROGRAMM_ORDNER))
    return f'''#!/bin/bash
# Startet den Fingerscan Viewer, geschrieben von install.py
PROGRAMM={programm}
PYTHON="$PROGRAMM/.venv/bin/python"
LOG="$HOME/Library/Logs/Fingerscan Viewer.log"

if [ ! -x "$PYTHON" ]; then
    osascript -e 'display alert "Fingerscan Viewer" message "Die Installation ist unvollständig oder wurde gelöscht. Bitte den Installer noch einmal ausführen."' >/dev/null 2>&1
    exit 1
fi

mkdir -p "$HOME/Library/Logs"
cd "$PROGRAMM/src/fingerscan_viewer" || exit 1
# Beim Start aus dem Finder fehlt die Sprache, Umlaute in den Ausgaben
# sollen trotzdem gehen
export PYTHONUTF8=1
exec "$PYTHON" "$PROGRAMM/src/fingerscan_viewer/main.py" > "$LOG" 2>&1
'''


def mac_info_plist() -> bytes:
    grund = ("Der Fingerscan Viewer liest und speichert dort die Scans und Auswertungen "
             "der Patienten.")
    return plistlib.dumps({
        "CFBundleExecutable": "launcher",
        "CFBundleIconFile": "logo.icns",
        "CFBundleIdentifier": MAC_BUNDLE_ID,
        "CFBundleName": "Fingerscan Viewer",
        "CFBundleDisplayName": "Fingerscan Viewer",
        "CFBundlePackageType": "APPL",
        "CFBundleShortVersionString": "1.0",
        "CFBundleVersion": "1",
        "NSHighResolutionCapable": True,
        # Text in den Abfragen von macOS, wenn die Patientendaten in einem
        # geschuetzten Ordner oder auf einem Netzlaufwerk liegen
        "NSDesktopFolderUsageDescription": grund,
        "NSDocumentsFolderUsageDescription": grund,
        "NSDownloadsFolderUsageDescription": grund,
        "NSNetworkVolumesUsageDescription": grund,
        "NSRemovableVolumesUsageDescription": grund,
    })


def _ist_unsere_app(pfad: Path) -> bool:
    try:
        with open(pfad / "Contents" / "Info.plist", "rb") as datei:
            return plistlib.load(datei).get("CFBundleIdentifier") == MAC_BUNDLE_ID
    except Exception:
        return False


def mac_icon_erzeugen(ziel: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        iconset = Path(tmp) / "Icon.iconset"
        iconset.mkdir()
        konvertier_skript = (
            "import sys\n"
            "from PIL import Image\n"
            "bild = Image.open(sys.argv[1]).convert('RGBA')\n"
            "for groesse in (16, 32, 128, 256, 512):\n"
            "    bild.resize((groesse, groesse)).save(f'{sys.argv[2]}/icon_{groesse}x{groesse}.png')\n"
            "    bild.resize((groesse * 2, groesse * 2)).save(f'{sys.argv[2]}/icon_{groesse}x{groesse}@2x.png')\n"
        )
        subprocess.run([str(VENV_PYTHON), "-c", konvertier_skript, str(LOGO_PNG_PFAD), str(iconset)], check=True)
        subprocess.run(["iconutil", "-c", "icns", str(iconset), "-o", str(ziel)], check=True)


def mac_app_einrichten() -> None:
    if MAC_APP_PFAD.is_symlink():
        MAC_APP_PFAD.unlink()
    elif MAC_APP_PFAD.exists():
        if not _ist_unsere_app(MAC_APP_PFAD):
            fehler(f"Unter {MAC_APP_PFAD} liegt schon etwas anderes. Bitte umbenennen oder löschen.")
        shutil.rmtree(MAC_APP_PFAD)
    inhalt = MAC_APP_PFAD / "Contents"
    (inhalt / "MacOS").mkdir(parents=True)
    (inhalt / "Resources").mkdir(parents=True)
    (inhalt / "Info.plist").write_bytes(mac_info_plist())
    mac_icon_erzeugen(inhalt / "Resources" / "logo.icns")
    startskript = inhalt / "MacOS" / "launcher"
    startskript.write_text(mac_startskript(), encoding="utf-8")
    startskript.chmod(0o755)

    # Selbst gebaut, also ohne Quarantaene. Die Ad-hoc-Signatur gibt der App
    # eine feste Identitaet, dann merkt sich macOS erteilte Freigaben.
    _still(["xattr", "-cr", str(MAC_APP_PFAD)])
    if not _still(["codesign", "--force", "--deep", "--sign", "-", str(MAC_APP_PFAD)]):
        print("Hinweis: Die App konnte nicht signiert werden, sie sollte trotzdem starten.")
    # Damit Finder und Dock gleich das richtige Icon zeigen
    _still(["/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/"
            "Support/lsregister", "-f", str(MAC_APP_PFAD)])
    print(f"App angelegt: {MAC_APP_PFAD}")


def mac_schreibtisch_verweis() -> None:
    # Der alte Installer hat die ganze App auf den Schreibtisch gelegt, die
    # wird durch einen Verweis auf die App in ~/Programme ersetzt
    verweis = MAC_SCHREIBTISCH_VERWEIS
    try:
        if verweis.is_symlink():
            verweis.unlink()
        elif verweis.exists():
            if not _ist_unsere_app(verweis):
                print(f"Hinweis: Auf dem Schreibtisch liegt schon '{verweis.name}', dort kein Verweis angelegt.")
                return
            shutil.rmtree(verweis)
        verweis.symlink_to(MAC_APP_PFAD)
        print(f"Verweis auf dem Schreibtisch angelegt: {verweis}")
    except OSError as e:
        print(f"Hinweis: Kein Verweis auf dem Schreibtisch möglich ({e}). "
              "Die App findet sich über Spotlight (Cmd + Leertaste, 'Fingerscan').")


# ---------- Ablauf ----------

if __name__ == "__main__":
    if not (REPO_ORDNER / "src" / "fingerscan_viewer" / "main.py").exists():
        fehler(f"main.py wurde nicht gefunden unter {REPO_ORDNER / 'src' / 'fingerscan_viewer'}")

    if not LOGO_PNG_PFAD.exists():
        fehler(
            f"logo.png wurde nicht gefunden unter {INSTALLER_ORDNER}. "
            "Bitte einmalig aus Inkscape als PNG exportieren (logo.svg -> logo.png, mind. 512x512)."
        )

    if SYSTEM == "Darwin":
        mac_alte_starts_beenden()
        mac_programm_kopieren()

    venv_sicherstellen()
    abhaengigkeiten_installieren()
    ersten_start_vorbereiten()

    if SYSTEM == "Windows":
        windows_icon_einrichten()
    elif SYSTEM == "Darwin":
        mac_app_einrichten()
        mac_schreibtisch_verweis()

    print("\nInstallation abgeschlossen.")
    if SYSTEM == "Darwin":
        print("Der Fingerscan Viewer liegt auf dem Schreibtisch und in deinem Benutzerordner unter "
              "'Programme', über Spotlight findet man ihn mit Cmd + Leertaste und 'Fingerscan'.")
        print("Der heruntergeladene Ordner wird nicht mehr gebraucht und kann gelöscht werden.")
        print(f"Startet er nicht, steht der Grund in: {MAC_LOG_PFAD}")
