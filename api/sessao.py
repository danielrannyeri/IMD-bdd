"""
api/sessao.py
Identidade do autor.

O autor nunca chega pelo corpo nem pela query. Se chegasse, bastaria trocar o
valor para ler o historico de outra pessoa ou avaliar a consulta dela. Enquanto
o acesso e anonimo, a identidade e um identificador de sessao assinado no
servidor e guardado em cookie; quando houver autenticacao de verdade, este
modulo passa a ler o cabecalho Authorization e o resto da API nao muda.
"""

import secrets
import sys

from fastapi import Request, Response
from itsdangerous import BadSignature, URLSafeSerializer

from . import config

if config.SEGREDO_SESSAO:
    _segredo = config.SEGREDO_SESSAO
else:
    _segredo = secrets.token_urlsafe(32)
    print("AVISO: TRILHA_SEGREDO_SESSAO nao definida. Segredo aleatorio gerado, "
          "e toda sessao cai no reinicio. Defina a variavel fora de "
          "desenvolvimento.", file=sys.stderr)

_serializador = URLSafeSerializer(_segredo, salt="trilha-autor")


def autor(request: Request, response: Response) -> str:
    """Dependencia que entrega o autor da sessao, criando uma se nao houver."""
    assinado = request.cookies.get(config.COOKIE_SESSAO)
    if assinado:
        try:
            return _serializador.loads(assinado)
        except BadSignature:
            pass

    novo = "sessao_" + secrets.token_hex(8)
    response.set_cookie(
        config.COOKIE_SESSAO,
        _serializador.dumps(novo),
        max_age=config.DIAS_SESSAO * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=config.COOKIE_SEGURO,
    )
    return novo
