"""
dominio.py
Regras de dominio do Trilha. R6, R7, R13 e R14 moram aqui e em lugar nenhum
mais.

Fica na raiz, e nao dentro de etl ou de app, porque carga e consulta precisam
das mesmas listas. Enquanto estavam escritas nos dois lugares, divergir era
questao de tempo, e divergencia aqui muda o numero que o usuario ve.
"""

import re

# R7. Grafia exata observada na base real, acento incluido.
APROVACAO = frozenset({
    "APROVADO",
    "APROVADO POR NOTA",
    "CUMPRIU",
})

RETENCAO = frozenset({
    "REPROVADO",
    "REPROVADO POR MÉDIA E POR FALTAS",
    "REPROVADO POR FALTAS",
    "REPROVADO POR NOTA",
    "REPROVADO POR NOTA E FALTA",
    "TRANCADO",
    # Reprovacao por frequencia no periodo inteiro, nao na disciplina. A carga
    # de 03/12/2026 encontrou 122 so em 2019.1, todas fora do escopo da ECT e
    # do IMD, mas o desfecho e reprovacao e precisa estar na lista antes de
    # aparecer dentro do escopo, nao depois.
    "REPROVADO EM TODO PERÍODO LETIVO",
})

# Denominador da taxa. Como TRANCADO entra aqui, o complemento da aprovacao se
# chama retencao, nunca reprovacao.
ENCERRAMENTO = APROVACAO | RETENCAO

# Matricula que nao chegou a produzir resultado. Carrega, fica fora da conta.
NAO_EFETIVADA = frozenset({
    "INDEFERIDO",
    "CANCELADO",
    "DESISTENCIA",
    "EXCLUIDA",
    "MATRICULADO",
    "EM ESPERA",
    # Os dois abaixo foram encontrados na base carregada, em 03/12/2026, fora
    # de qualquer grupo: 153 DISPENSADO e 52 AGUARDANDO DEFERIMENTO. Sao
    # poucos, e e justamente por isso que passavam despercebidos.
    #
    # DISPENSADO nao e aprovacao: o aluno foi dispensado por aproveitamento e
    # nao cursou, entao nao ha desempenho a medir. Conta-lo como aprovado
    # inflaria a taxa com quem nunca sentou na cadeira.
    "DISPENSADO",
    # AGUARDANDO DEFERIMENTO e solicitacao pendente, irma de INDEFERIDO.
    "AGUARDANDO DEFERIMENTO",
    # O aluno saiu da turma por movimentacao administrativa, nao por
    # desempenho: TRANSFERIDO mudou de turma ou de curso, INCORPORADO teve a
    # turma fundida em outra. Nos dois casos o desfecho real e contado na
    # turma de destino, e conta-los aqui seria contar a mesma matricula duas
    # vezes.
    "TRANSFERIDO",
    "INCORPORADO",
})

CLASSIFICADAS = ENCERRAMENTO | NAO_EFETIVADA

# Situacoes que ocupam vaga na turma. Serve a F05, que mede ocupacao e nao
# desempenho, e por isso nao pode usar as listas de R7: MATRICULADO ocupa vaga
# embora nao tenha desfecho, e INDEFERIDO nao ocupa embora conste no arquivo.
# Sem esta distincao o F05 contava solicitacao como matricula e chegava a 83
# matriculados numa turma de capacidade 72.
OCUPA_VAGA = ENCERRAMENTO | {"MATRICULADO"}

# Turma que a fonte publica mas que nao aconteceu.
#
# O conjunto Turmas traz quatro situacoes: CONSOLIDADA (79.382), EXCLUIDA
# (5.984), INTERROMPIDA (179) e ABERTA (93), medidas na base de 03/12/2026.
#
# EXCLUIDA e turma desfeita, e nao deve entrar em nada: ela ainda carregava
# 27.801 matriculas, das quais 4.889 com situacao de encerramento, somando
# 366 reprovacoes a indicadores de turmas que nao existiram. O filtro e
# aplicado na carga, entao essas linhas nao chegam ao banco.
#
# INTERROMPIDA e ABERTA ficam. Interrompida aconteceu e parou no meio, aberta
# esta em curso: as duas sao oferta real, e o desfecho que elas produzem e
# desfecho de verdade.
TURMA_NAO_REALIZADA = frozenset({"EXCLUIDA"})


def turma_aconteceu(situacao):
    """False para turma que a fonte publica mas que foi desfeita."""
    return normalizar_unidade(situacao) not in TURMA_NAO_REALIZADA


