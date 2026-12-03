"""
api/db.py
Dois reservatorios de conexao, um por papel do banco.

Reservatorio e necessario, nao e refinamento: abrir conexao por requisicao
custa mais que a propria consulta quando a consulta roda em 0,3 ms, que e o
caso de F02. A separacao por papel e o que sustenta a segunda cerca de
seguranca, e por isso sao dois reservatorios e nao um com troca de usuario.
"""

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import config

_leitura = ConnectionPool(
    config.DSN_LEITURA, min_size=1, max_size=8, open=False,
    kwargs={"row_factory": dict_row,
            "options": f"-c statement_timeout={config.TEMPO_LIMITE_LEITURA_MS}"},
    name="trilha_readonly")

_aplicacao = ConnectionPool(
    config.DSN_APLICACAO, min_size=1, max_size=4, open=False,
    kwargs={"row_factory": dict_row}, name="trilha_app")


def abrir():
    _leitura.open(wait=True, timeout=30)
    _aplicacao.open(wait=True, timeout=30)


def fechar():
    _leitura.close()
    _aplicacao.close()


def leitura():
    """Conexao do papel somente leitura, para dado publico e SQL de modelo."""
    return _leitura.connection()


def aplicacao():
    """Conexao do papel que escreve consulta e referencia."""
    return _aplicacao.connection()


def ler(sql, parametros=None):
    with leitura() as conexao, conexao.cursor() as cursor:
        cursor.execute(sql, parametros or {})
        return cursor.fetchall()


def ler_um(sql, parametros=None):
    linhas = ler(sql, parametros)
    return linhas[0] if linhas else None


def estado():
    """Usado por GET /saude. Diz se o banco responde por cada papel."""
    saida = {}
    for nome, reservatorio in (("leitura", _leitura), ("aplicacao", _aplicacao)):
        try:
            with reservatorio.connection() as conexao, conexao.cursor() as cursor:
                cursor.execute("SELECT 1 AS ok")
                cursor.fetchone()
            saida[nome] = "ok"
        except Exception as erro:
            saida[nome] = f"erro: {type(erro).__name__}"
    return saida
