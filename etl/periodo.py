"""
etl/periodo.py
Carga de um periodo letivo: turma, turma_horario, discente e cursa.

Tudo acontece numa transacao por par conjunto-periodo, com trava contra
execucao concorrente. Dentro dela a faixa do periodo e apagada e regravada, de
modo que reprocessar o mesmo arquivo nao duplica e uma falha no meio deixa o
banco como estava.
"""

import dominio
import portal
from config import COLUNAS, PREFIXO_NIVEL_GRADUACAO
from db import copiar, mesclar, registrar_carga, travar_periodo


class Rejeicoes:
    """Acumula o que foi descartado, com motivo e numero de linha.

    Rejeicao e linha que a carga nao conseguiu gravar. Filtro de escopo, como
    turma de pos-graduacao, nao e rejeicao e nao entra aqui.
    """

    __slots__ = ("ano", "periodo", "itens")

    def __init__(self, ano, periodo):
        self.ano = ano
        self.periodo = periodo
        self.itens = []

    def anotar(self, conjunto, motivo, linha=None, detalhe=None):
        self.itens.append((conjunto, self.ano, self.periodo, linha,
                           motivo, (detalhe or "")[:200]))

    def por_motivo(self):
        contagem = {}
        for item in self.itens:
            contagem[item[4]] = contagem.get(item[4], 0) + 1
        return contagem

    def __len__(self):
        return len(self.itens)


def _ler_turmas(ano, periodo, mapa_componente, escopo, rejeicoes):
    """Le as turmas do periodo, dentro do escopo da ECT e do IMD.

    Devolve (turmas, horarios, mapa, fora_do_escopo), onde mapa liga o id_turma
    publicado nas matriculas a chave de quatro colunas da entidade fraca. E a
    traducao que torna R3 implementavel.

    fora_do_escopo guarda os id_turma descartados por nivel de ensino ou por
    unidade responsavel, para que a matricula que aponta para eles seja contada
    como fora do escopo e nao como rejeicao. A distincao importa: a tabela
    rejeicao serve para perceber que a fonte mudou de formato, e um filtro de
    escopo a tornaria ilegivel. Em numeros: a UFRN inteira publica mais de 400
    mil matriculas por periodo e o escopo fica com uma fracao delas, de modo
    que sem esta separacao toda carga pareceria um desastre.
    """
    colunas = COLUNAS["turmas"]
    rotulo = f"{ano}.{periodo}"
    turmas, horarios, mapa = {}, set(), {}
    fora_do_escopo = set()
    outros_periodos = {}
    desfeitas = 0

    urls = portal.recursos("turmas", rotulo)
    if not urls:
        raise portal.FonteIndisponivel(
            f"o portal nao publica Turmas de {rotulo}. "
            f"Sem turma a matricula nao resolve a chave de quatro colunas.")

    for url in urls:
        with portal.abrir(url, "turmas", colunas) as (ix, registros):
            for numero, campos in registros:
                nivel = (campos[ix["nivel_ensino"]] or "").strip().upper()
                if not nivel.startswith(PREFIXO_NIVEL_GRADUACAO):
                    fora_do_escopo.add(campos[ix["id_turma"]].strip())
                    continue

                id_componente = campos[ix["id_componente_curricular"]].strip()
                codigo = mapa_componente.get(id_componente)
                if not codigo:
                    rejeicoes.anotar("turmas", "componente nao resolvido",
                                     numero, f"id_componente={id_componente}")
                    continue

                # Componente conhecido, mas de outra unidade. Filtro de
                # escopo, nao falha de carga: nao entra em rejeicao.
                if codigo not in escopo:
                    fora_do_escopo.add(campos[ix["id_turma"]].strip())
                    continue

                # Turma desfeita nao aconteceu, e por isso nao entra nem na
                # oferta nem no desempenho. A matricula que aponta para ela
                # cai junto, como fora do escopo e nao como rejeicao.
                if not dominio.turma_aconteceu(campos[ix["situacao_turma"]]):
                    fora_do_escopo.add(campos[ix["id_turma"]].strip())
                    desfeitas += 1
                    continue

                codigo_turma = campos[ix["codigo_turma"]].strip()
                ano_turma = dominio.inteiro(campos[ix["ano"]])
                periodo_turma = dominio.inteiro(campos[ix["periodo"]])
                if not codigo_turma or ano_turma is None or periodo_turma is None:
                    rejeicoes.anotar("turmas", "chave da turma incompleta", numero)
                    continue

                # O periodo gravado vem do pedido, nunca do arquivo. O portal ja
                # publicou um recurso rotulado 2024.1 com o conteudo de 2024.2,
                # e sem esta conferencia a carga gravava turma do periodo errado.
                if (ano_turma, periodo_turma) != (ano, periodo):
                    chave_outro = f"{ano_turma}.{periodo_turma}"
                    outros_periodos[chave_outro] = outros_periodos.get(chave_outro, 0) + 1
                    continue

                chave = (codigo, codigo_turma, ano_turma, periodo_turma)
                # O CSV publica uma linha por turma-docente, entao a mesma turma
                # chega repetida. A primeira vence; as demais sao a mesma oferta.
                if chave not in turmas:
                    turmas[chave] = (
                        dominio.inteiro(campos[ix["capacidade_aluno"]]),
                        campos[ix["situacao_turma"]],
                    )

                id_turma = campos[ix["id_turma"]].strip()
                if id_turma:
                    mapa[id_turma] = chave

                for encontro in (campos[ix["descricao_horario"]] or "").split():
                    horarios.add(chave + (encontro,))

    if not turmas and outros_periodos:
        raise portal.FonteIndisponivel(
            f"o recurso rotulado Turmas de {rotulo} nao contem nenhuma turma de "
            f"{rotulo}. O arquivo traz {outros_periodos}. E erro de publicacao "
            f"do portal, e o periodo fica sem carga em vez de entrar errado.")
    if outros_periodos:
        portal.aviso(f"  AVISO {rotulo}: {sum(outros_periodos.values())} turmas de "
                     f"outro periodo no arquivo, ignoradas: {outros_periodos}")
    if desfeitas:
        print(f"  {rotulo}: {desfeitas} turmas desfeitas na fonte, fora da base")

    return turmas, horarios, mapa, fora_do_escopo


