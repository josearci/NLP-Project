"""Genera las diapositivas en PDF con ReportLab a partir de la evaluación congelada."""
import json
import math
from pathlib import Path
from reportlab.lib import colors
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
M = json.loads((ROOT/'artifacts/resultados/metricas_finales.json').read_text())
F = json.loads((ROOT/'artifacts/resultados/freeze.json').read_text())
G = {r['claim_id']:r for r in map(json.loads,(ROOT/'data/gold/evaluation.jsonl').read_text().splitlines())}
R = json.loads((ROOT/'artifacts/exploratorio/titulos/metricas.json').read_text())['evaluation']
W,H=960,540
pdf=Canvas(str(ROOT/'deliverables/diapositivas.pdf'),pagesize=(W,H))
pdf.setTitle('Verificación de afirmaciones con Wikipedia actualizada')
navy='#163041'
teal='#13756B'
muted='#52636A'
claro='#DCEDEA'
gris='#E8ECEE'
grisbar='#B8C2C6'
rojo='#B5533C'
blanco='#FFFFFF'
CLASES=[('SUPPORTS','Sustentadas',teal,blanco),('REFUTES','Refutadas',navy,blanco),('NOT ENOUGH INFO','Información insuficiente',grisbar,navy)]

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

def centro(x,y,s,size,color,bold,ancho):
    """Escribe una línea centrada en x.

    Args:
        x: Centro horizontal en puntos.
        y: Posición vertical en puntos.
        s: Texto a escribir.
        size: Tamaño de letra.
        color: Color en hexadecimal.
        bold: Si es True, usa negrita.
        ancho: Ancho disponible en puntos.

    Raises:
        AssertionError: Si el texto no cabe en el ancho disponible.
    """
    fuente='Helvetica-Bold' if bold else 'Helvetica'
    assert pdf.stringWidth(s,fuente,size)<=ancho,s
    pdf.setFillColor(colors.HexColor(color));pdf.setFont(fuente,size)
    pdf.drawCentredString(x,y,s)

def caja(x,y,w,h,lineas,fondo,tinta=navy,size=17):
    """Dibuja un rectángulo con texto centrado; la primera línea va en negrita.

    Args:
        x: Borde izquierdo en puntos.
        y: Borde inferior en puntos.
        w: Ancho en puntos.
        h: Alto en puntos.
        lineas: Líneas de texto.
        fondo: Color de relleno en hexadecimal.
        tinta: Color del texto en hexadecimal.
        size: Tamaño de letra.
    """
    pdf.setFillColor(colors.HexColor(fondo));pdf.rect(x,y,w,h,fill=1,stroke=0)
    paso=size*1.3
    arriba=y+h/2+(len(lineas)-1)*paso/2-size*0.35
    for i,linea in enumerate(lineas):centro(x+w/2,arriba-i*paso,linea,size,tinta,i==0,w-12)

def flecha(x1,y1,x2,y2):
    """Dibuja una flecha de (x1, y1) a (x2, y2).

    Args:
        x1: Origen horizontal.
        y1: Origen vertical.
        x2: Destino horizontal.
        y2: Destino vertical.
    """
    pdf.setStrokeColor(colors.HexColor(muted));pdf.setLineWidth(2.5)
    pdf.line(x1,y1,x2,y2)
    a=math.atan2(y2-y1,x2-x1)
    for d in (2.6,-2.6):pdf.line(x2,y2,x2+10*math.cos(a+d),y2+10*math.sin(a+d))

def barra(x,y,w,h,color):
    """Dibuja una barra rellena.

    Args:
        x: Borde izquierdo en puntos.
        y: Borde inferior en puntos.
        w: Ancho en puntos.
        h: Alto en puntos.
        color: Color de relleno en hexadecimal.
    """
    pdf.setFillColor(colors.HexColor(color));pdf.rect(x,y,w,h,fill=1,stroke=0)

def apilada(x,y,h,conteos,px):
    """Dibuja una barra dividida en sustentadas, refutadas e información insuficiente.

    Args:
        x: Borde izquierdo en puntos.
        y: Borde inferior en puntos.
        h: Alto en puntos.
        conteos: Aciertos por clase, con las claves de CLASES.
        px: Ancho en puntos de un acierto.

    Returns:
        La posición horizontal donde termina la barra.
    """
    for clase,_,color,tinta in CLASES:
        w=conteos[clase]*px
        barra(x,y,w,h,color)
        if w>=18:centro(x+w/2,y+h/2-5,str(conteos[clase]),14,tinta,True,w)
        x+=w
    return x

