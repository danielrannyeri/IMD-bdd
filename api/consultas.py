"""
api/consultas.py
Uma consulta SQL por funcao do catalogo da Etapa 3.

Leitura de dado publico roda no papel somente leitura; consulta e referencia,
produzidas pela aplicacao, rodam no papel de aplicacao. As regras de dominio
vem de dominio.py na raiz e nunca sao reescritas aqui.
"""

import dominio

from . import config
from .db import aplicacao, ler, ler_um

APROVACAO = dominio.lista(dominio.APROVACAO)
RETENCAO = dominio.lista(dominio.RETENCAO)
ENCERRAMENTO = dominio.lista(dominio.ENCERRAMENTO)
OCUPA_VAGA = dominio.lista(dominio.OCUPA_VAGA)
CLASSIFICADAS = dominio.lista(dominio.CLASSIFICADAS)

# R13 aplicado a cada tabela que carrega ano e periodo.
R13_CURSA = dominio.filtro_periodo_encerrado("x")
R13_TURMA = dominio.filtro_periodo_encerrado("turma")

# Janela de periodos de F02 e F03: os N periodos encerrados mais recentes,
# contados para tras. Sai de turma, que tem indice por ano e periodo; cursa tem
# o codigo do componente na frente do indice e varreria tudo.
JANELA_RECENTE = f"""
    SELECT ano, periodo FROM (
        SELECT DISTINCT ano, periodo FROM turma
        WHERE {R13_TURMA}
        ORDER BY ano DESC, periodo DESC
        LIMIT %(periodos)s
    ) AS p
"""


def _limitar(valor, minimo, maximo, padrao):
    """Valida os limites que as specs declaram, em vez de confiar em quem chama."""
    if valor is None:
        return padrao
    return max(minimo, min(maximo, int(valor)))


def janela_carregada():
    """Primeiro e ultimo periodo com turma na base, para acompanhar o numero.

    Todo indicador precisa dizer sobre que intervalo foi calculado: cada carga
    substitui o periodo inteiro, e um numero sem janela nao e conferivel.
    """
    linha = ler_um("""
        SELECT min(ano * 10 + periodo) AS inicio, max(ano * 10 + periodo) AS fim
        FROM turma
    """)
    if not linha or linha["inicio"] is None:
        return None
    def rotulo(valor):
        return f"{valor // 10}.{valor % 10}"
    return {"de": rotulo(linha["inicio"]), "ate": rotulo(linha["fim"])}


# F01 buscar_componente -----------------------------------------------------
def buscar_componente(termo, limite=10):
    """F01. Materia da ECT e do IMD primeiro, depois as de fora que entram por
    equivalencia ou pre-requisito.

    A ordenacao por origem nao e enfeite: quem digita "calculo" esta quase
    sempre atras da materia do proprio curso, e a de fora so faz sentido como
    alternativa. Ordenar so por nome embaralhava as duas.
    """
    sql = """
        SELECT c.codigo, c.nome, c.unidade_responsavel, c.origem_escopo,
               (SELECT max(t.ano * 10 + t.periodo) FROM turma t
                 WHERE t.codigo_componente = c.codigo) AS ultima_oferta
        FROM componente c
        WHERE f_unaccent(lower(c.nome)) LIKE '%%' || f_unaccent(lower(%(termo)s)) || '%%'
           OR lower(c.codigo) LIKE '%%' || lower(%(termo)s) || '%%'
        ORDER BY CASE c.origem_escopo
                     WHEN 'NUCLEO' THEN 0 WHEN 'EQUIVALENTE' THEN 1 ELSE 2
                 END,
                 -- Oferta mais recente primeiro. O catalogo guarda codigo
                 -- aposentado com o mesmo nome do vigente: ECT1402, ECT2412 e
                 -- ECT3412 sao todos "MECANICA DOS SOLIDOS", e ordenar so por
                 -- nome deixava o desativado em cima, que e o unico dos tres
                 -- que o aluno nao pode cursar.
                 ultima_oferta DESC NULLS LAST,
                 c.nome
        LIMIT %(limite)s
    """
    return ler(sql, {"termo": termo, "limite": _limitar(limite, 1, 20, 10)})


