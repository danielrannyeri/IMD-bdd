import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import {
  api,
  type Aprovacao,
  type AprovacaoSerie,
  type ComponenteDetalhe,
  type Diagnostico,
  type Equivalencias,
  type Equivalente,
  type Preparo,
  type Trilha,
} from "../api/cliente";
import { BarrasRanqueadas, type ItemBarra } from "../componentes/BarrasRanqueadas";
import { Aviso, Desfecho, Vazio } from "../componentes/Estado";
import { GraficoPeriodos } from "../componentes/GraficoPeriodos";
import { GrafoTrilha } from "../componentes/GrafoTrilha";
import { Campo, Cartao, Metrica, Tabela } from "../componentes/Pecas";
import { SeloAmostra } from "../componentes/SeloAmostra";
import { SeloOrigem } from "../componentes/SeloOrigem";
import { explicarOrigem } from "../origem";
import { ContasDaTaxa, SemDados, SituacoesForaDaConta } from "../componentes/SemDados";
import { SinalPreparo } from "../componentes/SinalPreparo";
import { useConsulta } from "../ganchos/useConsulta";

/*
  A tela do aluno. Chama F02, F04, F14, a equivalencia e o diagnostico.

  A ordem dos blocos segue a ordem das perguntas que o aluno faz: esta materia
  tem dado? quanto reprova? posso trocar por outra? o que ela trava? como me
  preparo? O diagnostico vem primeiro de proposito: quando a resposta e "nao
  ha dado", saber disso de cara evita ler tres cartoes vazios ate concluir.
*/
export function Componente() {
  const { codigo = "" } = useParams();
  const [porPeriodo, setPorPeriodo] = useState(false);
  const [periodos, setPeriodos] = useState(5);
  // Equivalencia para codigo aposentado continua sendo equivalencia de
  // verdade, e some da tela por padrao porque o aluno nao pode cursar o que
  // nao abre turma. Fica a um clique, nao apagada.
  const [verAposentadas, setVerAposentadas] = useState(false);
  const [sentido, setSentido] = useState<"EXIGE" | "DESTRAVA">("DESTRAVA");
  const [profundidade, setProfundidade] = useState(3);
  const [visaoTrilha, setVisaoTrilha] = useState<"grafo" | "tabela">("grafo");

  const detalhe = useConsulta<ComponenteDetalhe>(
    () => api.GET("/api/v1/componentes/{codigo}", { params: { path: { codigo } } }),
    [codigo],
  );

  const diagnostico = useConsulta<Diagnostico>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/diagnostico", {
        params: { path: { codigo } },
      }),
    [codigo],
  );

  const aprovacao = useConsulta<Aprovacao | AprovacaoSerie>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/aprovacao", {
        params: { path: { codigo }, query: { por_periodo: porPeriodo, periodos } },
      }),
    [codigo, porPeriodo, periodos],
  );

  const equivalentes = useConsulta<Equivalencias>(
    () =>
      api.GET("/api/v1/componentes/{codigo}/equivalentes", {
        params: { path: { codigo } },
      }),
    [codigo],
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

  const semDado =
    diagnostico.fase === "pronto" && diagnostico.dados.motivo !== "COMPLETO";
  const nota = diagnostico.fase === "pronto" ? diagnostico.dados : null;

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
          {detalhe.fase === "pronto" ? (
            <>
              {" "}
              <SeloOrigem origem={detalhe.dados.origem_escopo} />
            </>
          ) : null}
        </h1>
        {detalhe.fase === "pronto" ? (
          <>
            <p>
              {detalhe.dados.unidade_responsavel ?? "unidade não informada"} ·{" "}
              {detalhe.dados.carga_horaria ?? "?"} horas ·{" "}
              {detalhe.dados.tipo ?? "tipo não informado"}
            </p>
            {detalhe.dados.origem_escopo !== "NUCLEO" ? (
              <p className="nota">
                {explicarOrigem(
                  detalhe.dados.origem_escopo,
                  detalhe.dados.unidade_responsavel ?? null,
                )}
              </p>
            ) : null}
          </>
        ) : null}
        <Desfecho estado={detalhe} />
      </header>

      {/* Diagnostico ----------------------------------------------------- */}
      {semDado && nota ? (
        <Cartao titulo="Por que esta matéria aparece sem número">
          <SemDados diagnostico={nota} />
        </Cartao>
      ) : null}

      {/* F02 ------------------------------------------------------------- */}
      <Cartao
        titulo="Taxa de aprovação"
        funcao="F02"
        acao={
          <div className="controles" style={{ margin: 0 }}>
            <div className="alternador" role="group" aria-label="Agregação">
              <button type="button" aria-pressed={!porPeriodo}
                      onClick={() => setPorPeriodo(false)}>
                Total
              </button>
              <button type="button" aria-pressed={porPeriodo}
                      onClick={() => setPorPeriodo(true)}>
                Por período
              </button>
            </div>
            <Campo rotulo={`Períodos encerrados: ${periodos}`}>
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
            <TotalAprovacao dados={aprovacao.dados as Aprovacao}
                            motivo={nota?.motivo} />
          )
        ) : null}

        {nota ? (
          <>
            <SituacoesForaDaConta diagnostico={nota} />
            <ContasDaTaxa
              diagnostico={nota}
              taxa={
                aprovacao.fase === "pronto" && !porPeriodo
                  ? (aprovacao.dados as Aprovacao)
                  : null
              }
            />
          </>
        ) : null}
      </Cartao>

      {/* Equivalencia ---------------------------------------------------- */}
      {equivalentes.fase === "pronto" && equivalentes.dados.itens.length > 0 ? (
        <Cartao
          titulo="Por qual matéria dá para trocar"
          nota={equivalentes.dados.nota}
        >
          <p className="nota" style={{ marginBottom: "var(--r3)" }}>
            A fonte declara estas matérias intercambiáveis com{" "}
            <span className="codigo">{codigo}</span>. A retenção de cada uma vem
            junto, porque a pergunta não é só por qual dá para trocar, e sim se
            a troca vale a pena.
          </p>
          <Tabela
            colunas={[
              { chave: "codigo", titulo: "Código" },
              { chave: "nome", titulo: "Nome" },
              { chave: "origem", titulo: "Origem" },
              { chave: "ret", titulo: "Retenção", numero: true },
              { chave: "enc", titulo: "Encerradas", numero: true },
              { chave: "oferta", titulo: "Última oferta" },
            ]}
          >
            {ordenarEquivalentes(equivalentes.dados.itens, verAposentadas)
              .map((item) => (
              <tr key={item.codigo}>
                <td className="codigo">
                  <Link to={`/componente/${item.codigo}`}>{item.codigo}</Link>
                </td>
                <td>{item.nome}</td>
                <td><SeloOrigem origem={item.origem_escopo} /></td>
                <td className="numero">
                  {item.taxa_retencao === null ? "—" : `${item.taxa_retencao}%`}
                  {item.amostra_insuficiente ? (
                    <> <SeloAmostra fragil /></>
                  ) : null}
                </td>
                <td className="numero">{item.encerradas.toLocaleString("pt-BR")}</td>
                <td>{item.ultima_oferta ?? "nunca ofertada"}</td>
              </tr>
            ))}
          </Tabela>
          <AvisoAposentadas
            itens={equivalentes.dados.itens}
            mostrando={verAposentadas}
            alternar={() => setVerAposentadas((valor) => !valor)}
          />
        </Cartao>
      ) : null}

      {/* F04 ------------------------------------------------------------- */}
      <Cartao
        titulo="Trilha de pré-requisitos"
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
                ? "Esta matéria não exige pré-requisito na expressão publicada pela fonte."
                : "Nenhuma matéria depende desta na expressão publicada pela fonte."}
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
                    { chave: "nivel", titulo: "Nível", numero: true },
                    { chave: "codigo", titulo: "Código" },
                    { chave: "nome", titulo: "Nome" },
                    { chave: "veio", titulo: "Veio de" },
                    { chave: "ret", titulo: "Retenção", numero: true },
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

