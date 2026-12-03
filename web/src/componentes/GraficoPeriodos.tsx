import { useId, useState } from "react";

import type { AprovacaoSerie } from "../api/cliente";
import { Vazio } from "./Estado";
import { SeloAmostra } from "./SeloAmostra";

/*
  F02 periodo a periodo. A pergunta e mudanca ao longo do tempo, entao a forma e
  linha, e nao barra.

  Serie unica, por isso nao ha legenda: o titulo do cartao ja diz o que esta
  plotado, e uma caixa com um unico quadradinho so repetiria o titulo.

  Rotulo direto so no ultimo ponto e no extremo. Numero em cima de todo ponto
  vira ruido e nao e lido; o eixo, a dica e a tabela carregam o resto.
*/

const LARGURA = 760;
const ALTURA = 230;
const MARGEM = { topo: 18, direita: 56, baixo: 34, esquerda: 42 };

type Ponto = {
  rotulo: string;
  taxa: number;
  aprovados: number;
  encerradas: number;
  fragil: boolean;
  x: number;
  y: number;
};

export function GraficoPeriodos({ serie }: { serie: AprovacaoSerie }) {
  const [visao, setVisao] = useState<"grafico" | "tabela">("grafico");
  const [ativo, setAtivo] = useState<number | null>(null);
  const idClip = useId();

  const linhas = serie.series ?? [];
  if (linhas.length === 0) {
    return (
      <Vazio>
        Nenhuma matricula encerrada nos periodos escolhidos. Aumente a janela de
        periodos para alcancar semestres com oferta.
      </Vazio>
    );
  }

  const util = {
    largura: LARGURA - MARGEM.esquerda - MARGEM.direita,
    altura: ALTURA - MARGEM.topo - MARGEM.baixo,
  };

  const pontos: Ponto[] = linhas.map((item, indice) => {
    const taxa = item.taxa_aprovacao ?? 0;
    const passo = linhas.length === 1 ? 0 : indice / (linhas.length - 1);
    return {
      rotulo: `${item.ano}.${item.periodo}`,
      taxa,
      aprovados: item.aprovados,
      encerradas: item.encerradas,
      fragil: item.amostra_insuficiente,
      x: MARGEM.esquerda + passo * util.largura,
      y: MARGEM.topo + (1 - taxa / 100) * util.altura,
    };
  });

  const caminho = pontos.map((p, i) => `${i === 0 ? "M" : "L"}${p.x} ${p.y}`).join(" ");
  const base = MARGEM.topo + util.altura;
  const area = `${caminho} L${pontos[pontos.length - 1].x} ${base} L${pontos[0].x} ${base} Z`;

  const ultimo = pontos[pontos.length - 1];
  const menor = pontos.reduce((a, b) => (b.taxa < a.taxa ? b : a));
  // Rotula o ultimo e o pior, e so quando nao sao o mesmo ponto nem vizinhos.
  const rotulados = new Set<number>([pontos.indexOf(ultimo)]);
  if (Math.abs(pontos.indexOf(menor) - pontos.indexOf(ultimo)) > 1) {
    rotulados.add(pontos.indexOf(menor));
  }

  const algumFragil = pontos.some((p) => p.fragil);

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
        <Tabela pontos={pontos} />
      ) : (
        <div className="area-grafico">
          <svg className="grafico" viewBox={`0 0 ${LARGURA} ${ALTURA}`}
               role="img"
               aria-label={
                 `Taxa de aprovacao de ${serie.codigo} por periodo, de ` +
                 `${pontos[0].rotulo} a ${ultimo.rotulo}. ` +
                 pontos.map((p) => `${p.rotulo}: ${p.taxa}%`).join("; ")
               }>
            <defs>
              <clipPath id={idClip}>
                <rect x={MARGEM.esquerda} y={MARGEM.topo}
                      width={util.largura} height={util.altura} />
              </clipPath>
            </defs>

            {[0, 25, 50, 75, 100].map((valor) => {
              const y = MARGEM.topo + (1 - valor / 100) * util.altura;
              return (
                <g key={valor}>
                  <line className="grafico-grade" x1={MARGEM.esquerda} y1={y}
                        x2={MARGEM.esquerda + util.largura} y2={y} />
                  <text className="grafico-tinta" x={MARGEM.esquerda - 8} y={y + 4}
                        textAnchor="end">
                    {valor}
                  </text>
                </g>
              );
            })}

            <g clipPath={`url(#${idClip})`}>
              <path className="grafico-area" d={area} />
              <path className="grafico-linha" d={caminho} />
            </g>

            {pontos.map((p, i) => (
              <g key={p.rotulo}>
                <circle className="grafico-ponto" cx={p.x} cy={p.y} r={4} />
                <rect className="grafico-alvo" x={p.x - 16} y={MARGEM.topo}
                      width={32} height={util.altura}
                      onMouseEnter={() => setAtivo(i)}
                      onMouseLeave={() => setAtivo(null)}
                      onFocus={() => setAtivo(i)}
                      onBlur={() => setAtivo(null)}
                      tabIndex={0}
                      aria-label={`${p.rotulo}: ${p.taxa} por cento, ${p.aprovados} de ${p.encerradas}`} />
                {rotulados.has(i) ? (
                  <text className="grafico-rotulo"
                        x={i === pontos.length - 1 ? p.x + 10 : p.x}
                        /* O extremo inferior rotula por baixo, senao o texto
                           encosta na propria linha. */
                        y={i === pontos.length - 1 ? p.y + 4 : p.y + 18}
                        textAnchor={i === pontos.length - 1 ? "start" : "middle"}>
                    {p.taxa}%
                  </text>
                ) : null}
              </g>
            ))}

            <line className="grafico-eixo" x1={MARGEM.esquerda} y1={base}
                  x2={MARGEM.esquerda + util.largura} y2={base} />

            {pontos.map((p, i) => {
              const mostrar =
                pontos.length <= 8 || i === 0 || i === pontos.length - 1 ||
                i % Math.ceil(pontos.length / 6) === 0;
              return mostrar ? (
                <text key={p.rotulo} className="grafico-tinta" x={p.x} y={ALTURA - 12}
                      textAnchor="middle">
                  {p.rotulo}
                </text>
              ) : null;
            })}

            <text className="grafico-tinta" x={MARGEM.esquerda - 8} y={MARGEM.topo - 6}
                  textAnchor="end">
              %
            </text>
          </svg>

          {ativo !== null ? (
            <div className="dica"
                 style={{
                   left: `${(pontos[ativo].x / LARGURA) * 100}%`,
                   top: `${(pontos[ativo].y / ALTURA) * 100}%`,
                   transform: "translate(-50%, calc(-100% - 12px))",
                 }}>
              <span className="dica-titulo">{pontos[ativo].rotulo}</span>
              <span className="dica-linha">
                {pontos[ativo].taxa}% de aprovacao
              </span>
              <br />
              <span className="dica-linha">
                {pontos[ativo].aprovados} de {pontos[ativo].encerradas} encerradas
              </span>
            </div>
          ) : null}
        </div>
      )}

      {algumFragil ? (
        <p className="nota" style={{ marginTop: "var(--r3)" }}>
          Periodos marcados com amostra insuficiente aparecem na tabela. Abaixo de
          30 matriculas encerradas a porcentagem e fragil e nao deve ser comparada
          com a de um periodo cheio.
        </p>
      ) : null}
    </>
  );
}

function Tabela({ pontos }: { pontos: Ponto[] }) {
  return (
    <div className="envoltorio-tabela">
      <table>
        <thead>
          <tr>
            <th>Periodo</th>
            <th className="numero">Aprovados</th>
            <th className="numero">Encerradas</th>
            <th className="numero">Aprovacao</th>
            <th>Amostra</th>
          </tr>
        </thead>
        <tbody>
          {pontos.map((p) => (
            <tr key={p.rotulo}>
              <td className="codigo">{p.rotulo}</td>
              <td className="numero">{p.aprovados}</td>
              <td className="numero">{p.encerradas}</td>
              <td className="numero">{p.taxa}%</td>
              <td><SeloAmostra fragil={p.fragil} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
