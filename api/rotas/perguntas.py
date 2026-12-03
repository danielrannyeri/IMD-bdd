"""
api/rotas/perguntas.py
F08, F09, F10 e F11. A pergunta em portugues e o historico dela.

Todas estas rotas dependem de sessao.autor. O autor nunca chega pelo corpo nem
pela query: bastaria trocar o valor para ler ou avaliar a consulta de outra
pessoa.
"""

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import consultas, esquemas, nl2sql, sessao

roteador = APIRouter(tags=["perguntas"])


@roteador.post("/perguntas", response_model=esquemas.Resposta)
def perguntar(entrada: esquemas.PerguntaEntrada, autor: str = Depends(sessao.autor)):
    """F10. Devolve 200 mesmo quando a execucao falha.

    A consulta foi registrada com sucesso; o que falhou foi a execucao, e o
    front precisa do id_consulta para permitir a avaliacao justamente nesses
    casos, que sao os que interessa medir.
    """
    return nl2sql.responder(entrada.pergunta, autor, entrada.sql)


@roteador.patch("/perguntas/{id_consulta}/avaliacao", response_model=esquemas.Erro | dict)
def avaliar(
    id_consulta: int,
    entrada: esquemas.AvaliacaoEntrada,
    autor: str = Depends(sessao.autor),
):
    """F11. So o autor avalia a propria consulta, conferido no mesmo UPDATE."""
    if not nl2sql.avaliar(id_consulta, autor, entrada.avaliacao):
        raise HTTPException(
            404, "consulta nao encontrada para esta sessao")
    return {"id_consulta": id_consulta, "avaliacao": entrada.avaliacao}


@roteador.get("/perguntas/mais-citados", response_model=list[esquemas.MaisCitado])
def mais_citados(limite: int = Query(10, ge=1, le=100)):
    """F09. Mede a qualidade da traducao feita pelo modelo."""
    return consultas.mais_citados(limite)


@roteador.get("/perguntas", response_model=list[esquemas.ItemHistorico])
def historico(
    limite: int = Query(20, ge=1, le=100),
    autor: str = Depends(sessao.autor),
):
    """F08. Restrito ao autor da sessao."""
    return [
        esquemas.ItemHistorico(
            id_consulta=linha["id_consulta"],
            pergunta=linha["pergunta"],
            sql_gerado=linha["sql_gerado"],
            status_execucao=linha["status_execucao"],
            avaliacao=linha["avaliacao"],
            data_hora=linha["data_hora"].isoformat(),
        )
        for linha in consultas.historico(autor, limite)
    ]