def componente(codigo):
    linhas = ler(
        "SELECT c.codigo, c.nome, c.carga_horaria, c.tipo, "
        "c.unidade_responsavel, c.origem_escopo, "
        "(SELECT max(t.ano * 10 + t.periodo) FROM turma t "
        "  WHERE t.codigo_componente = c.codigo) AS ultima_oferta "
        "FROM componente c WHERE c.codigo = %(codigo)s",
        {"codigo": codigo})
    return linhas[0] if linhas else None


def nome_componente(codigo):
    dados = componente(codigo)
    return dados["nome"] if dados else None


# F02 taxa_aprovacao_componente ---------------------------------------------
def taxa_aprovacao(codigo, por_periodo=False, periodos=None):
    """Aprovados e encerradas do componente, no total ou periodo a periodo.

    periodos conta os periodos encerrados mais recentes para tras, como a spec
    pede. Sem ele a consulta agregaria a janela inteira, que com dezesseis
    periodos mistura o ensino remoto de 2020 com o semestre passado.
    """
    agregados = f"""
        count(*) FILTER (WHERE x.situacao = ANY(%(aprovacao)s)) AS aprovados,
        count(*) AS encerradas
    """
    base = f"""
        FROM cursa x
        JOIN ({JANELA_RECENTE}) AS janela
          ON janela.ano = x.ano AND janela.periodo = x.periodo
        WHERE x.codigo_componente = %(codigo)s
          AND x.situacao = ANY(%(encerramento)s)
    """
    if por_periodo:
        sql = (f"SELECT x.ano, x.periodo, {agregados} {base} "
               f"GROUP BY x.ano, x.periodo ORDER BY x.ano, x.periodo")
    else:
        sql = f"SELECT {agregados} {base}"

    return ler(sql, {
        "codigo": codigo,
        "aprovacao": APROVACAO,
        "encerramento": ENCERRAMENTO,
        "periodos": _limitar(periodos, 1, 15, 5),
    })


# F04 trilha_pre_requisitos -------------------------------------------------
# Dois sentidos sobre o mesmo relacionamento recursivo. O vetor de visitados
# protege de ciclo indireto, que R11 nao proibe e que chega de erro na
# expressao publicada pela fonte.
_TRILHA = {
    "EXIGE": ("pr.codigo_pre_requisito", "pr.codigo_componente"),
    "DESTRAVA": ("pr.codigo_componente", "pr.codigo_pre_requisito"),
}


def trilha_prerequisitos(codigo, sentido="EXIGE", profundidade=3):
    """Devolve tambem a origem de cada passo, que e a aresta do grafo.

    Sem a origem, a resposta e uma lista de componentes com um numero de nivel,
    e nao da para desenhar a cadeia: saber que algo esta no nivel 2 nao diz de
    qual componente do nivel 1 ele veio.
    """
    alcancado, ancora = _TRILHA[sentido]
    sql = f"""
        WITH RECURSIVE trilha AS (
            SELECT %(codigo)s::text AS codigo, NULL::text AS origem, 0 AS nivel,
                   ARRAY[%(codigo)s::text] AS visitados
            UNION ALL
            SELECT {alcancado}, t.codigo, t.nivel + 1, t.visitados || {alcancado}
            FROM trilha t
            JOIN pre_requisito pr ON {ancora} = t.codigo
            WHERE t.nivel < %(profundidade)s
              AND {alcancado} <> ALL(t.visitados)
        ),
        nos AS (
            SELECT DISTINCT nivel, codigo, origem FROM trilha WHERE nivel > 0
        )
        SELECT n.nivel, n.codigo, n.origem, c.nome,
               agregado.retidos, agregado.encerradas,
               -- Nulo aqui quer dizer que o componente nunca abriu turma na
               -- janela, que e diferente de ter aberto e nao ter desfecho. O
               -- grafo precisa separar os dois: um e codigo aposentado que so
               -- sobrou na cadeia, o outro e materia viva sem nota publicada.
               (SELECT max(t.ano * 10 + t.periodo) FROM turma t
                 WHERE t.codigo_componente = n.codigo) AS ultima_oferta
        FROM nos n
        JOIN componente c ON c.codigo = n.codigo
        -- A retencao de cada no e o que torna a cadeia util de olhar: sem ela
        -- o grafo mostra a estrutura e esconde onde ela trava.
        LEFT JOIN LATERAL (
            SELECT count(*) FILTER (WHERE x.situacao = ANY(%(retencao)s)) AS retidos,
                   count(*) AS encerradas
            FROM cursa x
            WHERE x.codigo_componente = n.codigo
              AND x.situacao = ANY(%(encerramento)s)
              AND {R13_CURSA}
        ) AS agregado ON true
        ORDER BY n.nivel, n.codigo
    """
    return ler(sql, {"codigo": codigo,
                     "profundidade": _limitar(profundidade, 1, 5, 3),
                     "retencao": RETENCAO,
                     "encerramento": ENCERRAMENTO})


