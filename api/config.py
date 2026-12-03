"""
api/config.py
Configuracao do servico. Nenhum segredo nasce aqui: tudo vem de variavel de
ambiente, e o que nao vier tem padrao de desenvolvimento ou falta avisada.
"""

import os

PREFIXO = "/api/v1"

# Duas conexoes distintas, uma por papel. A de leitura executa o SQL gerado
# pelo modelo e tem SELECT em oito tabelas mais tempo limite de 5s; a de
# aplicacao grava consulta e referencia e nunca executa SQL de modelo.
DSN_LEITURA = os.environ.get(
    "TRILHA_DSN_RO",
    "host=localhost port=5432 dbname=trilha user=trilha_readonly password=readonly")
DSN_APLICACAO = os.environ.get(
    "TRILHA_DSN_APP",
    "host=localhost port=5432 dbname=trilha user=trilha_app password=app")

# CORS lista as origens do front, uma por uma. Curinga nao entra: a API guarda
# credencial de banco e chave de modelo, e qualquer pagina poderia chamar.
ORIGENS = [
    origem.strip()
    for origem in os.environ.get(
        "TRILHA_ORIGENS_CORS",
        "http://localhost:5173,http://localhost:8501").split(",")
    if origem.strip()
]

# Assina o identificador de sessao. Sem ele o servico sobe com segredo
# aleatorio, e toda sessao cai no reinicio, o que serve para desenvolver e
# nao para producao.
SEGREDO_SESSAO = os.environ.get("TRILHA_SEGREDO_SESSAO")
COOKIE_SESSAO = "trilha_sessao"
DIAS_SESSAO = 30

# Marca o cookie de sessao como "secure", e o navegador passa a so devolve-lo
# em HTTPS. Fica desligado por padrao porque desenvolvimento e http://localhost,
# onde o cookie marcado assim nunca voltaria. Ligue no ar, onde ha TLS.
COOKIE_SEGURO = os.environ.get("TRILHA_COOKIE_SEGURO", "0").strip().lower() in {
    "1", "true", "sim", "on", "yes"}

LLM_CHAVE = os.environ.get("TRILHA_LLM_API_KEY")
LLM_URL = os.environ.get("TRILHA_LLM_BASE_URL", "https://api.openai.com/v1")
LLM_MODELO = os.environ.get("TRILHA_LLM_MODEL", "gpt-4o-mini")
LLM_TEMPO_LIMITE = 60

# Tempo limite da conexao de leitura, em milissegundos. O mesmo valor esta em
# 03_roles.sql, no papel. Repetido aqui de proposito: provedor que nao da
# CREATEROLE impede o ALTER ROLE, e a regra nao pode depender disso. Vai na
# propria conexao, nao por SET, porque o reservatorio desfaz transacao ao
# devolver a conexao e um SET se perderia.
TEMPO_LIMITE_LEITURA_MS = 5000

# Teto de linhas de toda listagem, e tambem do resultado do SQL gerado.
TETO_LISTAGEM = 100
