# Imagem da API. O contexto de build e a raiz do projeto, porque dominio.py
# mora la: carga e API compartilham as mesmas regras de R7, R13 e R14.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY api/requirements.txt ./api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt

COPY dominio.py ./dominio.py
COPY api ./api

# Nao roda como root. O servico nao escreve em disco: tudo que ele guarda vai
# para o banco.
RUN useradd --system --create-home trilha
USER trilha

EXPOSE 8000

# O endpoint de saude responde pelo estado da API e dos dois papeis do banco.
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/saude', timeout=4).status == 200 else 1)"

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