# F14 risco e preparo -------------------------------------------------------
def retencao_prerequisitos(codigo):
    sql = f"""
        SELECT c.codigo, c.nome,
               count(x.id_discente) FILTER (WHERE x.situacao = ANY(%(retencao)s)) AS retidos,
               count(x.id_discente) AS encerradas
        FROM pre_requisito pr
        JOIN componente c ON c.codigo = pr.codigo_pre_requisito
        LEFT JOIN cursa x
               ON x.codigo_componente = pr.codigo_pre_requisito
              AND x.situacao = ANY(%(encerramento)s)
              AND {R13_CURSA}
        WHERE pr.codigo_componente = %(codigo)s
        GROUP BY c.codigo, c.nome
        ORDER BY (count(x.id_discente) FILTER (WHERE x.situacao = ANY(%(retencao)s)))::numeric
                 / NULLIF(count(x.id_discente), 0) DESC NULLS LAST
    """
    return ler(sql, {"codigo": codigo, "retencao": RETENCAO,
                      "encerramento": ENCERRAMENTO})


def sinal_preparo(codigo):
    """Sinal condicional do alerta de preparo.

    Para cada pre-requisito direto do alvo, compara a nota que dois grupos
    tiraram nele ANTES de encararem o alvo: quem depois ficou retido no alvo e
    quem depois passou. A comparacao e entre duas populacoes na mesma escala de
    nota do mesmo componente, e por isso e legitima.

    Tres cuidados que a consulta toma:

    1. Conta a PRIMEIRA vez que o discente encarou o alvo. A pergunta e como ele
       chegou nessa tentativa, nao como ficou depois de repetir.
    2. So olha desfecho do pre-requisito ANTERIOR ao alvo, pela comparacao de
       ano e periodo. Sem isso entraria quem cursou o pre-requisito depois, e a
       seta do tempo ficaria invertida.
    3. Entre varios desfechos do pre-requisito antes do alvo, vale o mais
       recente, que e o estado com que o discente chegou.

    O cruzamento e possivel porque o codigo pseudonimizado do discente e estavel
    entre componentes. Nenhuma saida expoe esse codigo: tudo sai agregado.
    """
    sql = f"""
        WITH alvo AS (
            SELECT DISTINCT ON (x.id_discente)
                   x.id_discente,
                   x.ano * 10 + x.periodo AS momento,
                   x.situacao = ANY(%(aprovacao)s) AS passou
            FROM cursa x
            WHERE x.codigo_componente = %(codigo)s
              AND x.situacao = ANY(%(encerramento)s)
              AND {R13_CURSA}
            ORDER BY x.id_discente, x.ano, x.periodo
        ),
        totais AS (
            SELECT count(*) FILTER (WHERE NOT passou) AS retidos_alvo,
                   count(*) FILTER (WHERE passou) AS aprovados_alvo
            FROM alvo
        ),
        antes AS (
            SELECT DISTINCT ON (a.id_discente, pr.codigo_pre_requisito)
                   a.passou,
                   pr.codigo_pre_requisito AS pre,
                   y.media_final
            FROM alvo a
            JOIN pre_requisito pr ON pr.codigo_componente = %(codigo)s
            JOIN cursa y
              ON y.id_discente = a.id_discente
             AND y.codigo_componente = pr.codigo_pre_requisito
             AND y.situacao = ANY(%(encerramento)s)
             AND y.ano * 10 + y.periodo < a.momento
            ORDER BY a.id_discente, pr.codigo_pre_requisito,
                     y.ano DESC, y.periodo DESC
        )
        SELECT antes.pre,
               count(media_final) FILTER (WHERE NOT passou) AS n_retidos,
               avg(media_final) FILTER (WHERE NOT passou) AS media_retidos,
               count(media_final) FILTER (WHERE passou) AS n_aprovados,
               avg(media_final) FILTER (WHERE passou) AS media_aprovados,
               t.retidos_alvo,
               t.aprovados_alvo
        FROM antes CROSS JOIN totais t
        GROUP BY antes.pre, t.retidos_alvo, t.aprovados_alvo
    """
    return ler(sql, {"codigo": codigo, "aprovacao": APROVACAO,
                     "encerramento": ENCERRAMENTO})