def leyenda(x,y,entradas):
    """Dibuja una leyenda horizontal.

    Args:
        x: Borde izquierdo en puntos.
        y: Borde inferior de los cuadros en puntos.
        entradas: Pares de nombre y color.
    """
    for nombre,color in entradas:
        barra(x,y,14,14,color)
        text(x+20,y+2,nombre,15)
        x+=38+pdf.stringWidth(nombre,'Helvetica',15)

def title(s,seccion):
    """Escribe la sección, el título de la diapositiva y la línea que lo subraya.

    Args:
        s: Texto del título.
        seccion: Parte de la exposición a la que pertenece la diapositiva.
    """
    text(55,508,seccion.upper(),13,teal,True)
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
nc=F['cobertura']['resueltos']
c,m=[M['corridas'][M[k]] for k in ['clasico','moderno']]
D=R['R4_bge_M4_orden_menos_R3_bge_M4_orden']
con=lambda k:sum(R['aciertos_por_clase'][k][x] for x in ['SUPPORTS','REFUTES'])

# 1. Portada
text(55,414,'Verificación de afirmaciones',48,bold=True)
text(55,353,'con Wikipedia actualizada',48,bold=True)
text(55,254,'¿Cuánto mejora el sistema al cambiar la selección de evidencia',25,teal)
text(55,218,'y el modelo que emite el veredicto?',25,teal)
text(55,105,'Ivan David Suarez Ruiz · Diego Rodríguez Baquero · Jose Arciniegas Polanco',20)
end('Procesamiento de Lenguaje Natural  /  Entrega 2')

# 2. La tarea
title('La tarea: verificar con evidencia','Objetivo')
caja(55,315,300,90,['Afirmación','«Sheryl Lee appeared in an American','romantic comedy-drama film.»'],gris,size=15)
flecha(362,360,413,360)
caja(420,315,200,90,['Sistema','busca en Wikipedia'],teal,blanco)
flecha(627,385,678,385);flecha(627,335,678,335)
caja(685,365,220,40,['Veredicto'],claro)
caja(685,315,220,40,['Oraciones de evidencia'],claro)
text(55,265,'Tres veredictos posibles',22,teal,True)
for x,(nombre,detalle,fondo,tinta) in zip([55,345,635],[('Sustentada (SUPPORTS)','La evidencia la confirma',teal,blanco),('Refutada (REFUTES)','La evidencia la contradice',navy,blanco),('Información insuficiente (NEI)','No hay evidencia para decidir',grisbar,navy)]):
    caja(x,185,270,62,[nombre,detalle],fondo,tinta,15)
text(55,125,'Objetivo: medir cuánto mejora el resultado al cambiar',24,teal,True)
text(55,93,'el selector de evidencia y el verificador.',24,teal,True)
end('Tarea de FEVER: el veredicto y la evidencia se evalúan juntos.')

# 3. Un ejemplo
title('Un ejemplo de la reserva','Objetivo')
caja(55,345,850,62,['Afirmación','«Sheryl Lee appeared in an American romantic comedy-drama film.»'],gris)
caja(55,215,400,105,['Página «Sheryl Lee»','«…had a small part as Karen in Café Society,','written and directed by Woody Allen.»'],claro,size=15)
centro(480,257,'+',34,teal,True,40)
caja(505,215,400,105,['Página «Café Society»','La película es una comedia dramática','romántica estadounidense.'],claro,size=15)
flecha(480,208,480,180)
caja(330,130,300,45,['Veredicto: SUSTENTADA'],teal,blanco,18)
text(55,84,'La evidencia completa son las dos oraciones, de dos páginas distintas.',22)
end('Caso 455 de la reserva de evaluación. La segunda oración se resume en español.')

