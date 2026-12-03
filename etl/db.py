"""
etl/db.py
Conexao e escrita em massa.

Toda insercao passa por COPY. Com a janela de dezesseis periodos a tabela cursa
passa de tres milhoes de linhas, e nesse volume COPY contra executemany e
diferenca de ordem de magnitude, nao de ajuste fino.
"""

import psycopg

from config import DSN


def conectar():
    return psycopg.connect(DSN)


def _lista(colunas):
    return ", ".join(colunas)


def copiar(cursor, tabela, colunas, linhas):
    """COPY direto na tabela.

    Serve onde a faixa de dados ja foi apagada na mesma transacao, de modo que
    nao existe conflito de chave possivel. As linhas precisam vir sem repetir
    chave: deduplicar e responsabilidade de quem monta.
    """
    gravadas = 0
    comando = f"COPY {tabela} ({_lista(colunas)}) FROM STDIN"
    with cursor.copy(comando) as copia:
        for linha in linhas:
            copia.write_row(linha)
            gravadas += 1
    return gravadas


def mesclar(cursor, tabela, colunas, chave, linhas, atualizar=None):
    """COPY para tabela temporaria seguido de INSERT ON CONFLICT.

    Caminho das tabelas base, que sao regravadas inteiras a cada carga e podem
    receber a mesma chave duas vezes no mesmo arquivo. O DISTINCT ON resolve a
    repeticao antes do INSERT, porque ON CONFLICT nao atualiza duas vezes a
    mesma linha na mesma instrucao.

    atualizar lista as colunas sobrescritas quando a chave ja existe. Vazio
    deixa a linha como esta.
    """
    temporaria = f"_carga_{tabela}"
    cursor.execute(
        f"CREATE TEMP TABLE {temporaria} (LIKE {tabela} INCLUDING DEFAULTS) "
        f"ON COMMIT DROP"
    )
    lidas = copiar(cursor, temporaria, colunas, linhas)

    if atualizar:
        atribuicoes = ", ".join(f"{c} = EXCLUDED.{c}" for c in atualizar)
        conflito = f"DO UPDATE SET {atribuicoes}"
    else:
        conflito = "DO NOTHING"

    cursor.execute(
        f"INSERT INTO {tabela} ({_lista(colunas)}) "
        f"SELECT DISTINCT ON ({_lista(chave)}) {_lista(colunas)} "
        f"FROM {temporaria} ORDER BY {_lista(chave)} "
        f"ON CONFLICT ({_lista(chave)}) {conflito}"
    )
    gravadas = cursor.rowcount
    cursor.execute(f"DROP TABLE {temporaria}")
    return lidas, gravadas


def travar_periodo(cursor, conjunto, ano, periodo):
    """Trava a carga do par conjunto-periodo contra execucao concorrente.

    A secao 4.8 pede isso porque duas execucoes sobre o mesmo periodo, uma pelo
    agendamento e outra a mao, apagam e inserem as duas e duplicariam o
    resultado. A trava e por transacao e cai sozinha no commit ou no rollback.
    """
    cursor.execute(
        "SELECT pg_advisory_xact_lock(hashtext(%s))",
        (f"{conjunto}:{ano}.{periodo}",),
    )


def registrar_carga(cursor, conjunto, ano, periodo, lidas, consolidadas, rejeitadas):
    cursor.execute(
        """
        INSERT INTO carga (conjunto, ano, periodo, status, data_download,
                           linhas_lidas, linhas_consolidadas, linhas_rejeitadas)
        VALUES (%s, %s, %s, 'OK', now(), %s, %s, %s)
        ON CONFLICT (conjunto, ano, periodo) DO UPDATE SET
            status = 'OK',
            data_download = now(),
            linhas_lidas = EXCLUDED.linhas_lidas,
            linhas_consolidadas = EXCLUDED.linhas_consolidadas,
            linhas_rejeitadas = EXCLUDED.linhas_rejeitadas
        """,
        (conjunto, ano, periodo, lidas, consolidadas, rejeitadas),
    )
