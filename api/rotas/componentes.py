"""
api/rotas/componentes.py
F01, F02, F04, F05, F07 e F14. As funcoes que partem de um componente.
"""

from fastapi import APIRouter, HTTPException, Query

import dominio

from .. import consultas, esquemas

roteador = APIRouter(tags=["componentes"])

NOTA_PRE_REQUISITO = (
    "A fonte publica o pré-requisito como texto, misturando códigos, "
    "conectivos e parênteses. A extração grava um par por código citado, o que "
    "apaga a diferença entre E e OU. A cadeia pode aparecer mais pesada do que "
    "é, e a leitura é conservadora de propósito."
)

NOTA_EQUIVALENCIA = (
    "Equivalência publicada pela fonte como expressão em texto. A extração "
    "grava um par por código citado e perde a diferença entre E e OU, igual "
    "ao pré-requisito. Confirme na coordenação antes de contar com a troca."
)

NOTA_PERFIL = (
    "Agrupado por curso de origem. Não há agrupamento por ano nem por forma de "
    "ingresso porque o conjunto Discentes identifica por matrícula e as "
    "matrículas identificam por código pseudonimizado, sem chave de junção."
)


def _montar_sinal(linha):
    """Monta o sinal condicional de um pre-requisito, ou None quando nao ha
    discente que tenha cursado os dois na ordem."""
    if linha is None:
        return None

    leitura, diferenca = dominio.ler_sinal(
        linha["n_retidos"], linha["media_retidos"],
        linha["n_aprovados"], linha["media_aprovados"])

    def arredondar(valor):
        return round(float(valor), 2) if valor is not None else None

    return esquemas.SinalCondicional(
        leitura=leitura,
        diferenca=diferenca,
        n_retidos=linha["n_retidos"],
        media_retidos=arredondar(linha["media_retidos"]),
        n_aprovados=linha["n_aprovados"],
        media_aprovados=arredondar(linha["media_aprovados"]),
        retidos_sem_nota_no_pre=max(0, linha["retidos_alvo"] - linha["n_retidos"]),
    )


def _exigir_componente(codigo):
    dados = consultas.componente(codigo)
    if not dados:
        raise HTTPException(404, f"componente '{codigo}' nao existe na base")
    return dados


@roteador.get("/componentes", response_model=list[esquemas.Componente])
def buscar(
    q: str = Query(min_length=3, description="nome ou codigo, minimo 3 caracteres"),
    limite: int = Query(10, ge=1, le=20),
):
    """F01. A funcao mais chamada e a mais barata: resolve o nome digitado para
    o codigo que todas as outras exigem."""
    return [
        esquemas.Componente(
            codigo=linha["codigo"], nome=linha["nome"],
            unidade_responsavel=linha["unidade_responsavel"],
            origem_escopo=linha["origem_escopo"],
            ultima_oferta=_rotulo_periodo(linha["ultima_oferta"]),
        )
        for linha in consultas.buscar_componente(q, limite)
    ]


@roteador.get("/componentes/{codigo}", response_model=esquemas.ComponenteDetalhe)
def detalhe(codigo: str):
    dados = _exigir_componente(codigo)
    # ultima_oferta sai do banco como ano*10+periodo, um inteiro. Vira texto
    # aqui, no mesmo formato que o resto da API usa.
    return esquemas.ComponenteDetalhe(
        **{chave: valor for chave, valor in dados.items()
           if chave != "ultima_oferta"},
        ultima_oferta=_rotulo_periodo(dados["ultima_oferta"]),
    )


