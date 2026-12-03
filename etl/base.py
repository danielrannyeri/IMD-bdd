"""
etl/base.py
Carga das tabelas que nao sao por periodo: curso, componente, pre_requisito,
equivalencia e curriculo.

Estas mudam pouco e sao regravadas inteiras. curso e componente usam mesclagem,
porque acumulam ao longo das cargas; curriculo, pre_requisito e equivalencia
sao apagados e regravados, porque a fonte publica o vinculo vigente e nao o
historico dele.

O escopo do sistema e aplicado aqui, no componente, e nao na leitura: o Trilha
cobre a ECT e o IMD, e o que nao entra nesta funcao nao existe para o resto do
sistema. As regras do recorte estao em dominio.py, porque a API precisa da
mesma definicao.
"""

import dominio
import portal
from config import (COLUNAS, NIVEL_COMPONENTE_GRADUACAO,
                    PREFIXO_NIVEL_GRADUACAO)
from db import copiar, mesclar


def carregar_cursos(conexao):
    """Le o conjunto Cursos da UFRN. Devolve o conjunto de id_curso gravados.

    Carrega todos os cursos, e nao so os da ECT e do IMD, de proposito: F07
    agrupa o desempenho pelo curso de origem do aluno, e quem cursa uma materia
    do IMD vem de muitos cursos. Restringir aqui apagaria justamente a
    comparacao que a tela faz. Sao 1.521 linhas, custo irrelevante.
    """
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


def ler_catalogo():
    """Le os tres recursos de Componentes Curriculares, so os de graduacao.

    Devolve (catalogo, mapa, fora_do_nivel), onde catalogo mapeia codigo para
    os campos lidos e mapa liga id_componente ao codigo.

    O mapa cobre o catalogo inteiro, inclusive o que ficara fora do escopo. E
    deliberado: periodo.py precisa distinguir turma de componente que existe
    mas nao interessa, que e filtro de escopo, de turma de componente que a
    carga nao conseguiu resolver, que e rejeicao. Sem essa distincao a tabela
    rejeicao se enche de ruido e para de servir para notar mudanca na fonte.

    O filtro por nivel e o que sustenta R1. Sem ele o mesmo codigo chega com
    dois componentes de niveis diferentes, a chave primaria junta os dois e o
    nome exibido passa a ser o do componente errado.
    """
    colunas = COLUNAS["componentes"]
    catalogo, mapa = {}, {}
    fora_do_nivel = 0
    for url in portal.recursos("componentes"):
        with portal.abrir(url, "componentes", colunas) as (ix, registros):
            for _, campos in registros:
                codigo = campos[ix["codigo"]].strip()
                if not codigo:
                    continue
                if campos[ix["nivel"]].strip() != NIVEL_COMPONENTE_GRADUACAO:
                    fora_do_nivel += 1
                    continue
                id_componente = campos[ix["id_componente"]].strip()
                if id_componente:
                    mapa[id_componente] = codigo
                if codigo in catalogo:
                    continue
                catalogo[codigo] = {
                    "nome": campos[ix["nome"]],
                    "carga_horaria": dominio.inteiro(campos[ix["ch_total"]]),
                    "tipo": campos[ix["tipo_componente"]],
                    "unidade": campos[ix["unidade_responsavel"]],
                    "pre_requisito": campos[ix["pre_requisito"]],
                    "equivalencia": campos[ix["equivalencia"]],
                }
    return catalogo, mapa, fora_do_nivel


