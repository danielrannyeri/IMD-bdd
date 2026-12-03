import type { OrigemEscopo } from "./api/cliente";

/*
  Por que uma materia esta na base.

  Mora fora do componente de tela porque e dado, nao desenho: o mapa de
  rotulos e a frase longa sao usados pelo selo e pelo cabecalho da materia, e
  um arquivo que exporta componente e constante junto quebra o recarregamento
  rapido do Vite.
*/

export const ORIGENS: Record<
  OrigemEscopo,
  { rotulo: string; titulo: string; classe: string }
> = {
  NUCLEO: {
    rotulo: "ECT/IMD",
    titulo:
      "Matéria da Escola de Ciências e Tecnologia ou do Instituto Metrópole Digital",
    classe: "origem-nucleo",
  },
  EQUIVALENTE: {
    rotulo: "equivalente",
    titulo:
      "De outra unidade. Está aqui porque a fonte a declara intercambiável " +
      "com uma matéria da ECT ou do IMD",
    classe: "origem-equivalente",
  },
  PRE_REQUISITO: {
    rotulo: "pré-requisito",
    titulo:
      "De outra unidade. Está aqui porque é exigida antes de uma matéria da " +
      "ECT ou do IMD",
    classe: "origem-pre",
  },
};

/** A frase longa, para o cabecalho da tela de materia. */
export function explicarOrigem(
  origem: OrigemEscopo,
  unidade: string | null,
): string {
  if (origem === "NUCLEO") return "";
  const de = unidade ? ` (${unidade})` : "";
  return origem === "EQUIVALENTE"
    ? `Esta matéria não é da ECT nem do IMD${de}. Ela aparece no Trilha porque a fonte a declara equivalente a uma matéria dessas unidades.`
    : `Esta matéria não é da ECT nem do IMD${de}. Ela aparece no Trilha porque é pré-requisito de uma matéria dessas unidades.`;
}
