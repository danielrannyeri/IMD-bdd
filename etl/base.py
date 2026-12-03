"""
etl/base.py
Carga das tabelas que nao sao por periodo: curso, componente, pre_requisito e
curriculo.

Estas quatro mudam pouco e sao regravadas inteiras. curso e componente usam
mesclagem, porque acumulam ao longo das cargas; curriculo e pre_requisito sao
apagados e regravados, porque a fonte publica o vinculo vigente e nao o
historico dele.
"""

import dominio
import portal
from config import (COLUNAS, NIVEL_COMPONENTE_GRADUACAO,
                    PREFIXO_NIVEL_GRADUACAO)
from db import copiar, mesclar


def carregar_cursos(conexao):
    """Le o conjunto Cursos da UFRN. Devolve o conjunto de id_curso gravados."""
    colunas = COLUNAS["cursos"]
    linhas = []
    for url in portal.recursos("cursos"):
        with portal.abrir(url, "cursos", colunas) as (ix, registros):
            for _, campos in registros:
                id_curso = dominio.inteiro(campos[ix["id_curso"]])
                if id_curso is None:
                    continue
                linhas.append((
                    id_curso,
                    campos[ix["nome"]],
                    campos[ix["unidade_responsavel"]],
                    campos[ix["grau_academico"]],
                    campos[ix["turno"]],
                ))

    with conexao.cursor() as cursor:
        _, gravadas = mesclar(
            cursor, "curso",
            ("id_curso", "nome", "unidade", "grau_academico", "turno"),
            ("id_curso",), linhas,
            atualizar=("nome", "unidade", "grau_academico", "turno"),
        )
    conexao.commit()
    print(f"cursos: {len(linhas)} lidas, {gravadas} gravadas")

    with conexao.cursor() as cursor:
        cursor.execute("SELECT id_curso FROM curso")
        return {linha[0] for linha in cursor.fetchall()}


def ler_componentes():
    """Le os tres recursos de Componentes Curriculares (presencial,
    semipresencial e EAD), so os de graduacao.

    Devolve (linhas, expressoes, mapa), onde mapa liga id_componente ao codigo.
    O mapa e a traducao que turmas e curriculo exigem, porque nenhum dos dois
    traz o codigo do componente.

    O filtro por nivel e o que sustenta R1. Sem ele o mesmo codigo chega com
    dois componentes diferentes de niveis diferentes, a chave primaria junta os
    dois e o nome exibido passa a ser o do componente errado.
    """
    colunas = COLUNAS["componentes"]
    linhas, expressoes, mapa = [], [], {}
    fora_do_escopo = 0
    for url in portal.recursos("componentes"):
        with portal.abrir(url, "componentes", colunas) as (ix, registros):
            for _, campos in registros:
                codigo = campos[ix["codigo"]].strip()
                if not codigo:
                    continue
                if campos[ix["nivel"]].strip() != NIVEL_COMPONENTE_GRADUACAO:
                    fora_do_escopo += 1
                    continue
                id_componente = campos[ix["id_componente"]].strip()
                if id_componente:
                    mapa[id_componente] = codigo
                linhas.append((
                    codigo,
                    campos[ix["nome"]],
                    dominio.inteiro(campos[ix["ch_total"]]),
                    campos[ix["tipo_componente"]],
                    campos[ix["unidade_responsavel"]],
                ))
                expressao = campos[ix["pre_requisito"]]
                if expressao and expressao.strip():
                    expressoes.append((codigo, expressao))
    return linhas, expressoes, mapa, fora_do_escopo


def carregar_componentes(conexao):
    """Grava componente e regrava pre_requisito. Devolve o mapa id para codigo."""
    linhas, expressoes, mapa, fora_do_escopo = ler_componentes()

    with conexao.cursor() as cursor:
        _, gravados = mesclar(
            cursor, "componente",
            ("codigo", "nome", "carga_horaria", "tipo", "unidade_responsavel"),
            ("codigo",), linhas,
            atualizar=("nome", "carga_horaria", "tipo", "unidade_responsavel"),
        )
        conexao.commit()

        cursor.execute("SELECT codigo FROM componente")
        codigos = {linha[0] for linha in cursor.fetchall()}

        # F13. Apaga e regrava na mesma transacao: sem isso existe uma janela em
        # que F04 devolveria cadeia vazia para o componente sendo regravado.
        cursor.execute("DELETE FROM pre_requisito")
        pares = (
            par
            for codigo, expressao in expressoes
            for par in dominio.pares_pre_requisito(codigo, expressao, codigos)
        )
        gravados_pre = copiar(
            cursor, "pre_requisito",
            ("codigo_componente", "codigo_pre_requisito"),
            _sem_repetir(pares),
        )
    conexao.commit()
    print(f"componentes: {len(linhas)} de graduacao, {gravados} gravados, "
          f"{fora_do_escopo} de outros niveis")
    print(f"pre_requisito: {gravados_pre} pares")
    return mapa