# R13. O periodo em andamento entra na oferta e na concorrencia por vaga, que
# sao dados do presente, e fica fora de todo indicador de desempenho, porque o
# arquivo do periodo corrente e republicado ao longo do semestre e a maior
# parte das matriculas ainda nao tem situacao final.
#
# None enquanto a janela carregada nao alcanca periodo aberto, que e o caso
# hoje: o conjunto Turmas para em 2025.2, entao nao ha periodo em andamento
# carregavel. Era um literal 2026.2 espalhado pelo codigo, que nao excluia nada
# e dava a impressao de que a regra estava em vigor.
PERIODO_EM_ANDAMENTO = None

# R14. Piso de matriculas encerradas para exibir porcentagem em vez de apenas
# os numeros absolutos.
MINIMO_AMOSTRA = 30

# Diferenca minima, em pontos de media, para chamar de sinal a distancia entre
# quem passou e quem ficou retido no componente alvo.
#
# E decisao do grupo, nao teste estatistico. Serve so para escolher a frase que
# a tela usa; os dois numeros aparecem sempre, lado a lado, para quem quiser
# julgar por conta propria. Meio ponto numa media de 0 a 10 e a menor distancia
# que o grupo considerou digna de ser apontada a um aluno.
DIFERENCA_MINIMA_SINAL = 0.5

CODIGO_COMPONENTE = re.compile(r"[A-Z]{2,4}\d{3,4}")


# Escopo de unidades --------------------------------------------------------
# O sistema cobre a ECT e o IMD, e nao a UFRN inteira. O recorte mora aqui, e
# nao em etl/config.py, porque carga e consulta precisam da mesma definicao:
# a carga decide o que gravar e a API decide o que mostrar, e divergir entre os
# dois significaria uma busca que oferece componente que a base nao tem.
#
# A comparacao e por nome normalizado, sem acento e em maiusculas, porque a
# fonte nao e consistente: publica "ESCOLA DE CIENCIAS E TECNOLOGIA" com acento
# e "INSTITUTO METROPOLE DIGITAL" sem.
UNIDADES_NUCLEO = frozenset({
    "ESCOLA DE CIENCIAS E TECNOLOGIA",
    "INSTITUTO METROPOLE DIGITAL",
    # Cinco componentes BCT saem com esta unidade em vez da ECT. Sao do mesmo
    # curso; deixar de fora abriria buraco no curriculo do Bacharelado em
    # Ciencias e Tecnologia sem nenhuma razao de dominio.
    "COORDENACAO DO CURSO DE CIENCIAS E TECNOLOGIA",
})

# Como o componente entrou na base. A coluna existe para a tela poder dizer ao
# aluno de onde vem cada materia, em vez de misturar tudo numa lista so.
#
#   NUCLEO       unidade responsavel e a ECT ou o IMD
#   EQUIVALENTE  de outra unidade, citado como equivalente de um do nucleo
#   PRE_REQUISITO  de outra unidade, exigido por um do nucleo
#
# Equivalente e pre-requisito entram porque o aluno precisa deles para decidir:
# um diz por qual materia ele pode trocar a do nucleo, o outro diz o que
# precisa cursar antes. Sem eles a trilha termina no ar toda vez que a cadeia
# sai da unidade, que e o caso comum no BTI, cujo curriculo passa pelo DIMAp.
NUCLEO = "NUCLEO"
EQUIVALENTE = "EQUIVALENTE"
PRE_REQUISITO = "PRE_REQUISITO"
ORIGENS = (NUCLEO, EQUIVALENTE, PRE_REQUISITO)


def normalizar_unidade(texto):
    """Maiusculas sem acento, para comparar nome de unidade com a fonte."""
    import unicodedata
    sem_acento = unicodedata.normalize("NFKD", (texto or "").strip())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    return " ".join(sem_acento.upper().split())


def e_do_nucleo(unidade):
    """True quando a unidade responsavel e a ECT ou o IMD."""
    return normalizar_unidade(unidade) in UNIDADES_NUCLEO


def lista(conjunto):
    """psycopg adapta list para array do Postgres, frozenset nao."""
    return sorted(conjunto)


