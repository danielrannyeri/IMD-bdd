"""
etl/carregar.py
Carga dos dados publicos da UFRN para o banco do Trilha.

Janela inteira, que e o padrao:
    python etl\\carregar.py

Um periodo, para desenvolver sem esperar a janela toda:
    python etl\\carregar.py --periodos 2025.2

Nenhum dado e inventado em modo algum. Carregar menos periodos carrega menos
dados reais, nunca dados de exemplo.
"""

import argparse
import sys
import time
from pathlib import Path

# dominio.py fica na raiz do projeto porque carga e consulta compartilham R7.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import base
import periodo as carga_periodo
import portal
from config import JANELA
from db import conectar


def _interpretar(texto):
    """'2025.2' para (2025, 2)."""
    try:
        ano, numero = texto.strip().split(".")
        return int(ano), int(numero)
    except ValueError:
        raise SystemExit(f"periodo invalido: '{texto}'. Use o formato 2025.2.")


def _periodos(argumento):
    if not argumento:
        return list(JANELA)
    return [_interpretar(item) for item in argumento.split(",")]


def main():
    analisador = argparse.ArgumentParser(
        description="Carga dos dados publicos da UFRN para o Trilha.")
    analisador.add_argument(
        "--periodos",
        help="lista separada por virgula, ex.: 2024.2,2025.1. "
             "Sem isto carrega a janela inteira de config.JANELA.")
    analisador.add_argument(
        "--pular-base", action="store_true",
        help="nao recarregar curso, componente, pre_requisito e curriculo")
    analisador.add_argument(
        "--somente-base", action="store_true",
        help="carregar so curso, componente, pre_requisito e curriculo")
    analisador.add_argument(
        "--podar", action="store_true",
        help="apagar componente que nao abriu turma na janela. Desligado por "
             "padrao: a poda leva junto 54%% do curriculo e 71%% dos pares de "
             "pre-requisito, e apaga justamente o que F06 procura")
    argumentos = analisador.parse_args()

    periodos = [] if argumentos.somente_base else _periodos(argumentos.periodos)
    janela_inteira = periodos == list(JANELA)
    comeco = time.monotonic()

    with conectar() as conexao:
        if argumentos.pular_base:
            mapa_componente = base.ler_componentes()[2]
            with conexao.cursor() as cursor:
                cursor.execute("SELECT id_curso FROM curso")
                cursos = {linha[0] for linha in cursor.fetchall()}
        else:
            cursos = base.carregar_cursos(conexao)
            mapa_componente = base.carregar_componentes(conexao)
            base.carregar_curriculo(conexao, cursos, mapa_componente)

        for ano, numero in periodos:
            try:
                carga_periodo.carregar(
                    conexao, ano, numero, cursos, mapa_componente)
            except portal.FonteIndisponivel as erro:
                portal.aviso(f"{ano}.{numero}: {erro}")

        # A poda e opcional e desligada por padrao. Ela honra a participacao
        # total de COMPONENTE em ABRE declarada no ERD, mas o custo medido e
        # alto demais: leva 54% do curriculo e 71% dos pares de pre-requisito,
        # e esvazia F06, cujo objeto e exatamente o componente do curriculo sem
        # turma. Corrigir o ERD para participacao parcial custa menos.
        #
        # Quando ligada, so vale depois da janela inteira: com um periodo so ela
        # apagaria componente que abre turma num periodo ainda nao carregado.
        if argumentos.podar:
            if janela_inteira:
                base.podar_componentes_sem_turma(conexao)
            else:
                print("poda nao executada: so vale depois da janela inteira")

        with conexao.cursor() as cursor:
            cursor.execute("ANALYZE")
        conexao.commit()

    print(f"carga concluida em {time.monotonic() - comeco:.0f}s")


if __name__ == "__main__":
    try:
        main()
    except portal.CabecalhoInesperado as erro:
        sys.exit(f"\nA fonte mudou de formato e nada foi gravado.\n{erro}")
    except portal.FonteIndisponivel as erro:
        sys.exit(f"\n{erro}")