@roteador.get(
    "/componentes/{codigo}/aprovacao",
    # As duas formas entram no contrato. Sem declarar, o OpenAPI sairia sem
    # esquema para esta rota e o cliente do front perderia a tipagem dela.
    response_model=esquemas.Aprovacao | esquemas.AprovacaoSerie,
)
def aprovacao(
    codigo: str,
    por_periodo: bool = False,
    periodos: int = Query(5, ge=1, le=15,
                          description="periodos encerrados, do mais recente para tras"),
):
    """F02. Aplica R6, R7, R13 e R14."""
    _exigir_componente(codigo)
    janela = consultas.janela_carregada()
    linhas = consultas.taxa_aprovacao(codigo, por_periodo, periodos)

    if por_periodo:
        return esquemas.AprovacaoSerie(
            codigo=codigo,
            periodos=periodos,
            janela=janela,
            series=[
                esquemas.AprovacaoPeriodo(
                    ano=linha["ano"], periodo=linha["periodo"],
                    **dominio.resumo_aprovacao(linha["aprovados"], linha["encerradas"]))
                for linha in linhas
            ],
        )

    linha = linhas[0] if linhas else {"aprovados": 0, "encerradas": 0}
    return esquemas.Aprovacao(
        codigo=codigo,
        periodos=periodos,
        janela=janela,
        **dominio.resumo_aprovacao(linha["aprovados"], linha["encerradas"]),
    )


def _rotulo_periodo(valor):
    """O banco agrega ano e periodo em ano*10+periodo para comparar com um
    inteiro so. Aqui volta a ser 2025.2."""
    if valor is None:
        return None
    return f"{valor // 10}.{valor % 10}"


@roteador.get("/componentes/{codigo}/diagnostico",
              response_model=esquemas.Diagnostico)
def diagnostico(codigo: str):
    """Por que esta materia aparece sem numero.

    Rota propria, e nao um campo em cada resposta, porque a pergunta e sobre a
    materia e nao sobre um indicador: a mesma resposta explica o vazio na taxa,
    na trilha e no perfil.
    """
    _exigir_componente(codigo)
    linha = consultas.diagnostico_componente(codigo)
    motivo = dominio.motivo_sem_dados(
        linha["turmas"], linha["matriculas"], linha["encerradas"])
    return esquemas.Diagnostico(
        motivo=motivo,
        explicacao=dominio.EXPLICACAO[motivo],
        turmas=linha["turmas"],
        periodos_com_turma=linha["periodos_com_turma"],
        matriculas=linha["matriculas"],
        encerradas=linha["encerradas"],
        nao_classificadas=linha["nao_classificadas"],
        primeira_oferta=_rotulo_periodo(linha["primeiro"]),
        ultima_oferta=_rotulo_periodo(linha["ultimo"]),
        situacoes=[esquemas.SituacaoContagem(**item)
                   for item in consultas.situacoes_do_componente(codigo)],
    )


@roteador.get("/componentes/{codigo}/equivalentes",
              response_model=esquemas.Equivalencias)
def equivalentes(codigo: str):
    """Por qual materia esta pode ser trocada, e se a troca vale a pena."""
    _exigir_componente(codigo)
    itens = []
    for linha in consultas.equivalentes(codigo):
        resumo = dominio.resumo_aprovacao(
            (linha["encerradas"] or 0) - (linha["retidos"] or 0),
            linha["encerradas"])
        itens.append(esquemas.Equivalente(
            codigo=linha["codigo"], nome=linha["nome"],
            unidade_responsavel=linha["unidade_responsavel"],
            origem_escopo=linha["origem_escopo"],
            retidos=linha["retidos"] or 0,
            encerradas=resumo["encerradas"],
            taxa_retencao=resumo["taxa_retencao"],
            amostra_insuficiente=resumo["amostra_insuficiente"],
            ultima_oferta=_rotulo_periodo(linha["ultima_oferta"]),
        ))
    return esquemas.Equivalencias(
        codigo=codigo, nota=NOTA_EQUIVALENCIA, itens=itens)


