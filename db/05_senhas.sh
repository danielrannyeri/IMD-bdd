#!/bin/bash
# Troca as senhas dos papeis pelas do ambiente, quando elas existirem.
#
# As senhas de 03_roles.sql servem para desenvolvimento local, onde o banco so
# escuta em localhost. Em producao elas nao podem valer: este script roda na
# primeira subida, depois dos scripts numerados, e substitui o que vier por
# variavel de ambiente. Sem as variaveis, nada muda e o local continua simples.
set -euo pipefail

trocar() {
    local papel="$1" senha="$2"
    if [ -n "$senha" ]; then
        psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
             -c "ALTER ROLE $papel PASSWORD '$senha'"
        echo "senha de $papel definida pelo ambiente"
    else
        echo "AVISO: $papel segue com a senha de desenvolvimento" >&2
    fi
}

trocar trilha_readonly "${TRILHA_SENHA_READONLY:-}"
trocar trilha_app "${TRILHA_SENHA_APP:-}"
