"""
api/rotas/cursos.py
F03 e F06. As funcoes da coordenacao, que partem de um curso.
"""

from fastapi import APIRouter, HTTPException, Query

import dominio

from .. import consultas, esquemas

roteador = APIRouter(tags=["cursos"])


def _exigir_curso(id_curso):
    linha = consultas.ler_um(
        "SELECT id_curso, nome FROM curso WHERE id_curso = %(id_curso)s",
        {"id_curso": id_curso})
    if not linha:
        raise HTTPException(404, f"curso {id_curso} nao existe na base")
    return linha


@roteador.get("/cursos", response_model=list[esquemas.Curso])
def listar(
    somente_com_curriculo: bool = Query(
        True,
        description="o portal publica 473 estruturas curriculares contra 1.760 "
                    "referenciadas, entao a maioria dos cursos nao tem "
                    "curriculo carregado e devolveria tela vazia"),
):
    return consultas.listar_cursos(somente_com_curriculo)


@roteador.get("/cursos/{id_curso}/gargalos", response_model=list[esquemas.Gargalo])
def gargalos(
    id_curso: int,
    semestre: int | None = Query(None, ge=1, le=12),
    somente_obrigatorios: bool = True,
    periodos: int = Query(5, ge=1, le=15),
    limite: int = Query(10, ge=1, le=50),
):
    """F03. A consulta mais cara do catalogo, e a que a coordenacao abre para
    justificar pedido de vaga ou proposta de revisao curricular.

    A coluna e taxa de retencao, nao de reprovacao: TRANCADO entra na conta.
    """
    _exigir_curso(id_curso)
    saida = []
    for linha in consultas.gargalos_curriculo(
            id_curso, semestre, somente_obrigatorios, periodos, limite):
        resumo = dominio.resumo_aprovacao(
            (linha["encerradas"] or 0) - (linha["retidos"] or 0), linha["encerradas"])
        saida.append(esquemas.Gargalo(
            codigo=linha["codigo"], nome=linha["nome"],
            semestre_sugerido=linha["semestre_sugerido"],
            obrigatoriedade=linha["obrigatoriedade"],
            retidos=linha["retidos"] or 0,
            encerradas=linha["encerradas"] or 0,
            taxa_retencao=resumo["taxa_retencao"],
            amostra_insuficiente=resumo["amostra_insuficiente"],
        ))
    return saida


@roteador.get("/cursos/{id_curso}/semestres",
              response_model=list[esquemas.SemestreCurriculo])
def semestres(
    id_curso: int,
    somente_obrigatorios: bool = True,
    periodos: int = Query(5, ge=1, le=15),
):
    """Onde o curriculo trava, por semestre sugerido.

    A dor da Etapa 1 tem dois lados. O gargalo por componente atende um; este
    atende o outro, que e saber em que ponto da estrutura a reprovacao se
    acumula, para dimensionar oferta e fundamentar revisao curricular.
    """
    _exigir_curso(id_curso)
    saida = []
    for linha in consultas.retencao_por_semestre(
            id_curso, somente_obrigatorios, periodos):
        resumo = dominio.resumo_aprovacao(
            (linha["encerradas"] or 0) - (linha["retidos"] or 0), linha["encerradas"])
        saida.append(esquemas.SemestreCurriculo(
            semestre=linha["semestre"],
            componentes=linha["componentes"],
            retidos=linha["retidos"] or 0,
            encerradas=linha["encerradas"] or 0,
            taxa_retencao=resumo["taxa_retencao"],
            amostra_insuficiente=resumo["amostra_insuficiente"],
        ))
    return saida


@roteador.get("/cursos/{id_curso}/sem-oferta", response_model=list[esquemas.SemOferta])
def sem_oferta(
    id_curso: int,
    ano: int = Query(ge=2000, le=2100),
    periodo: int = Query(ge=1, le=6),
    somente_obrigatorios: bool = True,
):
    """F06. A unica funcao que procura ausencia em vez de presenca."""
    _exigir_curso(id_curso)
    return consultas.componentes_sem_oferta(
        id_curso, ano, periodo, somente_obrigatorios)
