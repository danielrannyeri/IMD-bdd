"""
app/main.py
Telas do Trilha, em Streamlit, sobre a API.

Protipo de referencia. Ele existe para exercitar o contrato da API e para
demonstrar as funcoes do catalogo; o front definitivo e React e vem na fase
seguinte. Nenhuma consulta SQL mora aqui: toda leitura passa pela API.

Rodar, com a API ja no ar:
    streamlit run app\\main.py
"""

import streamlit as st

import cliente

st.set_page_config(page_title="Trilha", layout="wide")


def chamar(funcao, *argumentos, **nomeados):
    """Trata os quatro estados que toda tela precisa distinguir.

    Carregando, vazio, erro de rede e erro da API sao coisas diferentes e
    devem parecer diferentes. Vazio nao e erro: componente sem pre-requisito,
    ou sem matricula no recorte, e resposta legitima.
    """
    try:
        with st.spinner("Consultando..."):
            return funcao(*argumentos, **nomeados)
    except cliente.ApiIndisponivel as erro:
        st.error(str(erro))
    except cliente.ErroDaApi as erro:
        if erro.status == 404:
            st.info(str(erro))
        else:
            st.error(f"A API recusou a consulta: {erro}")
    return None


def vazio(mensagem):
    st.caption(mensagem)


saude = chamar(cliente.obter, "/saude")

st.sidebar.title("Trilha")
tela = st.sidebar.radio(
    "Telas",
    ["Busca", "Componente", "Pergunta em portugues", "Coordenacao", "Historico"])

if saude:
    janela = saude.get("janela") or {}
    st.sidebar.caption(
        f"Janela carregada: {janela.get('de', '?')} a {janela.get('ate', '?')}")
    st.sidebar.caption(
        "IA configurada" if saude.get("modelo_configurado") else "IA nao configurada")


# Tela 1, busca -------------------------------------------------------------
if tela == "Busca":
    st.header("Busca de componente (F01)")
    termo = st.text_input("Nome ou codigo, minimo 3 caracteres")
    if len(termo) >= 3:
        achados = chamar(cliente.obter, "/componentes", q=termo, limite=20)
        if achados is not None:
            if not achados:
                vazio("Nenhum componente encontrado para este texto.")
            else:
                st.dataframe(achados, use_container_width=True, hide_index=True)
                rotulos = {f"{a['codigo']} - {a['nome']}": a["codigo"] for a in achados}
                escolha = st.selectbox("Selecione para abrir a pagina", list(rotulos))
                if st.button("Abrir pagina do componente"):
                    st.session_state.componente = rotulos[escolha]
                    st.success(f"{rotulos[escolha]} selecionado. "
                               f"Abra a tela 'Componente'.")


