# Front estatico. O build do Vite sai num estagio e so os arquivos prontos vao
# para a imagem final: nada de node_modules em producao.
FROM node:22-alpine AS construcao

WORKDIR /app

COPY web/package.json web/package-lock.json ./
RUN npm ci

COPY web/ ./

# Vazio faz o front chamar a mesma origem, que e o caso quando o nginx deste
# contêiner serve /api por proxy. Para front em CDN com a API noutra origem,
# passe a URL no build e configure TRILHA_ORIGENS_CORS na API.
ARG VITE_API_URL=""
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:1.27-alpine

COPY web/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=construcao /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