# 4. Los datos
title('Los datos: 300 afirmaciones de FEVER','Metodología')
u=850/300
caja(55,355,100*u-4,48,['Calibración: 100'],gris,size=18)
caja(55+100*u,355,200*u,48,['Evaluación: 200'],claro,size=18)
text(55,328,'Para elegir la configuración',15,muted)
text(55+100*u,328,'Para medir el resultado, una sola vez',15,muted)
for x0,total,hechos in [(55,100,nc),(55+100*u,200,n)]:
    caja(x0,255,hechos*u-(4 if total==100 else 0)-2,48,[f'{hechos} resueltas'],teal,blanco,18)
    resto=(total-hechos)*u
    barra(x0+hechos*u-(4 if total==100 else 0),255,resto,48,grisbar)
    centro(x0+hechos*u-(4 if total==100 else 0)+resto/2,273,str(total-hechos),15,navy,True,resto)
leyenda(55,222,[('Resueltas: tienen etiqueta de referencia',teal),('Pendientes',grisbar)])
text(55,170,'Un caso queda pendiente cuando la afirmación es ambigua',21)
text(55,142,'o la búsqueda de evidencia no fue concluyente.',21)
text(55,90,f'La comparación final usa los {n} casos resueltos de evaluación.',24,teal,True)
end('Fuente: FEVER 1.0. Los casos pendientes quedan visibles en los datos y fuera del denominador.')

# 5. La referencia
title('La referencia: Wikipedia de octubre de 2026','Metodología')
for x,lineas,fondo,tinta in [(55,['Wikipedia en inglés','1 de octubre de 2026','19 fragmentos'],gris,navy),(275,['Astra','anota cada caso','automáticamente'],claro,navy),(495,['Claude Opus 5.5','revisa 53 casos'],claro,navy),(715,['Referencia','etiqueta + página,','revisión y oración'],teal,blanco)]:
    caja(x,320,190,85,lineas,fondo,tinta,15)
for x in [250,470,690]:flecha(x,362,x+20,362)
text(55,275,'La anotación vio más que los sistemas',22,teal,True)
caja(55,120,420,130,['Anotación','Toda la Wikipedia','7.246.296 artículos'],gris,size=18)
caja(540,165,70,40,[''],teal)
text(625,190,'Índice de los sistemas',18,bold=True)
text(625,165,'50.037 artículos (muestra por prefijos)',18)
text(55,78,'Una oración de la referencia puede no estar en el índice de los sistemas.',22)
end('Exportación enwiki del 1 de octubre de 2026 y manifiesto del índice. Los cuadros no están a escala.')

# 6. Los sistemas
title('Dos sistemas con las mismas etapas','Metodología')
for x,w,lineas in [(55,170,['Afirmación']),(265,200,['Búsqueda','20 páginas, 100 oraciones']),(505,190,['Selector','elige 5 oraciones']),(735,170,['Verificador','da el veredicto'])]:
    caja(x,340,w,65,lineas,navy,blanco,15)
for x in [232,472,702]:flecha(x,372,x+26,372)
caja(55,245,170,62,['Sistema clásico'],gris)
caja(55,165,170,62,['Sistema moderno'],teal,blanco)
caja(265,165,200,142,['BM25','con coincidencias','de título','(igual en los dos)'],claro,size=15)
caja(505,245,190,62,['Coincidencia','de palabras'],gris,size=15)
caja(735,245,170,62,['Regresión logística','M2'],gris,size=15)
caja(505,165,190,62,['BGE','red neuronal'],teal,blanco,15)
caja(735,165,170,62,['DeBERTa-v3','ajustado: M4'],teal,blanco,15)
text(55,110,'Cambian el selector y el verificador a la vez:',22,teal,True)
text(55,80,'la comparación mide el sistema completo.',22,teal,True)
end('Configuraciones seleccionadas: R3 léxico + M2 y R3 BGE + M4 con orden de entrenamiento intercalado.')

# 7. Qué cuenta como un acierto
title('Qué cuenta como un acierto','Metodología')
for y,lineas,resultado,fondo in [(340,['Etiqueta correcta','y evidencia completa entre las 5 oraciones'],'Acierto',teal),(260,['Etiqueta correcta','pero falta una oración de la evidencia'],'No cuenta',rojo),(180,['Etiqueta NEI correcta','no se exige evidencia'],'Acierto',teal)]:
    caja(55,y,540,65,lineas,gris,size=18)
    flecha(603,y+32,647,y+32)
    caja(655,y,250,65,[resultado],fondo,blanco,22)
