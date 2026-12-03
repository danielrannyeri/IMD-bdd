# Imagem da carga. Sobe, roda, morre: e tarefa agendada, nao servico perpetuo.
#
# O contexto de build e a raiz do projeto, porque dominio.py mora la: carga e
# API compartilham as mesmas regras de R6, R7, R13 e R14.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY etl/requirements.txt ./etl/requirements.txt
RUN pip install --no-cache-dir -r etl/requirements.txt

COPY dominio.py ./dominio.py
COPY etl ./etl

# A verificacao de certificado fica ligada. O pacote de CAs e montado em
# portal.py, somando certifi ao intermediario da RNP que vem em
# etl/certificados e que o portal nao envia. A loja da distribuicao nao serve
# aqui, porque nao traz a raiz GlobalSign Root R46. Ver etl/certificados/LEIAME.md.

RUN useradd --system --create-home trilha
USER trilha

# Sem argumento carrega a janela inteira de config.JANELA.
ENTRYPOINT ["python", "etl/carregar.py"]
