"""
etl/portal.py
Acesso ao Portal de Dados Abertos da UFRN (CKAN).

Descobre os recursos CSV de cada conjunto e le os arquivos em fluxo. Ler em
fluxo e necessario, nao e refinamento: o CSV de matriculas de um periodo passa
de 64 MB e 671 mil linhas, e carregar dezesseis deles na memoria de uma vez
nao cabe.
"""

import atexit
import contextlib
import csv
import glob
import os
import sys
import tempfile

import certifi
import requests

from config import CKAN, CONJUNTOS, TEMPO_LIMITE_API, TEMPO_LIMITE_DOWNLOAD


def _pacote_de_certificados():
    """Monta o pacote de CAs usado para verificar dados.ufrn.br.

    O portal serve a cadeia incompleta: manda so a folha, sem o intermediario
    da RNP que liga *.ufrn.br a uma raiz confiavel. O Windows busca sozinho o
    que falta, o Linux nao, e por isso a carga passava aqui e falhava em
    contêiner.

    A correcao e apontar o pacote correto, nunca desligar a verificacao. O
    pacote e certifi, que tem a raiz GlobalSign Root R46, mais o intermediario
    guardado em etl/certificados. Nao serve usar a loja da distribuicao: a do
    Debian nao traz a R46.
    """
    pasta = os.path.join(os.path.dirname(os.path.abspath(__file__)), "certificados")
    extras = sorted(glob.glob(os.path.join(pasta, "*.crt")))
    if not extras:
        return certifi.where()

    combinado = tempfile.NamedTemporaryFile(
        "w", suffix=".pem", delete=False, encoding="ascii")
    with open(certifi.where(), "r", encoding="ascii") as base:
        combinado.write(base.read())
    for caminho in extras:
        with open(caminho, "r", encoding="ascii") as extra:
            combinado.write("\n")
            combinado.write(extra.read())
    combinado.close()
    atexit.register(lambda: os.path.exists(combinado.name)
                    and os.unlink(combinado.name))
    return combinado.name


CERTIFICADOS = os.environ.get("TRILHA_CA_BUNDLE") or _pacote_de_certificados()

# ementa, bibliografia e conteudo sao campos longos em componentes-curriculares
# e passam do limite padrao do modulo csv.
csv.field_size_limit(10 * 1024 * 1024)


def recursos(conjunto, periodo=None):
    """URLs dos recursos CSV do conjunto, na ordem em que o portal publica.

    periodo, quando informado no formato '2025.2', restringe aos recursos cujo
    nome ou URL carregam o rotulo do periodo.
    """
    slug, filtro_nome = CONJUNTOS[conjunto]
    resposta = requests.get(
        f"{CKAN}/api/3/action/package_show",
        params={"id": slug},
        timeout=TEMPO_LIMITE_API,
        verify=CERTIFICADOS,
    )
    resposta.raise_for_status()
    corpo = resposta.json()
    if not corpo.get("success"):
        raise FonteIndisponivel(f"conjunto '{slug}' nao encontrado no portal")

    urls = []
    for recurso in corpo["result"]["resources"]:
        if (recurso.get("format") or "").upper() != "CSV":
            continue
        nome = recurso.get("name") or ""
        alvo = f"{nome} {recurso.get('url') or ''}"
        if filtro_nome and filtro_nome not in nome:
            continue
        if periodo and periodo not in alvo:
            continue
        urls.append(recurso["url"])
    return urls


class FonteIndisponivel(RuntimeError):
    """O portal nao entregou o que a carga precisa para prosseguir."""


class CabecalhoInesperado(RuntimeError):
    """O CSV mudou de formato. Para a carga antes de gravar qualquer linha."""


def _baixar(url):
    """Grava a resposta num arquivo temporario e devolve o caminho."""
    with requests.get(url, timeout=TEMPO_LIMITE_DOWNLOAD, stream=True,
                      verify=CERTIFICADOS) as resposta:
        resposta.raise_for_status()
        destino = tempfile.NamedTemporaryFile(suffix=".csv", delete=False)
        try:
            for bloco in resposta.iter_content(1 << 20):
                destino.write(bloco)
        finally:
            destino.close()
    return destino.name


def _codificacao(caminho):
    """utf-8 com marca de ordem de byte, caindo para latin-1."""
    with open(caminho, "rb") as arquivo:
        amostra = arquivo.read(1 << 20)
    try:
        amostra.decode("utf-8-sig")
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "latin-1"


@contextlib.contextmanager
def abrir(url, conjunto, exigidas):
    """Abre um CSV do portal e entrega (indice, linhas).

    indice mapeia nome de coluna para posicao, para que o chamador leia por
    indice em vez de montar um dicionario por linha.
    linhas gera (numero_da_linha, lista_de_campos), numerando a partir de 2
    para que o numero corresponda ao do arquivo, cabecalho incluido.
    """
    caminho = _baixar(url)
    try:
        with open(caminho, "r", encoding=_codificacao(caminho), newline="") as arquivo:
            leitor = csv.reader(arquivo, delimiter=";")
            try:
                cabecalho = next(leitor)
            except StopIteration:
                raise CabecalhoInesperado(f"conjunto '{conjunto}': arquivo vazio")

            indice = {nome: posicao for posicao, nome in enumerate(cabecalho)}
            faltando = [nome for nome in exigidas if nome not in indice]
            if faltando:
                raise CabecalhoInesperado(
                    f"conjunto '{conjunto}': colunas {faltando} nao existem no CSV.\n"
                    f"Cabecalho real: {cabecalho}\n"
                    f"Ajuste COLUNAS['{conjunto}'] em etl/config.py."
                )
            yield indice, enumerate(leitor, start=2)
    finally:
        os.unlink(caminho)


def aviso(texto):
    """Mensagem de carga no erro padrao, para nao se misturar ao resumo."""
    print(texto, file=sys.stderr)