/**
 * Equivalentes uteis primeiro, aposentados por ultimo e so quando pedidos.
 *
 * "Util" aqui e a materia que ainda abre turma: a lista existe para o aluno
 * decidir por qual trocar, e nao da para trocar por codigo que nao e ofertado
 * ha anos. Entre as que abrem, a oferta mais recente vem primeiro.
 */
function ordenarEquivalentes(itens: Equivalente[], incluirAposentadas: boolean) {
  const periodo = (valor: string | null | undefined) =>
    valor ? Number(valor.replace(".", "")) : -1;
  const vivas = itens.filter((item) => item.ultima_oferta != null);
  const aposentadas = itens.filter((item) => item.ultima_oferta == null);
  // Se nenhuma abre turma, esconder tudo deixaria um cartao vazio dizendo que
  // ha equivalentes. Nesse caso elas aparecem, e o aviso explica.
  const mostrar = incluirAposentadas || vivas.length === 0
    ? [...vivas, ...aposentadas]
    : vivas;
  return [...mostrar].sort((a, b) => {
    const diferenca = periodo(b.ultima_oferta) - periodo(a.ultima_oferta);
    return diferenca !== 0 ? diferenca : a.codigo.localeCompare(b.codigo);
  });
}

function AvisoAposentadas({
  itens, mostrando, alternar,
}: {
  itens: Equivalente[];
  mostrando: boolean;
  alternar: () => void;
}) {
  const aposentadas = itens.filter((item) => item.ultima_oferta == null).length;
  if (aposentadas === 0) return null;
  const todasAposentadas = aposentadas === itens.length;
  return (
    <p className="nota" style={{ marginTop: "var(--r3)" }}>
      {todasAposentadas ? (
        <>
          Nenhuma destas abre turma na janela carregada: a equivalência consta
          do catálogo, mas não há oferta recente por onde trocar.
        </>
      ) : (
        <>
          {mostrando
            ? `Mostrando também ${aposentadas} que não abrem turma na janela carregada. `
            : `${aposentadas} ${aposentadas === 1
                ? "equivalente não abre turma" : "equivalentes não abrem turma"}` +
              " na janela carregada e ficou de fora da lista. "}
          <button type="button" className="elo-nota" onClick={alternar}>
            {mostrando ? "mostrar só as ofertadas" : "mostrar mesmo assim"}
          </button>
        </>
      )}
    </p>
  );
}

