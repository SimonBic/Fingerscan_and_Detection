from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QSlider
from PySide6.QtCore import Qt

import konstanten as k
from ui_unterklassen.hauptmenue.seiten_leiste import SeitenKnopf


class FarbAuswahlWidget(QWidget):
    def __init__(self, standard_farbe: str = "#000000", parent=None):
        super().__init__(parent)
        self.farbe = standard_farbe

        # Oben die Pipette, ein Feld wie die Knoepfe der Leiste links bis zum
        # Rand (die Groesse setzt das HauptFenster). Darunter Vorschau und
        # Regler mit etwas Abstand. Das Raster mit den Farbvorschlaegen ist
        # raus, gesichert im Trash-Ordner (farbraster.py).
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.button_pipette = SeitenKnopf("Pipette (Farbe vom Scan)")
        layout.addWidget(self.button_pipette)

        unten = QVBoxLayout()
        unten.setContentsMargins(k.SEITEN_TEXT_RAND, 8, k.SEITEN_TEXT_RAND, 6)
        layout.addLayout(unten)

        self.vorschau = QLabel()
        self.vorschau.setFixedHeight(40)
        unten.addWidget(self.vorschau)

        self.slider_r = self._baue_slider("red")
        self.slider_g = self._baue_slider("green")
        self.slider_b = self._baue_slider("blue")
        for slider in (self.slider_r, self.slider_g, self.slider_b):
            unten.addWidget(slider)
            slider.valueChanged.connect(self._slider_geaendert)

        self.setze_farbe(standard_farbe)

    def _baue_slider(self, farbname: str) -> QSlider:
        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 255)
        slider.setStyleSheet(f"""
            QSlider::groove:horizontal {{ height: 10px; border-radius: 5px;
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 white, stop:1 {farbname}); }}
            QSlider::handle:horizontal {{ width: 16px; background: #4A90D9; border: 1px solid #3A73AD;
                border-radius: 8px; margin: -4px 0; }}
            """)
        return slider

    def _slider_geaendert(self):
        hex_code = f"#{self.slider_r.value():02X}{self.slider_g.value():02X}{self.slider_b.value():02X}"
        self.farbe = hex_code
        self.vorschau.setStyleSheet(f"background-color: {hex_code}; border: 2px solid #4A90D9; border-radius: 6px;")

    def setze_farbe(self, hex_code: str) -> None:
        """Setzt die Farbe von aussen (Pipette) - hält Vorschau UND Slider
        synchron."""
        self.farbe = hex_code
        self.vorschau.setStyleSheet(f"background-color: {hex_code}; border: 2px solid #4A90D9; border-radius: 6px;")

        r, g, b = int(hex_code[1:3], 16), int(hex_code[3:5], 16), int(hex_code[5:7], 16)
        for slider, wert in [(self.slider_r, r), (self.slider_g, g), (self.slider_b, b)]:
            slider.blockSignals(True)
            slider.setValue(wert)
            slider.blockSignals(False)