# Tela 2, pagina do componente ---------------------------------------------
elif tela == "Componente":
    st.header("Pagina do componente")
    codigo = st.session_state.get("componente")
    if not codigo:
        vazio("Use a tela 'Busca' para escolher um componente primeiro.")
    else:
        dados = chamar(cliente.obter, f"/componentes/{codigo}")
        if dados:
            st.subheader(f"{dados['codigo']} — {dados['nome']}")
            st.caption(f"{dados.get('unidade_responsavel') or 'unidade nao informada'} · "
                       f"{dados.get('carga_horaria') or '?'} h · "
                       f"{dados.get('tipo') or 'tipo nao informado'}")

        st.markdown("### Taxa de aprovacao (F02)")
        coluna_a, coluna_b = st.columns([1, 2])
        por_periodo = coluna_a.checkbox("Ver por periodo")
        periodos = coluna_b.slider(
            "Periodos encerrados, do mais recente para tras", 1, 15, 5)

        resposta = chamar(cliente.obter, f"/componentes/{codigo}/aprovacao",
                          por_periodo=por_periodo, periodos=periodos)
        if resposta:
            if por_periodo:
                series = resposta["series"]
                if not series:
                    vazio("Sem matricula encerrada nos periodos escolhidos.")
                else:
                    st.dataframe(series, use_container_width=True, hide_index=True)
                    st.line_chart(
                        {"taxa de aprovacao (%)": [
                            item["taxa_aprovacao"] for item in series]},
                        x_label="periodos, do mais antigo ao mais recente")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Aprovados", resposta["aprovados"])
                c2.metric("Encerradas", resposta["encerradas"])
                taxa = resposta["taxa_aprovacao"]
                c3.metric("Taxa de aprovacao",
                          f"{taxa}%" if taxa is not None else "sem dados")
                if resposta["amostra_insuficiente"]:
                    st.warning(
                        "Amostra insuficiente (R14). Os numeros absolutos valem; "
                        "a porcentagem e fragil e nao deve ser comparada com a de "
                        "um componente que tem milhares de matriculas.")

        st.markdown("### Trilha de pre-requisitos (F04)")
        c1, c2 = st.columns(2)
        sentido = c1.radio("Sentido", ["EXIGE", "DESTRAVA"], horizontal=True)
        profundidade = c2.slider("Profundidade", 1, 5, 3)
        trilha = chamar(cliente.obter, f"/componentes/{codigo}/trilha",
                        sentido=sentido, profundidade=profundidade)
        if trilha:
            if not trilha["itens"]:
                vazio("Nenhum componente alcancado neste sentido.")
            else:
                st.dataframe(trilha["itens"], use_container_width=True,
                             hide_index=True)
            st.caption(trilha["nota"])

        st.markdown("### Alerta de preparo (F14)")
        preparo = chamar(cliente.obter, f"/componentes/{codigo}/preparo")
        if preparo:
            retencao = preparo["taxa_retencao"]
            st.write("Retencao do componente: "
                     + (f"{retencao}%" if retencao is not None else "sem dados"))
            if not preparo["pre_requisitos"]:
                vazio("Este componente nao tem pre-requisito cadastrado.")
            else:
                st.dataframe(preparo["pre_requisitos"],
                             use_container_width=True, hide_index=True)


# Tela 3, pergunta em portugues --------------------------------------------
elif tela == "Pergunta em portugues":
    st.header("Pergunta em portugues (F10 e F11)")
    tem_ia = bool(saude and saude.get("modelo_configurado"))

    if tem_ia:
        st.caption("A pergunta vira SQL automaticamente. "
                   "O SQL gerado aparece junto da resposta, sempre.")
        sql_manual = None
    else:
        st.warning("Modelo de linguagem nao configurado. Modo manual: escreva o "
                   "SQL e o pipeline segue por todos os outros passos, "
                   "incluindo o validador.")
        sql_manual = st.text_area("SQL manual (somente SELECT)", height=110) or None

    pergunta = st.text_input("Sua pergunta (10 a 500 caracteres)")
    if st.button("Perguntar"):
        corpo = {"pergunta": pergunta}
        if sql_manual:
            corpo["sql"] = sql_manual
        st.session_state.resposta = chamar(cliente.enviar, "/perguntas", corpo)

    resposta = st.session_state.get("resposta")
    if resposta:
        st.markdown(f"**Status:** {resposta['status']}")
        if resposta.get("sql_gerado"):
            # Sempre visivel, nunca atras de um botao de detalhes: e o que
            # permite a quem recebe o numero conferir de onde ele veio.
            st.code(resposta["sql_gerado"], language="sql")

        if resposta["status"] == "OK":
            linhas = resposta.get("linhas") or []
            if not linhas:
                vazio("A consulta rodou e nao devolveu linha alguma.")
            else:
                st.dataframe(
                    [dict(zip(resposta["colunas"], linha)) for linha in linhas],
                    use_container_width=True, hide_index=True)

            st.markdown("**Avaliar a resposta (F11)**")
            c1, c2, c3 = st.columns(3)
            for coluna, valor in ((c1, "UTIL"), (c2, "INUTIL"), (c3, "ERRADA")):
                if coluna.button(valor):
                    feito = chamar(
                        cliente.alterar,
                        f"/perguntas/{resposta['id_consulta']}/avaliacao",
                        {"avaliacao": valor})
                    if feito:
                        st.success(f"Avaliado como {valor}.")
        elif resposta.get("erro"):
            st.error(resposta["erro"])