function TotalAprovacao(
  { dados, motivo }: { dados: Aprovacao; motivo?: Diagnostico["motivo"] },
) {
  return (
    <>
      <div className="metricas">
        <Metrica
          rotulo="Aprovação"
          valor={
            dados.taxa_aprovacao === null ? "sem dados" : `${dados.taxa_aprovacao}%`
          }
          /* A taxa sai dos ultimos N periodos encerrados, nao da janela
             inteira. O rotulo dizia "janela de..ate", e atribuia o numero a
             um intervalo que nao foi o usado. */
          pe={`últimos ${dados.periodos} períodos encerrados`}
        />
        <Metrica rotulo="Aprovados" valor={dados.aprovados.toLocaleString("pt-BR")} />
        <Metrica
          rotulo="Matrículas encerradas"
          valor={dados.encerradas.toLocaleString("pt-BR")}
          pe={`últimos ${dados.periodos} períodos`}
        />
        <Metrica
          rotulo="Retenção"
          valor={dados.taxa_retencao === null ? "sem dados" : `${dados.taxa_retencao}%`}
          pe="trancamento entra na conta"
        />
      </div>

      {dados.encerradas === 0 ? (
        <div style={{ marginTop: "var(--r4)" }}>
          <Vazio>
            {/* Mandar aumentar a janela so ajuda quando existe semestre com
                oferta para alcancar. Numa materia que nunca abriu turma, o
                conselho e falso: o controle vai ate o fim e o numero continua
                zero. O diagnostico ja sabe qual dos casos e este. */}
            {motivo === "SEM_TURMA" ? (
              <>
                Esta matéria nunca abriu turma na janela carregada, então não há
                matrícula para contar em nenhum recorte. Aumentar a janela não
                muda este número.
              </>
            ) : motivo === "TURMA_SEM_MATRICULA" ? (
              <>
                As turmas desta matéria não têm matrícula publicada na fonte,
                então não há desfecho para contar.
              </>
            ) : (
              <>
                Nenhuma matrícula encerrada nos últimos {dados.periodos}{" "}
                períodos. Aumente a janela para alcançar semestres com oferta.
              </>
            )}
          </Vazio>
        </div>
      ) : dados.amostra_insuficiente ? (
        <div style={{ marginTop: "var(--r4)" }}>
          {/* R14 na tela, nao apenas no JSON. */}
          <Aviso titulo="Amostra insuficiente">
            Menos de 30 matrículas encerradas neste recorte. Os números absolutos
            valem; a porcentagem é frágil e não deve ser comparada com a de uma
            matéria que tem milhares de matrículas.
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
          rotulo="Retenção desta matéria"
          valor={
            dados.taxa_retencao === null ? "sem dados" : `${dados.taxa_retencao}%`
          }
          pe={
            `${dados.encerradas.toLocaleString("pt-BR")} encerradas na janela ` +
            "inteira, e não nos últimos períodos do bloco acima"
          }
        />
      </div>

      {dados.pre_requisitos.length === 0 ? (
        <Vazio>
          Esta matéria não tem pré-requisito cadastrado, então não há com o que
          cruzar a retenção.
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
            Nota média no pré-requisito antes de encarar esta matéria, pela
            primeira tentativa de cada discente, comparando os dois desfechos.
          </p>
          <SinalPreparo itens={dados.pre_requisitos} />

          <h3 style={{ marginTop: "var(--r6)", marginBottom: "var(--r3)" }}>
            Retenção de cada pré-requisito direto
          </h3>
          <p className="nota" style={{ marginBottom: "var(--r3)" }}>
            Sinal mais fraco: diz que o pré-requisito reprova muito, não que ele
            explique a reprovação aqui.
          </p>
          <BarrasRanqueadas itens={itens} />
          <div style={{ marginTop: "var(--r4)" }}>
            <Tabela
              colunas={[
                { chave: "codigo", titulo: "Código" },
                { chave: "nome", titulo: "Nome" },
                { chave: "retidos", titulo: "Retidos", numero: true },
                { chave: "encerradas", titulo: "Encerradas", numero: true },
                { chave: "taxa", titulo: "Retenção", numero: true },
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
