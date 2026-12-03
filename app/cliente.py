"""
app/cliente.py
Cliente HTTP da API do Trilha.

A tela nao fala com o banco. Ela fala com a API, igual ao front React que vem
depois, e assim o contrato e exercitado de verdade em vez de ficar so no
OpenAPI. Nenhuma credencial de banco e nenhuma chave de modelo passam por aqui.
"""

import os

import requests
import streamlit as st

BASE = os.environ.get("TRILHA_API", "http://localhost:8000/api/v1")
TEMPO_LIMITE = 70


class ApiIndisponivel(RuntimeError):
    pass


class ErroDaApi(RuntimeError):
    def __init__(self, mensagem, status):
        super().__init__(mensagem)
        self.status = status


@st.cache_resource
def _sessao():
    """Uma sessao por processo, para o cookie de autor sobreviver aos reruns.

    O Streamlit reexecuta o script a cada interacao. Sem isto, cada clique
    chegaria na API como uma sessao nova e o historico de F08 nunca acumularia.
    """
    return requests.Session()


def _chamar(metodo, caminho, **kwargs):
    try:
        resposta = _sessao().request(
            metodo, f"{BASE}{caminho}", timeout=TEMPO_LIMITE, **kwargs)
    except requests.ConnectionError:
        raise ApiIndisponivel(
            f"A API nao respondeu em {BASE}. Suba com: "
            f"uvicorn api.main:app --port 8000")

    if resposta.status_code >= 400:
        try:
            mensagem = resposta.json().get("erro", resposta.text)
        except ValueError:
            mensagem = resposta.text
        raise ErroDaApi(mensagem, resposta.status_code)
    return resposta.json()


def obter(caminho, **parametros):
    limpos = {c: v for c, v in parametros.items() if v is not None}
    return _chamar("GET", caminho, params=limpos)


def enviar(caminho, corpo):
    return _chamar("POST", caminho, json=corpo)


def alterar(caminho, corpo):
    return _chamar("PATCH", caminho, json=corpo)
