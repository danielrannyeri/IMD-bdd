"""
manutencao/aplicar_esquema.py
Aplica os scripts de db/ contra um Postgres que nao e nosso.

Em contêiner, o entrypoint do Postgres roda db/*.sql sozinho, em ordem e uma
vez so, com o volume vazio. Postgres gerenciado nao faz isso: o banco ja nasce
criado e vazio, e quem aplica o esquema e quem implanta. Este script e esse
passo.

    python manutencao/aplicar_esquema.py "postgresql://usuario:senha@host/banco"

Sem argumento usa TRILHA_DSN_ADMIN. As senhas dos dois papeis saem de
TRILHA_SENHA_READONLY e TRILHA_SENHA_APP, como no 05_senhas.sh, e sem elas os
papeis ficam com a senha de desenvolvimento e o script avisa.

Reaplicar e inofensivo: cada arquivo aplicado fica registrado na tabela
migracao e nao roda de novo. E isso que torna a recriacao do banco um comando
so, o que importa em provedor cujo banco gratuito expira.
"""

import os
import pathlib
import sys

import psycopg

RAIZ = pathlib.Path(__file__).resolve().parent.parent
PASTA_DB = RAIZ / "db"

CRIAR_CONTROLE = """
CREATE TABLE IF NOT EXISTS migracao (
    arquivo     TEXT PRIMARY KEY,
    aplicado_em TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def scripts():
    """Os .sql de db/, na ordem do nome, que e a ordem de aplicacao.

    Os .sh ficam de fora: o unico que existe, 05_senhas.sh, serve ao entrypoint
    do contêiner, e aqui o mesmo trabalho e feito por _trocar_senhas.
    """
    return sorted(PASTA_DB.glob("*.sql"))


def _conferir_privilegios(conexao):
    """Diz de antemao o que vai faltar, em vez de deixar o erro no meio.

    Postgres gerenciado nao da superusuario. Duas coisas que fazemos precisam
    de permissao que o provedor pode nao dar: criar os dois papeis (03_roles)
    e criar as extensoes pg_trgm e unaccent (01_esquema). As extensoes sao
    "trusted" desde o Postgres 13, ou seja, o dono do banco as cria sem ser
    superusuario; criar papel depende de CREATEROLE, que varia por provedor.
    Quando falta, o caminho e criar os papeis no painel do provedor e rodar
    este script de novo.
    """
    with conexao.cursor() as cursor:
        cursor.execute("""
            SELECT current_user, rolcreaterole, rolsuper
              FROM pg_roles WHERE rolname = current_user
        """)
        usuario, cria_papel, super_usuario = cursor.fetchone()
    print(f"conectado como {usuario}: "
          f"{'superusuario' if super_usuario else 'usuario comum'}, "
          f"{'pode' if cria_papel else 'NAO pode'} criar papel")
    if not (cria_papel or super_usuario):
        faltando = []
        with conexao.cursor() as cursor:
            for papel in ("trilha_readonly", "trilha_app"):
                cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s",
                               (papel,))
                if cursor.fetchone() is None:
                    faltando.append(papel)
        if faltando:
            raise SystemExit(
                "Este usuario nao pode criar papel, e faltam: "
                + ", ".join(faltando) + "." + "\n"
                "Crie-os no painel do provedor (ou com um usuario que "
                "tenha CREATEROLE) e rode este script de novo. Ele so "
                "precisa que os papeis existam; os GRANT e o tempo "
                "limite ficam por conta dele.")
        print("  os dois papeis ja existem, segue em frente")


def _trocar_senhas(conexao):
    """Senha dos papeis vinda do ambiente, como faz 05_senhas.sh.

    As senhas de 03_roles.sql servem para desenvolvimento local, onde o banco
    so escuta em localhost. Num banco acessivel pela internet elas nao podem
    valer, e o script avisa alto quando a variavel falta.
    """
    for papel, variavel in (("trilha_readonly", "TRILHA_SENHA_READONLY"),
                            ("trilha_app", "TRILHA_SENHA_APP")):
        senha = os.environ.get(variavel)
        if not senha:
            print(f"AVISO: {papel} segue com a senha de desenvolvimento. "
                  f"Defina {variavel}.", file=sys.stderr)
            continue
        try:
            with conexao.cursor() as cursor:
                # A senha nao pode ir por parametro: ALTER ROLE nao aceita
                # bind. Vem do ambiente de quem implanta, nunca de entrada de
                # usuario, e as aspas sao escapadas pelo proprio driver.
                cursor.execute(
                    psycopg.sql.SQL("ALTER ROLE {} PASSWORD {}").format(
                        psycopg.sql.Identifier(papel),
                        psycopg.sql.Literal(senha)))
            conexao.commit()
        except psycopg.errors.InsufficientPrivilege:
            conexao.rollback()
            print(f"AVISO: sem permissao para trocar a senha de {papel}. "
                  f"Defina a senha no painel do provedor e use a mesma em "
                  f"TRILHA_DSN_RO / TRILHA_DSN_APP.", file=sys.stderr)
            continue
        print(f"senha de {papel} definida pelo ambiente")


def aplicar(dsn):
    arquivos = scripts()
    if not arquivos:
        raise SystemExit(f"nenhum .sql em {PASTA_DB}")

    with psycopg.connect(dsn) as conexao:
        _conferir_privilegios(conexao)

        with conexao.cursor() as cursor:
            cursor.execute(CRIAR_CONTROLE)
        conexao.commit()

        with conexao.cursor() as cursor:
            cursor.execute("SELECT arquivo FROM migracao")
            aplicados = {linha[0] for linha in cursor.fetchall()}

        novos = 0
        for caminho in arquivos:
            if caminho.name in aplicados:
                print(f"  {caminho.name}: ja aplicado")
                continue
            sql = caminho.read_text(encoding="utf-8")
            # Um arquivo, uma transacao: se o script falhar no meio, nada dele
            # fica, e o nome nao entra em migracao. Corrigir e rodar de novo.
            try:
                with conexao.cursor() as cursor:
                    cursor.execute(sql)
                    cursor.execute(
                        "INSERT INTO migracao (arquivo) VALUES (%s)",
                        (caminho.name,))
                conexao.commit()
            except Exception as erro:
                conexao.rollback()
                raise SystemExit(
                    f"\n{caminho.name} falhou e nada dele foi aplicado.\n"
                    f"{type(erro).__name__}: {erro}")
            print(f"  {caminho.name}: aplicado")
            novos += 1

        _trocar_senhas(conexao)

    print(f"esquema em dia: {novos} script(s) novo(s), "
          f"{len(arquivos) - novos} ja estavam aplicados")


def main():
    dsn = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("TRILHA_DSN_ADMIN")
    if not dsn:
        raise SystemExit(
            "informe a connection string de administrador, por argumento ou "
            "em TRILHA_DSN_ADMIN.\n"
            "  python manutencao/aplicar_esquema.py "
            "\"postgresql://usuario:senha@host/banco\"")
    aplicar(dsn)


if __name__ == "__main__":
    main()
