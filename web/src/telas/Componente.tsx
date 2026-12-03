import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  api,
  type Aprovacao,
  type AprovacaoSerie,
  type ComponenteDetalhe,
  type Preparo,
  type Trilha,
} from "../api/cliente";
import { BarrasRanqueadas, type ItemBarra } from "../componentes/BarrasRanqueadas";
import { Aviso, Desfecho, Vazio } from "../componentes/Estado";
import { GraficoPeriodos } from "../componentes/GraficoPeriodos";
import { GrafoTrilha } from "../componentes/GrafoTrilha";
import { Campo, Cartao, Metrica, Tabela } from "../componentes/Pecas";
import { SeloAmostra } from "../componentes/SeloAmostra";
import { SinalPreparo } from "../componentes/SinalPreparo";
import { useConsulta } from "../ganchos/useConsulta";

/*
  A tela do aluno, com tres blocos: a taxa de aprovacao, a trilha de
  pre-requisitos e o alerta de preparo. Chama F02, F04 e F14.
*/
export function Componente() {
  const { codigo = "" } = useParams();
  const [porPeriodo, setPorPeriodo] = useState(false);
  const [periodos, setPeriodos] = useState(5);
  const [sentido, setSentido] = useState<"EXIGE" | "DESTRAVA">("DESTRAVA");
  const [profundidade, setProfundidade] = useState(3);
  const [visaoTrilha, setVisaoTrilha] = useState<"grafo" | "tabela">("grafo");

  const detalhe = useConsulta<ComponenteDetalhe>(
    () => api.GET("/api/v1/componentes/{codigo}", { params: { path: { codigo } } }),
    [codigo],
  );

  const aprovacao = useConsulta<Aprovacao | AprovacaoSerie>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/aprovacao", {
        params: { path: { codigo }, query: { por_periodo: porPeriodo, periodos } },
      }),
    [codigo, porPeriodo, periodos],
  );

  const trilha = useConsulta<Trilha>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/trilha", {
        params: { path: { codigo }, query: { sentido, profundidade } },
      }),
    [codigo, sentido, profundidade],
  );

  const preparo = useConsulta<Preparo>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/preparo", { params: { path: { codigo } } }),
    [codigo],
  );

  return (
    <>
      <header className="cabecalho-tela">
        <Link to="/" style={{ fontSize: "0.8125rem" }}>
          voltar para a busca
        </Link>
        <h1>
          {detalhe.fase === "pronto"
            ? `${detalhe.dados.codigo} · ${detalhe.dados.nome}`
            : codigo}
        </h1>
        {detalhe.fase === "pronto" ? (
          <p>
            {detalhe.dados.unidade_responsavel ?? "unidade nao informada"} ·{" "}
            {detalhe.dados.carga_horaria ?? "?"} horas ·{" "}
            {detalhe.dados.tipo ?? "tipo nao informado"}
          </p>
        ) : null}
        <Desfecho estado={detalhe} />
      </header>

      {/* F02 ------------------------------------------------------------- */}
      <Cartao
        titulo="Taxa de aprovacao"
        funcao="F02"
        acao={
          <div className="controles" style={{ margin: 0 }}>
            <div className="alternador" role="group" aria-label="Agregacao">
              <button type="button" aria-pressed={!porPeriodo}
                      onClick={() => setPorPeriodo(false)}>
                Total
              </button>
              <button type="button" aria-pressed={porPeriodo}
                      onClick={() => setPorPeriodo(true)}>
                Por periodo
              </button>
            </div>
            <Campo rotulo={`Periodos encerrados: ${periodos}`}>
              <input type="range" min={1} max={15} value={periodos}
                     onChange={(e) => setPeriodos(Number(e.target.value))} />
            </Campo>
          </div>
        }
      >
        <Desfecho estado={aprovacao} />
        {aprovacao.fase === "pronto" ? (
          porPeriodo ? (
            <GraficoPeriodos serie={aprovacao.dados as AprovacaoSerie} />
          ) : (
            <TotalAprovacao dados={aprovacao.dados as Aprovacao} />
          )
        ) : null}
      </Cartao>

      {/* F04 ------------------------------------------------------------- */}
      <Cartao
        titulo="Trilha de pre-requisitos"
        funcao="F04"
        acao={
          <div className="controles" style={{ margin: 0 }}>
            <div className="alternador" role="group" aria-label="Sentido da trilha">
              <button type="button" aria-pressed={sentido === "EXIGE"}
                      onClick={() => setSentido("EXIGE")}>
                O que exige
              </button>
              <button type="button" aria-pressed={sentido === "DESTRAVA"}
                      onClick={() => setSentido("DESTRAVA")}>
                O que destrava
              </button>
            </div>
            <Campo rotulo={`Profundidade: ${profundidade}`}>
              <input type="range" min={1} max={5} value={profundidade}
                     onChange={(e) => setProfundidade(Number(e.target.value))} />
            </Campo>
            <div className="alternador" role="group" aria-label="Forma de ver a trilha">
              <button type="button" aria-pressed={visaoTrilha === "grafo"}
                      onClick={() => setVisaoTrilha("grafo")}>
                Grafo
              </button>
              <button type="button" aria-pressed={visaoTrilha === "tabela"}
                      onClick={() => setVisaoTrilha("tabela")}>
                Tabela
              </button>
            </div>
          </div>
        }
      >
        <p className="nota" style={{ marginBottom: "var(--r3)" }}>
          {sentido === "DESTRAVA"
            ? "O que deixo de cursar se reprovar aqui."
            : "O que preciso ter cursado antes."}
        </p>
        <Desfecho estado={trilha} />
        {trilha.fase === "pronto" ? (
          trilha.dados.itens.length === 0 ? (
            <Vazio>
              {sentido === "EXIGE"
                ? "Este componente nao exige pre-requisito na expressao publicada pela fonte."
                : "Nenhum componente depende deste na expressao publicada pela fonte."}
            </Vazio>
          ) : (
            <>
              {visaoTrilha === "grafo" ? (
                <GrafoTrilha
                  trilha={trilha.dados}
                  nomeAlvo={detalhe.fase === "pronto" ? detalhe.dados.nome : codigo}
                />
              ) : (
                <Tabela
                  colunas={[
                    { chave: "nivel", titulo: "Nivel", numero: true },
                    { chave: "codigo", titulo: "Codigo" },
                    { chave: "nome", titulo: "Nome" },
                    { chave: "veio", titulo: "Veio de" },
                    { chave: "ret", titulo: "Retencao", numero: true },
                  ]}
                >
                  {trilha.dados.itens.map((item) => (
                    <tr key={`${item.nivel}-${item.origem}-${item.codigo}`}>
                      <td className="numero">{item.nivel}</td>
                      <td className="codigo">
                        <Link to={`/componente/${item.codigo}`}>{item.codigo}</Link>
                      </td>
                      <td>{item.nome}</td>
                      <td className="codigo" style={{ color: "var(--tinta-fraca)" }}>
                        {item.origem ?? "—"}
                      </td>
                      <td className="numero">
                        {item.taxa_retencao === null ? "—" : `${item.taxa_retencao}%`}
                      </td>
                    </tr>
                  ))}
                </Tabela>
              )}
              <p className="nota" style={{ marginTop: "var(--r3)" }}>
                {trilha.dados.nota}
              </p>
            </>
          )
        ) : null}
      </Cartao>

      {/* F14 ------------------------------------------------------------- */}
      <Cartao titulo="Alerta de preparo" funcao="F14">
        <Desfecho estado={preparo} />
        {preparo.fase === "pronto" ? <BlocoPreparo dados={preparo.dados} /> : null}
      </Cartao>
    </>
  );
}

