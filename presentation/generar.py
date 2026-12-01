"""Genera las diapositivas en PDF con ReportLab a partir de la evaluación congelada."""
import json
from collections import Counter
from pathlib import Path
from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT/'artifacts/resultados/metricas_finales.json').read_text())
F = json.loads((ROOT/'artifacts/resultados/freeze.json').read_text())
G = {r['claim_id']:r for r in map(json.loads,(ROOT/'data/gold/evaluation.jsonl').read_text().splitlines())}
W,H=960,540
pdf=Canvas(str(ROOT/'deliverables/diapositivas.pdf'),pagesize=(W,H))
pdf.setTitle('Verificación de afirmaciones con Wikipedia actualizada')
navy='#163041'
teal='#13756B'
muted='#52636A'

def text(x,y,s,size=24,color=navy,bold=False):
    """Escribe una línea de texto en la diapositiva actual.

    Args:
        x: Posición horizontal en puntos.
        y: Posición vertical en puntos.
        s: Texto a escribir.
        size: Tamaño de letra.
        color: Color en hexadecimal.
        bold: Si es True, usa negrita.

    Raises:
        AssertionError: Si el texto no cabe en el ancho de la diapositiva.
    """
    pdf.setFillColor(colors.HexColor(color))
    pdf.setFont('Helvetica-Bold' if bold else 'Helvetica',size)
    assert pdf.stringWidth(s,'Helvetica-Bold' if bold else 'Helvetica',size)<W-x-18,s
    pdf.drawString(x,y,s)

def title(s):
    """Escribe el título de la diapositiva y la línea que lo subraya.

    Args:
        s: Texto del título.
    """
    text(55,463,s,35,bold=True)
    pdf.setStrokeColor(colors.HexColor(teal));pdf.setLineWidth(2);pdf.line(55,436,905,436)

def block(y,head,lines):
    """Escribe un bloque con encabezado y líneas de texto.

    Args:
        y: Posición vertical del encabezado.
        head: Encabezado del bloque.
        lines: Líneas de texto debajo del encabezado.
    """
    text(55,y,head,24,teal,True)
    for i,line in enumerate(lines):text(55,y-36-i*30,line,22)

def end(source):
    """Escribe la nota al pie y cierra la diapositiva.

    Args:
        source: Texto de la nota al pie.
    """
    text(55,33,source,13,muted)
    pdf.showPage()

def num(x):
    """Formatea un número con un decimal y coma decimal.

    Args:
        x: Número a formatear.

    Returns:
        El número como texto, por ejemplo '4,2'.
    """
    return f'{x:.1f}'.replace('.',',')

n=M['cobertura']['resueltos']
c,m=[M['corridas'][M[k]] for k in ['clasico','moderno']]
text(55,414,'Verificación de afirmaciones',48,bold=True)
text(55,353,'con Wikipedia actualizada',48,bold=True)
text(55,254,'¿Cuánto mejora el sistema al cambiar la selección de evidencia',25,teal)
text(55,218,'y el modelo que emite el veredicto?',25,teal)
text(55,105,'Ivan David Suarez Ruiz · Diego Rodríguez Baquero · Jose Arciniegas Polanco',20)
end('Procesamiento de Lenguaje Natural  /  Entrega 2')
title('Una reserva, dos escalas de búsqueda')
block(380,'300 afirmaciones en inglés de FEVER',['100 para calibrar el sistema y 200 para evaluarlo.'])
block(278,'Referencia de octubre de 2026',['Para anotar, consultamos los 19 fragmentos de Wikipedia en inglés.','Cada cita identifica la página, la revisión y la oración.'])
block(145,'Índice disponible para los sistemas',['Recuperamos evidencia en 50.037 artículos de una muestra por prefijos.'])
end('Fuentes: FEVER 1.0, exportación enwiki del 1 de octubre de 2026 y manifiesto del índice.')
title('Dos sistemas sobre los mismos candidatos')
block(375,'Recuperación común',['BM25 con coincidencias de título propone artículos y oraciones.'])
block(275,'Sistema clásico',['Un selector léxico ordena las oraciones. M2 clasifica con rasgos de texto.'])
block(170,'Sistema moderno',['BGE reordena los candidatos y DeBERTa-v3 emite el veredicto.','El sistema puede devolver hasta cinco oraciones de evidencia.'])
end('Configuraciones seleccionadas: R3 léxico + M2 y R3 BGE + M4 con orden de entrenamiento intercalado.')
title('Qué cuenta como un acierto')
block(375,'Afirmación sustentada o refutada',['Se exige el veredicto correcto y al menos un grupo completo','de oraciones de referencia entre las cinco recuperadas.'])
block(242,'Información insuficiente',['Si el veredicto de referencia es NEI, basta con acertar esa etiqueta.'])
block(140,'Denominador de la comparación',[f'Se resolvieron {F["cobertura"]["resueltos"]}/100 casos de calibración y {n}/200 de evaluación.'])
end('FEVER adaptado al volcado de 2026. Se excluyen del denominador los casos pendientes.')
title('El sistema moderno logró más aciertos')
for y,label,d,col in [(355,'Clásico',c,muted),(257,'Moderno',m,teal)]:
    text(55,y,label,25,bold=True)
    pct=d['fever']*100
    pdf.setFillColor(colors.HexColor(col));pdf.rect(215,y-5,pct/20*490,29,fill=1,stroke=0)
    text(235+pct/20*490,y,f'{d["correctos"]}/{n}  ({num(pct)} %)',22,bold=True)