def montar_escopo(catalogo):
    """Decide quais componentes entram e por que. Devolve codigo para origem.

    Tres camadas, nesta ordem, porque a primeira que classifica vence:

    1. NUCLEO: unidade responsavel e a ECT ou o IMD. Sao 639 dos 23.169
       componentes de graduacao do catalogo.
    2. EQUIVALENTE: de outra unidade, citado na expressao de equivalencia de um
       do nucleo. Um salto, nao fecho: a pergunta que o aluno faz e "por qual
       materia posso trocar esta", e equivalente de equivalente ja e outra
       pergunta. Sao 127.
    3. PRE_REQUISITO: de outra unidade, alcancavel pela cadeia de
       pre-requisitos a partir do nucleo. Aqui o fecho e transitivo, e nao um
       salto, porque a cadeia so serve inteira: parar no primeiro salto
       deixaria a trilha do BTI terminando no ar no meio do DIMAp. O fecho
       custa 230 componentes e chega a 11 niveis de profundidade.

    Total de 996 componentes, contra os 23.169 do catalogo.
    """
    def citados(expressao, origem):
        achados = dominio.CODIGO_COMPONENTE.findall((expressao or "").upper())
        return {codigo for codigo in set(achados)
                if codigo != origem and codigo in catalogo}

    nucleo = {codigo for codigo, dados in catalogo.items()
              if dominio.e_do_nucleo(dados["unidade"])}

    equivalentes = set()
    for codigo in nucleo:
        equivalentes |= citados(catalogo[codigo]["equivalencia"], codigo)
    equivalentes -= nucleo

    # Fecho transitivo. A fila comeca no nucleo e nos equivalentes, porque o
    # equivalente so e escolhivel se o aluno puder ver o que ele exige antes.
    alcancados = set(nucleo) | equivalentes
    fila = list(alcancados)
    pre_requisitos = set()
    while fila:
        codigo = fila.pop()
        for pre in citados(catalogo[codigo]["pre_requisito"], codigo):
            if pre not in alcancados:
                alcancados.add(pre)
                pre_requisitos.add(pre)
                fila.append(pre)

    escopo = {codigo: dominio.NUCLEO for codigo in nucleo}
    escopo.update({codigo: dominio.EQUIVALENTE for codigo in equivalentes})
    escopo.update({codigo: dominio.PRE_REQUISITO for codigo in pre_requisitos})
    return escopo


def carregar_componentes(conexao):
    """Grava componente, pre_requisito e equivalencia dentro do escopo.

    Devolve (mapa, escopo): o mapa id_componente para codigo, que turmas e
    curriculo exigem porque nenhum dos dois traz o codigo, e o dicionario de
    escopo, que periodo.py usa para separar fora do escopo de rejeicao.
    """
    catalogo, mapa, fora_do_nivel = ler_catalogo()
    escopo = montar_escopo(catalogo)

    linhas = [
        (codigo,
         catalogo[codigo]["nome"],
         catalogo[codigo]["carga_horaria"],
         catalogo[codigo]["tipo"],
         catalogo[codigo]["unidade"],
         origem)
        for codigo, origem in escopo.items()
    ]

    with conexao.cursor() as cursor:
        _, gravados = mesclar(
            cursor, "componente",
            ("codigo", "nome", "carga_horaria", "tipo", "unidade_responsavel",
             "origem_escopo"),
            ("codigo",), linhas,
            atualizar=("nome", "carga_horaria", "tipo", "unidade_responsavel",
                       "origem_escopo"),
        )
        conexao.commit()

        # Componente que saiu do escopo entre duas cargas precisa sair da base,
        # senao a busca continua oferecendo materia que nenhuma outra tabela
        # acompanha. As dependentes caem antes, pela ordem das chaves.
        cursor.execute("SELECT codigo FROM componente")
        na_base = {linha[0] for linha in cursor.fetchall()}
        sobrando = na_base - set(escopo)
        if sobrando:
            _remover_componentes(cursor, sorted(sobrando))

        # F13. Apaga e regrava na mesma transacao: sem isso existe uma janela
        # em que F04 devolveria cadeia vazia para o componente sendo regravado.
        cursor.execute("DELETE FROM pre_requisito")
        pares_pre = (
            par
            for codigo in escopo
            for par in dominio.pares_pre_requisito(
                codigo, catalogo[codigo]["pre_requisito"], escopo)
        )
        gravados_pre = copiar(
            cursor, "pre_requisito",
            ("codigo_componente", "codigo_pre_requisito"),
            _sem_repetir(pares_pre),
        )

        # Equivalencia vai nos dois sentidos. A fonte declara numa ponta so, e
        # sem o espelho a troca apareceria para quem chega por um lado e nao
        # para quem chega pelo outro, sendo a mesma troca.
        cursor.execute("DELETE FROM equivalencia")
        gravados_eq = copiar(
            cursor, "equivalencia",
            ("codigo_componente", "codigo_equivalente"),
            _sem_repetir(_pares_equivalencia(catalogo, escopo)),
        )
    conexao.commit()

    contagem = {}
    for origem in escopo.values():
        contagem[origem] = contagem.get(origem, 0) + 1
    print(f"componentes: {len(catalogo)} de graduacao no catalogo, "
          f"{len(escopo)} no escopo, {gravados} gravados "
          f"({', '.join(f'{o.lower()}={contagem.get(o, 0)}' for o in dominio.ORIGENS)})")
    if fora_do_nivel:
        print(f"  {fora_do_nivel} registros de outros niveis de ensino")
    print(f"pre_requisito: {gravados_pre} pares")
    print(f"equivalencia: {gravados_eq} pares, nos dois sentidos")
    return mapa, escopo