# F03 gargalos_do_curriculo -------------------------------------------------
def gargalos_curriculo(id_curso, semestre=None, somente_obrigatorios=True,
                       periodos=None, limite=10):
    """A consulta mais cara do catalogo, por cruzar quatro conjuntos.

    A forma importa mais que o volume aqui. Escrita como LEFT JOIN de curriculo
    para cursa com o filtro de periodo num EXISTS, o planejador abandonava o
    indice e varria as 2,19 milhoes de linhas de cursa, em 1.502 ms. Agregando
    cursa primeiro, restrita aos componentes do curriculo, o mesmo resultado sai
    em 23,9 ms por Index Only Scan, um laco por componente. Por isso nao existe
    visao materializada aqui: ela resolveria um problema que a consulta nao tem.
    """
    sql = f"""
        WITH janela AS ({JANELA_RECENTE}),
        comps AS (
            SELECT cu.codigo_componente, cu.semestre_sugerido, cu.obrigatoriedade
            FROM curriculo cu
            WHERE cu.id_curso = %(id_curso)s
              AND (%(semestre)s::integer IS NULL
                   OR cu.semestre_sugerido = %(semestre)s::integer)
              AND (%(somente_obrigatorios)s = false OR cu.obrigatoriedade = true)
        ),
        agregado AS (
            SELECT x.codigo_componente,
                   count(*) AS encerradas,
                   count(*) FILTER (WHERE x.situacao = ANY(%(retencao)s)) AS retidos
            FROM cursa x
            JOIN janela j ON j.ano = x.ano AND j.periodo = x.periodo
            WHERE x.codigo_componente IN (SELECT codigo_componente FROM comps)
              AND x.situacao = ANY(%(encerramento)s)
            GROUP BY x.codigo_componente
        )
        SELECT c.codigo, c.nome, comps.semestre_sugerido, comps.obrigatoriedade,
               a.retidos, a.encerradas,
               round(100.0 * a.retidos / NULLIF(a.encerradas, 0), 1) AS taxa_retencao
        FROM agregado a
        JOIN comps ON comps.codigo_componente = a.codigo_componente
        JOIN componente c ON c.codigo = a.codigo_componente
        ORDER BY taxa_retencao DESC NULLS LAST, a.encerradas DESC
        LIMIT %(limite)s
    """
    return ler(sql, {
        "id_curso": id_curso,
        "semestre": semestre,
        "somente_obrigatorios": bool(somente_obrigatorios),
        "retencao": RETENCAO,
        "encerramento": ENCERRAMENTO,
        "periodos": _limitar(periodos, 1, 15, 5),
        "limite": _limitar(limite, 1, 50, 10),
    })