def resumo_aprovacao(aprovados, encerradas):
    """Atributos derivados da taxa, mais a marca de R14.

    Taxa nao e coluna em nenhuma tabela, e calculada a cada leitura, para nao
    existir numero guardado que possa divergir da base. A marca de amostra
    insuficiente vem junto do resultado, e nao em lugar dele: abaixo do piso os
    numeros absolutos continuam validos, so a porcentagem e que e fragil.
    """
    # count() chega como int e sum() como Decimal, porque o Postgres devolve
    # numeric na soma. Converter aqui evita que cada chamador se lembre disso.
    aprovados = int(aprovados or 0)
    encerradas = int(encerradas or 0)
    if encerradas == 0:
        return {
            "aprovados": 0,
            "encerradas": 0,
            "taxa_aprovacao": None,
            "taxa_retencao": None,
            "amostra_insuficiente": True,
        }
    taxa = round(100.0 * aprovados / encerradas, 1)
    return {
        "aprovados": aprovados,
        "encerradas": encerradas,
        "taxa_aprovacao": taxa,
        "taxa_retencao": round(100.0 - taxa, 1),
        "amostra_insuficiente": encerradas < MINIMO_AMOSTRA,
    }


def ler_sinal(n_retidos, media_retidos, n_aprovados, media_aprovados):
    """Classifica o sinal condicional do alerta de preparo.

    A retencao propria do pre-requisito e sinal fraco de causa: diz que ele
    reprova muito, nao que ele explique a reprovacao no alvo. O sinal forte e
    condicional, e compara duas populacoes na mesma escala de nota: entre quem
    ficou retido no alvo e entre quem passou, como cada grupo tinha ido no
    pre-requisito antes.

    Tres desfechos, e um deles e "nao prediz". Medido em DIM0121, a nota em
    IMD0028 sai 6,04 entre os retidos e 5,94 entre os aprovados, diferenca
    negativa: ali o pre-requisito nao antecipa nada, e a tela precisa poder
    dizer isso em vez de insinuar causa onde nao ha.
    """
    if (n_retidos or 0) < MINIMO_AMOSTRA or (n_aprovados or 0) < MINIMO_AMOSTRA:
        return "amostra_insuficiente", None
    diferenca = round(float(media_aprovados) - float(media_retidos), 2)
    if diferenca >= DIFERENCA_MINIMA_SINAL:
        return "antecipa", diferenca
    return "nao_antecipa", diferenca


# Motivo da ausencia de dado ------------------------------------------------
# Uma materia pode aparecer sem numero por cinco razoes diferentes, e elas
# pedem respostas diferentes do aluno. Ate aqui a tela mostrava um vazio igual
# para todas, o que fazia o sistema parecer quebrado quando na verdade estava
# dizendo a verdade sobre a fonte.
SEM_TURMA = "SEM_TURMA"
TURMA_SEM_MATRICULA = "TURMA_SEM_MATRICULA"
SEM_DESFECHO = "SEM_DESFECHO"
AMOSTRA_INSUFICIENTE = "AMOSTRA_INSUFICIENTE"
COMPLETO = "COMPLETO"

EXPLICACAO = {
    SEM_TURMA:
        "Esta matéria não abriu nenhuma turma na janela carregada. Ela consta "
        "do catálogo e pode estar no currículo, mas não foi ofertada, então "
        "não existe reprovação a contar.",
    TURMA_SEM_MATRICULA:
        "A matéria abriu turma na janela, mas nenhuma matrícula foi publicada "
        "para essas turmas. Costuma ser turma cancelada antes do início.",
    SEM_DESFECHO:
        "Há matrícula, mas nenhuma com situação final. São solicitações "
        "indeferidas, canceladas ou ainda em andamento, que ocupam vaga e não "
        "produzem aprovação nem reprovação.",
    AMOSTRA_INSUFICIENTE:
        f"Menos de {MINIMO_AMOSTRA} matrículas encerradas. Os números "
        "absolutos valem; a porcentagem fica de fora porque com tão poucos "
        "casos um aluno a mais move a taxa vários pontos.",
    COMPLETO: "",
}


def motivo_sem_dados(turmas, matriculas, encerradas):
    """Por que esta materia nao tem indicador, em uma palavra.

    A ordem das perguntas e a ordem causal: sem turma nao ha matricula, sem
    matricula nao ha desfecho, sem desfecho nao ha taxa. Responder pela
    primeira que falha e o que torna a frase util, porque aponta o elo que
    quebrou e nao o ultimo sintoma.
    """
    if not turmas:
        return SEM_TURMA
    if not matriculas:
        return TURMA_SEM_MATRICULA
    if not encerradas:
        return SEM_DESFECHO
    if encerradas < MINIMO_AMOSTRA:
        return AMOSTRA_INSUFICIENTE
    return COMPLETO