def _pares_equivalencia(catalogo, escopo):
    """Pares de equivalencia com as duas pontas dentro do escopo."""
    for codigo in escopo:
        achados = dominio.CODIGO_COMPONENTE.findall(
            (catalogo[codigo]["equivalencia"] or "").upper())
        for outro in set(achados):
            if outro != codigo and outro in escopo:
                yield codigo, outro
                yield outro, codigo


def _remover_componentes(cursor, codigos):
    """Tira da base o componente que saiu do escopo, com suas dependentes."""
    cursor.execute("DELETE FROM cursa WHERE codigo_componente = ANY(%s)", (codigos,))
    cursor.execute("DELETE FROM turma_horario WHERE codigo_componente = ANY(%s)", (codigos,))
    cursor.execute("DELETE FROM turma WHERE codigo_componente = ANY(%s)", (codigos,))
    cursor.execute("DELETE FROM referencia WHERE codigo_componente = ANY(%s)", (codigos,))
    cursor.execute("DELETE FROM curriculo WHERE codigo_componente = ANY(%s)", (codigos,))
    cursor.execute(
        "DELETE FROM equivalencia WHERE codigo_componente = ANY(%s) "
        "OR codigo_equivalente = ANY(%s)", (codigos, codigos))
    cursor.execute(
        "DELETE FROM pre_requisito WHERE codigo_componente = ANY(%s) "
        "OR codigo_pre_requisito = ANY(%s)", (codigos, codigos))
    cursor.execute("DELETE FROM componente WHERE codigo = ANY(%s)", (codigos,))
    print(f"  {len(codigos)} componentes fora do escopo removidos da base")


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
    """Le Curriculo Componente, so as linhas de graduacao e dentro do escopo.

    O escopo de nivel e aplicado pela coluna nivel_ensino, e nao pelo nome do
    recurso: os dois recursos se chamam "Graduacao" e "Pos Graduacao", e
    filtrar pelo nome deixava mestrado, doutorado e residencia entrarem.

    O vinculo so entra se o componente estiver na base. Nao ha filtro por
    curso: o curriculo de qualquer curso que use materia da ECT ou do IMD
    continua valendo, e e assim que a tela de coordenacao mostra onde essas
    materias travam cada curso.
    """
    colunas = COLUNAS["curriculo"]
    estruturas = mapa_estruturas()

    with conexao.cursor() as cursor:
        cursor.execute("SELECT codigo FROM componente")
        codigos = {linha[0] for linha in cursor.fetchall()}

    linhas, fora_das_fks, fora_do_nivel, fora_do_escopo = [], 0, 0, 0
    for url in portal.recursos("curriculo"):
        with portal.abrir(url, "curriculo", colunas) as (ix, registros):
            for _, campos in registros:
                nivel = (campos[ix["nivel_ensino"]] or "").strip().upper()
                if not nivel.startswith(PREFIXO_NIVEL_GRADUACAO):
                    fora_do_nivel += 1
                    continue

                codigo = mapa_componente.get(
                    campos[ix["id_componente_curricular"]].strip())
                if codigo is not None and codigo not in codigos:
                    fora_do_escopo += 1
                    continue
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
    print(f"curriculo: {gravadas} gravadas, {fora_do_escopo} fora do escopo, "
          f"{fora_das_fks} fora das FKs, {fora_do_nivel} de outro nivel")


def _sem_repetir_por_chave(linhas, posicoes):
    vistos = set()
    for linha in linhas:
        chave = tuple(linha[p] for p in posicoes)
        if chave not in vistos:
            vistos.add(chave)
            yield linha


def podar_componentes_sem_turma(conexao):
    """Apaga componente que nao abriu turma alguma na janela carregada.

    Continua opcional e desligada por padrao. Com o escopo da ECT e do IMD ela
    ficou menos destrutiva do que era no catalogo inteiro, mas ainda apaga o
    componente que F06 procura, que e exatamente o do curriculo sem oferta. A
    tela resolve melhor o mesmo problema: em vez de sumir com a materia, ela
    diz que nunca abriu turma na janela.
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
        cursor.execute("""
            DELETE FROM equivalencia
            WHERE codigo_componente IN (SELECT codigo FROM _sem_turma)
               OR codigo_equivalente IN (SELECT codigo FROM _sem_turma)
        """)
        equivalentes = cursor.rowcount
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
          f"{vinculos} vinculos de curriculo, {pares} pares de pre-requisito, "
          f"{equivalentes} pares de equivalencia")