def retencao_por_semestre(id_curso, somente_obrigatorios=True, periodos=None):
    """Retencao agregada por semestre sugerido do curriculo.

    Responde direto a pergunta da coordenacao que abre a Etapa 1: em que ponto
    da estrutura curricular os alunos acumulam reprovacao. O gargalo por
    componente diz qual materia trava; este diz quando o curso trava.

    Usa a mesma forma de F03, agregando cursa antes e restrita aos componentes
    do curriculo, porque a forma ingenua abandona o indice.
    """
    sql = f"""
        WITH janela AS ({JANELA_RECENTE}),
        comps AS (
            SELECT cu.codigo_componente, cu.semestre_sugerido
            FROM curriculo cu
            WHERE cu.id_curso = %(id_curso)s
              AND cu.semestre_sugerido IS NOT NULL
              AND (%(somente_obrigatorios)s = false OR cu.obrigatoriedade = true)
        ),
        agregado AS (
            SELECT x.codigo_componente,
                   count(*) AS encerradas,
                   count(*) FILTER (WHERE x.situacao = ANY(%(retencao)s)) AS retidos
            FROM cursa x
            JOIN janela j ON j.ano = x.ano AND j.periodo = x.periodo
            WHERE x.codigo_componente IN (SELECT codigo_componente FROM comps)
              AND x.situacao = ANY(%(encerramento)s)
            GROUP BY x.codigo_componente
        )
        SELECT comps.semestre_sugerido AS semestre,
               count(*) AS componentes,
               sum(a.retidos) AS retidos,
               sum(a.encerradas) AS encerradas
        FROM agregado a
        JOIN comps ON comps.codigo_componente = a.codigo_componente
        GROUP BY comps.semestre_sugerido
        ORDER BY comps.semestre_sugerido
    """
    return ler(sql, {
        "id_curso": id_curso,
        "somente_obrigatorios": bool(somente_obrigatorios),
        "retencao": RETENCAO,
        "encerramento": ENCERRAMENTO,
        "periodos": _limitar(periodos, 1, 15, 5),
    })


# F05 concorrencia_por_vaga -------------------------------------------------
def concorrencia_por_vaga(codigo, ano, periodo):
    """Ocupacao da turma, nao desempenho, e por isso usa OCUPA_VAGA.

    E a unica funcao que aceita o periodo em andamento, porque mede o presente.
    """
    sql = """
        SELECT t.codigo_turma, t.capacidade, t.situacao,
               count(DISTINCT cu.id_discente) AS matriculados,
               round(count(DISTINCT cu.id_discente)::numeric
                     / NULLIF(t.capacidade, 0), 2) AS por_vaga,
               (SELECT string_agg(DISTINCT th.horario, ' ' ORDER BY th.horario)
                  FROM turma_horario th
                 WHERE th.codigo_componente = t.codigo_componente
                   AND th.codigo_turma = t.codigo_turma
                   AND th.ano = t.ano AND th.periodo = t.periodo) AS horarios
        FROM turma t
        LEFT JOIN cursa cu
               ON cu.codigo_componente = t.codigo_componente
              AND cu.codigo_turma = t.codigo_turma
              AND cu.ano = t.ano AND cu.periodo = t.periodo
              AND cu.situacao = ANY(%(ocupa_vaga)s)
        WHERE t.codigo_componente = %(codigo)s
          AND t.ano = %(ano)s AND t.periodo = %(periodo)s
        GROUP BY t.codigo_componente, t.codigo_turma, t.ano, t.periodo,
                 t.capacidade, t.situacao
        ORDER BY t.codigo_turma
    """
    return ler(sql, {"codigo": codigo, "ano": ano, "periodo": periodo,
                      "ocupa_vaga": OCUPA_VAGA})


# F06 componentes_sem_oferta ------------------------------------------------
def componentes_sem_oferta(id_curso, ano, periodo, somente_obrigatorios=True):
    """A unica funcao que procura ausencia em vez de presenca."""
    sql = """
        SELECT c.codigo, c.nome, cu.semestre_sugerido
        FROM curriculo cu
        JOIN componente c ON c.codigo = cu.codigo_componente
        WHERE cu.id_curso = %(id_curso)s
          AND (%(somente_obrigatorios)s = false OR cu.obrigatoriedade = true)
          AND NOT EXISTS (
              SELECT 1 FROM turma t
              WHERE t.codigo_componente = cu.codigo_componente
                AND t.ano = %(ano)s AND t.periodo = %(periodo)s)
        ORDER BY cu.semestre_sugerido NULLS LAST, c.codigo
    """
    return ler(sql, {"id_curso": id_curso, "ano": ano, "periodo": periodo,
                      "somente_obrigatorios": bool(somente_obrigatorios)})