text(55,125,'Ejemplo: en el caso de Sheryl Lee, el moderno dijo «sustentada»',21)
text(55,97,'pero citó oraciones de otras páginas. No cuenta.',21)
end(f'FEVER adaptado al volcado de 2026. Los dos sistemas se puntúan sobre los mismos {n} casos resueltos.')

# 8. Resultado principal
title('El sistema moderno logró más aciertos','Resultados')
for y,label,d,col in [(370,'Clásico',c,muted),(310,'Moderno',m,teal)]:
    text(55,y,label,25,bold=True)
    pct=d['fever']*100
    barra(215,y-5,pct/20*490,29,col)
    text(235+pct/20*490,y,f'{d["correctos"]}/{n}  ({num(pct)} %)',22,bold=True)
text(55,238,f'Diferencia de {num(M["diferencia_pp"])} puntos porcentuales',28,teal,True)
e=490/15
text(55,172,'Margen de error',18,bold=True)
barra(215+M['IC95_pp'][0]*e,170,(M['IC95_pp'][1]-M['IC95_pp'][0])*e,16,'#8CC5BD')
barra(215+M['diferencia_pp']*e-3,164,6,28,navy)
pdf.setStrokeColor(colors.HexColor(muted));pdf.setLineWidth(1.5);pdf.line(215,158,215+15*e,158)
for v in [0,5,10,15]:
    pdf.line(215+v*e,158,215+v*e,152)
    centro(215+v*e,136,str(v),14,muted,False,40)
text(215+15*e+18,172,f'de {num(M["IC95_pp"][0])} a {num(M["IC95_pp"][1])}',18,bold=True)
text(55,95,'El intervalo del 95 % no incluye el cero: la ventaja no es azar.',22)
end('FEVER adaptado sobre los mismos casos adjudicados. Intervalo por bootstrap pareado con 10.000 remuestreos.')

# 9. Dónde está la mejora
title('La mejora se concentra en información insuficiente','Resultados')
for y,label,key in [(365,'Clásico','clasico'),(305,'Moderno','moderno')]:
    conteos={k:sum(r[key] for r in M['pares'] if G[r['claim_id']]['label']==k) for k,_,_,_ in CLASES}
    text(55,y,label,25,bold=True)
    x=apilada(215,y-7,34,conteos,22)
    text(x+12,y,f'{sum(conteos.values())} aciertos',22,bold=True)
leyenda(215,262,[(nombre,color) for _,nombre,color,_ in CLASES])
text(55,195,'Solo cuatro aciertos modernos incluyen evidencia completa.',25,teal,True)
text(55,150,'En información insuficiente basta con la etiqueta: esos aciertos',21)
text(55,122,'no demuestran que el sistema encontró evidencia.',21)
text(55,80,'Ningún sistema acertó una afirmación refutada.',21)
end('Aciertos estrictos de FEVER adaptado, por etiqueta de referencia.')

# 10. Verificador o búsqueda
title('¿Falla el verificador o la búsqueda?','Resultados')
text(55,398,'Calidad de la clasificación de DeBERTa (macro-F1, de 0 a 1)',18,muted)
for y,label,v,col in [(345,'Con la evidencia que recuperó',0.509,grisbar),(285,'Con la evidencia de referencia',0.777,teal)]:
    text(55,y,label,21,bold=True)
    barra(400,y-7,v*400,34,col)
    text(412+v*400,y,f'{v:.3f}'.replace('.',','),22,bold=True)
text(55,205,'El verificador funciona cuando recibe buena evidencia.',25,teal,True)
text(55,160,'Le entregamos las oraciones anotadas, sin búsqueda, y clasificó mejor.',21)
text(55,118,'El límite está antes: en encontrar la evidencia.',21,bold=True)
end('Diagnóstico separado de clasificación con evidencia anotada.')

