import { useState } from "react";

import type { Esquema } from "../api/cliente";
import { Vazio } from "./Estado";
import { SeloAmostra } from "./SeloAmostra";

type Semestre = Esquema["SemestreCurriculo"];

/*
  Onde o curriculo trava, semestre a semestre.

  Colunas, e nao barras horizontais, porque o eixo e uma sequencia natural: o
  semestre 1 vem antes do 2, e a leitura da esquerda para a direita e a propria
  progressao do aluno no curso.

  Serie unica, sem legenda, com o valor na cabeca de cada coluna. A cor nao
  codifica nada; a altura carrega a magnitude.
*/

const LARGURA = 760;
const ALTURA = 240;
const MARGEM = { topo: 26, direita: 16, baixo: 46, esquerda: 42 };
const ESPESSURA_MAXIMA = 24;

export function ColunasSemestre({ itens }: { itens: Semestre[] }) {
  const [visao, setVisao] = useState<"grafico" | "tabela">("grafico");
  const [ativo, setAtivo] = useState<number | null>(null);

  if (itens.length === 0) {
    return (
      <Vazio>
        Nenhum componente deste curriculo tem semestre sugerido e matricula
        encerrada na janela escolhida.
      </Vazio>
    );
  }

  const util = {
    largura: LARGURA - MARGEM.esquerda - MARGEM.direita,
    altura: ALTURA - MARGEM.topo - MARGEM.baixo,
  };
  const base = MARGEM.topo + util.altura;
  const passo = util.largura / itens.length;
  const espessura = Math.min(ESPESSURA_MAXIMA, passo * 0.5);
  const teto = Math.max(50, ...itens.map((i) => i.taxa_retencao ?? 0));

  return (
    <>
      <div className="visao">
        <div className="alternador" role="group" aria-label="Forma de ver os dados">
          <button type="button" aria-pressed={visao === "grafico"}
                  onClick={() => setVisao("grafico")}>
            Grafico
          </button>
          <button type="button" aria-pressed={visao === "tabela"}
                  onClick={() => setVisao("tabela")}>
            Tabela
          </button>
        </div>
      </div>

      {visao === "tabela" ? (
        <div className="envoltorio-tabela">
          <table>
            <thead>
              <tr>
                <th>Semestre</th>
                <th className="numero">Componentes</th>
                <th className="numero">Retidos</th>
                <th className="numero">Encerradas</th>
                <th className="numero">Retencao</th>
                <th>Amostra</th>
              </tr>
            </thead>
            <tbody>
              {itens.map((item) => (
                <tr key={item.semestre}>
                  <td className="codigo">{item.semestre}</td>
                  <td className="numero">{item.componentes}</td>
                  <td className="numero">{item.retidos}</td>
                  <td className="numero">{item.encerradas}</td>
                  <td className="numero">
                    {item.taxa_retencao === null ? "—" : `${item.taxa_retencao}%`}
                  </td>
                  <td><SeloAmostra fragil={item.amostra_insuficiente} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="area-grafico">
          <svg className="grafico" viewBox={`0 0 ${LARGURA} ${ALTURA}`} role="img"
               aria-label={
                 "Retencao por semestre sugerido do curriculo: " +
                 itens
                   .map((i) => `semestre ${i.semestre}, ${i.taxa_retencao ?? 0} por cento`)
                   .join("; ")
               }>
            {[0, teto / 2, teto].map((valor) => {
              const y = base - (valor / teto) * util.altura;
              return (
                <g key={valor}>
                  <line className="grafico-grade" x1={MARGEM.esquerda} y1={y}
                        x2={MARGEM.esquerda + util.largura} y2={y} />
                  <text className="grafico-tinta" x={MARGEM.esquerda - 8} y={y + 4}
                        textAnchor="end">
                    {Math.round(valor)}%
                  </text>
                </g>
              );
            })}

            {itens.map((item, indice) => {
              const valor = item.taxa_retencao ?? 0;
              const altura = Math.max(2, (valor / teto) * util.altura);
              const centro = MARGEM.esquerda + passo * (indice + 0.5);
              const x = centro - espessura / 2;
              const y = base - altura;
              return (
                <g key={item.semestre}>
                  {/* Cabeca arredondada de 4px, quadrada na linha de base. */}
                  <path className="grafico-barra"
                        d={cabecaArredondada(x, y, espessura, altura, 4)} />
                  <text className="grafico-rotulo" x={centro} y={y - 8}
                        textAnchor="middle">
                    {valor}%
                  </text>
                  <text className="grafico-tinta" x={centro} y={base + 18}
                        textAnchor="middle">
                    {item.semestre}
                  </text>
                  <rect className="grafico-alvo"
                        x={MARGEM.esquerda + passo * indice} y={MARGEM.topo}
                        width={passo} height={util.altura} tabIndex={0}
                        onMouseEnter={() => setAtivo(indice)}
                        onMouseLeave={() => setAtivo(null)}
                        onFocus={() => setAtivo(indice)}
                        onBlur={() => setAtivo(null)}
                        aria-label={
                          `Semestre ${item.semestre}: ${valor} por cento de ` +
                          `retencao, ${item.retidos} em ${item.encerradas}`
                        } />
                </g>
              );
            })}

            <line className="grafico-eixo" x1={MARGEM.esquerda} y1={base}
                  x2={MARGEM.esquerda + util.largura} y2={base} />
            <text className="grafico-tinta" x={MARGEM.esquerda + util.largura / 2}
                  y={ALTURA - 8} textAnchor="middle">
              semestre sugerido no curriculo
            </text>
          </svg>

          {ativo !== null ? (
            <div className="dica"
                 style={{
                   left: `${((MARGEM.esquerda + passo * (ativo + 0.5)) / LARGURA) * 100}%`,
                   top: 0,
                   transform: "translate(-50%, -8px)",
                 }}>
              <span className="dica-titulo">Semestre {itens[ativo].semestre}</span>
              <span className="dica-linha">
                {itens[ativo].retidos} retidos em {itens[ativo].encerradas} encerradas
              </span>
              <br />
              <span className="dica-linha">
                {itens[ativo].componentes} componentes obrigatorios
              </span>
            </div>
          ) : null}
        </div>
      )}
    </>
  );
}

function cabecaArredondada(
  x: number, y: number, largura: number, altura: number, raio: number,
) {
  const r = Math.min(raio, altura, largura / 2);
  return [
    `M${x} ${y + altura}`,
    `V${y + r}`,
    `Q${x} ${y} ${x + r} ${y}`,
    `H${x + largura - r}`,
    `Q${x + largura} ${y} ${x + largura} ${y + r}`,
    `V${y + altura}`,
    "Z",
  ].join(" ");
}