# F07 desempenho_por_perfil -------------------------------------------------
def desempenho_por_perfil(codigo, limite=30):
    """Agrupa por curso de origem.

    Nao agrupa por ano nem por forma de ingresso, como a spec previa, porque o
    conjunto Discentes identifica por matricula e as matriculas identificam por
    codigo pseudonimizado, sem chave de juncao entre os dois.
    """
    sql = f"""
        SELECT co.nome AS curso,
               count(*) FILTER (WHERE x.situacao = ANY(%(aprovacao)s)) AS aprovados,
               count(*) AS encerradas,
               round(100.0 * count(*) FILTER (WHERE x.situacao = ANY(%(aprovacao)s))
                     / NULLIF(count(*), 0), 1) AS taxa_aprovacao
        FROM cursa x
        JOIN discente d ON d.id_discente = x.id_discente
        JOIN curso co ON co.id_curso = d.id_curso
        WHERE x.codigo_componente = %(codigo)s
          AND x.situacao = ANY(%(encerramento)s)
          AND {R13_CURSA}
        GROUP BY co.nome
        ORDER BY encerradas DESC
        LIMIT %(limite)s
    """
    return ler(sql, {"codigo": codigo, "aprovacao": APROVACAO,
                      "encerramento": ENCERRAMENTO,
                      "limite": _limitar(limite, 1, 50, 30)})


def listar_cursos(somente_com_curriculo=True):
    """Cursos para os seletores da tela de coordenacao.

    Por padrao lista so quem tem curriculo carregado. O portal publica 473
    estruturas curriculares contra 1.760 referenciadas, de modo que a maioria
    dos 1.521 cursos devolveria tela vazia sem dizer por que.
    """
    if somente_com_curriculo:
        sql = """
            SELECT c.id_curso, c.nome
            FROM curso c
            WHERE EXISTS (SELECT 1 FROM curriculo cu WHERE cu.id_curso = c.id_curso)
            ORDER BY c.nome
        """
    else:
        sql = "SELECT id_curso, nome FROM curso ORDER BY nome"
    return ler(sql)


# F08 e F09, tabelas produzidas pela aplicacao ------------------------------
def historico(autor, limite=20):
    with aplicacao() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            """SELECT id_consulta, pergunta, sql_gerado, status_execucao,
                      avaliacao, data_hora
               FROM consulta WHERE autor = %(autor)s
               ORDER BY data_hora DESC LIMIT %(limite)s""",
            {"autor": autor, "limite": _limitar(limite, 1, config.TETO_LISTAGEM, 20)})
        return cursor.fetchall()


def mais_citados(limite=10):
    """Componentes mais citados e a proporcao de execucoes sem erro, que e a
    medida de qualidade da traducao feita pelo modelo."""
    with aplicacao() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            """SELECT c.codigo, c.nome, count(*) AS citacoes,
                      round(100.0 * count(*) FILTER (WHERE s.status_execucao = 'OK')
                            / count(*), 1) AS pct_sem_erro
               FROM referencia r
               JOIN consulta s ON s.id_consulta = r.id_consulta
               JOIN componente c ON c.codigo = r.codigo_componente
               GROUP BY c.codigo, c.nome
               ORDER BY citacoes DESC LIMIT %(limite)s""",
            {"limite": _limitar(limite, 1, config.TETO_LISTAGEM, 10)})
        return cursor.fetchall()


# Por que esta materia nao tem numero ---------------------------------------
def diagnostico_componente(codigo):
    """Os tres contadores de que dominio.motivo_sem_dados precisa, e mais o
    contorno da oferta.

    Uma consulta so, com subconsultas correlacionadas, em vez de tres idas ao
    banco: a tela chama isto junto com a taxa toda vez que abre uma materia, e
    tres viagens para responder "por que esta vazio" custariam mais do que a
    resposta vale.

    nao_classificadas conta matricula cuja situacao nao esta em nenhum dos
    grupos de R7. Nao e curiosidade: situacao nova na fonte nao entra em
    indicador nenhum ate o grupo decidir onde ela cabe, e enquanto isso ela
    some silenciosamente da conta. Exibir o numero e o que impede que o
    silencio passe por exatidao.
    """
    sql = """
        SELECT
          (SELECT count(*) FROM turma t
            WHERE t.codigo_componente = %(codigo)s) AS turmas,
          (SELECT count(DISTINCT (t.ano, t.periodo)) FROM turma t
            WHERE t.codigo_componente = %(codigo)s) AS periodos_com_turma,
          (SELECT min(t.ano * 10 + t.periodo) FROM turma t
            WHERE t.codigo_componente = %(codigo)s) AS primeiro,
          (SELECT max(t.ano * 10 + t.periodo) FROM turma t
            WHERE t.codigo_componente = %(codigo)s) AS ultimo,
          (SELECT count(*) FROM cursa x
            WHERE x.codigo_componente = %(codigo)s) AS matriculas,
          (SELECT count(*) FROM cursa x
            WHERE x.codigo_componente = %(codigo)s
              AND x.situacao = ANY(%(encerramento)s)) AS encerradas,
          (SELECT count(*) FROM cursa x
            WHERE x.codigo_componente = %(codigo)s
              AND NOT (x.situacao = ANY(%(classificadas)s))) AS nao_classificadas
    """
    return ler_um(sql, {"codigo": codigo,
                        "encerramento": ENCERRAMENTO,
                        "classificadas": CLASSIFICADAS})