# 11. Cobertura
title('El índice no tenía las páginas necesarias','Resultados')
for i in range(R['n_verificables']):
    barra(55+i%20*20,390-i//20*20,16,16,teal if i<R['grupo_paginas_R3'] else grisbar)
text(55,225,f'{R["grupo_paginas_R3"]} de {R["n_verificables"]} casos verificables',24,bold=True)
text(55,196,'tenían sus páginas en el índice.',21)
caja(520,345,200,60,['Índice parcial','50.037 artículos'],grisbar,navy,15)
flecha(620,338,620,312)
caja(520,175,385,130,['Wikipedia completa','7.246.296 artículos','19.304.708 páginas'],teal,blanco,18)
text(55,120,'Análisis adicional (R4): los mismos sistemas buscan por título',22,teal,True)
text(55,90,'en un índice con toda la Wikipedia.',22,teal,True)
end('Casos verificables: afirmaciones sustentadas o refutadas, que exigen evidencia. R4 es posterior a la congelación.')

# 12. R4
title('Con la Wikipedia completa, el moderno llega a 72','Resultados')
px=400/50*100/n  # ancho de un acierto; la escala llega a 50 %
for y,label,k in [(387,'Clásico, índice parcial','R3_lexico_M2'),(341,'Moderno, índice parcial','R3_bge_M4_orden'),(295,'Clásico, Wikipedia completa','R4_lexico_M2'),(249,'Moderno, Wikipedia completa','R4_bge_M4_orden')]:
    text(55,y,label,20,bold=True)
    x=apilada(370,y-5,26,R['aciertos_por_clase'][k],px)
    text(x+10,y,f'{R["aciertos"][k]}/{n}  ({num(R["fever"][k]*100)} %)',20,bold=True)
leyenda(370,205,[(nombre,color) for _,nombre,color,_ in CLASES])
text(55,150,f'Aciertos del moderno con evidencia completa: de {con("R3_bge_M4_orden")} a {con("R4_bge_M4_orden")}.',25,teal,True)
text(55,112,f'Casos verificables con sus páginas en el índice: de {R["grupo_paginas_R3"]} a {R["grupo_en_indice_completo"]}, sobre {R["n_verificables"]}.',22)
text(55,78,'Mismos modelos. Análisis exploratorio posterior a la congelación; requiere una reserva nueva.',20)
end(f'Búsqueda por título en la exportación completa (R4). Diferencia pareada del moderno: {num(D["pp"])} pp (IC del 95 %: {num(D["IC95_pp"][0])} a {num(D["IC95_pp"][1])}).')

# 13. Embudo
title('Dónde se pierden los casos','Resultados')
e=380/R['n_verificables']
etapas=[('Páginas en el índice',R['grupo_paginas_R3'],R['grupo_en_indice_completo']),('Entre las 20 páginas recuperadas',R['grupo_paginas_R3'],R['grupo_paginas_R4']),('Entre las 100 oraciones',R['grupo_pool100_R3'],R['grupo_pool100_R4']),('Entre las 5 oraciones finales',R['grupo_top5_R3'],R['grupo_top5_R4']),('Acierto estricto',con('R3_bge_M4_orden'),con('R4_bge_M4_orden'))]
for i,(label,a,b) in enumerate(etapas):
    y=385-i*48
    text(55,y-6,label,19,bold=True)
    barra(400,y+2,a*e,15,grisbar);text(408+a*e,y+4,str(a),14)
    barra(400,y-16,b*e,15,teal);text(408+b*e,y-14,str(b),14,bold=True)
leyenda(400,140,[('Índice parcial',grisbar),('Wikipedia completa',teal)])
text(55,92,f'La mayor pérdida que queda: elegir las páginas (de {etapas[0][2]} a {etapas[1][2]}).',24,teal,True)
end(f'Casos verificables de evaluación ({R["n_verificables"]}) que conservan un grupo completo de evidencia en cada etapa. Sistema moderno.')

# 14. Conclusiones
title('Conclusiones y límites','Conclusiones')
block(380,'Qué concluimos',[f'El sistema moderno supera al clásico: {m["correctos"]} aciertos frente a {c["correctos"]}.',f'La búsqueda limitaba más que el verificador: con toda Wikipedia, {R["aciertos"]["R4_bge_M4_orden"]}.'])
block(262,'Qué limita el resultado',['La referencia de 2026 es automática: Astra, con revisión de Claude Opus 5.5.',f'Quedaron {200-n} de 200 casos sin resolver; no entran en la comparación.',f'En 39 de {n} casos la etiqueta difiere de la original de FEVER.'])
block(110,'Siguiente paso',['Repetir la prueba con casos nuevos y mejorar la elección de páginas.'])
end('Anotación automática de Astra, revisada por Claude Opus 5.5 en 53 casos. El análisis con toda Wikipedia es exploratorio.')
pdf.save()