function TotalAprovacao({ dados }: { dados: Aprovacao }) {
  return (
    <>
      <div className="metricas">
        <Metrica
          rotulo="Aprovacao"
          valor={
            dados.taxa_aprovacao === null ? "sem dados" : `${dados.taxa_aprovacao}%`
          }
          pe={dados.janela ? `janela ${dados.janela.de} a ${dados.janela.ate}` : undefined}
        />
        <Metrica rotulo="Aprovados" valor={dados.aprovados.toLocaleString("pt-BR")} />
        <Metrica
          rotulo="Matriculas encerradas"
          valor={dados.encerradas.toLocaleString("pt-BR")}
          pe={`ultimos ${dados.periodos} periodos`}
        />
        <Metrica
          rotulo="Retencao"
          valor={dados.taxa_retencao === null ? "sem dados" : `${dados.taxa_retencao}%`}
          pe="trancamento entra na conta"
        />
      </div>

      {dados.encerradas === 0 ? (
        <div style={{ marginTop: "var(--r4)" }}>
          <Vazio>
            Nenhuma matricula encerrada nos ultimos {dados.periodos} periodos.
            Aumente a janela para alcancar semestres com oferta.
          </Vazio>
        </div>
      ) : dados.amostra_insuficiente ? (
        <div style={{ marginTop: "var(--r4)" }}>
          {/* R14 na tela, nao apenas no JSON. */}
          <Aviso titulo="Amostra insuficiente">
            Menos de 30 matriculas encerradas neste recorte. Os numeros absolutos
            valem; a porcentagem e fragil e nao deve ser comparada com a de um
            componente que tem milhares de matriculas.
          </Aviso>
        </div>
      ) : null}
    </>
  );
}