text(55,158,f'Diferencia pareada de {num(M["diferencia_pp"])} puntos porcentuales',31,teal,True)
text(55,111,f'IC del 95 % de {num(M["IC95_pp"][0])} a {num(M["IC95_pp"][1])} puntos, con 10.000 remuestreos.',22)
end('FEVER adaptado sobre los mismos casos adjudicados. El intervalo se obtuvo por bootstrap pareado.')
title('La mejora se concentra en información insuficiente')
xpos=[60,438,635]
for x,v in zip(xpos,['Aciertos estrictos','Clásico','Moderno']):text(x,375,v,24,bold=True)
for y,lab,k in [(309,'Información insuficiente','NOT ENOUGH INFO'),(255,'Afirmaciones sustentadas','SUPPORTS'),(201,'Afirmaciones refutadas','REFUTES')]:
    counts=[sum(r[key] for r in M['pares'] if G[r['claim_id']]['label']==k) for key in ['clasico','moderno']]
    for x,v in zip(xpos,[lab,*map(str,counts)]):text(x,y,v,24)
text(55,110,'Solo cuatro aciertos modernos incluyen evidencia completa.',25,teal,True)
text(55,73,'Con evidencia de referencia, el macro-F1 de DeBERTa pasa de 0,509 a 0,777.',22)
end('Conteos de FEVER adaptado y diagnóstico separado de clasificación con evidencia anotada.')
R=json.loads((ROOT/'artifacts/exploratorio/titulos/metricas.json').read_text())['evaluation']
D=R['R4_bge_M4_orden_menos_R3_bge_M4_orden']
title('Con la Wikipedia completa, el moderno llega a 72')
clases=[('SUPPORTS','Sustentadas',teal,'#FFFFFF'),('REFUTES','Refutadas',navy,'#FFFFFF'),('NOT ENOUGH INFO','Información insuficiente','#B8C2C6',navy)]
px=400/50*100/n  # ancho de un acierto; la escala llega a 50 %
for y,label,k in [(387,'Clásico, índice parcial','R3_lexico_M2'),(341,'Moderno, índice parcial','R3_bge_M4_orden'),(295,'Clásico, Wikipedia completa','R4_lexico_M2'),(249,'Moderno, Wikipedia completa','R4_bge_M4_orden')]:
    text(55,y,label,20,bold=True)
    x=370
    for clase,_,col,tinta in clases:
        w=R['aciertos_por_clase'][k][clase]*px
        pdf.setFillColor(colors.HexColor(col));pdf.rect(x,y-5,w,26,fill=1,stroke=0)
        if w>=18:
            pdf.setFillColor(colors.HexColor(tinta));pdf.setFont('Helvetica-Bold',14)
            pdf.drawCentredString(x+w/2,y+3,str(R['aciertos_por_clase'][k][clase]))
        x+=w
    text(x+10,y,f'{R["aciertos"][k]}/{n}  ({num(R["fever"][k]*100)} %)',20,bold=True)
x=370
for _,nombre,col,_ in clases:
    pdf.setFillColor(colors.HexColor(col));pdf.rect(x,205,14,14,fill=1,stroke=0)
    text(x+20,207,nombre,15)
    x+=38+pdf.stringWidth(nombre,'Helvetica',15)
con=lambda k:sum(R['aciertos_por_clase'][k][c] for c in ['SUPPORTS','REFUTES'])
text(55,150,f'Aciertos del moderno con evidencia completa: de {con("R3_bge_M4_orden")} a {con("R4_bge_M4_orden")}.',25,teal,True)
text(55,112,f'Casos verificables con sus páginas en el índice: de {R["grupo_paginas_R3"]} a {R["grupo_en_indice_completo"]}, sobre {R["n_verificables"]}.',22)
text(55,78,'Mismos modelos. Análisis exploratorio posterior a la congelación; requiere una reserva nueva.',20)
end(f'Búsqueda por título en la exportación completa (R4). Diferencia pareada del moderno: {num(D["pp"])} pp (IC del 95 %: {num(D["IC95_pp"][0])} a {num(D["IC95_pp"][1])}).')
title('Alcance de la comparación')
block(375,'Cambio de versión',['En 39 de los 167 casos, la etiqueta adjudicada difiere de la histórica.','También cambiaron la búsqueda y la anotación entre versiones.'])
block(240,'Cobertura del índice',['La anotación pudo consultar más páginas que los modelos. Un candidato','ausente limita lo que pueden recuperar BGE y el verificador.'])
block(110,'Siguiente paso',['Confirmar la mejora con una reserva nueva y mejorar la elección de páginas.'])
end('Anotación automática de Astra, revisada por Claude Opus 5.5 en 53 casos. Los 33 pendientes limitan la generalización.')
pdf.save()
