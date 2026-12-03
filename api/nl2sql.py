"""
api/nl2sql.py
Pipeline da pergunta em portugues (F10) e da avaliacao (F11).

Seis passos, nesta ordem, sem atalho:
  1. monta o pedido com o esquema e as regras de dominio, nunca com dado;
  2. pede o SQL ao modelo;
  3. grava consulta e referencia ANTES de executar;
  4. valida de forma estrita;
  5. executa no papel somente leitura, com tempo limite de 5s;
  6. atualiza o desfecho.

A premissa e que o SQL gerado por um modelo nao e confiavel, e que nenhuma
cerca sozinha basta. O validador deste modulo e a primeira cerca, a mais rapida
e a mais fragil. A segunda e o papel do banco, que tem SELECT em oito tabelas e
escrita em nenhuma. A terceira e o tempo limite.
"""

import re

import psycopg
import requests

import dominio

from . import config
from .db import aplicacao, leitura

# Tabelas que o SQL gerado pode tocar. A mesma lista existe como permissao do
# papel trilha_readonly no banco. Esta checagem so para mais cedo e com
# mensagem melhor; quem de fato impede e o banco.
LISTA_BRANCA = frozenset({
    "curso", "componente", "turma", "turma_horario",
    "discente", "curriculo", "pre_requisito", "equivalencia", "cursa",
})


def _texto_situacoes(conjunto):
    return ", ".join(f"'{situacao}'" for situacao in dominio.lista(conjunto))


def _regra_periodo():
    if dominio.PERIODO_EM_ANDAMENTO is None:
        return ("- Todos os periodos carregados estao encerrados e entram no "
                "calculo de desempenho.")
    ano, numero = dominio.PERIODO_EM_ANDAMENTO
    return (f"- Para desempenho, ignore o periodo {ano}.{numero}, que ainda "
            f"esta em andamento.")


# Enviado ao modelo: nomes de tabela, nomes de coluna e regras de dominio.
# Nenhum registro da base entra nesta mensagem, em nenhuma hipotese. As regras
# sao geradas de dominio.py para nao divergirem das consultas das telas.
ESQUEMA = f"""
Voce traduz uma pergunta em portugues para UMA consulta SQL PostgreSQL de leitura.
Responda APENAS com o SQL, sem explicacao e sem ponto e virgula.
Use somente estas tabelas e colunas:

curso(id_curso, nome, unidade, grau_academico, turno)
componente(codigo, nome, carga_horaria, tipo, unidade_responsavel, origem_escopo)
turma(codigo_componente, codigo_turma, ano, periodo, capacidade, situacao)
turma_horario(codigo_componente, codigo_turma, ano, periodo, horario)
discente(id_discente, id_curso, ano_ingresso, forma_ingresso, status)
curriculo(id_curso, codigo_componente, semestre_sugerido, obrigatoriedade)
pre_requisito(codigo_componente, codigo_pre_requisito)
equivalencia(codigo_componente, codigo_equivalente)
cursa(id_discente, codigo_componente, codigo_turma, ano, periodo, media_final, numero_faltas, situacao)

Regras de dominio:
- Aprovacao so conta situacoes de encerramento.
  Aprovado: {_texto_situacoes(dominio.APROVACAO)}.
  Retencao: {_texto_situacoes(dominio.RETENCAO)}.
- O denominador da taxa e a soma dos dois grupos. Como TRANCADO entra na
  retencao, chame o complemento da aprovacao de retencao, nunca de reprovacao.
- Situacoes fora dos dois grupos nao entram em indicador de desempenho:
  {_texto_situacoes(dominio.NAO_EFETIVADA)}.
- Para ocupacao de vaga, que e presente e nao desempenho, conta quem ocupa
  vaga: {_texto_situacoes(dominio.OCUPA_VAGA)}.
{_regra_periodo()}
- Abaixo de {dominio.MINIMO_AMOSTRA} matriculas encerradas a amostra e
  insuficiente para apresentar porcentagem.
- Uma turma e identificada por codigo_componente, codigo_turma, ano e periodo.
- A base cobre a Escola de Ciencias e Tecnologia e o Instituto Metropole
  Digital, nao a UFRN inteira. componente.origem_escopo diz por que a materia
  esta aqui: 'NUCLEO' e materia dessas duas unidades, 'EQUIVALENTE' e de outra
  unidade e serve de troca para uma do nucleo, 'PRE_REQUISITO' e de outra
  unidade e e exigida por uma do nucleo. Quando a pergunta nao disser o
  contrario, restrinja a origem_escopo = 'NUCLEO'.
- equivalencia esta gravada nos dois sentidos, entao basta filtrar por
  codigo_componente; nao faca UNION com o sentido inverso.
- A tabela curso cobre a UFRN inteira, porque quem cursa uma materia do IMD
  vem de muitos cursos. Nao suponha que todo curso seja da ECT ou do IMD.
- Sempre SELECT; nunca escreva nos dados.
"""


def tem_chave():
    return bool(config.LLM_CHAVE)


def gerar_sql(pergunta):
    """Passo 2. Devolve None quando nao ha chave configurada."""
    if not config.LLM_CHAVE:
        return None
    resposta = requests.post(
        f"{config.LLM_URL}/chat/completions",
        headers={"Authorization": f"Bearer {config.LLM_CHAVE}"},
        json={
            "model": config.LLM_MODELO,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": ESQUEMA},
                {"role": "user", "content": pergunta},
            ],
        },
        timeout=config.LLM_TEMPO_LIMITE,
    )
    resposta.raise_for_status()
    return _limpar(resposta.json()["choices"][0]["message"]["content"])


