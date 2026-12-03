#!/bin/bash
# Partida do contêiner unico: uvicorn atras, nginx na frente.
#
# Dois processos numa imagem e excecao, nao regra. A regra aqui e a mesma
# origem: o cookie de sessao e httponly e samesite=lax, e separar front e API
# em dois enderecos publicos o mataria. Num plano gratuito, onde cada servico
# e um endereco publico, a unica forma de manter a mesma origem e esta.
#
# Se qualquer um dos dois morrer, o contêiner inteiro cai. Sem isso, o uvicorn
# poderia morrer calado e o nginx seguiria servindo o front com toda chamada
# de API devolvendo 502, que e a pior falha possivel: parece no ar e nao esta.
set -euo pipefail

export PORT="${PORT:-8080}"

# Postgres gerenciado nao roda db/*.sql sozinho: o banco nasce vazio e quem
# aplica o esquema e quem implanta. Fazemos isso aqui, na partida, porque
# aplicar e inofensivo (a tabela migracao guarda o que ja rodou) e porque
# assim nao existe passo manual esquecido entre criar o banco e o ar.
# TRILHA_APLICAR_ESQUEMA=0 desliga, para quando o banco e cuidado a parte.
if [[ -n "${TRILHA_DSN_ADMIN:-}" && "${TRILHA_APLICAR_ESQUEMA:-1}" != "0" ]]; then
    echo "aplicando o esquema antes de subir" >&2
    python manutencao/aplicar_esquema.py "$TRILHA_DSN_ADMIN"
fi

# A API nao conecta com o usuario do provedor: conecta com os dois papeis. O
# provedor entrega uma connection string so, e os arquivos de infraestrutura
# nao juntam texto, entao as duas saem daqui.
for papel in RO:trilha_readonly:TRILHA_SENHA_READONLY              APP:trilha_app:TRILHA_SENHA_APP; do
    IFS=: read -r sufixo usuario variavel <<< "$papel"
    nome="TRILHA_DSN_${sufixo}"
    if [[ -z "${!nome:-}" && -n "${TRILHA_DSN_ADMIN:-}" ]]; then
        senha="${!variavel:-}"
        if [[ -z "$senha" ]]; then
            echo "ERRO: defina $variavel ou $nome" >&2
            exit 1
        fi
        export "$nome"="$(python manutencao/dsn_papel.py             "$TRILHA_DSN_ADMIN" "$usuario" "$senha")"
        echo "$nome montado a partir de TRILHA_DSN_ADMIN" >&2
    fi
done

mkdir -p /tmp/nginx/client /tmp/nginx/proxy /tmp/nginx/fastcgi \
         /tmp/nginx/uwsgi /tmp/nginx/scgi

# So PORT e substituida. Sem a lista, envsubst comeria as variaveis do proprio
# nginx, como $uri e $host, e o arquivo sairia quebrado.
envsubst '${PORT}' < /app/deploy/nginx.conf.template > /tmp/nginx.conf
nginx -t -c /tmp/nginx.conf

encerrar() {
    kill -TERM "${pid_api:-}" "${pid_web:-}" 2>/dev/null || true
    wait 2>/dev/null || true
}
trap encerrar TERM INT

uvicorn api.main:app --host 127.0.0.1 --port 8000 --workers 1 &
pid_api=$!

nginx -c /tmp/nginx.conf -g 'daemon off;' &
pid_web=$!

# Devolve o codigo do primeiro que sair, qualquer um dos dois.
wait -n "$pid_api" "$pid_web"
codigo=$?
echo "uma das pecas encerrou (codigo $codigo); derrubando o contêiner" >&2
encerrar
exit "$codigo"