def periodos_ausentes(carregados):
    """Periodos regulares que faltam entre o primeiro e o ultimo carregado.

    carregados e uma lista de pares (ano, periodo). So os periodos 1 e 2
    entram na conta: 2020.5 e 2020.6 sao especiais, previstos em R3, e nunca
    estao faltando por nao existirem.

    Serve para a tela poder declarar a lacuna. Hoje falta 2024.1, porque o
    portal publica o recurso com esse rotulo contendo os dados de 2024.2, e um
    grafico que pula de 2023.2 para 2024.2 sem explicacao parece defeito do
    sistema quando e defeito da fonte.
    """
    regulares = sorted({(ano, p) for ano, p in carregados if p in (1, 2)})
    if not regulares:
        return []
    atual, ultimo = regulares[0], regulares[-1]
    presentes, faltando = set(regulares), []
    while atual <= ultimo:
        if atual not in presentes:
            faltando.append(f"{atual[0]}.{atual[1]}")
        atual = (atual[0], 2) if atual[1] == 1 else (atual[0] + 1, 1)
    return faltando


def filtro_periodo_encerrado(tabela=None):
    """Clausula SQL de R13 para a tabela indicada.

    Os valores vem de PERIODO_EM_ANDAMENTO, constante do modulo, e nunca de
    entrada do usuario, entao interpolar aqui nao abre injecao.
    """
    if PERIODO_EM_ANDAMENTO is None:
        return "TRUE"
    ano, numero = PERIODO_EM_ANDAMENTO
    prefixo = f"{tabela}." if tabela else ""
    return f"NOT ({prefixo}ano = {ano} AND {prefixo}periodo = {numero})"


def numero(texto):
    """Decimal com virgula para float. Vazio vira None."""
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return None


def inteiro(texto):
    texto = (texto or "").strip()
    if not texto:
        return None
    try:
        return int(texto)
    except ValueError:
        return None


def obrigatorio(texto):
    """tipo_vinculo_componente para booleano. Prefixo, nao igualdade, para nao
    depender da acentuacao do arquivo."""
    valor = (texto or "").strip().upper()
    if not valor:
        return None
    return valor.startswith("OBRIG")


def pares_pre_requisito(codigo, expressao, existentes):
    """R11 e F13. Extrai os codigos citados na expressao publicada.

    A leitura e conservadora de proposito: a expressao mistura codigos,
    conectivos e parenteses, e a extracao perde a diferenca entre E e OU.
    Errar para mais mantem o componente certo na tela, ao custo de uma cadeia
    mais pesada do que a real.
    """
    for pre in set(CODIGO_COMPONENTE.findall((expressao or "").upper())):
        if pre != codigo and pre in existentes:
            yield codigo, pre


class Matriculas:
    """R6. A fonte publica uma linha por unidade de avaliacao, nao por
    matricula. Em 2025.2 sao 671.330 linhas para 205.664 pares discente-turma.

    Consolida guardando uma linha por par, e entre as unidades vence a de maior
    numero: e o desfecho que de fato aconteceu com o aluno. A regra importa
    porque em 2.348 pares a situacao diverge entre unidades, tipicamente
    INDEFERIDO na unidade 1 virando APROVADO no fim, e tomar a primeira linha
    jogava 1.421 matriculas fora do indicador.
    """

    __slots__ = ("_por_par", "lidas", "sem_chave")

    def __init__(self):
        self._por_par = {}
        self.lidas = 0
        self.sem_chave = 0

    def adicionar(self, discente, id_turma, unidade, media, faltas, situacao, id_curso):
        self.lidas += 1
        if not discente or not id_turma or not situacao:
            self.sem_chave += 1
            return False

        chave = (discente, id_turma)
        anterior = self._por_par.get(chave)
        if anterior is not None and anterior[0] >= unidade:
            return True
        self._por_par[chave] = (unidade, media, faltas, situacao, id_curso)
        return True

    def __len__(self):
        return len(self._por_par)

    def itens(self):
        """Gera (discente, id_turma, media, faltas, situacao, id_curso)."""
        for (discente, id_turma), dados in self._por_par.items():
            _, media, faltas, situacao, id_curso = dados
            yield discente, id_turma, media, faltas, situacao, id_curso

    def situacoes_nao_classificadas(self):
        """Situacoes fora dos dois grupos de R7, com a contagem de cada uma.

        Situacao nova na fonte carrega, mas nenhum indicador a usa ate o grupo
        decidir onde ela entra, e a carga precisa avisar que ela apareceu.
        """
        contagem = {}
        for dados in self._por_par.values():
            situacao = dados[3]
            if situacao not in CLASSIFICADAS:
                contagem[situacao] = contagem.get(situacao, 0) + 1
        return contagem