def _limpar(texto):
    """Remove cerca de codigo que o modelo porventura inclua."""
    limpo = texto.strip()
    if limpo.startswith("```"):
        limpo = limpo.strip("`")
        if limpo.lower().startswith("sql"):
            limpo = limpo[3:]
    return limpo.strip()


# Passo 4, validacao estrita ------------------------------------------------
_ESCRITA = re.compile(
    r"\b(insert|update|delete|drop|alter|create|grant|revoke|truncate|copy)\b",
    re.IGNORECASE)
_TABELAS = re.compile(r"\b(?:from|join)\s+([a-zA-Z_]\w*)", re.IGNORECASE)
_CTES = re.compile(r"\b(\w+)\s+as\s*\(", re.IGNORECASE)


def validar(sql):
    """Devolve (aceito, motivo)."""
    limpo = sql.strip().rstrip(";").strip()
    if not limpo:
        return False, "SQL vazio."
    if ";" in limpo:
        return False, "Mais de um comando nao e permitido."
    inicio = limpo.lower()
    if not (inicio.startswith("select") or inicio.startswith("with")):
        return False, "So SELECT ou WITH e permitido."
    if _ESCRITA.search(limpo):
        return False, "Comando de escrita ou DDL detectado."

    ctes = {nome.lower() for nome in _CTES.findall(limpo)}
    fora = {nome.lower() for nome in _TABELAS.findall(limpo)} - LISTA_BRANCA - ctes
    if fora:
        return False, f"Tabela fora da lista branca: {', '.join(sorted(fora))}."
    return True, ""


def _com_teto(sql):
    """Envelopa para forcar o teto de linhas mesmo quando o SQL traz LIMIT."""
    limpo = sql.strip().rstrip(";").strip()
    return f"SELECT * FROM (\n{limpo}\n) AS _sub LIMIT {config.TETO_LISTAGEM}"


# Passos 3 e 6, registro e desfecho ----------------------------------------
def _codigos_citados(texto):
    """Codigos de componente citados que existem de fato na base."""
    achados = set(dominio.CODIGO_COMPONENTE.findall(texto.upper()))
    if not achados:
        return []
    with leitura() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            "SELECT codigo FROM componente WHERE codigo = ANY(%s)",
            (sorted(achados),))
        return [linha["codigo"] for linha in cursor.fetchall()]


def _registrar(pergunta, sql, autor):
    """Grava antes de executar.

    A ordem importa. Se o registro dependesse do sucesso, justamente os casos
    que interessa medir, SQL invalido e tempo esgotado, nunca chegariam ao
    banco. As duas insercoes vao na mesma transacao: consulta registrada sem os
    componentes que cita faria F09 contar menos citacoes do que houve, e o erro
    seria silencioso.
    """
    codigos = _codigos_citados(f"{pergunta} {sql}")
    with aplicacao() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            """INSERT INTO consulta (pergunta, sql_gerado, autor, status_execucao)
               VALUES (%s, %s, %s, 'EM_EXECUCAO') RETURNING id_consulta""",
            (pergunta, sql, autor))
        id_consulta = cursor.fetchone()["id_consulta"]
        if codigos:
            cursor.executemany(
                """INSERT INTO referencia (id_consulta, codigo_componente)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                [(id_consulta, codigo) for codigo in codigos])
    return id_consulta, codigos


def _desfecho(id_consulta, status):
    with aplicacao() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            "UPDATE consulta SET status_execucao = %s WHERE id_consulta = %s",
            (status, id_consulta))


def responder(pergunta, autor, sql=None):
    """F10 completa. sql informado salta o passo 2 e serve ao modo manual."""
    if sql is None:
        sql = gerar_sql(pergunta)
    if not sql:
        return {
            "status": "SEM_SQL",
            "erro": "Modelo de linguagem nao configurado. Informe o SQL para "
                    "usar o modo manual.",
        }

    id_consulta, codigos = _registrar(pergunta, sql, autor)
    base = {"id_consulta": id_consulta, "sql_gerado": sql,
            "componentes_citados": codigos}

    aceito, motivo = validar(sql)
    if not aceito:
        _desfecho(id_consulta, "ERRO_VALIDACAO")
        return {**base, "status": "ERRO_VALIDACAO", "erro": motivo}

    try:
        with leitura() as conexao, conexao.cursor() as cursor:
            cursor.execute(_com_teto(sql))
            linhas = cursor.fetchall()
            colunas = [descricao.name for descricao in cursor.description or []]
    except psycopg.errors.QueryCanceled:
        _desfecho(id_consulta, "TEMPO_ESGOTADO")
        return {**base, "status": "TEMPO_ESGOTADO",
                "erro": "A consulta passou de 5 segundos e foi cancelada."}
    except psycopg.Error as erro:
        _desfecho(id_consulta, "ERRO_SQL")
        return {**base, "status": "ERRO_SQL", "erro": str(erro).strip()}

    _desfecho(id_consulta, "OK")
    return {
        **base,
        "status": "OK",
        "colunas": colunas,
        "linhas": [[linha[coluna] for coluna in colunas] for linha in linhas],
    }


def avaliar(id_consulta, autor, avaliacao):
    """F11. A conferencia do autor acontece dentro do proprio UPDATE.

    Nao e leitura seguida de escrita: duas abas do mesmo usuario passariam as
    duas pela conferencia e a segunda sobrescreveria a primeira sem aviso.
    """
    with aplicacao() as conexao, conexao.cursor() as cursor:
        cursor.execute(
            """UPDATE consulta SET avaliacao = %s
               WHERE id_consulta = %s AND autor = %s""",
            (avaliacao, id_consulta, autor))
        return cursor.rowcount > 0
