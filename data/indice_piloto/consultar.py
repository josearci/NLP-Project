"""Busca evidencia candidata en el índice local y recupera revisiones completas."""
import argparse
import json
import sqlite3
from pathlib import Path

CARPETA = Path(__file__).resolve().parent


def consultar(consulta, pagina, limite):
    """Devuelve artículos por ID exacto o candidatos ordenados por BM25.

    Args:
        consulta: Expresión de búsqueda FTS5.
        pagina: ID de página para leer su texto completo.
        limite: Cantidad máxima de resultados de búsqueda.

    Returns:
        Filas con ID de revisión, título y pasajes o texto completo.
    """
    with sqlite3.connect((CARPETA/"indice.sqlite").as_uri()+"?mode=ro",uri=True) as db:
        db.row_factory = sqlite3.Row
        if pagina is not None:
            filas=db.execute("SELECT * FROM paginas WHERE page_id=?",(pagina,)).fetchall()
        else:
            filas=db.execute("""SELECT p.page_id,p.revision_id,p.titulo,
                snippet(paginas_fts,1,'[',']','…',32) AS pasaje
                FROM paginas_fts JOIN paginas p ON p.page_id=paginas_fts.rowid
                WHERE paginas_fts MATCH ? ORDER BY bm25(paginas_fts,4,1), p.page_id LIMIT ?""",(consulta,limite)).fetchall()
    return [dict(fila,snapshot_id="enwiki-2026-10-01") for fila in filas]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("consulta",nargs="?")
    parser.add_argument("--pagina",type=int)
    parser.add_argument("--limite",type=int,default=5)
    args=parser.parse_args()
    if (args.pagina is None)==(args.consulta is None) or args.limite<1:
        parser.error("Indicar una consulta o --pagina y un límite positivo")
    for resultado in consultar(args.consulta,args.pagina,args.limite):
        print(json.dumps(resultado,ensure_ascii=False))