def _ler_matriculas(ano, periodo, rejeicoes):
    """Le as matriculas do periodo e consolida uma linha por discente-turma."""
    colunas = COLUNAS["matriculas"]
    rotulo = f"{ano}.{periodo}"
    matriculas = dominio.Matriculas()

    for url in portal.recursos("matriculas", rotulo):
        with portal.abrir(url, "matriculas", colunas) as (ix, registros):
            for numero, campos in registros:
                aceita = matriculas.adicionar(
                    campos[ix["discente"]].strip(),
                    campos[ix["id_turma"]].strip(),
                    dominio.inteiro(campos[ix["unidade"]]) or 0,
                    dominio.numero(campos[ix["media_final"]]),
                    dominio.inteiro(campos[ix["numero_total_faltas"]]),
                    (campos[ix["descricao"]] or "").strip(),
                    dominio.inteiro(campos[ix["id_curso"]]),
                )
                if not aceita:
                    rejeicoes.anotar("matriculas", "campo chave vazio", numero)
    return matriculas


def carregar(conexao, ano, periodo, cursos, mapa_componente, escopo):
    """Carrega um periodo inteiro. Devolve o resumo impresso."""
    rotulo = f"{ano}.{periodo}"
    rejeicoes = Rejeicoes(ano, periodo)

    turmas, horarios, mapa_turma, fora_do_escopo = _ler_turmas(
        ano, periodo, mapa_componente, escopo, rejeicoes)
    matriculas = _ler_matriculas(ano, periodo, rejeicoes)

    # Discente e um rascunho tirado das proprias matriculas: codigo pseudonimizado
    # e curso. O conjunto Discentes nao serve para completar isso, porque
    # identifica por matricula e nao pelo codigo pseudonimizado, sem chave de
    # juncao entre os dois.
    discentes = {}
    for discente, _, _, _, _, id_curso in matriculas.itens():
        if id_curso in cursos and discente not in discentes:
            discentes[discente] = id_curso

    linhas_cursa, vistos = [], set()
    matriculas_fora_do_escopo = 0
    for discente, id_turma, media, faltas, situacao, _ in matriculas.itens():
        chave_turma = mapa_turma.get(id_turma)
        if chave_turma is None:
            if id_turma in fora_do_escopo:
                matriculas_fora_do_escopo += 1
            else:
                rejeicoes.anotar("matriculas", "turma nao resolvida",
                                 detalhe=f"id_turma={id_turma}")
            continue
        if discente not in discentes:
            rejeicoes.anotar("matriculas", "curso do discente inexistente",
                             detalhe=f"discente={discente}")
            continue
        chave = (discente,) + chave_turma
        if chave in vistos:
            # Duas turmas reais da fonte caem na mesma chave de quatro colunas.
            rejeicoes.anotar("matriculas", "chave de turma duplicada",
                             detalhe=f"id_turma={id_turma}")
            continue
        vistos.add(chave)
        linhas_cursa.append(chave + (media, faltas, situacao))

    with conexao.cursor() as cursor:
        travar_periodo(cursor, "matriculas", ano, periodo)

        cursor.execute("DELETE FROM cursa WHERE ano = %s AND periodo = %s",
                       (ano, periodo))
        cursor.execute("DELETE FROM turma_horario WHERE ano = %s AND periodo = %s",
                       (ano, periodo))
        cursor.execute("DELETE FROM turma WHERE ano = %s AND periodo = %s",
                       (ano, periodo))
        cursor.execute("DELETE FROM rejeicao WHERE ano = %s AND periodo = %s",
                       (ano, periodo))

        copiar(cursor, "turma",
               ("codigo_componente", "codigo_turma", "ano", "periodo",
                "capacidade", "situacao"),
               (chave + dados for chave, dados in turmas.items()))

        copiar(cursor, "turma_horario",
               ("codigo_componente", "codigo_turma", "ano", "periodo", "horario"),
               horarios)

        mesclar(cursor, "discente", ("id_discente", "id_curso"),
                ("id_discente",), discentes.items())

        copiar(cursor, "cursa",
               ("id_discente", "codigo_componente", "codigo_turma", "ano",
                "periodo", "media_final", "numero_faltas", "situacao"),
               linhas_cursa)

        if rejeicoes.itens:
            copiar(cursor, "rejeicao",
                   ("conjunto", "ano", "periodo", "linha", "motivo", "detalhe"),
                   rejeicoes.itens)

        registrar_carga(cursor, "matriculas", ano, periodo,
                        matriculas.lidas, len(linhas_cursa), len(rejeicoes))
    conexao.commit()

    print(f"{rotulo}: turmas={len(turmas)} cursa={len(linhas_cursa)} "
          f"(lidas={matriculas.lidas}, rejeitadas={len(rejeicoes)}, "
          f"fora do escopo={len(fora_do_escopo)} turmas "
          f"e {matriculas_fora_do_escopo} matriculas)")
    if rejeicoes.itens:
        detalhe = ", ".join(f"{motivo}={quantas}"
                            for motivo, quantas in sorted(rejeicoes.por_motivo().items()))
        print(f"  rejeicao: {detalhe}")

    nao_classificadas = matriculas.situacoes_nao_classificadas()
    if nao_classificadas:
        portal.aviso(
            f"  AVISO {rotulo}: situacao fora dos grupos de R7, nenhum indicador "
            f"a usa: {nao_classificadas}")
