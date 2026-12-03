"""
api/main.py
Servico do Trilha.

Rodar em desenvolvimento, a partir da raiz do projeto:
    uvicorn api.main:app --reload

A regra inegociavel do desenho e que o navegador nunca fala com o banco. As
credenciais de banco e a chave do modelo de linguagem existem so neste
processo, em variavel de ambiente, e nunca chegam ao front.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, consultas, db, nl2sql
from .esquemas import Saude
from .rotas import componentes, cursos, perguntas


@asynccontextmanager
async def ciclo(_: FastAPI):
    db.abrir()
    try:
        yield
    finally:
        db.fechar()


app = FastAPI(
    title="Trilha",
    version="1.0",
    summary="Oferta e desempenho nos componentes curriculares da UFRN, "
            "sobre os dados publicos do Portal de Dados Abertos.",
    lifespan=ciclo,
)

# Origens listadas uma por uma. Curinga nao entra: esta API guarda credencial
# de banco e chave de modelo, e allow_credentials com curinga deixaria qualquer
# pagina usar o cookie de sessao de quem estiver autenticado.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ORIGENS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(HTTPException)
async def erro_http(_: Request, excecao: HTTPException):
    """Contrato de erro: {"erro": mensagem}, nunca o detail do framework."""
    return JSONResponse(status_code=excecao.status_code,
                        content={"erro": excecao.detail})


@app.exception_handler(RequestValidationError)
async def erro_validacao(_: Request, excecao: RequestValidationError):
    """Entrada fora do contrato das specs, como pergunta com menos de dez
    caracteres ou profundidade acima de cinco."""
    primeiro = excecao.errors()[0] if excecao.errors() else {}
    campo = ".".join(str(parte) for parte in primeiro.get("loc", [])[1:]) or "corpo"
    return JSONResponse(
        status_code=422,
        content={"erro": f"{campo}: {primeiro.get('msg', 'entrada invalida')}"})


@app.get(f"{config.PREFIXO}/saude", response_model=Saude, tags=["servico"])
def saude():
    """Tres sinais bastam para saber se o sistema esta bem: este endpoint, a
    tabela carga e a distribuicao de status_execucao em consulta."""
    return Saude(
        api="ok",
        banco=db.estado(),
        janela=consultas.janela_carregada(),
        modelo_configurado=nl2sql.tem_chave(),
    )


app.include_router(componentes.roteador, prefix=config.PREFIXO)
app.include_router(cursos.roteador, prefix=config.PREFIXO)
app.include_router(perguntas.roteador, prefix=config.PREFIXO)