def _sem_repetir(itens):
    """COPY nao tem ON CONFLICT, entao a chave repetida e cortada aqui."""
    vistos = set()
    for item in itens:
        if item not in vistos:
            vistos.add(item)
            yield item


def mapa_estruturas():
    """id_curriculo para id_curso, do conjunto Estruturas Curriculares.

    O portal publica 473 estruturas contra 1.760 id_curriculo citados em
    Curriculo Componente, e e por isso que a maior parte das linhas de
    curriculo nao resolve o curso. E limite da fonte, nao da carga.
    """
    colunas = COLUNAS["estruturas"]
    mapa = {}
    for url in portal.recursos("estruturas"):
        with portal.abrir(url, "estruturas", colunas) as (ix, registros):
            for _, campos in registros:
                id_curriculo = campos[ix["id_curriculo"]].strip()
                id_curso = dominio.inteiro(campos[ix["id_curso"]])
                if id_curriculo and id_curso is not None:
                    mapa[id_curriculo] = id_curso
    return mapa


def carregar_curriculo(conexao, cursos, mapa_componente):
    """Le Curriculo Componente, so as linhas de graduacao.

    O escopo e aplicado pela coluna nivel_ensino, e nao pelo nome do recurso:
    os dois recursos se chamam "Graduacao" e "Pos Graduacao", e filtrar pelo
    nome deixava mestrado, doutorado e residencia entrarem.
    """
    colunas = COLUNAS["curriculo"]
    estruturas = mapa_estruturas()

    with conexao.cursor() as cursor:
        cursor.execute("SELECT codigo FROM componente")
        codigos = {linha[0] for linha in cursor.fetchall()}

    linhas, fora_das_fks, fora_do_escopo = [], 0, 0
    for url in portal.recursos("curriculo"):
        with portal.abrir(url, "curriculo", colunas) as (ix, registros):
            for _, campos in registros:
                nivel = (campos[ix["nivel_ensino"]] or "").strip().upper()
                if not nivel.startswith(PREFIXO_NIVEL_GRADUACAO):
                    fora_do_escopo += 1
                    continue

                codigo = mapa_componente.get(
                    campos[ix["id_componente_curricular"]].strip())
                id_curso = estruturas.get(campos[ix["id_curriculo"]].strip())
                if id_curso not in cursos or codigo not in codigos:
                    fora_das_fks += 1
                    continue
                linhas.append((
                    id_curso,
                    codigo,
                    dominio.inteiro(campos[ix["semestre_oferta"]]),
                    dominio.obrigatorio(campos[ix["tipo_vinculo_componente"]]),
                ))

    with conexao.cursor() as cursor:
        cursor.execute("DELETE FROM curriculo")
        gravadas = copiar(
            cursor, "curriculo",
            ("id_curso", "codigo_componente", "semestre_sugerido", "obrigatoriedade"),
            _sem_repetir_por_chave(linhas, (0, 1)),
        )
    conexao.commit()
    print(f"curriculo: {gravadas} gravadas, {fora_das_fks} fora das FKs, "
          f"{fora_do_escopo} fora do escopo")


def _sem_repetir_por_chave(linhas, posicoes):
    vistos = set()
    for linha in linhas:
        chave = tuple(linha[p] for p in posicoes)
        if chave not in vistos:
            vistos.add(chave)
            yield linha


def podar_componentes_sem_turma(conexao):
    """Apaga componente que nao abriu turma alguma na janela carregada.

    O ERD declara participacao total de COMPONENTE em ABRE, e a secao 3.3 diz
    que quem sustenta isso e uma decisao de carga. Sem esta poda o diagrama
    afirma o que o banco nega: dos 46.426 componentes do catalogo, 41.452 nao
    tinham turma alguma.

    Roda depois da janela inteira, nunca depois de um periodo so, senao apaga
    componente que abre turma num periodo ainda nao carregado.
    """
    with conexao.cursor() as cursor:
        cursor.execute("""
            CREATE TEMP TABLE _sem_turma ON COMMIT DROP AS
            SELECT c.codigo FROM componente c
            WHERE NOT EXISTS (SELECT 1 FROM turma t
                              WHERE t.codigo_componente = c.codigo)
        """)
        cursor.execute("""
            DELETE FROM pre_requisito
            WHERE codigo_componente IN (SELECT codigo FROM _sem_turma)
               OR codigo_pre_requisito IN (SELECT codigo FROM _sem_turma)
        """)
        pares = cursor.rowcount
        cursor.execute(
            "DELETE FROM curriculo "
            "WHERE codigo_componente IN (SELECT codigo FROM _sem_turma)")
        vinculos = cursor.rowcount
        cursor.execute(
            "DELETE FROM componente "
            "WHERE codigo IN (SELECT codigo FROM _sem_turma)")
        componentes = cursor.rowcount
    conexao.commit()
    print(f"poda: {componentes} componentes sem turma, "
          f"{vinculos} vinculos de curriculo, {pares} pares de pre-requisito")