@roteador.get("/componentes/{codigo}/trilha", response_model=esquemas.Trilha)
def trilha(
    codigo: str,
    sentido: str = Query("EXIGE", pattern="^(EXIGE|DESTRAVA)$"),
    profundidade: int = Query(3, ge=1, le=5),
):
    """F04. DESTRAVA responde a pergunta que o aluno faz de fato, que nao e o
    que preciso para cursar isto, e sim o que deixo de cursar se reprovar."""
    _exigir_componente(codigo)
    itens = []
    for passo in consultas.trilha_prerequisitos(codigo, sentido, profundidade):
        resumo = dominio.resumo_aprovacao(
            (passo["encerradas"] or 0) - (passo["retidos"] or 0), passo["encerradas"])
        itens.append(esquemas.ItemTrilha(
            nivel=passo["nivel"], codigo=passo["codigo"],
            nome=passo["nome"], origem=passo["origem"],
            retidos=passo["retidos"] or 0,
            encerradas=passo["encerradas"] or 0,
            taxa_retencao=resumo["taxa_retencao"],
            amostra_insuficiente=resumo["amostra_insuficiente"],
            ultima_oferta=_rotulo_periodo(passo["ultima_oferta"]),
        ))

    return esquemas.Trilha(
        codigo=codigo,
        sentido=sentido,
        profundidade=profundidade,
        nota=NOTA_PRE_REQUISITO,
        itens=itens,
    )


@roteador.get("/componentes/{codigo}/preparo", response_model=esquemas.Preparo)
def preparo(codigo: str):
    """F14. Cruza a retencao do componente com a de cada pre-requisito direto."""
    _exigir_componente(codigo)
    propria = consultas.taxa_aprovacao(codigo, periodos=15)
    linha = propria[0] if propria else {"aprovados": 0, "encerradas": 0}
    resumo = dominio.resumo_aprovacao(linha["aprovados"], linha["encerradas"])

    sinais = {linha["pre"]: linha for linha in consultas.sinal_preparo(codigo)}

    pre_requisitos = []
    for item in consultas.retencao_prerequisitos(codigo):
        parcial = dominio.resumo_aprovacao(
            (item["encerradas"] or 0) - (item["retidos"] or 0), item["encerradas"])
        pre_requisitos.append(esquemas.PreRequisitoRetencao(
            codigo=item["codigo"], nome=item["nome"],
            retidos=item["retidos"] or 0, encerradas=item["encerradas"] or 0,
            taxa_retencao=parcial["taxa_retencao"],
            amostra_insuficiente=parcial["amostra_insuficiente"],
            sinal=_montar_sinal(sinais.get(item["codigo"])),
        ))

    return esquemas.Preparo(
        codigo=codigo,
        taxa_retencao=resumo["taxa_retencao"],
        encerradas=resumo["encerradas"],
        amostra_insuficiente=resumo["amostra_insuficiente"],
        nota=NOTA_PRE_REQUISITO,
        pre_requisitos=pre_requisitos,
    )


@roteador.get("/componentes/{codigo}/perfil", response_model=esquemas.Perfil)
def perfil(codigo: str, limite: int = Query(30, ge=1, le=50)):
    """F07. Separa se o problema e do componente ou de um publico especifico."""
    _exigir_componente(codigo)
    cursos = [
        esquemas.PerfilCurso(
            curso=linha["curso"],
            **{chave: valor
               for chave, valor in dominio.resumo_aprovacao(
                   linha["aprovados"], linha["encerradas"]).items()
               if chave != "taxa_retencao"},
        )
        for linha in consultas.desempenho_por_perfil(codigo, limite)
    ]
    return esquemas.Perfil(codigo=codigo, nota=NOTA_PERFIL, cursos=cursos)


@roteador.get("/componentes/{codigo}/turmas", response_model=list[esquemas.Turma])
def turmas(
    codigo: str,
    ano: int = Query(ge=2000, le=2100),
    periodo: int = Query(ge=1, le=6),
):
    """F05. A unica funcao que aceita o periodo em andamento, porque mede
    ocupacao, que e dado do presente."""
    _exigir_componente(codigo)
    return consultas.concorrencia_por_vaga(codigo, ano, periodo)
