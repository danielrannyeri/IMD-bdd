# Imagem unica de implantacao: front estatico servido por nginx, que entrega
# /api ao uvicorn em 127.0.0.1 dentro do mesmo contêiner.
#
# As imagens de api/, web/ e etl/ continuam valendo e sao o que o
# docker-compose.prod.yml usa. Esta existe para plataforma de plano gratuito,
# onde cada servico publicado e um endereco proprio e manter front e API em
# dois servicos quebraria a mesma origem de que o cookie de sessao depende.
#
# O contexto de build e a raiz do projeto, porque dominio.py mora la.

FROM node:22-alpine AS construcao

WORKDIR /front
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./

# Vazio faz o front chamar a mesma origem, que e exatamente o caso aqui.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build


FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# nginx para servir e fazer proxy; gettext-base traz o envsubst que substitui
# a porta no template.
RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx gettext-base \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

COPY dominio.py ./dominio.py
COPY api ./api
# Os scripts do esquema e quem os aplica entram na imagem: em Postgres
# gerenciado nao existe entrypoint que rode db/*.sql, e quem aplica e a
# partida deste contêiner.
COPY db ./db
COPY manutencao/aplicar_esquema.py ./manutencao/aplicar_esquema.py
COPY manutencao/dsn_papel.py ./manutencao/dsn_papel.py
COPY deploy/nginx.conf.template ./deploy/nginx.conf.template
COPY deploy/entrada.sh ./deploy/entrada.sh
COPY --from=construcao /front/dist ./web

RUN chmod +x ./deploy/entrada.sh \
    && useradd --system --create-home trilha \
    && chown -R trilha:trilha /app /var/lib/nginx /var/log/nginx

# Nao roda como root. A porta vem da plataforma e fica acima de 1024, entao
# nginx sem privilegio consegue escutar.
USER trilha

ENV PORT=8080
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT','8080')}/api/v1/saude\", timeout=4).status == 200 else 1)"

CMD ["./deploy/entrada.sh"]
