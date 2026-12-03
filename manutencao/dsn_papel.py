"""
manutencao/dsn_papel.py
Monta a connection string de um papel a partir da de administrador.

Existe por um limite do render.yaml e de arquivos parecidos: eles injetam a
connection string que o provedor gera, mas nao sabem juntar pedaco de texto.
A nossa API nao usa o usuario do provedor, usa trilha_readonly e trilha_app,
e precisa da mesma maquina, porta, banco e sslmode com outro usuario e outra
senha. E isso que este script faz, na partida do contêiner.

    python manutencao/dsn_papel.py "<dsn admin>" trilha_readonly "<senha>"
"""

import sys

from psycopg.conninfo import conninfo_to_dict, make_conninfo


def montar(dsn_admin, usuario, senha):
    partes = conninfo_to_dict(dsn_admin)
    # O que e do administrador sai; o resto (host, port, dbname, sslmode) fica,
    # porque descreve o servidor e nao quem conecta.
    partes.pop("passfile", None)
    partes.pop("options", None)
    partes["user"] = usuario
    partes["password"] = senha
    return make_conninfo(**partes)


def main():
    if len(sys.argv) != 4:
        raise SystemExit(
            'uso: python manutencao/dsn_papel.py "<dsn admin>" <papel> <senha>')
    print(montar(sys.argv[1], sys.argv[2], sys.argv[3]))


if __name__ == "__main__":
    main()
