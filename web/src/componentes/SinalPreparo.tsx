import { useState } from "react";

import type { Esquema } from "../api/cliente";
import { IconeAtencao, Vazio } from "./Estado";

type PreRequisito = Esquema["PreRequisitoRetencao"];

/*
  O sinal condicional do alerta de preparo, desenhado como halteres.

  A forma responde a pergunta: dois grupos medidos na mesma escala, e a
  distancia entre eles e o assunto. Duas barras lado a lado esconderiam
  justamente a distancia; dois pontos ligados por uma haste a mostram.

  Duas series, entao a legenda e obrigatoria e fica no topo do bloco, uma so
  para todas as linhas. O valor de cada ponto tambem aparece escrito, de modo
  que a identidade nunca depende so da cor.
*/

const LARGURA = 760;
const FAIXA = 34;
const ESQUERDA = 150;
const DIREITA = 120;
const NOTA_MAXIMA = 10;

export function SinalPreparo({ itens }: { itens: PreRequisito[] }) {
  const [ativo, setAtivo] = useState<number | null>(null);

  const comSinal = itens.filter(
    (item) => item.sinal && item.sinal.leitura !== "amostra_insuficiente",
  );
  const semAmostra = itens.filter(
    (item) => item.sinal?.leitura === "amostra_insuficiente",
  );
  const semCruzamento = itens.filter((item) => !item.sinal);

  if (comSinal.length === 0 && semAmostra.length === 0) {
    return (
      <Vazio>
        Nenhum discente cursou um destes pre-requisitos antes de encarar este
        componente na janela carregada, entao nao ha o que comparar.
      </Vazio>
    );
  }

  const util = LARGURA - ESQUERDA - DIREITA;
  const altura = Math.max(1, comSinal.length) * FAIXA + 30;
  const posicao = (nota: number) => ESQUERDA + (nota / NOTA_MAXIMA) * util;

  return (
    <>
      <div className="halteres-legenda">
        <span className="halteres-chave">
          <span className="halteres-ponto halteres-ponto-1" />
          nota media de quem depois passou
        </span>
        <span className="halteres-chave">
          <span className="halteres-ponto halteres-ponto-2" />
          nota media de quem depois ficou retido
        </span>
      </div>

      {comSinal.length > 0 ? (
        <div className="area-grafico">
          <svg className="grafico" viewBox={`0 0 ${LARGURA} ${altura}`} role="img"
               aria-label={
                 "Nota media no pre-requisito, por desfecho no componente: " +
                 comSinal
                   .map(
                     (item) =>
                       `${item.codigo}, quem passou ${item.sinal!.media_aprovados}, ` +
                       `quem ficou retido ${item.sinal!.media_retidos}`,
                   )
                   .join("; ")
               }>
            {[0, 2, 4, 6, 8, 10].map((nota) => (
              <g key={nota}>
                <line className="grafico-grade" x1={posicao(nota)} y1={4}
                      x2={posicao(nota)} y2={comSinal.length * FAIXA + 4} />
                <text className="grafico-tinta" x={posicao(nota)} y={altura - 8}
                      textAnchor="middle">
                  {nota}
                </text>
              </g>
            ))}

            {comSinal.map((item, indice) => {
              const sinal = item.sinal!;
              const y = indice * FAIXA + FAIXA / 2 + 4;
              const xRetidos = posicao(sinal.media_retidos ?? 0);
              const xAprovados = posicao(sinal.media_aprovados ?? 0);
              return (
                <g key={item.codigo}>
                  <text className="grafico-tinta" x={ESQUERDA - 10} y={y + 4}
                        textAnchor="end">
                    {item.codigo}
                  </text>
                  <line className="grafico-haste" x1={xRetidos} y1={y}
                        x2={xAprovados} y2={y} />
                  <circle className="grafico-ponto-2" cx={xRetidos} cy={y} r={5} />
                  <circle className="grafico-ponto" cx={xAprovados} cy={y} r={5} />
                  <text className="grafico-rotulo"
                        x={Math.max(xRetidos, xAprovados) + 12} y={y + 4}>
                    {comSinal2(sinal.diferenca)}
                  </text>
                  <rect className="grafico-alvo" x={0} y={indice * FAIXA + 4}
                        width={LARGURA} height={FAIXA} tabIndex={0}
                        onMouseEnter={() => setAtivo(indice)}
                        onMouseLeave={() => setAtivo(null)}
                        onFocus={() => setAtivo(indice)}
                        onBlur={() => setAtivo(null)}
                        aria-label={
                          `${item.codigo}: quem passou tirou ${sinal.media_aprovados} ` +
                          `em media, quem ficou retido tirou ${sinal.media_retidos}`
                        } />
                </g>
              );
            })}

            <line className="grafico-eixo" x1={ESQUERDA} y1={4}
                  x2={ESQUERDA} y2={comSinal.length * FAIXA + 4} />
          </svg>

          {ativo !== null ? (
            <div className="dica"
                 style={{
                   left: `${(ESQUERDA / LARGURA) * 100}%`,
                   top: `${((ativo * FAIXA + 4) / altura) * 100}%`,
                   transform: "translateY(-100%)",
                 }}>
              <span className="dica-titulo">{comSinal[ativo].nome}</span>
              <span className="dica-linha">
                passou no alvo: media {comSinal[ativo].sinal!.media_aprovados} (n={" "}
                {comSinal[ativo].sinal!.n_aprovados})
              </span>
              <br />
              <span className="dica-linha">
                ficou retido: media {comSinal[ativo].sinal!.media_retidos} (n={" "}
                {comSinal[ativo].sinal!.n_retidos})
              </span>
            </div>
          ) : null}
        </div>
      ) : null}

      <div style={{ marginTop: "var(--r4)", display: "grid", gap: "var(--r3)" }}>
        {comSinal.map((item) => (
          <Leitura key={item.codigo} item={item} />
        ))}
        {semAmostra.map((item) => (
          <Leitura key={item.codigo} item={item} />
        ))}
      </div>

      {semCruzamento.length > 0 ? (
        <p className="nota" style={{ marginTop: "var(--r3)" }}>
          Sem cruzamento possivel para{" "}
          {semCruzamento.map((item) => item.codigo).join(", ")}: nenhum discente
          da janela cursou esses pre-requisitos antes de encarar este componente.
        </p>
      ) : null}
    </>
  );
}