# Tela 4, coordenacao ------------------------------------------------------
elif tela == "Coordenacao":
    st.header("Visao da coordenacao")
    cursos = chamar(cliente.obter, "/cursos") or []
    if not cursos:
        vazio("Nenhum curso com curriculo carregado.")
    else:
        rotulos = {f"{c['nome']} (id {c['id_curso']})": c["id_curso"] for c in cursos}
        aba3, aba5, aba6, aba7 = st.tabs(
            ["F03 Gargalos", "F05 Concorrencia", "F06 Sem oferta", "F07 Desempenho"])

        with aba3:
            curso = st.selectbox("Curso", list(rotulos), key="curso3")
            c1, c2, c3 = st.columns(3)
            semestre = c1.number_input("Semestre (0 = todos)", 0, 12, 0)
            periodos = c2.slider("Periodos", 1, 15, 5, key="per3")
            limite = c3.slider("Linhas", 1, 50, 10, key="lim3")
            obrigatorios = st.checkbox("Somente obrigatorios", True, key="ob3")
            dados = chamar(cliente.obter, f"/cursos/{rotulos[curso]}/gargalos",
                           semestre=semestre or None, periodos=periodos,
                           limite=limite, somente_obrigatorios=obrigatorios)
            if dados is not None:
                if not dados:
                    vazio("Nenhum componente com matricula encerrada neste recorte.")
                else:
                    st.dataframe(dados, use_container_width=True, hide_index=True)
                    st.caption("A coluna e taxa de retencao, nao de reprovacao: "
                               "TRANCADO entra na conta.")

        with aba5:
            codigo = st.text_input("Codigo do componente", key="cod5")
            c1, c2 = st.columns(2)
            ano = c1.number_input("Ano", 2019, 2025, 2025, key="ano5")
            periodo = c2.number_input("Periodo", 1, 6, 2, key="per5")
            if codigo:
                dados = chamar(cliente.obter, f"/componentes/{codigo}/turmas",
                               ano=ano, periodo=periodo)
                if dados is not None:
                    if not dados:
                        vazio("Este componente nao abriu turma neste periodo.")
                    else:
                        st.dataframe(dados, use_container_width=True, hide_index=True)
                        st.caption("Matriculados conta quem ocupa vaga. "
                                   "Solicitacao indeferida ou cancelada nao ocupa.")

        with aba6:
            curso = st.selectbox("Curso", list(rotulos), key="curso6")
            c1, c2 = st.columns(2)
            ano = c1.number_input("Ano", 2019, 2025, 2025, key="ano6")
            periodo = c2.number_input("Periodo", 1, 6, 2, key="per6")
            obrigatorios = st.checkbox("Somente obrigatorios", True, key="ob6")
            dados = chamar(cliente.obter, f"/cursos/{rotulos[curso]}/sem-oferta",
                           ano=ano, periodo=periodo,
                           somente_obrigatorios=obrigatorios)
            if dados is not None:
                if not dados:
                    vazio("Todo componente do curriculo abriu turma neste periodo.")
                else:
                    st.dataframe(dados, use_container_width=True, hide_index=True)

        with aba7:
            codigo = st.text_input("Codigo do componente", key="cod7")
            if codigo:
                dados = chamar(cliente.obter, f"/componentes/{codigo}/perfil")
                if dados:
                    if not dados["cursos"]:
                        vazio("Sem matricula encerrada para este componente.")
                    else:
                        st.dataframe(dados["cursos"], use_container_width=True,
                                     hide_index=True)
                    st.caption(dados["nota"])


# Tela 5, historico --------------------------------------------------------
elif tela == "Historico":
    st.header("Historico (F08) e mais citados (F09)")

    st.subheader("Suas ultimas consultas")
    historico = chamar(cliente.obter, "/perguntas", limite=20)
    if historico is not None:
        if not historico:
            vazio("Esta sessao ainda nao fez nenhuma pergunta.")
        else:
            st.dataframe(historico, use_container_width=True, hide_index=True)

    st.subheader("Componentes mais citados nas perguntas")
    citados = chamar(cliente.obter, "/perguntas/mais-citados", limite=10)
    if citados is not None:
        if not citados:
            vazio("Nenhuma pergunta citou componente existente ainda.")
        else:
            st.dataframe(citados, use_container_width=True, hide_index=True)
            st.caption("pct_sem_erro mede a qualidade da traducao feita pelo modelo.")