function BlocoPreparo({ dados }: { dados: Preparo }) {
  const itens: ItemBarra[] = dados.pre_requisitos.map((pre) => ({
    chave: pre.codigo,
    rotulo: pre.codigo,
    apoio: pre.nome,
    valor: pre.taxa_retencao,
    detalhe: `${pre.retidos} retidos em ${pre.encerradas} encerradas`,
    fragil: pre.amostra_insuficiente,
  }));

  return (
    <>
      <div className="metricas" style={{ marginBottom: "var(--r5)" }}>
        <Metrica
          rotulo="Retencao deste componente"
          valor={
            dados.taxa_retencao === null ? "sem dados" : `${dados.taxa_retencao}%`
          }
          pe={
            `${dados.encerradas.toLocaleString("pt-BR")} encerradas na janela ` +
            "inteira, e nao nos ultimos periodos do bloco acima"
          }
        />
      </div>

      {dados.pre_requisitos.length === 0 ? (
        <Vazio>
          Este componente nao tem pre-requisito cadastrado, entao nao ha com o que
          cruzar a retencao.
        </Vazio>
      ) : (
        <>
          {/* O sinal forte vem primeiro: a retencao propria do pre-requisito
              diz que ele reprova muito, o condicional diz se ele explica a
              reprovacao aqui. */}
          <h3 style={{ marginBottom: "var(--r2)" }}>
            Como chegou quem passou e quem ficou retido
          </h3>
          <p className="nota" style={{ marginBottom: "var(--r4)" }}>
            Nota media no pre-requisito antes de encarar este componente, pela
            primeira tentativa de cada discente, comparando os dois desfechos.
          </p>
          <SinalPreparo itens={dados.pre_requisitos} />

          <h3 style={{ marginTop: "var(--r6)", marginBottom: "var(--r3)" }}>
            Retencao de cada pre-requisito direto
          </h3>
          <p className="nota" style={{ marginBottom: "var(--r3)" }}>
            Sinal mais fraco: diz que o pre-requisito reprova muito, nao que ele
            explique a reprovacao aqui.
          </p>
          <BarrasRanqueadas itens={itens} />
          <div style={{ marginTop: "var(--r4)" }}>
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Codigo" },
                { chave: "nome", titulo: "Nome" },
                { chave: "retidos", titulo: "Retidos", numero: true },
                { chave: "encerradas", titulo: "Encerradas", numero: true },
                { chave: "taxa", titulo: "Retencao", numero: true },
                { chave: "amostra", titulo: "Amostra" },
              ]}
            >
              {dados.pre_requisitos.map((pre) => (
                <tr key={pre.codigo}>
                  <td className="codigo">
                    <Link to={`/componente/${pre.codigo}`}>{pre.codigo}</Link>
                  </td>
                  <td>{pre.nome}</td>
                  <td className="numero">{pre.retidos}</td>
                  <td className="numero">{pre.encerradas}</td>
                  <td className="numero">
                    {pre.taxa_retencao === null ? "sem dados" : `${pre.taxa_retencao}%`}
                  </td>
                  <td><SeloAmostra fragil={pre.amostra_insuficiente} /></td>
                </tr>
              ))}
            </Tabela>
          </div>
          <p className="nota" style={{ marginTop: "var(--r3)" }}>{dados.nota}</p>
        </>
      )}
    </>
  );
}
