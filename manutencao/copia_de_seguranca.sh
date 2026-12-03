#!/bin/bash
# Copia de seguranca do que nao e reconstruivel.
#
# As oito tabelas de dados publicos sao descartaveis: basta rodar a carga de
# novo e elas voltam da fonte. O que nao volta e consulta e referencia, que
# guardam o uso da ferramenta, e e so disso que se faz copia. Elas sao
# pequenas, entao a copia e rapida e cabe em qualquer lugar.
#
#   ./manutencao/copia_de_seguranca.sh                 grava em ./copias
#   ./manutencao/copia_de_seguranca.sh /outro/caminho
#
# Fica em manutencao/ e nao em db/ porque db/ e montado inteiro em
# /docker-entrypoint-initdb.d, e o Postgres executa todo .sh de la na primeira
# subida. Este script chama docker compose, que nao existe dentro do conteiner:
# rodava na inicializacao, falhava com set -e e derrubava a criacao do banco.
#
# Restaurar e um comando so, e pode rodar quantas vezes quiser:
#
#   docker compose -f docker-compose.prod.yml exec -T db \
#       psql -U postgres -d trilha -v ON_ERROR_STOP=1 < copias/trilha-uso-....sql
#
# A copia sai com os dados apenas, sem CREATE TABLE. Com o esquema junto, a
# restauracao morreria na primeira instrucao, porque as tabelas ja existem.
set -euo pipefail

DESTINO="${1:-./copias}"
SERVICO="${TRILHA_SERVICO_DB:-db}"
COMPOSE="${TRILHA_COMPOSE:-docker-compose.prod.yml}"

mkdir -p "$DESTINO"
ARQUIVO="$DESTINO/trilha-uso-$(date +%Y-%m-%d-%H%M).sql"

{
    echo "-- Uso do Trilha: consulta e referencia, em $(date -u +%Y-%m-%dT%H:%M:%SZ)."
    echo "-- Restaura por inteiro, substituindo o que houver. Repetir nao duplica."
    echo "BEGIN;"
    # referencia aponta para consulta, entao as duas caem juntas.
    echo "TRUNCATE referencia, consulta RESTART IDENTITY CASCADE;"

    docker compose -f "$COMPOSE" exec -T "$SERVICO" \
        pg_dump --username postgres --dbname trilha \
                --data-only --column-inserts --no-owner \
                --table=consulta --table=referencia

    # A identidade precisa voltar de onde parou, senao a proxima pergunta
    # colide com um id que ja existe.
    #
    # O esquema vai qualificado porque o pg_dump deixa search_path vazio por
    # seguranca, e sem o prefixo a tabela nao e encontrada.
    echo "SELECT setval(pg_get_serial_sequence('public.consulta', 'id_consulta'),"
    echo "              COALESCE((SELECT max(id_consulta) FROM public.consulta), 1));"
    echo "COMMIT;"
} > "$ARQUIVO"

INSERCOES=$(grep -c '^INSERT INTO' "$ARQUIVO" || true)
echo "copia em $ARQUIVO ($INSERCOES linhas de dados)"

# Arquivo sem a marca de fechamento e sinal de que o pg_dump morreu no meio.
if ! grep -q '^COMMIT;' "$ARQUIVO"; then
    echo "AVISO: a copia saiu incompleta, confira o conteudo" >&2
    exit 1
fi