/** A diferenca sempre com sinal explicito: +0.61 le melhor que 0.61. */
function comSinal2(valor: number | null | undefined) {
  if (valor === null || valor === undefined) return "";
  return valor > 0 ? `+${valor.toFixed(2)}` : valor.toFixed(2);
}

function Leitura({ item }: { item: PreRequisito }) {
  const sinal = item.sinal!;

  if (sinal.leitura === "amostra_insuficiente") {
    return (
      <p className="leitura leitura-neutra">
        <IconeAtencao />
        <span>
          <strong>{item.codigo}</strong>: amostra insuficiente para comparar.
          Apenas {sinal.n_retidos} retidos e {sinal.n_aprovados} aprovados tem nota
          registrada nele antes do alvo.
        </span>
      </p>
    );
  }

  if (sinal.leitura === "nao_antecipa") {
    return (
      <p className="leitura leitura-neutra">
        <IconeIgual />
        <span>
          <strong>{item.codigo}</strong> nao antecipa o resultado: os dois grupos
          chegaram com nota parecida ({sinal.media_aprovados} contra{" "}
          {sinal.media_retidos}). Ir bem aqui nao protege la.
        </span>
      </p>
    );
  }

  return (
    <p className="leitura leitura-antecipa">
      <IconeSeta />
      <span>
        Quem tropeca neste componente costumava vir mais fraco de{" "}
        <strong>{item.codigo}</strong>: media {sinal.media_retidos} contra{" "}
        {sinal.media_aprovados} de quem passou, diferenca de{" "}
        {sinal.diferenca?.toFixed(2)} ponto
        {Math.abs(sinal.diferenca ?? 0) >= 2 ? "s" : ""}.{" "}
        {sinal.retidos_sem_nota_no_pre > 0 ? (
          <span style={{ color: "var(--tinta-fraca)", fontWeight: 400 }}>
            Outros {sinal.retidos_sem_nota_no_pre} retidos encararam o componente
            sem nota registrada neste pre-requisito.
          </span>
        ) : null}
      </span>
    </p>
  );
}

function IconeSeta() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 17 9 11l4 4 8-8" />
      <path d="M17 7h4v4" />
    </svg>
  );
}

function IconeIgual() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
         strokeLinecap="round" aria-hidden="true">
      <path d="M5 9h14M5 15h14" />
    </svg>
  );
}