def situacoes_do_componente(codigo):
    """Cada situacao publicada para a materia, com a contagem.

    E a prestacao de contas da taxa: quem desconfiar do numero ve de que
    situacoes ele saiu e quais ficaram de fora, sem precisar acreditar na
    palavra da tela.
    """
    sql = """
        SELECT x.situacao,
               count(*) AS quantas,
               x.situacao = ANY(%(aprovacao)s) AS conta_como_aprovacao,
               x.situacao = ANY(%(retencao)s) AS conta_como_retencao,
               NOT (x.situacao = ANY(%(classificadas)s)) AS fora_das_listas
        FROM cursa x
        WHERE x.codigo_componente = %(codigo)s
        GROUP BY x.situacao
        ORDER BY count(*) DESC
    """
    return ler(sql, {"codigo": codigo, "aprovacao": APROVACAO,
                     "retencao": RETENCAO, "classificadas": CLASSIFICADAS})


# Equivalencia --------------------------------------------------------------
def equivalentes(codigo):
    """Materias que a fonte declara intercambiaveis com esta.

    Vem com a retencao de cada uma, porque a pergunta do aluno nao e apenas
    por qual posso trocar, e sim se vale a pena trocar. Uma lista de codigos
    sem numero nenhum nao ajuda a decidir.
    """
    sql = f"""
        SELECT c.codigo, c.nome, c.unidade_responsavel, c.origem_escopo,
               agregado.retidos, agregado.encerradas,
               (SELECT max(t.ano * 10 + t.periodo) FROM turma t
                 WHERE t.codigo_componente = c.codigo) AS ultima_oferta
        FROM equivalencia e
        JOIN componente c ON c.codigo = e.codigo_equivalente
        LEFT JOIN LATERAL (
            SELECT count(*) FILTER (WHERE x.situacao = ANY(%(retencao)s)) AS retidos,
                   count(*) AS encerradas
            FROM cursa x
            WHERE x.codigo_componente = c.codigo
              AND x.situacao = ANY(%(encerramento)s)
              AND {R13_CURSA}
        ) AS agregado ON true
        WHERE e.codigo_componente = %(codigo)s
        ORDER BY c.origem_escopo, c.codigo
    """
    return ler(sql, {"codigo": codigo, "retencao": RETENCAO,
                     "encerramento": ENCERRAMENTO})


# Cobertura da janela -------------------------------------------------------
def periodos_carregados():
    """Periodos com turma na base, com o tamanho de cada um.

    A tela usa isto para mostrar a lacuna. O portal publica o recurso rotulado
    "Turmas de 2024.1" com o conteudo de 2024.2, entao 2024.1 nao carrega, e um
    grafico que pula de 2023.2 para 2024.2 sem dizer nada parece erro do
    sistema quando e defeito da fonte.
    """
    sql = """
        SELECT t.ano, t.periodo,
               count(*) AS turmas,
               (SELECT count(*) FROM cursa x
                 WHERE x.ano = t.ano AND x.periodo = t.periodo) AS matriculas
        FROM turma t
        GROUP BY t.ano, t.periodo
        ORDER BY t.ano, t.periodo
    """
    return ler(sql)
