"""Genera deliverables/diapositivas.pptx con el mismo contenido que generar.py.

Ejecuta generar.py sin modificarlo: sustituye el lienzo de ReportLab por uno que
copia cada texto, rectángulo y línea a una diapositiva editable de PowerPoint.
No reescribe el PDF.

Uso: uv run --no-project --with reportlab==4.4.9 --with python-pptx python presentation/generar_pptx.py
"""
import runpy
from pathlib import Path

import reportlab.pdfgen.canvas as rl
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_AUTO_SIZE, PP_ALIGN
from pptx.util import Pt

AQUI = Path(__file__).resolve().parent
ASCENSO = 0.905  # ponytail: ascenso de Arial; ajustar si se cambia la fuente


class Lienzo(rl.Canvas):
    """Lienzo que dibuja en PowerPoint lo que generar.py pide dibujar en PDF."""

    def __init__(self, ruta, pagesize):
        super().__init__(ruta, pagesize=pagesize)
        self.ancho, self.alto = pagesize
        self.destino = Path(ruta).with_suffix('.pptx')
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Pt(self.ancho), Pt(self.alto)
        self.relleno = self.trazo = RGBColor(0, 0, 0)
        self.fuente, self.cuerpo, self.grosor = 'Helvetica', 12, 1
        self.hoja = None

    def _hoja(self):
        if self.hoja is None:
            self.hoja = self.prs.slides.add_slide(self.prs.slide_layouts[6])  # en blanco
        return self.hoja.shapes

    @staticmethod
    def _rgb(color):
        return RGBColor(*(round(v * 255) for v in color.rgb()))

    def setTitle(self, titulo):
        self.prs.core_properties.title = titulo

    def setFillColor(self, color):
        self.relleno = self._rgb(color)

    def setStrokeColor(self, color):
        self.trazo = self._rgb(color)

    def setLineWidth(self, grosor):
        self.grosor = grosor

    def setFont(self, fuente, cuerpo):
        self.fuente, self.cuerpo = fuente, cuerpo

    def _texto(self, x, y, s, centrado):
        ancho = self.stringWidth(s, self.fuente, self.cuerpo) * 1.06 + 4
        caja = self._hoja().add_textbox(Pt(x - ancho / 2 if centrado else x), Pt(self.alto - y - ASCENSO * self.cuerpo), Pt(ancho), Pt(self.cuerpo * 1.2))
        marco = caja.text_frame
        marco.word_wrap, marco.auto_size = False, MSO_AUTO_SIZE.NONE
        marco.margin_left = marco.margin_right = marco.margin_top = marco.margin_bottom = 0
        parrafo = marco.paragraphs[0]
        parrafo.alignment = PP_ALIGN.CENTER if centrado else PP_ALIGN.LEFT
        tramo = parrafo.add_run()
        tramo.text = s
        tramo.font.name, tramo.font.size = 'Arial', Pt(self.cuerpo)
        tramo.font.bold = self.fuente.endswith('Bold')
        tramo.font.color.rgb = self.relleno

    def drawString(self, x, y, s):
        self._texto(x, y, s, False)

    def drawCentredString(self, x, y, s):
        self._texto(x, y, s, True)

    def rect(self, x, y, w, h, fill=0, stroke=0):
        if w <= 0:
            return
        caja = self._hoja().add_shape(MSO_SHAPE.RECTANGLE, Pt(x), Pt(self.alto - y - h), Pt(w), Pt(h))
        caja.fill.solid()
        caja.fill.fore_color.rgb = self.relleno
        caja.line.fill.background()
        caja.shadow.inherit = False

    def line(self, x1, y1, x2, y2):
        linea = self._hoja().add_connector(MSO_CONNECTOR.STRAIGHT, Pt(x1), Pt(self.alto - y1), Pt(x2), Pt(self.alto - y2))
        linea.line.color.rgb, linea.line.width = self.trazo, Pt(self.grosor)

    def showPage(self):
        self._hoja()
        self.hoja = None

    def save(self):
        self.prs.save(self.destino)
        print(self.destino, len(self.prs.slides), 'diapositivas')


rl.Canvas = Lienzo
runpy.run_path(str(AQUI / 'generar.py'))
